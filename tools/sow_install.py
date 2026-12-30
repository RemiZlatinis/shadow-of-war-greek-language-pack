#!/usr/bin/env python3
"""Greek localization installer for Middle-earth: Shadow of War (Definitive Edition, Steam).

Works on Linux / Steam (including CachyOS / Arch) with Python 3 stdlib only.
No root needed.  Never modifies a stock game file without a verified backup.

Install mode: overlay (default and only)
    Creates ``<game>/el_overlay/`` containing only the replacement payloads:

      el_overlay/database/string/enus/string.strdb        (raw SKDB v9 string table)
      el_overlay/interface/bundles/gfx/font_latin.embb    (EMBB v5 wrapper + Scaleform GFX)
      el_overlay/interface/bundles/gfx/font_latin.bndl    (BNDL v6 asset manifest, when present)
      el_overlay/interface/fonts/fonts_latin.gfx          (raw GFX route, when present)

    and inserts ``..\\el_overlay`` into ``<game>/x64/default.archcfg`` immediately
    after ``..\\HotChunk.Arch06`` (or after the last non-blank stock line when
    that line is absent).  The original bytes are preserved apart from our one
    CRLF line; stock ``*.arch06`` archives and loose ``Game/`` files are never
    touched.  Restore puts the original ``default.archcfg`` bytes back and
    removes the overlay files and backup folder.

Commands: install (default), --check, --restore, --dry-run.
"""

from __future__ import annotations

import argparse
import array
import hashlib
import json
import os
import posixpath
import re
import shutil
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

VERSION = "0.3.0"
TOOL_NAME = "shadow-of-war-greek"

# Never leave __pycache__/*.pyc inside the package folder or the game folder.
sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
BASE_DIR = SCRIPT_DIR.parent

BACKUP_DIRNAME = "_greek_mod_backup"
OVERLAY_DIRNAME = "el_overlay"
OVERLAY_LINE = b"..\\el_overlay"
_MARKER_LINES = {b"..\\el_overlay", b"../el_overlay"}
_HOTCHUNK_LINES = {b"..\\hotchunk.arch06", b"../hotchunk.arch06"}
ARCHCFG_REL = "x64/default.archcfg"
APP_ID = "356190"

_GREEK_RE = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")

# Language styles selectable at install time.
STYLES = {
    "full": {
        "label": "Full Greek (UI, menus, items, dialogue and subtitles)",
        "strings": "string.strdb",
    },
    "subtitles": {
        "label": "Subtitles & dialogue only (UI, menus, items stay English)",
        "strings": "string.subtitles.strdb",
    },
}
DEFAULT_STYLE = "full"
STYLE_ALIASES = {"subs": "subtitles", "sub": "subtitles", "dialog": "subtitles", "dialogue": "subtitles"}

# payload name -> (group, description, required)
PAYLOAD_FILES = {
    "string.strdb": ("strings", "Greek string table (full, raw SKDB v9)", False),
    "string.subtitles.strdb": ("strings", "subtitles & dialogue string table (mixed, raw SKDB v9)", False),
    "font_latin.embb": ("font", "Greek-capable font bundle (EMBB wrapper + GFX)", True),
    "font_latin.bndl": ("font", "font bundle asset manifest (BNDL v6, optional)", False),
    "fonts_latin.gfx": ("font", "raw Scaleform GFX font (raw overlay route, optional)", False),
}
OPTIONAL_PAYLOADS = {"font_latin.bndl", "fonts_latin.gfx"}

# Overlay targets relative to the game root.  Two public overlay routes exist:
#   wrapped (awgs / Thai 2025): interface/bundles/gfx/font_latin.embb (+ .bndl)
#   raw GFX (Poormaz Persian 2026): interface/fonts/fonts_latin.gfx
# Both are installed together from the same GFX when the payloads are present.
# sow-ce ui.html mentions interface/bundles/font_latin.embb, so the wrapped
# path stays configurable (--font-overlay-rel / --font-both).
STRING_OVERLAY_REL = "el_overlay/database/string/enus/string.strdb"
FONT_OVERLAY_REL_DEFAULT = "el_overlay/interface/bundles/gfx/font_latin.embb"
FONT_OVERLAY_REL_ALT = "el_overlay/interface/bundles/font_latin.embb"
RAW_GFX_OVERLAY_REL = "el_overlay/interface/fonts/fonts_latin.gfx"


def overlay_files_for(
    font_rels: list[str],
    include_bndl: bool = False,
    include_raw_gfx: bool = False,
    strings_payload: str = "string.strdb",
) -> dict[str, str]:
    """Ordered overlay map: game-relative destination -> payload name."""
    out = {STRING_OVERLAY_REL: strings_payload}
    for rel in font_rels:
        out[rel] = "font_latin.embb"
        if include_bndl:
            out[f"{posixpath.dirname(rel)}/font_latin.bndl"] = "font_latin.bndl"
    if include_raw_gfx:
        out[RAW_GFX_OVERLAY_REL] = "fonts_latin.gfx"
    return out


# Default overlay file map (wrapped path, no bndl, no raw gfx): relative path -> payload name
OVERLAY_FILES = overlay_files_for([FONT_OVERLAY_REL_DEFAULT])


class InstallerError(Exception):
    """Fatal, user-facing error."""


# ---------------------------------------------------------------------------
# small utilities
# ---------------------------------------------------------------------------


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def short(sha: str | None) -> str:
    return (sha or "")[:12]


def _fsync_dir(path: Path) -> None:
    try:
        fd = os.open(str(path), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def atomic_write_bytes(path: Path, data: bytes, like: Path | None = None) -> None:
    """Write bytes to path atomically (temp file in same dir + os.replace)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.greekmod.tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if like is not None and like.exists():
        try:
            os.chmod(tmp, like.stat().st_mode & 0o7777)
        except OSError:
            pass
    os.replace(tmp, path)
    _fsync_dir(path.parent)


def human_size(n: int) -> str:
    x = float(n)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if x < 1024 or unit == "GiB":
            return f"{x:.1f} {unit}" if unit != "B" else f"{int(x)} B"
        x /= 1024
    return f"{n} B"


# ---------------------------------------------------------------------------
# payload parsers (string.strdb, font_latin.embb, font_latin.bndl)
# ---------------------------------------------------------------------------


def skdb_stats_bytes(data: bytes) -> dict:
    """Validate and summarise a raw SoW SKDB v9 string table.

    Layout: 0x00 'SKDB' | u32 9 | u32 header_size 0x1C | u32 key_count |
    u32 narrow_rows 0 | u32 text_units | u32 narrow_text_size 0;
    key_count * (u32 key_hash, u32 char_offset) strictly ascending;
    UTF-16LE NUL-terminated strings, offsets in UTF-16 units.

    Real public SoW tables (official English 7,797,584 B) end exactly at
    text_units, but community-rebuilt tables can be shorter than the header's
    text_units value (e.g. Thai 7,694,004 B).  Both are accepted as long as
    every key offset stays inside the actual text area.
    """
    if len(data) < 0x1C or data[:4] != b"SKDB":
        raise ValueError("not an SKDB string table (missing 'SKDB' magic)")
    ver, header_size, key_count, narrow_rows, text_units_header, narrow_text_size = struct.unpack_from("<6I", data, 4)
    if ver != 9:
        raise ValueError(f"unsupported SKDB version {ver} (expected 9)")
    if header_size != 0x1C:
        raise ValueError(f"unexpected SKDB header size {header_size} (expected 0x1C)")
    if key_count == 0:
        raise ValueError("string table has 0 keys")
    if narrow_rows != 0 or narrow_text_size != 0:
        raise ValueError(
            f"unsupported narrow table fields (narrow_rows={narrow_rows}, narrow_text_size={narrow_text_size}); expected 0"
        )
    keys_end = 0x1C + key_count * 8
    if len(data) < keys_end:
        raise ValueError(f"file too short for {key_count} keys (need {keys_end} bytes, have {len(data)})")
    text_bytes = len(data) - keys_end
    if text_bytes % 2 != 0:
        raise ValueError(f"odd text area size {text_bytes} bytes (must be UTF-16LE units)")
    text_units = text_bytes // 2
    if text_units > text_units_header:
        raise ValueError(
            f"text area has {text_units} UTF-16 units, more than header text_units {text_units_header}"
        )

    keys = [struct.unpack_from("<II", data, 0x1C + i * 8) for i in range(key_count)]
    sorted_ok = True
    duplicate_hashes = 0
    prev = None
    for h, _off in keys:
        if prev is not None:
            if h < prev:
                sorted_ok = False
            elif h == prev:
                duplicate_hashes += 1
                sorted_ok = False
        prev = h

    units = array.array("H")
    units.frombytes(data[keys_end:])
    if sys.byteorder != "little":
        units.byteswap()

    bad_offsets = 0
    unterminated = 0
    bad_utf16 = 0
    nonempty = 0
    greek = 0
    unique_offsets: set[int] = set()
    for _h, off in keys:
        unique_offsets.add(off)
        if off >= text_units:
            bad_offsets += 1
            continue
        pos = off
        while pos < text_units and units[pos] != 0:
            pos += 1
        if pos >= text_units:
            unterminated += 1
        raw = units[off:pos].tobytes()
        try:
            text = raw.decode("utf-16le")
        except UnicodeDecodeError:
            bad_utf16 += 1
            text = raw.decode("utf-16le", "replace")
        if text:
            nonempty += 1
        if _GREEK_RE.search(text):
            greek += 1

    return {
        "key_count": key_count,
        "text_units": text_units,
        "text_units_header": text_units_header,
        "exact_end": text_units == text_units_header,
        "unique_offsets": len(unique_offsets),
        "nonempty": nonempty,
        "greek_entries": greek,
        "sorted": sorted_ok,
        "duplicate_hashes": duplicate_hashes,
        "bad_offsets": bad_offsets,
        "unterminated": unterminated,
        "bad_utf16": bad_utf16,
        "narrow_rows": narrow_rows,
        "narrow_text_size": narrow_text_size,
        "header_size": header_size,
        "file_bytes": len(data),
    }


def skdb_problems(st: dict) -> list[str]:
    probs = []
    if not st.get("sorted"):
        probs.append(f"key hashes are not strictly ascending ({st.get('duplicate_hashes', 0)} duplicate(s))")
    if st.get("bad_offsets"):
        probs.append(f"{st['bad_offsets']} key offset(s) outside the text area")
    if st.get("unterminated"):
        probs.append(f"{st['unterminated']} string(s) without NUL terminator")
    if st.get("bad_utf16"):
        probs.append(f"{st['bad_utf16']} string(s) with invalid UTF-16")
    return probs


def skdb_stats_file(path: Path) -> dict:
    return skdb_stats_bytes(path.read_bytes())


def _u32(data: bytes, off: int) -> int:
    return struct.unpack_from("<I", data, off)[0]


def font_stats_bytes(data: bytes) -> dict:
    """Validate a SoW font_latin.embb (EMBB v5 wrapper + Scaleform GFX v9).

    Real layout (Thai/VN public patches, 2025):
      0x00 'EMBB' | u32 version 5 | u32 header_size 0x20 | u32 count 1
      0x10 NUL-terminated asset path: 'interface\\fonts\\fonts_latin.gfx'
      0x30 u32 0 | 0x34 u32 nominal size field (9,649,751 in public patches)
      0x38 Scaleform GFX: 'GFX\\x09' + u32 gfx_length (+ 0x38 == file length)
    The nominal u32 at 0x34 is NOT updated by public patches when glyphs are
    added (Thai/VN keep 9,649,751); the authoritative size is the GFX header
    length at 0x3c, which must equal the remaining file length.
    """
    if len(data) < 0x40:
        raise ValueError("font file is too short for an EMBB wrapper + GFX header")
    gfx_off = 0x38
    if data[gfx_off : gfx_off + 3] != b"GFX":
        found = data.find(b"GFX", 0, 128)
        if found < 4:
            raise ValueError("no Scaleform GFX magic ('GFX') near the start of the file (expected at offset 0x38)")
        gfx_off = found
    gfx_ver = data[gfx_off + 3]
    if gfx_ver not in (8, 9):
        raise ValueError(f"unsupported Scaleform GFX version {gfx_ver} (expected 8 or 9)")
    gfx_len = len(data) - gfx_off
    internal = _u32(data, gfx_off + 4)
    if internal != gfx_len:
        raise ValueError(f"GFX length field at 0x{gfx_off + 4:x} ({internal}) != GFX bytes in file ({gfx_len})")
    wrapper_magic = data[:4].decode("latin-1")
    wrapper_version = _u32(data, 4)
    nominal = _u32(data, gfx_off - 4)
    asset_path = None
    if wrapper_magic in ("EMBB", "BNDL"):
        end = data.find(b"\x00", 0x10, gfx_off)
        if end > 0x10:
            try:
                asset_path = data[0x10:end].decode("ascii")
            except UnicodeDecodeError:
                asset_path = None
    return {
        "file_bytes": len(data),
        "wrapper_magic": wrapper_magic,
        "wrapper_version": wrapper_version,
        "wrapper_path": asset_path,
        "gfx_offset": gfx_off,
        "nominal_size": nominal,
        "nominal_size_matches": nominal == gfx_len,
        "gfx_version": gfx_ver,
        "gfx_bytes": gfx_len,
        "gfx_internal_size": internal,
        "gfx_internal_size_ok": internal == gfx_len,
        "gfx_magic_ok": True,
    }


def font_stats_file(path: Path) -> dict:
    return font_stats_bytes(path.read_bytes())


def gfx_stats_bytes(data: bytes) -> dict:
    """Validate a raw Scaleform GFX file (fonts_latin.gfx, raw overlay route)."""
    if len(data) < 8 or data[:3] != b"GFX":
        raise ValueError("not a Scaleform GFX file (missing 'GFX' magic)")
    ver = data[3]
    if ver not in (8, 9):
        raise ValueError(f"unsupported Scaleform GFX version {ver} (expected 8 or 9)")
    internal = _u32(data, 4)
    if internal != len(data):
        raise ValueError(f"GFX length field ({internal}) != file length ({len(data)})")
    return {
        "file_bytes": len(data),
        "gfx_version": ver,
        "gfx_bytes": len(data),
        "gfx_internal_size": internal,
        "gfx_internal_size_ok": True,
        "gfx_magic_ok": True,
    }


def gfx_stats_file(path: Path) -> dict:
    return gfx_stats_bytes(path.read_bytes())


def bndl_stats_bytes(data: bytes) -> dict:
    """Validate the 84-byte BNDL v6 font bundle manifest (font_latin.bndl).

    Real layout: 'BNDL' | u32 6 | u32 0x20 | u32 0x38 | u32 1 | u32 nominal |
    0x18 asset path 'interface\\fonts\\fonts_latin.gfx' | 0x38 type
    'Bundles/Types:UI_Font' | zero padding.
    """
    if len(data) < 0x38 or data[:4] != b"BNDL":
        raise ValueError("not a BNDL manifest (missing 'BNDL' magic)")
    ver, _f1, ptr_off, count, nominal = struct.unpack_from("<5I", data, 4)
    if ver != 6:
        raise ValueError(f"unsupported BNDL version {ver} (expected 6)")
    if count != 1:
        raise ValueError(f"expected 1 asset reference in font bndl, found {count}")
    if ptr_off < 0x18 or ptr_off >= len(data):
        raise ValueError(f"BNDL pointer offset 0x{ptr_off:x} outside file")
    end_path = data.find(b"\x00", 0x18, ptr_off)
    if end_path < 0:
        raise ValueError("BNDL asset path is not NUL-terminated before the type string")
    try:
        asset_path = data[0x18:end_path].decode("ascii")
    except UnicodeDecodeError:
        raise ValueError("BNDL asset path is not ASCII")
    end_type = data.find(b"\x00", ptr_off)
    if end_type < 0:
        raise ValueError("BNDL bundle type string is not NUL-terminated")
    try:
        bundle_type = data[ptr_off:end_type].decode("ascii")
    except UnicodeDecodeError:
        raise ValueError("BNDL bundle type is not ASCII")
    if "fonts_latin.gfx" not in asset_path.lower():
        raise ValueError(f"BNDL asset path {asset_path!r} does not reference fonts_latin.gfx")
    return {
        "file_bytes": len(data),
        "version": ver,
        "ptr_off": ptr_off,
        "count": count,
        "nominal_size": nominal,
        "asset_path": asset_path,
        "bundle_type": bundle_type,
    }


def bndl_stats_file(path: Path) -> dict:
    return bndl_stats_bytes(path.read_bytes())


# ---------------------------------------------------------------------------
# payload discovery + validation
# ---------------------------------------------------------------------------


class Payloads:
    def __init__(self, paths: dict[str, Path], checked_sums: bool, label: str):
        self.paths = paths
        self.names = list(paths.keys())
        self.checked_sums = checked_sums
        self.label = label
        self.sha: dict[str, str] = {}
        self.size: dict[str, int] = {}
        self.stats: dict[str, dict] = {}
        self.warnings: list[str] = []

    @property
    def has_bndl(self) -> bool:
        return "font_latin.bndl" in self.paths

    @property
    def has_raw_gfx(self) -> bool:
        return "fonts_latin.gfx" in self.paths

    def path(self, name: str) -> Path:
        return self.paths[name]

    def read(self, name: str) -> bytes:
        return self.paths[name].read_bytes()


def resolve_payloads(payload_dir_arg: str | None, style: str = DEFAULT_STYLE) -> Payloads:
    """Locate payload files and verify their integrity."""
    strings_payload = STYLES[style]["strings"]
    required = [strings_payload, "font_latin.embb"]
    tries: list[tuple[str, dict[str, Path], Path | None]] = []
    if payload_dir_arg:
        d = Path(payload_dir_arg).expanduser()
        if not d.is_dir():
            raise InstallerError(f"--payload-dir {d} does not exist or is not a directory")
        tries.append((str(d), {n: d / n for n in PAYLOAD_FILES}, d / "SHA256SUMS"))
    pkg_payload = BASE_DIR / "payload"
    if pkg_payload.is_dir():
        tries.append((str(pkg_payload), {n: pkg_payload / n for n in PAYLOAD_FILES}, pkg_payload / "SHA256SUMS"))
    dev_dirs = {
        "strings": BASE_DIR / "build" / "sow" / "strings",
        "font": BASE_DIR / "build" / "sow" / "font",
    }
    dev_paths = {n: dev_dirs[grp] / n for n, (grp, _d, _r) in PAYLOAD_FILES.items()}
    tries.append((str(BASE_DIR / "build" / "sow"), dev_paths, None))

    missing_report = []
    for label, paths, sums in tries:
        missing = [n for n in required if not paths[n].is_file()]
        if missing:
            missing_report.append(f"  {label}: missing {', '.join(missing)} (style={style})")
            continue
        return _load_payloads(paths, sums, label, required)
    raise InstallerError(
        "payload files not found. Looked in:\n"
        + "\n".join(missing_report)
        + "\nPass --payload-dir DIR (folder with string.strdb, string.subtitles.strdb, font_latin.embb and optional font_latin.bndl)."
    )


def _load_payloads(paths: dict[str, Path], sums_path: Path | None, label: str, required: list[str]) -> Payloads:
    active = []
    for name in PAYLOAD_FILES:
        if paths.get(name) is not None and paths[name].is_file():
            active.append(name)
    missing = [n for n in required if n not in active]
    if missing:
        raise InstallerError(f"payload files missing from {label}: {', '.join(missing)}")
    p = Payloads({n: paths[n] for n in active}, False, label)
    if sums_path is not None and sums_path.is_file():
        listed: dict[str, str] = {}
        for line in sums_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) != 2 or len(parts[0]) != 64:
                raise InstallerError(f"malformed line in {sums_path}: {line!r}")
            name = parts[1].lstrip("*")
            if name.startswith("./"):
                name = name[2:]
            if name not in PAYLOAD_FILES:
                raise InstallerError(f"{sums_path} lists unexpected file {name!r}")
            listed[name] = parts[0].lower()
        for name in PAYLOAD_FILES:
            is_required = PAYLOAD_FILES[name][2] or name in required
            if is_required and name not in listed:
                raise InstallerError(f"{sums_path} does not list {name}")
            if name in listed and not paths[name].is_file():
                raise InstallerError(f"{sums_path} lists {name}, but the file is missing next to it")
            if name in active and name not in listed:
                raise InstallerError(f"{sums_path} does not list {name}, but the file is present")
        for name in active:
            digest = sha256_file(paths[name])
            if digest != listed[name]:
                raise InstallerError(
                    f"payload checksum mismatch for {name} in {label}: got {digest}, SHA256SUMS says {listed[name]}"
                )
        p.checked_sums = True
    for name in active:
        p.sha[name] = sha256_file(paths[name])
        p.size[name] = paths[name].stat().st_size
    _validate_payload_contents(p)
    return p


def _validate_payload_contents(p: Payloads) -> None:
    for strings_name in ("string.strdb", "string.subtitles.strdb"):
        if strings_name not in p.paths:
            continue
        try:
            st = skdb_stats_bytes(p.read(strings_name))
        except ValueError as e:
            raise InstallerError(f"payload {strings_name} is invalid: {e}")
        probs = skdb_problems(st)
        if probs:
            raise InstallerError(f"payload {strings_name} is not a valid SKDB v9 table: " + "; ".join(probs))
        p.stats[strings_name] = st
        if st["greek_entries"] == 0:
            p.warnings.append(f"{strings_name} contains no Greek characters (English/test build?)")
    if "font_latin.embb" in p.paths:
        try:
            fs = font_stats_bytes(p.read("font_latin.embb"))
        except ValueError as e:
            raise InstallerError(f"payload font_latin.embb is invalid: {e}")
        p.stats["font_latin.embb"] = fs
    if "font_latin.bndl" in p.paths:
        try:
            bs = bndl_stats_bytes(p.read("font_latin.bndl"))
        except ValueError as e:
            raise InstallerError(f"payload font_latin.bndl is invalid: {e}")
        p.stats["font_latin.bndl"] = bs
    if "fonts_latin.gfx" in p.paths:
        try:
            gs = gfx_stats_bytes(p.read("fonts_latin.gfx"))
        except ValueError as e:
            raise InstallerError(f"payload fonts_latin.gfx is invalid: {e}")
        p.stats["fonts_latin.gfx"] = gs
        if "font_latin.embb" in p.paths and "font_latin.embb" in p.stats:
            fs = p.stats["font_latin.embb"]
            embb_gfx = p.read("font_latin.embb")[fs["gfx_offset"] :]
            if embb_gfx != p.read("fonts_latin.gfx"):
                raise InstallerError(
                    "payload fonts_latin.gfx does not match the GFX inside font_latin.embb "
                    "(they must come from the same Greek GFX)"
                )


# ---------------------------------------------------------------------------
# game directory discovery
# ---------------------------------------------------------------------------


def _has_arch06(d: Path) -> bool:
    try:
        if any(d.glob("*.arch06")):
            return True
        x64 = d / "x64"
        return x64.is_dir() and any(x64.glob("*.arch06"))
    except OSError:
        return False


def looks_like_sow(p: Path, strict: bool = False) -> bool:
    """True if p looks like a Shadow of War game folder.

    Markers: x64/default.archcfg, x64/ShadowOfWar.exe, ShadowOfWar.exe, or
    *.arch06 files.  The *.arch06 suffix is distinctive enough to accept even
    in strict mode; a folder with only x64/ is handled by normalize_game_dir.
    """
    if not p.is_dir():
        return False
    if (p / "x64" / "default.archcfg").is_file() or (p / "x64" / "ShadowOfWar.exe").is_file():
        return True
    if (p / "ShadowOfWar.exe").is_file():
        return True
    if _has_arch06(p):
        return True
    return False


def normalize_game_dir(p: Path, explicit: bool) -> Path:
    p = p.expanduser()
    if not p.exists():
        raise InstallerError(f"game directory does not exist: {p}")
    p = p.resolve()
    if not p.is_dir():
        raise InstallerError(f"game directory is not a directory: {p}")
    if p.name.lower() == "x64" and (
        (p / "default.archcfg").is_file() or (p / "ShadowOfWar.exe").is_file() or _has_arch06(p)
    ):
        return p.parent  # user pointed at <game>/x64
    if looks_like_sow(p):
        return p
    # e.g. steamapps/common, or a parent folder holding the game folder
    cands = []
    try:
        for child in sorted(p.iterdir()):
            if child.is_dir() and looks_like_sow(child, strict=True):
                cands.append(child)
    except OSError:
        pass
    if len(cands) == 1:
        return cands[0]
    if len(cands) > 1:
        raise InstallerError(
            "multiple Shadow of War-looking folders found under "
            f"{p}:\n" + "\n".join(f"  {c}" for c in cands) + "\nPlease pass --game-dir with the exact game folder."
        )
    raise InstallerError(
        f"{p} does not look like a Shadow of War install "
        "(no x64/default.archcfg, no x64/ShadowOfWar.exe, no *.arch06)."
    )


def _parse_vdf_paths(text: str) -> list[str]:
    out = []
    for m in re.finditer(r'"path"\s+"((?:[^"\\]|\\.)*)"', text, re.IGNORECASE):
        val = m.group(1).replace("\\\\", "\\")
        if val:
            out.append(val)
    # older libraryfolders.vdf variants: "1" "/path/to/library"
    for m in re.finditer(r'"\d+"\s+"((?:[^"\\]|\\.)*)"', text):
        val = m.group(1).replace("\\\\", "\\")
        if val.startswith("/"):
            out.append(val)
    return out


def _parse_acf_installdir(text: str) -> str | None:
    m = re.search(r'"installdir"\s+"([^"]+)"', text, re.IGNORECASE)
    return m.group(1) if m else None


def steam_library_dirs() -> tuple[list[Path], list[str]]:
    home = Path.home()
    roots = []
    env_root = os.environ.get("STEAM_ROOT")
    if env_root:
        roots.append(Path(env_root).expanduser())
    roots += [
        home / ".steam" / "steam",
        home / ".steam" / "root",
        home / ".steam" / "debian-installation",
        home / ".local" / "share" / "Steam",
        home / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam",
        home / ".var" / "app" / "com.valvesoftware.Steam" / ".steam" / "steam",
        home / "snap" / "steam" / "common" / ".local" / "share" / "Steam",
    ]
    libs: list[Path] = []
    notes: list[str] = []
    seen_roots = set()
    for root in roots:
        try:
            if not root.exists():
                continue
            rr = root.resolve()
        except OSError:
            continue
        if rr in seen_roots:
            continue
        seen_roots.add(rr)
        notes.append(f"Steam root: {rr}")
        libs.append(rr)
        vdf = rr / "steamapps" / "libraryfolders.vdf"
        if vdf.is_file():
            try:
                for lp in _parse_vdf_paths(vdf.read_text(encoding="utf-8", errors="replace")):
                    p = Path(lp)
                    try:
                        if p.exists():
                            libs.append(p.resolve())
                    except OSError:
                        pass
            except OSError:
                pass
    out, seen = [], set()
    for lib in libs:
        if lib not in seen:
            seen.add(lib)
            out.append(lib)
    return out, notes


WELL_KNOWN_DIRS = (
    "Shadow of War",
    "ShadowOfWar",
    "Middle-earth Shadow of War",
    "Middle-earth - Shadow of War",
    "Middle-earth Shadow of War Definitive Edition",
    "Middle-earth - Shadow of War Definitive Edition",
)


def auto_discover_game_dir() -> Path:
    for env_name in ("SOW_GAME_DIR", "SHADOW_OF_WAR_DIR"):
        val = os.environ.get(env_name)
        if val:
            p = Path(val).expanduser()
            if not p.exists():
                raise InstallerError(f"${env_name} is set to {val}, but that path does not exist")
            return normalize_game_dir(p, explicit=True)

    libs, notes = steam_library_dirs()
    found: list[Path] = []
    seen: set[Path] = set()

    def consider(p: Path) -> None:
        try:
            if not p.is_dir():
                return
            rp = p.resolve()
        except OSError:
            return
        if rp in seen:
            return
        seen.add(rp)
        if looks_like_sow(rp, strict=True):
            found.append(rp)

    checked = 0
    for lib in libs:
        steamapps = lib / "steamapps"
        if not steamapps.is_dir():
            continue
        checked += 1
        common = steamapps / "common"
        if not common.is_dir():
            continue
        # 1) appmanifest_356190.acf -> installdir
        for acf in sorted(steamapps.glob("appmanifest_356190.acf")):
            try:
                installdir = _parse_acf_installdir(acf.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                installdir = None
            if installdir:
                consider(common / installdir)
        # 2) well-known folder names
        for name in WELL_KNOWN_DIRS:
            consider(common / name)
        # 3) scan steamapps/common children (cheap marker check)
        try:
            for child in sorted(common.iterdir()):
                if not child.is_dir():
                    continue
                low = child.name.lower()
                if (
                    "shadow of war" in low
                    or "shadowofwar" in low
                    or (child / "x64" / "ShadowOfWar.exe").is_file()
                    or _has_arch06(child)
                ):
                    consider(child)
        except OSError:
            pass

    if len(found) == 1:
        return found[0]
    if len(found) > 1:
        raise InstallerError(
            "found more than one Shadow of War install:\n"
            + "\n".join(f"  {p}" for p in found)
            + "\nPlease choose one with --game-dir PATH."
        )
    hint = [
        "Could not find a Shadow of War (Steam app 356190) install automatically.",
        "Searched:",
        *[f"  - {n}" for n in notes],
        f"  - steamapps folders checked: {checked}",
        "  - env vars SOW_GAME_DIR, SHADOW_OF_WAR_DIR",
        "Pass --game-dir PATH, where PATH is the game folder that contains",
        "  x64/default.archcfg, x64/ShadowOfWar.exe and *.arch06",
        "(Steam: Library -> right-click game -> Manage -> Browse local files).",
    ]
    raise InstallerError("\n".join(hint))


# ---------------------------------------------------------------------------
# default.archcfg handling (byte exact)
# ---------------------------------------------------------------------------


def _line_content(raw_line: bytes) -> bytes:
    return raw_line[:-1] if raw_line.endswith(b"\r") else raw_line


def _is_marker(raw_line: bytes) -> bool:
    return _line_content(raw_line).strip().lower() in _MARKER_LINES


def _is_hotchunk(raw_line: bytes) -> bool:
    return _line_content(raw_line).strip().lower() in _HOTCHUNK_LINES


def _anchor_index(lines: list[bytes], hotchunks: list[int] | None = None, nonblank: list[int] | None = None) -> int | None:
    """Line index after which '..\\el_overlay' belongs.

    Immediately after the '..\\HotChunk.Arch06' line when present (awgs / real
    Thai config), otherwise after the last non-blank stock line.
    """
    if hotchunks is None:
        hotchunks = [i for i, ln in enumerate(lines) if _is_hotchunk(ln)]
    if hotchunks:
        return hotchunks[-1]
    if nonblank is None:
        nonblank = [i for i, ln in enumerate(lines) if _line_content(ln).strip() and not _is_marker(ln)]
    if nonblank:
        return nonblank[-1]
    return None


def archcfg_state(data: bytes) -> dict:
    lines = data.split(b"\n")
    markers = [i for i, ln in enumerate(lines) if _is_marker(ln)]
    hotchunks = [i for i, ln in enumerate(lines) if _is_hotchunk(ln)]
    anchor = _anchor_index(lines, hotchunks=hotchunks)
    expected_index = anchor + 1 if anchor is not None else 0
    lf_only = sum(1 for ln in lines[:-1] if not ln.endswith(b"\r"))
    return {
        "markers": markers,
        "hotchunks": hotchunks,
        "anchor": anchor,
        "expected_index": expected_index,
        "expected_line": expected_index + 1,
        "present": bool(markers),
        "active": len(markers) == 1 and markers[0] == expected_index,
        "after_hotchunk": (not hotchunks) or (bool(markers) and markers[0] > hotchunks[-1]),
        "crlf_ok": lf_only == 0,
        "lf_only_lines": lf_only,
    }


def strip_marker_lines(data: bytes) -> tuple[bytes, int]:
    lines = data.split(b"\n")
    kept = [ln for ln in lines if not _is_marker(ln)]
    return b"\n".join(kept), len(lines) - len(kept)


def insert_marker_line(data: bytes) -> bytes:
    """Insert '..\\el_overlay' as a CRLF line after HotChunk / last non-blank line."""
    if not data:
        return OVERLAY_LINE + b"\r\n"
    lines = data.split(b"\n")
    anchor = _anchor_index(lines)
    if anchor is None:
        return OVERLAY_LINE + b"\r\n" + data
    if anchor == len(lines) - 1:
        # last line has no trailing newline
        return data + b"\r\n" + OVERLAY_LINE + b"\r\n"
    lines.insert(anchor + 1, OVERLAY_LINE + b"\r")
    return b"\n".join(lines)


def archcfg_install_bytes(original: bytes) -> bytes:
    """Compute installed default.archcfg bytes from original bytes (idempotent)."""
    st = archcfg_state(original)
    if st["active"]:
        return original  # already immediately after the anchor line
    if st["present"]:
        stripped, _ = strip_marker_lines(original)
        return insert_marker_line(stripped)  # move our line to the canonical spot
    return insert_marker_line(original)


# ---------------------------------------------------------------------------
# manifest helpers
# ---------------------------------------------------------------------------


def backup_dir_of(root: Path) -> Path:
    return root / BACKUP_DIRNAME


def load_manifest(bdir: Path) -> dict | None:
    mp = bdir / "manifest.json"
    if not mp.is_file():
        return None
    try:
        return json.loads(mp.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise InstallerError(f"backup manifest {mp} is unreadable or corrupt: {e}")


def save_manifest(bdir: Path, manifest: dict) -> None:
    manifest["updated_at"] = utcnow()
    atomic_write_bytes(bdir / "manifest.json", (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def verify_backup_files(bdir: Path, manifest: dict) -> list[str]:
    """Verify every backed-up file exists and matches its recorded sha256."""
    problems = []
    for item in manifest.get("backed_up", []):
        bp = bdir / item["backup"]
        if not bp.is_file():
            problems.append(f"backup file missing: {bp}")
            continue
        got = sha256_file(bp)
        if got != item["sha256"]:
            problems.append(f"backup file corrupt: {bp} (sha256 {short(got)}, expected {short(item['sha256'])})")
    return problems


def supersede_backup_dir(bdir: Path, root: Path) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = root / f"{BACKUP_DIRNAME}.superseded-{stamp}"
    n = 1
    while dest.exists():
        dest = root / f"{BACKUP_DIRNAME}.superseded-{stamp}-{n}"
        n += 1
    os.replace(bdir, dest)
    return dest


# ---------------------------------------------------------------------------
# overlay mode: install / check / restore
# ---------------------------------------------------------------------------


def normalize_font_overlay_rel(raw: str) -> str:
    """Normalize a --font-overlay-rel value to 'el_overlay/.../*.embb'."""
    s = raw.strip().replace("\\", "/")
    if not s:
        raise InstallerError("--font-overlay-rel cannot be empty")
    if s.startswith("/") or re.match(r"^[A-Za-z]:", s):
        raise InstallerError(f"--font-overlay-rel must be relative to the game or overlay folder, got {raw!r}")
    s = posixpath.normpath(s)
    while s.startswith("./"):
        s = s[2:]
    if s in (".", "..") or s.startswith("../"):
        raise InstallerError(f"--font-overlay-rel must stay inside the game folder, got {raw!r}")
    if not s.startswith(OVERLAY_DIRNAME + "/"):
        s = f"{OVERLAY_DIRNAME}/{s}"
    parts = [p for p in s.split("/") if p]
    if len(parts) < 2 or parts[0] != OVERLAY_DIRNAME:
        raise InstallerError(f"--font-overlay-rel must point to a file inside {OVERLAY_DIRNAME}/, got {raw!r}")
    if not s.lower().endswith(".embb"):
        raise InstallerError(f"--font-overlay-rel must point to an .embb file, got {raw!r}")
    if s == STRING_OVERLAY_REL:
        raise InstallerError("--font-overlay-rel collides with the string overlay path")
    return s


def parse_font_layout_args(font_rel_arg: str | None, font_both: bool) -> list[str]:
    """CLI font layout flags -> list of overlay font rel paths ([] = unset)."""
    if font_rel_arg and font_both:
        raise InstallerError("use either --font-overlay-rel or --font-both, not both")
    if font_both:
        return [FONT_OVERLAY_REL_DEFAULT, FONT_OVERLAY_REL_ALT]
    if font_rel_arg:
        return [normalize_font_overlay_rel(font_rel_arg)]
    return []


def _overlay_dirs_for(paths: list[str]) -> list[str]:
    dirs = {OVERLAY_DIRNAME}
    for rel in paths:
        p = posixpath.dirname(rel)
        while p and p != "." and (p == OVERLAY_DIRNAME or p.startswith(OVERLAY_DIRNAME + "/")):
            dirs.add(p)
            p = posixpath.dirname(p)
    return sorted(dirs, key=lambda s: (s.count("/"), len(s)), reverse=True)


def _preflight_overlay_paths(root: Path, overlay_map: dict[str, str]) -> None:
    overlay_root = root / OVERLAY_DIRNAME
    if overlay_root.exists() and not overlay_root.is_dir():
        raise InstallerError(f"{overlay_root} exists but is not a folder")
    for rel in overlay_map:
        dest = root / rel
        cur = dest.parent
        while cur != root:
            if cur.exists() and not cur.is_dir():
                raise InstallerError(f"{cur} exists but is not a folder (needed for {rel})")
            if cur.parent == cur:
                break
            cur = cur.parent
        if dest.is_dir():
            raise InstallerError(f"{dest} is a directory, expected a file")


def _manifest_font_rels(manifest: dict | None) -> list[str]:
    if manifest is None:
        return []
    rels = [it["path"] for it in manifest.get("created", []) if it.get("payload") == "font_latin.embb"]
    return rels


def _archcfg_missing_hint(root: Path) -> str:
    return (
        f"default.archcfg not found at {root / ARCHCFG_REL}.\n"
        "Overlay mode needs x64/default.archcfg next to x64/ShadowOfWar.exe. "
        "Pass --game-dir with the SoW game folder (not a subfolder without x64/)."
    )


def overlay_install(
    root: Path,
    payloads: Payloads,
    dry_run: bool,
    font_rels_arg: list[str] | None = None,
    style: str = DEFAULT_STYLE,
) -> int:
    archcfg = root / ARCHCFG_REL
    strings_payload = STYLES[style]["strings"]
    if not archcfg.is_file():
        raise InstallerError(_archcfg_missing_hint(root))
    bdir = backup_dir_of(root)
    if bdir.exists() and not bdir.is_dir():
        raise InstallerError(f"backup path {bdir} exists but is not a folder. Move it aside and re-run.")
    manifest = load_manifest(bdir) if bdir.exists() else None
    if bdir.exists() and manifest is None:
        raise InstallerError(
            f"backup folder {bdir} exists but has no manifest.json. Move it aside and re-run."
        )
    if manifest is not None and manifest.get("mode") != "overlay":
        raise InstallerError(
            f"existing backup at {bdir} is from mode {manifest.get('mode')!r}, expected 'overlay'. "
            "Restore or move it aside first."
        )

    font_rels_arg = font_rels_arg or []
    manifest_font_rels = _manifest_font_rels(manifest)
    if manifest is not None and font_rels_arg and set(font_rels_arg) != set(manifest_font_rels):
        raise InstallerError(
            "installed overlay uses font path(s): "
            + ", ".join(manifest_font_rels or [FONT_OVERLAY_REL_DEFAULT])
            + ". Run --restore before changing --font-overlay-rel/--font-both."
        )
    chosen_font_rels = manifest_font_rels if (manifest_font_rels and not font_rels_arg) else (
        font_rels_arg if font_rels_arg else [FONT_OVERLAY_REL_DEFAULT]
    )
    overlay_map = overlay_files_for(
        chosen_font_rels,
        include_bndl=payloads.has_bndl,
        include_raw_gfx=payloads.has_raw_gfx,
        strings_payload=strings_payload,
    )
    _preflight_overlay_paths(root, overlay_map)

    # Refuse foreign files already sitting inside our overlay folder.
    old_created_paths = {it["path"] for it in (manifest or {}).get("created", []) if it.get("path")}
    overlay_root = root / OVERLAY_DIRNAME
    if overlay_root.is_dir():
        foreign = []
        for p in sorted(overlay_root.rglob("*")):
            if p.is_dir():
                continue
            rel = p.relative_to(root).as_posix()
            if rel not in overlay_map and rel not in old_created_paths:
                foreign.append(rel)
        if foreign:
            raise InstallerError(
                f"{OVERLAY_DIRNAME}/ already contains file(s) not created by this installer: "
                + ", ".join(foreign)
                + ". Move them aside and re-run."
            )

    current_archcfg = archcfg.read_bytes()
    current_sha = sha256_bytes(current_archcfg)
    st_raw = archcfg_state(current_archcfg)
    if not st_raw["crlf_ok"]:
        raise InstallerError(
            f"{ARCHCFG_REL} contains {st_raw['lf_only_lines']} LF-only line(s), but the game requires CRLF. "
            "Restore the stock config first (Steam -> Verify integrity of game files), then re-run."
        )

    # Resolve backup state. If the config was changed by someone else since our
    # backup (Steam verify resets it to original; another mod/update changes it),
    # decide whether the old backup is still the right "original".
    original_archcfg: bytes = current_archcfg
    supersede_old = False
    if manifest is not None:
        problems = verify_backup_files(bdir, manifest)
        if problems:
            raise InstallerError(
                "existing backup is damaged:\n  " + "\n  ".join(problems) + "\nRefusing to touch the game."
            )
        a = manifest.get("archcfg", {})
        orig_sha = a.get("original_sha256")
        inst_sha = a.get("installed_sha256")
        backup_file = bdir / "files" / ARCHCFG_REL
        if not backup_file.is_file():
            raise InstallerError(f"backup file missing: {backup_file}")
        backup_bytes = backup_file.read_bytes()
        if current_sha == orig_sha or (inst_sha and current_sha == inst_sha):
            original_archcfg = backup_bytes
        else:
            # default.archcfg changed externally after our backup.
            print(
                "note: x64/default.archcfg changed since the previous install "
                f"(now {short(current_sha)}). Old backup will be superseded and the current file used as the new original."
            )
            supersede_old = True

    # Check overlay target files
    old_created = {}
    if manifest is not None:
        for item in manifest.get("created", []):
            old_created[item["path"]] = item.get("sha256")
    stale = [rel for rel in old_created if rel not in overlay_map]
    if stale:
        raise InstallerError(
            "installed overlay has file(s) that the current payload/layout does not provide: "
            + ", ".join(stale)
            + ". Run --restore first (or use matching payloads/flags)."
        )
    actions: list[tuple[Path, bytes, str]] = []  # (dest, payload bytes, payload name)
    for rel, pname in overlay_map.items():
        dest = root / rel
        want = payloads.read(pname)
        want_sha = payloads.sha[pname]
        if dest.exists():
            have_sha = sha256_file(dest)
            if have_sha == want_sha:
                continue
            if rel in old_created and have_sha == old_created[rel]:
                actions.append((dest, want, pname))  # our older payload version
                continue
            raise InstallerError(
                f"{dest} already exists and was not created by this installer "
                f"(sha256 {short(have_sha)}). Move it aside and re-run."
            )
        actions.append((dest, want, pname))

    desired_archcfg = archcfg_install_bytes(original_archcfg)
    archcfg_changes = desired_archcfg != current_archcfg
    original_changed = original_archcfg != current_archcfg
    st_cur = archcfg_state(current_archcfg)
    st_orig = archcfg_state(original_archcfg)

    # Plan output
    print(f"game folder : {root}")
    print(f"mode        : overlay ({OVERLAY_DIRNAME}/ + {ARCHCFG_REL})")
    print(f"style       : {style} — {STYLES[style]['label']}")
    print(f"payloads    : {payloads.label}" + (" (SHA256SUMS verified)" if payloads.checked_sums else ""))
    print(f"font target : {', '.join(chosen_font_rels)}")
    if payloads.has_bndl:
        print(f"font bndl   : {posixpath.dirname(chosen_font_rels[0])}/font_latin.bndl")
    if payloads.has_raw_gfx:
        print(f"raw gfx     : {RAW_GFX_OVERLAY_REL}")
    for w in payloads.warnings:
        print(f"warning     : {w}")
    for dest, _data, pname in actions:
        print(
            f"  copy  {dest.relative_to(root)}  <-  {pname} "
            f"({human_size(payloads.size[pname])}, sha256 {short(payloads.sha[pname])})"
        )
    if not actions:
        print("  overlay files already up to date")
    if archcfg_changes:
        if original_changed:
            print(f"  update {ARCHCFG_REL}  (original restored from backup, then overlay line inserted)")
        elif st_cur["present"]:
            print(f"  update {ARCHCFG_REL}  (move '..\\el_overlay' to line {st_orig['expected_line']})")
        else:
            if st_orig["hotchunks"]:
                where = f"immediately after '..\\HotChunk.Arch06' (line {st_orig['hotchunks'][-1] + 1}, before line {st_orig['expected_line'] + 1})"
            else:
                where = f"after the last non-blank stock line (line {st_orig['expected_line']})"
            print(f"  insert {ARCHCFG_REL}  + line '..\\el_overlay' {where} (CRLF preserved, other lines kept)")
    else:
        where = "after '..\\HotChunk.Arch06'" if st_cur["hotchunks"] else "after the last non-blank stock line"
        print(f"  {ARCHCFG_REL} already has '..\\el_overlay' {where}")
    if supersede_old:
        print("  note: old backup folder will be renamed (kept) and a fresh backup made")
    if dry_run:
        print("dry run: no files were changed")
        return 0

    # Truly idempotent: when the installed state already matches, touch nothing
    # (not even manifest timestamps).
    prev_manifest = manifest
    ordered_names = [strings_payload] + [
        n for n in ("font_latin.embb", "font_latin.bndl", "fonts_latin.gfx") if n in payloads.names
    ]
    expected_payloads = {n: {"sha256": payloads.sha[n], "size": payloads.size[n]} for n in ordered_names}
    expected_created = [
        {"path": rel, "sha256": payloads.sha[pname], "size": payloads.size[pname], "payload": pname}
        for rel, pname in overlay_map.items()
    ]
    up_to_date = (
        not supersede_old
        and prev_manifest is not None
        and prev_manifest.get("status") == "installed"
        and prev_manifest.get("style", DEFAULT_STYLE) == style
        and not actions
        and not archcfg_changes
        and prev_manifest.get("payloads") == expected_payloads
        and prev_manifest.get("created") == expected_created
        and prev_manifest.get("package_version") == VERSION
        and prev_manifest.get("archcfg", {}).get("installed_sha256") == sha256_bytes(desired_archcfg)
    )
    if up_to_date:
        print("already installed and up to date (nothing changed)")
        print("installed OK")
        print(f"  style       : {style} — {STYLES[style]['label']}")
        print(f"  backup      : {bdir.relative_to(root)}/ (restore with: ./install.sh --restore)")
        print("  Game text language must be English (Options > Sound > Text Language, or Steam launcher option).")
        print("Next: run ./install.sh --check, then start the game.")
        return 0

    # If the old backup is stale (config changed externally), supersede it.
    if supersede_old:
        archived_old = supersede_backup_dir(bdir, root)
        print(f"note: old backup moved to {archived_old.name}")
        manifest = None
        # old_created is kept: those overlay files are still ours (from the previous install)

    # Backup default.archcfg BEFORE modifying anything
    bdir.mkdir(parents=True, exist_ok=True)
    backup_rel = f"files/{ARCHCFG_REL}"
    backup_path = bdir / backup_rel
    orig_sha = sha256_bytes(original_archcfg)
    if not (backup_path.is_file() and sha256_file(backup_path) == orig_sha):
        atomic_write_bytes(backup_path, original_archcfg)
    if sha256_file(backup_path) != orig_sha:
        raise InstallerError(f"backup verification failed for {backup_path}")
    now = utcnow()
    manifest = {
        "manifest_version": 1,
        "tool": TOOL_NAME,
        "package_version": VERSION,
        "mode": "overlay",
        "style": style,
        "status": "installing",
        "created_at": (manifest or {}).get("created_at", now),
        "updated_at": now,
        "game_dir": str(root),
        "archcfg": {
            "path": ARCHCFG_REL,
            "line": OVERLAY_LINE.decode(),
            "original_sha256": sha256_bytes(original_archcfg),
            "original_size": len(original_archcfg),
            "installed_sha256": sha256_bytes(desired_archcfg),
            "installed_size": len(desired_archcfg),
            "line_added": archcfg_state(desired_archcfg)["active"],
            "after_hotchunk": archcfg_state(desired_archcfg)["after_hotchunk"],
        },
        "backed_up": [
            {
                "path": ARCHCFG_REL,
                "backup": backup_rel,
                "sha256": sha256_bytes(original_archcfg),
                "size": len(original_archcfg),
            }
        ],
        "font_overlay_rels": chosen_font_rels,
        "overlay_files": overlay_map,
        "payloads": expected_payloads,
        "created": [],
    }
    save_manifest(bdir, manifest)

    # 1) write overlay files
    created = []
    for rel, pname in overlay_map.items():
        dest = root / rel
        data = payloads.read(pname)
        if not dest.exists() or sha256_file(dest) != payloads.sha[pname]:
            atomic_write_bytes(dest, data)
        if sha256_file(dest) != payloads.sha[pname]:
            raise InstallerError(f"verification failed right after writing {dest}")
        created.append(
            {
                "path": rel,
                "sha256": payloads.sha[pname],
                "size": len(data),
                "payload": pname,
            }
        )

    # 2) update default.archcfg (atomic, CRLF line inserted after HotChunk / last non-blank)
    if archcfg_changes:
        atomic_write_bytes(archcfg, desired_archcfg, like=archcfg)
    if archcfg.read_bytes() != desired_archcfg:
        raise InstallerError(f"verification failed right after writing {archcfg}")

    manifest["created"] = created
    manifest["status"] = "installed"
    save_manifest(bdir, manifest)

    print("installed OK")
    print(f"  backup      : {bdir.relative_to(root)}/ (restore with: ./install.sh --restore)")
    print("  Game text language must be English (Options > Sound > Text Language, or Steam launcher option).")
    print("Next: run ./install.sh --check, then start the game.")
    return 0


def overlay_check(root: Path, payloads: Payloads, font_rel_arg: str | None = None, style: str = DEFAULT_STYLE) -> int:
    archcfg = root / ARCHCFG_REL
    print(f"game folder : {root}")
    print("mode        : overlay")
    print(f"style       : {style} — {STYLES[style]['label']}")
    ok = True

    def report(name: str, good: bool, detail: str) -> None:
        nonlocal ok
        if not good:
            ok = False
        print(f"  [{'OK' if good else 'FAIL'}] {name}: {detail}")

    if not payloads.checked_sums and payloads.label:
        print(f"payloads    : {payloads.label} (hashes computed from files)")

    bdir = backup_dir_of(root)
    manifest = load_manifest(bdir) if bdir.is_dir() else None
    if manifest is not None and manifest.get("created"):
        expected_map = {
            it["path"]: it["payload"]
            for it in manifest.get("created", [])
            if it.get("path") and it.get("payload") in PAYLOAD_FILES
        }
    else:
        expected_map = overlay_files_for(
            [FONT_OVERLAY_REL_DEFAULT],
            include_bndl=payloads.has_bndl,
            include_raw_gfx=payloads.has_raw_gfx,
            strings_payload=STYLES[style]["strings"],
        )

    expected_font_rels = [rel for rel, pname in expected_map.items() if pname == "font_latin.embb"]
    if font_rel_arg:
        want_rel = normalize_font_overlay_rel(font_rel_arg)
        report(
            "--font-overlay-rel matches installed overlay",
            want_rel in expected_font_rels,
            f"requested {want_rel}, installed font path(s): {', '.join(expected_font_rels) or '(none)'}",
        )

    for rel, pname in expected_map.items():
        dest = root / rel
        if pname not in payloads.sha:
            report(rel, False, f"payload {pname} is not available in {payloads.label}")
            continue
        want = payloads.sha[pname]
        if not dest.is_file():
            report(rel, False, f"missing (expected Greek payload {short(want)})")
        else:
            got = sha256_file(dest)
            report(rel, got == want, f"sha256 {short(got)}" + ("" if got == want else f", expected {short(want)}"))

    # Extra overlay files (not in our manifest map) are reported, not deleted.
    if manifest is not None and (root / OVERLAY_DIRNAME).is_dir():
        found = sorted(
            p.relative_to(root).as_posix() for p in (root / OVERLAY_DIRNAME).rglob("*") if p.is_file()
        )
        extras = [f for f in found if f not in expected_map]
        report("no foreign files in overlay folder", not extras, "only our files present" if not extras else f"unexpected: {extras}")

    if manifest is None:
        report("backup manifest", False, f"{BACKUP_DIRNAME}/manifest.json missing (install not complete; restore unavailable)")
    elif manifest.get("mode") != "overlay":
        report("backup manifest", False, f"belongs to mode {manifest.get('mode')!r}, not overlay")
    else:
        probs = verify_backup_files(bdir, manifest)
        installed_style = manifest.get("style", DEFAULT_STYLE)
        if installed_style != style:
            probs = [*probs, f"installed style is {installed_style!r}, expected {style!r}"]
        report("backup manifest", not probs, "present, mode overlay, backup file verified" if not probs else "; ".join(probs))

    if not archcfg.is_file():
        report(ARCHCFG_REL, False, "missing")
        print("RESULT: NOT installed correctly")
        return 1
    data = archcfg.read_bytes()
    st = archcfg_state(data)
    if st["hotchunks"]:
        where = f"immediately after '..\\HotChunk.Arch06' (line {st['hotchunks'][-1] + 1})"
    else:
        where = "immediately after the last non-blank stock line"
    report(
        f"{ARCHCFG_REL} line",
        st["active"],
        (
            f"'..\\el_overlay' is at line {st['markers'][0] + 1}, {where}"
            if st["active"]
            else f"marker lines at {[i + 1 for i in st['markers']]}; expected exactly one at line {st['expected_line']} ({where})"
        ),
    )
    if st["hotchunks"]:
        hc_lines = ", ".join(str(i + 1) for i in st["hotchunks"])
        report(
            f"{ARCHCFG_REL} after '..\\HotChunk.Arch06'",
            st["after_hotchunk"],
            f"'..\\el_overlay' at line(s) {[i + 1 for i in st['markers']]} vs HotChunk line(s) {hc_lines}",
        )
    else:
        report(
            f"{ARCHCFG_REL} after '..\\HotChunk.Arch06'",
            True,
            "no '..\\HotChunk.Arch06' line in this config; overlay line is checked after the last non-blank line",
        )
    report(
        f"{ARCHCFG_REL} CRLF",
        st["crlf_ok"],
        "all lines CRLF" if st["crlf_ok"] else f"{st['lf_only_lines']} LF-only line(s) found",
    )
    if manifest is not None and manifest.get("mode") == "overlay":
        a = manifest.get("archcfg", {})
        orig_sha = a.get("original_sha256")
        inst_sha = a.get("installed_sha256")
        cur_sha = sha256_bytes(data)
        bp = bdir / "files" / ARCHCFG_REL
        orig_bytes = bp.read_bytes() if bp.is_file() else b""
        rest_cur, n_cur = strip_marker_lines(data)
        rest_orig, _n_orig = strip_marker_lines(orig_bytes)
        exact = cur_sha == inst_sha and n_cur > 0 and rest_cur == rest_orig
        report(
            "config matches manifest (our line only added on top of original backup)",
            exact,
            f"current sha256 {short(cur_sha)} (manifest installed {short(inst_sha)}); "
            f"without our line {short(sha256_bytes(rest_cur))} {'==' if rest_cur == rest_orig else '!='} original backup {short(orig_sha)}",
        )
    print("RESULT: " + ("installed and verified" if ok else "NOT installed correctly (see FAIL lines)"))
    return 0 if ok else 1


def overlay_restore(root: Path) -> int:
    bdir = backup_dir_of(root)
    archcfg = root / ARCHCFG_REL
    if not bdir.exists():
        print(f"nothing to restore: no {BACKUP_DIRNAME}/ folder in {root}")
        return 0
    if not bdir.is_dir():
        raise InstallerError(f"{bdir} exists but is not a folder; cannot restore safely")
    manifest = load_manifest(bdir)
    if manifest is None:
        raise InstallerError(f"{bdir} exists but manifest.json is missing; cannot restore safely")
    if manifest.get("mode") != "overlay":
        raise InstallerError(f"backup at {bdir} is for mode {manifest.get('mode')!r}, expected 'overlay'")

    problems = verify_backup_files(bdir, manifest)
    if problems:
        raise InstallerError("backup is damaged; refusing to restore:\n  " + "\n  ".join(problems))

    a = manifest["archcfg"]
    orig_sha = a["original_sha256"]
    inst_sha = a.get("installed_sha256")
    original = (bdir / "files" / ARCHCFG_REL).read_bytes()
    if sha256_bytes(original) != orig_sha:
        raise InstallerError("backup default.archcfg does not match manifest sha256")

    print(f"game folder : {root}")
    print("mode        : overlay (restore)")

    # 1) config first: restore original or remove our line
    current = archcfg.read_bytes() if archcfg.is_file() else b""
    cur_sha = sha256_bytes(current)
    kept_backup = False
    if cur_sha == orig_sha:
        print(f"  {ARCHCFG_REL}: already original (sha256 {short(orig_sha)})")
    elif cur_sha == inst_sha:
        atomic_write_bytes(archcfg, original, like=archcfg)
        print(f"  {ARCHCFG_REL}: original bytes restored (sha256 {short(orig_sha)})")
    else:
        # Config changed after install (another mod, manual edit, update).
        stripped, removed = strip_marker_lines(current)
        if removed:
            atomic_write_bytes(archcfg, stripped, like=archcfg)
            print(f"  {ARCHCFG_REL}: removed {removed} '..\\el_overlay' line(s), kept other changes")
        else:
            print(f"  {ARCHCFG_REL}: no '..\\el_overlay' line present; left as is")
        if sha256_bytes(archcfg.read_bytes()) != orig_sha:
            kept_backup = True
            print(
                "  WARNING: default.archcfg has changes made after install; it is not byte-identical to the\n"
                f"           original backup. Compare with {bdir / 'files' / ARCHCFG_REL}."
            )
        else:
            print(f"  {ARCHCFG_REL}: byte-identical to original again (sha256 {short(orig_sha)})")

    if not kept_backup and sha256_bytes(archcfg.read_bytes()) != orig_sha:
        raise InstallerError("restore verification failed: default.archcfg sha256 does not match original")

    # 2) remove overlay files we created (only if unchanged since install)
    created_paths = []
    for item in manifest.get("created", []):
        rel = item["path"]
        created_paths.append(rel)
        dest = root / rel
        if not dest.exists():
            continue
        if dest.is_file() and sha256_file(dest) == item["sha256"]:
            dest.unlink()
            print(f"  removed {rel}")
        else:
            print(f"  left {rel} in place (content differs from what the installer wrote)")

    # clean up empty overlay directories (never delete non-empty ones)
    for rel in _overlay_dirs_for(created_paths):
        try:
            (root / rel).rmdir()
        except OSError:
            pass

    if kept_backup:
        print("RESULT: partial restore - our overlay line is gone, backup folder kept for safety.")
        return 1

    # 3) clean backup
    shutil.rmtree(bdir)
    print("  backup folder removed")
    print("RESULT: restored to original (default.archcfg sha256 verified, overlay files removed)")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def normalize_style(raw: str | None) -> str | None:
    if raw is None:
        return None
    value = raw.strip().lower()
    value = STYLE_ALIASES.get(value, value)
    if value not in STYLES:
        raise InstallerError(f"unknown style {raw!r}; choose full or subtitles")
    return value


def installed_style_of(root: Path) -> str | None:
    bdir = backup_dir_of(root)
    manifest = load_manifest(bdir) if (bdir / "manifest.json").is_file() else None
    if manifest and manifest.get("mode") == "overlay":
        return manifest.get("style", DEFAULT_STYLE)
    return None


def choose_style_interactive(default: str = DEFAULT_STYLE) -> str:
    print("Choose a Greek language style:")
    print("  1) Full Greek — UI, menus, HUD, items, tutorials, dialogue and subtitles all in Greek")
    print("  2) Subtitles & dialogue only — spoken dialogue and subtitles in Greek; UI, menus, items and tutorials stay English")
    while True:
        try:
            answer = input("Select 1 or 2 [1]: ").strip().lower()
        except EOFError:
            return default
        if answer in ("", "1", "full"):
            return "full"
        if answer in ("2", "subtitles", "subtitles-only", "dialogue", "dialog", "subs"):
            return "subtitles"
        print("Please enter 1 or 2.")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="install.sh",
        description="Greek localization installer for Middle-earth: Shadow of War (Definitive Edition, Steam).",
        epilog=(
            "Default action: install (overlay mode). Use --dry-run to preview, --check to verify, --restore to uninstall. "
            "Run without --style in a terminal to pick Full Greek or Subtitles & dialogue only interactively."
        ),
    )
    ap.add_argument("--game-dir", metavar="PATH", help="Shadow of War game folder (contains x64/default.archcfg and *.arch06)")
    ap.add_argument(
        "--style",
        choices=("full", "subtitles"),
        default=None,
        help="language style: 'full' (all text Greek) or 'subtitles' (only dialogue/subtitles Greek; UI stays English). "
             "Default: ask when interactive, otherwise full; --check auto-detects the installed style.",
    )
    ap.add_argument("--payload-dir", metavar="DIR", help="folder with string.strdb, string.subtitles.strdb, font_latin.embb (+ optional font_latin.bndl)")
    ap.add_argument("--dry-run", action="store_true", help="show what would be done, change nothing")
    ap.add_argument("--check", action="store_true", help="verify the installed Greek files, config line and backup")
    ap.add_argument("--restore", action="store_true", help="uninstall: restore original default.archcfg and remove the overlay")
    ap.add_argument(
        "--font-overlay-rel",
        metavar="REL",
        help="font overlay path relative to game/overlay, e.g. interface/bundles/font_latin.embb (default: interface/bundles/gfx/font_latin.embb)",
    )
    ap.add_argument(
        "--font-both",
        action="store_true",
        help="install the font under both interface/bundles/gfx/ and interface/bundles/ (fallback if the font is not picked up)",
    )
    ap.add_argument("--version", action="version", version=f"{TOOL_NAME} {VERSION}")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.game_dir:
            root = normalize_game_dir(Path(args.game_dir), explicit=True)
        else:
            root = auto_discover_game_dir()
        font_rels = parse_font_layout_args(args.font_overlay_rel, args.font_both)

        print(f"Shadow of War Greek installer v{VERSION}")

        if args.check and args.restore:
            raise InstallerError("use either --check or --restore, not both")

        # --restore does not need payloads
        if args.restore:
            return overlay_restore(root)

        if args.check:
            style = normalize_style(args.style) or installed_style_of(root) or DEFAULT_STYLE
        else:
            style = normalize_style(args.style)
            if style is None:
                style = choose_style_interactive() if sys.stdin.isatty() else DEFAULT_STYLE

        payloads = resolve_payloads(args.payload_dir, style)
        if args.check:
            return overlay_check(root, payloads, args.font_overlay_rel, style)
        return overlay_install(root, payloads, args.dry_run, font_rels, style)
    except InstallerError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except PermissionError as e:
        print(
            f"error: permission denied: {e}\nClose the game and check that you own the game folder (no root needed).",
            file=sys.stderr,
        )
        return 1
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
