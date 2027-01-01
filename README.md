# Greek localization for Middle-earth: Shadow of War (Definitive Edition, Steam)

**Status: release candidate — final Greek payloads built; in-game confirmation is pending the
operator.** The mod, installer and payloads were built from verified public formats and tested on
synthetic fixtures; no Shadow of War install was available on the build machine. Your run on the
real CachyOS Steam copy is the first in-game test.

Fan-made, non-commercial Greek (el-GR) **text** localization for *Middle-earth: Shadow of War —
Definitive Edition* (Steam app 356190, game version 1.21). Two styles are available at install time:
**Full Greek** (UI, menus, HUD, tutorials, gear, skills, Nemesis text, dialogue and subtitles all
Greek) or **Subtitles & dialogue only** (spoken dialogue, cutscene subtitles, ambient orc chatter
and sound captions Greek; UI, menus, items, tutorials, objectives, intel and names stay English).
**English voice audio stays unchanged in both styles.** Not affiliated with or endorsed by Monolith
Productions, Warner Bros. Interactive Entertainment, Middle-earth Enterprises or Valve.

The Greek table is translated from the official English string table (public fixture
`Shadow-of-War-Modding-Community/ImHex-Patterns`); the Greek-capable font is rebuilt from a public
Vietnamese fan-patch base with DejaVu glyph donors (Bitstream Vera license). See `CREDITS.md`.

**No game files are included in this package.** It ships only our installer/checker/restore script,
our Greek translation data (rebuilt as `string.strdb`) and our rebuilt font files. No `*.arch06`
archives, no stock game dumps, no executables, no FFDec binaries and no fan-patch installers are
included. See `CREDITS.md`, `LICENSE` and `payload/SHA256SUMS`.

## What is in the package

| File | What it is |
|---|---|
| `install.sh` | One-command installer / checker / uninstaller (calls `tools/sow_install.py`) |
| `tools/sow_install.py` | Installer logic (Python 3 stdlib only) |
| `payload/string.strdb` | Full Greek string table, raw SKDB v9 (`68547` keys, `67735` entries contain Greek letters, `59080` unique texts) |
| `payload/string.subtitles.strdb` | Subtitles & dialogue mixed table, raw SKDB v9 (`53080` of `68142` non-empty key entries contain Greek letters; other entries are English; `8304614` bytes) |
| `payload/font_latin.embb` | Wrapped font: EMBB v5 header + Scaleform GFX v9 (`9687763` bytes GFX) |
| `payload/font_latin.bndl` | Font asset manifest (BNDL v6, 84 bytes) |
| `payload/fonts_latin.gfx` | Raw Scaleform GFX v9 font, same bytes as inside the `.embb` (raw overlay route) |
| `payload/SHA256SUMS` | SHA-256 of every payload (verified before every install) |
| `README.md`, `LICENSE`, `CREDITS.md`, `BUILD-INFO.json` | Docs, credits, license, build record |

Version `0.3.3`, built `2027-01-01T20:58:52Z`.

## Requirements

- CachyOS / Arch (or any Linux with Steam) and Shadow of War — Definitive Edition installed
  (Steam app 356190, game version 1.21).
- `bash` and `python3` (standard library only; no pip packages, **no root**).
- Game text language set to **English**:
  - Steam launcher option `Text Language: English` (some setups), and/or
  - in game: **Options → Sound → Text Language → English**.
  The mod replaces the English string table; another text language bypasses it.
- About 30 MB free disk space (the font is stored once as wrapped `font_latin.embb` and once as
  raw `fonts_latin.gfx` so both known overlay routes work).

## Install (English)

Close the game first. Open a terminal in the extracted `shadow-of-war-greek/` folder:

```bash
./install.sh --dry-run     # 1. preview: game folder, chosen style, files to copy, config line position
./install.sh               # 2. install: asks you to choose 1) Full Greek or 2) Subtitles & dialogue only
./install.sh --check       # 3. verify: style, payload hashes, config line, CRLF, backup
```

When run in a terminal without `--style`, the installer asks which style you want:

```
Choose a Greek language style:
  1) Full Greek — UI, menus, HUD, items, tutorials, dialogue and subtitles all in Greek
  2) Subtitles & dialogue only — spoken dialogue and subtitles in Greek; UI, menus, items and tutorials stay English
Select 1 or 2 [1]:
```

For scripts / non-interactive use, or to skip the prompt, pass `--style`:

```bash
./install.sh --style full         # everything in Greek
./install.sh --style subtitles    # subtitles & dialogue only; UI stays English
```

Switch styles at any time by running `./install.sh --style full` or `./install.sh --style subtitles`
again (no uninstall needed). `--check` automatically reports the installed style; add
`--style ...` to `--check` to require a specific one. The classification of which strings count as
dialogue/subtitles is a reviewed selection, not an official engine category — report any string that
is in the wrong language with a screenshot.

If auto-detection fails, pass the game folder explicitly — the folder containing
`x64/default.archcfg`, `x64/ShadowOfWar.exe` and the `*.arch06` files (Steam: Library → right-click
the game → Manage → Browse local files):

```bash
./install.sh --game-dir "$HOME/.local/share/Steam/steamapps/common/Shadow of War"
```

The installer also looks at `~/.steam/steam`, `~/.local/share/Steam`, Flatpak Steam paths,
`steamapps/libraryfolders.vdf`, `appmanifest_356190.acf`, and the env vars `SOW_GAME_DIR` /
`SHADOW_OF_WAR_DIR`.

### What the install changes (overlay mode, default)

1. Creates `<game>/el_overlay/` with our overlay files:
   - `el_overlay/database/string/enus/string.strdb` (the full or subtitles-mixed table, according to
     the chosen `--style`)
   - `el_overlay/interface/bundles/gfx/font_latin.embb` (wrapped font route, as in public Thai/VN
     packages and awgs Foundry's guide)
   - `el_overlay/interface/bundles/gfx/font_latin.bndl` (font asset manifest, when provided)
   - `el_overlay/interface/fonts/fonts_latin.gfx` (raw GFX route, as in the public Persian patch;
     same GFX as inside the wrapped `.embb`)
2. Inserts the single line `..\el_overlay` into `<game>/x64/default.archcfg` **immediately after
   `..\HotChunk.Arch06`** (case-insensitive match, before the `; DLC archives` / HighMip lines), or
   after the last non-blank stock line if that marker is absent. The line uses CRLF; all other
   lines are kept byte-identical.
3. Before touching anything, backs up the original `x64/default.archcfg` and writes a manifest
   with SHA-256 hashes to `<game>/_greek_mod_backup/`.

Stock `*.arch06` archives and the loose `Game/` folder are **not modified**. Re-running
`./install.sh` is safe (idempotent): it never overwrites the original backup with modded files.

### Uninstall / restore

```bash
./install.sh --restore
```

This puts the original `x64/default.archcfg` bytes back (SHA-256 verified byte-identical), removes
the overlay files and their now-empty folders, verifies the hash, and deletes
`_greek_mod_backup/`. If another mod or edit changed `default.archcfg` after install, restore
removes only our `..\el_overlay` line, keeps your other changes, tells you so and keeps the backup
folder.

### Steam verify-integrity, updates and other mods

- **Steam → right-click game → Properties → Installed Files → Verify integrity of game files**
  rewrites stock files (it drops our `default.archcfg` line). After a Steam verify or game update,
  run `./install.sh --restore` (if the backup is still there), then `./install.sh` again.
- Other overlay mods: the installer preserves existing lines (for example `..\th`, `..\fa`). If
  another overlay mod sits after ours in `default.archcfg` and overrides the same string/font files,
  remove or disable that mod, or reorder the lines so `..\el_overlay` is after it.
- Keep `_greek_mod_backup/` until you are happy with the mod; it is the only record of the original
  config. `--restore` refuses to run if the backup is damaged.

## Troubleshooting

- **Game still shows English** — check Steam/launcher `Text Language: English` and in-game
  **Options → Sound → Text Language**. Then run `./install.sh --check`; it must print
  `installed and verified`.
- **Greek shows as boxes, blanks or wrong glyphs** — the font was not picked up. Please report it
  with a screenshot: which screen, and the output of `./install.sh --check`. Optional fallback: if
  the wrapped font is not read on your build, reinstall with
  `./install.sh --restore && ./install.sh --font-both`, or try
  `./install.sh --restore && ./install.sh --font-overlay-rel interface/bundles/font_latin.embb`.
- **Game fails to start after install** — run `./install.sh --restore`; the stock config and files
  come back byte-identical. Report the error text and `--check` output.
- **What to report** — a screenshot (or photo) of the screen, your game version / Steam build, and
  the exact `./install.sh --check` output. For missing glyphs (tofu boxes), note the character and
  screen.

## Known limits

- **In-game confirmation pending the operator** — overlay behaviour follows public SoW guides and
  real Thai/Persian/Vietnamese patch layouts, but the first real boot/rendering test is still
  yours.
- **Text only** — English voice audio, textures, videos and gameplay files are untouched. No
  Oodle/Ozz archive repacking is done or needed; archive fallback (`*.arch06` patching) is not
  implemented.
- **DLC / Ozz / UGC text coverage untested** — the base-game Greek table is built from the English
  table; strings in DLC archives, Ozz subtitles or online/community names beyond that table are not
  covered and have not been tested in game.
- **Font rendering unconfirmed** — the Greek glyphs are merged into the Latin font; every UI
  context (HUD, Nemesis screens, subtitles, menus) still needs an in-game check.
- **CJK language-name labels** — all Greek text is covered in all 5 fonts. 12 CJK characters
  appear only in 4 native-language-name labels and are covered only by Arial Unicode MS; if those
  labels are rendered with another font, those characters may show as missing glyphs / boxes.
  Please report with a screenshot if you see them.
- **Other mods** — the installer owns only `el_overlay/` and its own line in `default.archcfg`; it
  refuses to overwrite foreign files or damaged backups.
- **Credits and licenses** — this is a fan-made, non-commercial mod. English source, font base,
  DejaVu donors and the Bitstream Vera license notice are documented in `CREDITS.md`.

## Ελληνικά (Greek)

**Κατάσταση: υποψήφια έκδοση — η επιβεβαίωση μέσα στο παιχνίδι εκκρεμεί από τον χρήστη.** Η
μετάφραση και ο installer δοκιμάστηκαν σε συνθετικά fixtures και ελέγχους δομής· η πρώτη
δοκιμή σε πραγματική εγκατάσταση Shadow of War (CachyOS/Steam) γίνεται από εσάς.

Φτιαγμένη από fans, μη εμπορική ελληνική (el-GR) **μετάφραση κειμένων** για το *Middle-earth:
Shadow of War — Definitive Edition* (Steam app 356190, έκδοση 1.21). Δύο στυλ κατά την εγκατάσταση:
**Πλήρη ελληνικά** (μενού, HUD, οδηγίες, αντικείμενα, ικανότητες, κείμενα Nemesis, διάλογοι και
υπότιτλοι όλα ελληνικά) ή **Μόνο υπότιτλοι & διάλογοι** (διάλογοι, υπότιτλοι, σχόλια Orc και
λεζάντες ήχου στα ελληνικά· μενού, HUD, αντικείμενα, οδηγίες, στόχοι, intel και ονόματα μένουν
αγγλικά). **Ο αγγλικός ήχος φωνής δεν αλλάζει σε κανένα στυλ.** Δεν σχετίζεται με ούτε εγκρίνεται
από Monolith Productions, Warner Bros., Middle-earth Enterprises ή Valve.

Η ελληνική μετάφραση βασίζεται στο επίσημο αγγλικό string table (δημόσιο fixture
`Shadow-of-War-Modding-Community/ImHex-Patterns`) και η γραμματοσειρά σε δημόσιο base από το
βιετναμέζικο fan patch με glyphs από DejaVu (άδεια Bitstream Vera). Δείτε το `CREDITS.md`.

**Δεν περιλαμβάνονται αρχεία του παιχνιδιού** σε αυτό το πακέτο — μόνο ο installer, η ελληνική
μετάφραση (`string.strdb`) και τα ξαναχτισμένα αρχεία γραμματοσειράς. Δεν υπάρχουν `*.arch06`,
αρχεία παιχνιδιού, εκτελέσιμα, FFDec ή installers από άλλα patches.

### Απαιτήσεις

- CachyOS / Arch (ή οποιοδήποτε Linux) με Steam και Shadow of War — Definitive Edition (Steam app
  356190, έκδοση 1.21).
- `bash` και `python3` (μόνο standard library, **χωρίς root**).
- Γλώσσα κειμένου **English**: Steam launcher `Text Language: English` ή/και μέσα στο παιχνίδι
  **Options → Sound → Text Language → English**. Η ελληνική μετάφραση αντικαθιστά το αγγλικό
  string table· άλλη γλώσσα κειμένου την παρακάμπτει.

### Εγκατάσταση

Κλείστε πρώτα το παιχνίδι. Στο φάκελο `shadow-of-war-greek/`:

```bash
./install.sh --dry-run     # προεπισκόπηση: φάκελος παιχνιδιού, στυλ, αρχεία, θέση γραμμής στο config
./install.sh               # εγκατάσταση: ρωτά 1) Πλήρη ελληνικά ή 2) Μόνο υπότιτλοι & διάλογοι
./install.sh --check       # έλεγχος: στυλ, hashes, γραμμή config, CRLF, backup

# Χωρίς ερώτηση (ή για αλλαγή στυλ αργότερα):
./install.sh --style full         # όλα στα ελληνικά
./install.sh --style subtitles    # μόνο υπότιτλοι & διάλογοι στα ελληνικά, UI στα αγγλικά
```

Η επιλογή των κειμένων που θεωρούνται διάλογοι/υπότιτλοι είναι επιμελημένη επιλογή και όχι επίσημη
κατηγορία της μηχανής· αναφέρετε με στιγμιότυπο ό,τι θα θέλατε σε άλλη γλώσσα.

Αν η αυτόματη αναζήτηση αποτύχει, δώστε το φάκελο του παιχνιδιού (αυτός που περιέχει
`x64/default.archcfg`, `x64/ShadowOfWar.exe` και τα `*.arch06`):

```bash
./install.sh --game-dir "$HOME/.local/share/Steam/steamapps/common/Shadow of War"
```

Ο installer ελέγχει επίσης `~/.steam/steam`, `~/.local/share/Steam`, Flatpak Steam, τα
`steamapps/libraryfolders.vdf`, `appmanifest_356190.acf` και τις μεταβλητές `SOW_GAME_DIR` /
`SHADOW_OF_WAR_DIR`.

### Τι αλλάζει

1. Δημιουργεί `<game>/el_overlay/` με:
   - `el_overlay/database/string/enus/string.strdb`
   - `el_overlay/interface/bundles/gfx/font_latin.embb` (και `font_latin.bndl` όταν υπάρχει)
   - `el_overlay/interface/fonts/fonts_latin.gfx` (raw GFX, ίδιο περιεχόμενο με το `.embb`)
2. Εισάγει τη γραμμή `..\el_overlay` στο `<game>/x64/default.archcfg` **αμέσως μετά το
   `..\HotChunk.Arch06`** (ή μετά την τελευταία μη κενή γραμμή αν δεν υπάρχει), με CRLF, χωρίς να
   αλλάζει άλλες γραμμές.
3. Πριν αγγίξει οτιδήποτε, κρατά αντίγραφο του αρχικού `x64/default.archcfg` και manifest με
   SHA-256 στο `<game>/_greek_mod_backup/`.

Τα `*.arch06` και ο φάκελος `Game/` **δεν τροποποιούνται**. Η επανεγκατάσταση είναι ασφαλής
(idempotent).

### Απεγκατάσταση / επαναφορά

```bash
./install.sh --restore
```

Επαναφέρει τα αρχικά bytes του `x64/default.archcfg` (με έλεγχο SHA-256), αφαιρεί τα αρχεία του
overlay και τους άδειους φακέλους και διαγράφει το `_greek_mod_backup/`. Αν άλλο mod άλλαξε το
config μετά την εγκατάσταση, αφαιρεί μόνο τη δική μας γραμμή, κρατά τις άλλες αλλαγές και κρατά
το backup για ασφάλεια.

### Αντιμετώπιση προβλημάτων

- **Το παιχνίδι δείχνει ακόμα αγγλικά** — ελέγξτε `Text Language: English` (Steam/launcher και
  Options → Sound) και τρέξτε `./install.sh --check` (πρέπει να γράφει `installed and verified`).
- **Κουτάκια / κενά αντί για ελληνικά** — η γραμματοσειρά δεν φορτώθηκε. Στείλτε screenshot και
  την έξοδο του `--check`. Δοκιμάστε `./install.sh --restore && ./install.sh --font-both` ή
  `./install.sh --restore && ./install.sh --font-overlay-rel interface/bundles/font_latin.embb`.
- **Το παιχνίδι δεν ξεκινά** — τρέξτε `./install.sh --restore` (επαναφέρει τα αρχικά αρχεία) και
  στείλτε το μήνυμα σφάλματος.
- **Τι να αναφέρετε** — screenshot, έκδοση παιχνιδιού/Steam build και την έξοδο του `--check`.
  Για missing glyphs (κουτάκια), πείτε τον χαρακτήρα και την οθόνη.

### Γνωστοί περιορισμοί

- **Η επιβεβαίωση μέσα στο παιχνίδι εκκρεμεί** — η πρώτη πραγματική δοκιμή γίνεται από εσάς.
- **Μόνο κείμενο** — δεν αγγίζονται ήχος, textures, βίντεο ή αρχεία gameplay. Δεν γίνεται
  repacking των αρχείων `*.arch06` (Oodle/Ozz) και δεν υπάρχει archive fallback.
- **DLC / Ozz / UGC** — κείμενα σε DLC archives, Ozz υπότιτλοι ή ονόματα εκτός του πίνακα δεν
  καλύπτονται και δεν έχουν δοκιμαστεί.
- **Απόδοση γραμματοσειράς** — κάθε οθόνη (HUD, Nemesis, υπότιτλοι, μενού) χρειάζεται έλεγχο στο
  παιχνίδι.
- **Ετικέτες ονομάτων γλώσσας (CJK)** — όλα τα ελληνικά καλύπτονται και στις 5 γραμματοσειρές.
  12 χαρακτήρες CJK υπάρχουν μόνο σε 4 ετικέτες ονόματος γλώσσας και καλύπτονται μόνο από τη
  γραμματοσειρά Arial Unicode MS· αν αυτές οι ετικέτες χρησιμοποιούν άλλη γραμματοσειρά, μπορεί να
  εμφανιστούν ως missing glyphs / κουτάκια. Αναφέρετέ το με screenshot αν τους δείτε.
- **Άλλα mods** — ο installer δεν αγγίζει ξένα αρχεία ή χαλασμένα backups.
- **Credits** — δείτε το `CREDITS.md` για την πηγή των αγγλικών κειμένων, το base της
  γραμματοσειράς, τους δότες DejaVu και την άδεια Bitstream Vera. Fan-made, μη εμπορικό.
