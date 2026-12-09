# Changelog

## 1.0.1 — 2026-10-27

### Added
- English as the default language for the application and the installer.
- Bilingual installer with a language selector in the top-right corner
  (English by default, Russian available).
- English user guide (`README-USER.txt`) next to the Russian one.
- GitHub-ready source export, MIT license and repository documentation.
- `tools/langcheck.py`: checks every page for untranslated Russian text in
  English mode.
- English screenshots in `docs/screenshots/`.

### Changed
- The installer now copies the user guide matching the selected language.
- Settings written by earlier builds are migrated to English once; a later
  user choice is preserved (`settings_version = 2`).
- Workflow combo values, command categories, favourites, console system
  messages and dialogs are translated when the interface language changes.
- Parsed frequency is language-neutral (`LF 125 kHz`).
- Documentation split into English `README.md` and Russian `README.ru.md`.

### Fixed
- Language and scale selectors now save the correct values after translation.
- Command catalogue category labels and the “no description” cell are
  translated in English mode.
- Dump sizes, sector labels and truncated-file notices follow the interface
  language.

## 1.0.0 — 2026-10-26

- First complete build: 11 sections, 915-command catalogue, persistent client
  session, dumps, sniffer, antenna tuning and firmware update wizard.
