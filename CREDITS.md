# Credits, provenance and licenses

Fan-made Greek (el-GR) text localization for *Middle-earth: Shadow of War — Definitive Edition*
(Steam app 356190, game version 1.21), built `2026-12-30T17:32:53Z`. Fan-made and non-commercial,
provided for personal use with a legally owned copy of the game. Not affiliated with, sponsored by
or endorsed by Monolith Productions, Warner Bros. Games, Middle-earth Enterprises or Valve. The
game and all of its assets remain the property of their respective owners.

## What this package contains (and what it does not)

Included: our installer/checker/uninstaller (`install.sh`, `tools/sow_install.py`), our Greek
translation data as a rebuilt raw string table (`payload/string.strdb`), and our rebuilt font
payloads (`payload/font_latin.embb`, `payload/font_latin.bndl`, `payload/fonts_latin.gfx`).
**No game files are included**: no `*.arch06` archives, no stock/official English `string.strdb`,
no English source JSONL, no executables, no FFDec jars, no third-party fan-patch installers
(Thai/Persian/Vietnamese/Turkish/Çevirihane), no unmodified base GFX copies and no translation
shards.

## Translation and English source

- Greek translation of `68547` keys: `68142` non-empty English source entries are
  translated (100% coverage of non-empty source strings; 405 empty-source keys stay empty),
  `59080` unique texts, `67735` entries contain Greek letters. English voice
  audio, textures, videos and gameplay files are untouched.
- **English source (not redistributed here)**: official stock English string table
  `database\string\enus\string.strdb` (Steam 1.21 shape), public fixture from
  `Shadow-of-War-Modding-Community/ImHex-Patterns`, path `tests/strdb/string.strdb`, commit
  `2e902bf4b396ae934394f97c9b7f54ead4aeb79e` (2024-11-17, PR #8 by xNightswitch), raw URL
  `https://raw.githubusercontent.com/Shadow-of-War-Modding-Community/ImHex-Patterns/2e902bf4b396ae934394f97c9b7f54ead4aeb79e/tests/strdb/string.strdb`.
  Size 7,797,584 B; SHA-256
  `4bb3ab10217299e2dace8a83a12f62d4f69d0e0cc449ae4372f81a6db65bb4d7`; 68,547 keys, 3,624,590
  UTF-16 text units, 59,969 unique strings; known key `0xDCDB4713` (`UI_1Sword_Starting_N`) =
  `Urfael`. The same public table also appears in the Vietnamese fan repo below as
  `vn/database/string/enus/string.strdb_enlish.Backup.txt` (68,547 lines). The English table and
  extracted JSONL are not shipped in this package.
- Credits: Shadow of War Modding Community / ImHex-Patterns contributors (xNightswitch,
  survivalizeed et al.) for the public English table fixture. Greek translation produced by this
  project's Greek localization pipeline (2026-12-29). Game © Monolith Productions / Warner Bros.
  Games / Middle-earth Enterprises.
- **Subtitles & dialogue style (`string.subtitles.strdb`):** this second mixed table uses the Greek
  translation only for entries classified as spoken dialogue, cutscene subtitles, ambient orc
  chatter or voice captions; every other key stays English. The classification is a reviewed
  content selection (per-string review plus consistency rules), not an official engine category.
  `53080` of `68142` non-empty key entries contain Greek letters. Report
  misclassified strings with a screenshot; the selection can be refined and rebuilt without
  retranslating.

## Font provenance and donor license

- Shipped font payloads: `font_latin.embb` (EMBB v5 wrapper + Scaleform `GFX\x09` movie
  `interface\fonts\fonts_latin.gfx`), `font_latin.bndl` (84-byte BNDL v6 manifest for that movie)
  and raw `fonts_latin.gfx` (`9687854` bytes, identical GFX bytes, used by the raw overlay
  route). The GFX contains 5 `DefineFont3` fonts: AstoriaRoman, MS PMincho, Anonymous Pro,
  MS Gothic and Arial Unicode MS.
- **Base font**: public Vietnamese fan patch `font_latin.embb` from
  `hieutran018/MiddleEarthShadowofWar_VIETHOA`, SHA-256
  `2ed591d3b5f62e8fcaea954c738cb8d79e78e1bd13f741713597f4f75e11072d` (9,669,733 B; GFX
  9,669,677 B). Chosen as the least-modified public base (itself derived from the game's font;
  only +102 Vietnamese characters in AstoriaRoman relative to the shared stock-like base). The
  original unmodified Vietnamese package/GFX is not included.
- **Overlay route proofs and references** (research only; no files from these packages are
  shipped): Thai 2025 `ShadowOfWar_TH.zip` (NoØnetranslator / MediaFire, SHA-256
  `b005b218…144eb0`; wrapped font route `interface/bundles/gfx/font_latin.embb` +
  `font_latin.bndl` + `..\th` after `..\HotChunk.Arch06`), Persian Poormaz patch (poormaz.com,
  2026-06-30, free; raw `fonts_latin.gfx` route + `..\fa` after `..\HotChunk.Arch06`), awgs Foundry
  SoW guide (awgsfoundry.com/blog-entry-545.html), and the sow-ce engine/ui documentation.
- Greek, Hebrew and punctuation glyphs required by the translation were added to the reference
  fonts with glyph outlines from the **DejaVu fonts** via JPEXS Free Flash Decompiler's
  `DefineFont3Tag.addCharacter` on the build machine: DejaVu Serif for AstoriaRoman and Arial
  Unicode MS, DejaVu Sans for MS PMincho / Anonymous Pro / MS Gothic, and DejaVu Sans fallback for
  Hebrew. Existing Latin glyphs were left untouched. Neither FFDec/JAR files nor DejaVu TTF files
  are shipped.
- DejaVu fonts: <https://dejavu-fonts.github.io/> — Copyright (c) 2003 by Bitstream, Inc. DejaVu
  changes are in the public domain. DejaVu is distributed under the Bitstream Vera Fonts license,
  reproduced below. Only glyph outlines were merged into the GFX; no font is renamed to contain
  "Bitstream" or "Vera".
- License note: adding glyphs to a font under the Bitstream Vera license requires modified fonts
  not to use the "Bitstream" or "Vera" names; the rebuilt GFX keeps the game's original internal
  font names (AstoriaRoman, MS PMincho, Anonymous Pro, MS Gothic, Arial Unicode MS) and does not
  use Bitstream/Vera names. The base is a fan derivative of the game's font; no stock font data
  is distributed beyond the rebuilt mod payload.

### Bitstream Vera Fonts license (DejaVu fonts)

```
Copyright (c) 2003 by Bitstream, Inc. All Rights Reserved.
Bitstream Vera is a trademark of Bitstream, Inc.
DejaVu changes are in public domain.

Permission is hereby granted, free of charge, to any person obtaining a copy
of the fonts accompanying this license ("Fonts") and associated
documentation files (the "Font Software"), to reproduce and distribute the
Font Software, including without limitation the rights to use, copy, merge,
publish, distribute, and/or sell copies of the Font Software, and to permit
persons to whom the Font Software is furnished to do so, subject to the
following conditions:

The above copyright and trademark notices and this permission notice shall
be included in all copies of one or more of the Font Software typefaces.

The Font Software may be modified, altered, or added to, and in particular
the designs of glyphs or characters in the Fonts may be modified and
additional glyphs or characters may be added to the Fonts, only if the fonts
are renamed to names not containing either the words "Bitstream" or the word
"Vera".

This License becomes null and void to the extent applicable to Fonts or Font
Software that has been modified and is distributed under the "Bitstream
Vera" names.

The Font Software may be sold as part of a larger software package but no
copy of one or more of the Font Software typefaces may be sold by itself.

THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF COPYRIGHT, PATENT,
TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL BITSTREAM OR THE GNOME
FOUNDATION BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, INCLUDING
ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL DAMAGES,
WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF
THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM OTHER DEALINGS IN THE
FONT SOFTWARE.

Except as contained in this notice, the names of Gnome, the Gnome
Foundation, and Bitstream Inc., shall not be used in advertising or
otherwise to promote the sale, use or other dealings in this Font Software
without prior written authorization from the Gnome Foundation or Bitstream
Inc., respectively. For further information, contact: fonts at gnome dot
org.
```

## Installer method and format research

- Overlay install: place `string.strdb` at `database/string/enus/string.strdb`, the wrapped font at
  `interface/bundles/gfx/font_latin.embb` (+ `font_latin.bndl`) and the raw GFX at
  `interface/fonts/fonts_latin.gfx` under an `el_overlay/` folder in the game root, then insert
  `..\el_overlay` immediately after `..\HotChunk.Arch06` in `x64/default.archcfg` (CRLF preserved)
  and keep the text language set to English. Follows the public awgs Foundry SoW guide, the Thai
  2025 wrapped-font package and the Persian 2026 raw-GFX package; only the documented method was
  used, and none of their files are included.
- Formats (`SKDB` v9 raw string table, `EMBB` v5 wrapper, `BNDL` v6 manifest, Scaleform `GFX\x09`):
  public community documentation (`sow-ce.github.io/engine/`, awgs Foundry, `sow-knowledge`,
  `ImHex-Patterns`) and local inspection of the public patches above. The installer validates all
  payload structures and backs up the original `x64/default.archcfg` under `_greek_mod_backup/`.
- Community references (research only, not shipped): Shadow-of-War-Modding-Community/ImHex-Patterns,
  Alistair-Afton/sow-knowledge, LordMonstey/sow-workbench, rehan-remade/universal-modder,
  sow-ce.github.io. SoM tooling/code from this repository was reused/adapted (MIT); no third-party
  binaries are shipped.
- `tools/sow_install.py`, `tools/sow_install.sh`, `tools/sow_package.py`,
  `tools/sow_verify_release.py`, `tools/sow_make_testgame.py` — MIT License (see `LICENSE`).
  Python 3 standard library only at install time; no network access, no telemetry, no root.
