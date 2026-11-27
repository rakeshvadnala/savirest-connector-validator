# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-11-27

### Added
- Skills: `saviynt-rest-json` (create), `validate-saviynt-json` (validate and fix), `format-saviynt-json`
  (format, repair, pack/unpack `httpParams`, explain).
- `scripts/savirest.py` CLI (Python 3.8+, standard library only) with `validate`, `format`, `summary`, `scaffold`
  and `types` commands.
- Rule checks for ConnectionJSON, ImportAccountEntJSON, ImportUserJSON, STATUS_THRESHOLD_CONFIG, all provisioning
  JSONs, CreateTicketJSON, TicketStatusJSON and snippets.
- 18 starter templates and condensed reference notes for every JSON type.
- Self-test suite with known-bad fixtures; CI on Linux and Windows; tag-based release that attaches the `.plugin` file.
