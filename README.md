# SaviRest Connector Validator

[![CI](https://github.com/rakeshvadnala/savirest-connector-validator/actions/workflows/ci.yml/badge.svg)](https://github.com/rakeshvadnala/savirest-connector-validator/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue)
![Claude plugin](https://img.shields.io/badge/Claude-plugin-d97757)

A Claude plugin and standalone CLI that **creates, validates, parses and formats Saviynt EIC REST connector JSON**.
It follows the rules in Saviynt's *Developers Handbook for REST Integration*.

Writing REST connector JSON by hand is error-prone. Saviynt silently ignores misspelled attributes. `httpParams` needs
every inner quote escaped. A missing `~#~char` or an unmapped `keyField` only shows up when an import job fails. This
plugin catches those problems before you paste the JSON into EIC.

---

## Contents

- [Features](#features)
- [Installation](#installation)
- [Using it in Claude](#using-it-in-claude)
- [Command-line usage](#command-line-usage)
- [What gets checked](#what-gets-checked)
- [Templates](#templates)
- [Repository layout](#repository-layout)
- [Development](#development)
- [Limitations](#limitations)
- [License](#license)

## Features

| Component | What it does |
|---|---|
| Skill **`saviynt-rest-json`** | Builds connector JSON from your API details and sample responses. It picks the right parameters, starts from a template, escapes `httpParams`, validates the result and returns one file per Saviynt parameter. |
| Skill **`validate-saviynt-json`** | Runs the validator, explains each finding, fixes the JSON and re-validates until there are no errors. |
| Skill **`format-saviynt-json`** | Pretty-prints, minifies and repairs paste damage. It also decodes or encodes `httpParams` and explains in plain language what a JSON does. |
| **`scripts/savirest.py`** | The engine behind all three skills. Python 3.8+, standard library only. Usable on its own or in CI. |
| **`templates/`** | 18 starter JSONs that pass validation with no errors. |
| **Reference notes** | Condensed notes on every JSON type, the binding objects, pagination, data types and common pitfalls. |

Supported Saviynt parameters:

| Group | Parameters |
|---|---|
| Connection | `ConnectionJSON` (oauth2, Basic, BasicWithAccessToken, BasicWithHmac, HMAC, cookies, SignedHeaders, Jwt) |
| Import | `ImportAccountEntJSON` (accounts, entitlements, acctEnt, entOwner, entMapping), `ImportUserJSON`, `STATUS_THRESHOLD_CONFIG` |
| Provisioning | `CreateAccountJSON`, `UpdateAccountJSON`, `EnableAccountJSON`, `DisableAccountJSON`, `RemoveAccountJSON`, `AddAccessJSON`, `RemoveAccessJSON`, `ChangePassJSON`, `UpdateUserJSON` |
| Ticketing | `CreateTicketJSON`, `TicketStatusJSON` |
| Snippets | `"pagination": {...}`, a single call object, a `colsToPropsMap`, `successResponses` … |

## Installation

**Claude (desktop or web)**
Download `savirest-connector-validator.plugin` from the
[latest release](https://github.com/rakeshvadnala/savirest-connector-validator/releases/latest), open it in Claude and
accept the plugin.

**Claude Code**

```
/plugin install savirest-connector-validator --marketplace rakeshvadnala/savirest-connector-validator
```

**CLI only**

```bash
git clone https://github.com/rakeshvadnala/savirest-connector-validator.git
cd savirest-connector-validator
python3 scripts/savirest.py --help
```

No dependencies to install. On Windows use `python` or `py` instead of `python3`.

## Using it in Claude

Ask in plain language. For example:

- *"Create the ConnectionJSON and ImportAccountEntJSON for this API. Here are the users and groups responses."*
- *"Validate these Saviynt JSONs"* (attach the files or paste them)
- *"Why does my account import create duplicates?"* (paste the ImportAccountEntJSON)
- *"Decode the httpParams in this CreateAccountJSON"* / *"Minify this for EIC"*
- *"Explain what this ImportAccountEntJSON does"*

## Command-line usage

```bash
# Discover
python3 scripts/savirest.py types                      # supported JSON types
python3 scripts/savirest.py scaffold --list            # templates
python3 scripts/savirest.py scaffold connection-oauth2 -o ConnectionJSON.json

# Validate
python3 scripts/savirest.py validate ImportAccountEntJSON.json
python3 scripts/savirest.py validate -c ConnectionJSON.json *.json          # cross-check "connection" names
python3 scripts/savirest.py validate -t AddAccess --ent-types Group,Role AddAccessJSON.json
python3 scripts/savirest.py validate --repair --strict --json pasted.json

# Format / parse
python3 scripts/savirest.py format FILE --indent 4 -o OUT
python3 scripts/savirest.py format FILE --minify
python3 scripts/savirest.py format FILE --repair --in-place
python3 scripts/savirest.py format FILE --unpack-params     # "{\"a\":\"${user.email}\"}"  ->  {"a": "${user.email}"}
python3 scripts/savirest.py format FILE --pack-params       # and back again, correctly escaped
python3 scripts/savirest.py summary FILE                    # what the JSON does, call by call
```

| Option | Meaning |
|---|---|
| `-t, --type` | Force the JSON type. Auto-detection can't tell Update/Enable/Disable/Remove/AddAccess/RemoveAccess/ChangePass apart, so pass `-t` for those. |
| `-c, --connection` | A ConnectionJSON to check every `connection` reference against |
| `--ent-types` | Entitlement type names, used to check Add/RemoveAccess call names |
| `--repair` | Fixes curly quotes, non-breaking and zero-width spaces, comments, trailing commas and raw newlines in strings |
| `--strict` | Treat warnings as errors |
| `--json` | Machine-readable output |

Exit codes: `0` no errors · `1` errors (or warnings with `--strict`) · `2` unparseable input or unknown type.

Sample output:

```
== ImportAccountEntJSON.json  [ImportAccountEntJSON (auto-detected)]
  ERROR $.accountParams.call.call1.colsToPropsMap.name
        Mapping 'login#char' is not in the form <sourcePath>~#~<dataType>.
        -> Separator must be '~#~', e.g. "login~#~char".
  ERROR $.accountParams.call.call1.keyField
        keyField 'accountId' is not mapped in colsToPropsMap.
        -> Map it, or set keyField to one of: accountID, name, customproperty1
  WARN  $.accountParams.call.call1.colsToPropMap
        Unknown import call attribute 'colsToPropMap' - did you mean 'colsToPropsMap'?
        -> Saviynt silently ignores misspelled attributes.
  Result: 2 error(s), 1 warning(s), 0 info
```

Severity levels:
- **ERROR**: EIC will reject or ignore the setting, or the job or task will fail.
- **WARN**: Very likely a mistake.
- **INFO**: A placeholder to fill in, or a hygiene note.

## What gets checked

**Syntax**
- Reports the exact line and column with a caret and the likely cause.
- Reports duplicate keys.
- Decodes JSON that was encoded as a string twice.
- Wraps fragments in `{ }` automatically.

**ConnectionJSON**
- The required attributes for each authType.
- `#HEADERS#` token paths, `tokenType`, refresh and retry attributes, status-code lists.
- Content-type typos and misspelled attribute names.
- A note when the file contains literal secrets.

**ImportAccountEntJSON / ImportUserJSON**
- `processingType`, including the acctEntParams types: `acctToEntMapping`, `entToAcctMapping`, `httpEntToAcct`, `httpAcctToEnt`, `http`.
- Call structure, and `callOrder` / `stageNumber` / `entTypeOrder`.
- `connection` references.
- `colsToPropsMap` syntax (`~#~` plus a valid data type), and that `keyField` is mapped.
- Required columns: `name`, `entitlement_value`, `username`.
- `STORE#ACC#ENT#MAPPINGINFO` requirements and dependent calls.
- All pagination styles (nextUrl, page, offset).
- Types in `statusAndThresholdConfig`, and that `statusColumn` is mapped.
- Obsolete flags, hard-coded tokens in `Authorization` headers, and URL typos.

**Provisioning and ticket JSONs**
- Required call fields, `accountIdPath`, `ticketIdPath` and `ticketStatusPath`.
- `httpParams` body validity. `${...}` expressions are ignored for this check, and the failing character is located.
- Balanced `${...}` expressions.
- Binding attribute names against the handbook's lists (case-sensitive, with suggestions).
- `response.<call>` references point only to earlier calls.
- `${password}` in ChangePass, and call name = entitlement type for Add/RemoveAccess.
- `callCondition` scope, status-code typos and unreplaced `<PLACEHOLDER>`s.

The rules were checked against all 107 code samples in the handbook. All 97 complete JSON samples survive decoding and
re-escaping `httpParams` with no change in content. The validator also flags real mistakes in several of the handbook's
own samples:
- a mapping with no data type
- `https:/` URLs
- `httpParams` bodies with a missing or extra brace
- status code `2014`
- a hard-coded bearer token

## Templates

| Template | Parameter |
|---|---|
| `connection-oauth2`, `connection-basic`, `connection-bearer-token`, `connection-jwt` | ConnectionJSON |
| `import-account-ent` | ImportAccountEntJSON (accounts + groups + memberships, page and nextUrl pagination) |
| `import-user` | ImportUserJSON |
| `status-threshold-config` | STATUS_THRESHOLD_CONFIG |
| `create-account`, `update-account`, `enable-account`, `disable-account`, `remove-account` | Account provisioning |
| `add-access`, `remove-access` | Entitlement provisioning |
| `change-pass`, `update-user` | ChangePassJSON, UpdateUserJSON |
| `create-ticket`, `ticket-status` | Ticket JSONs |

Every value you have to supply is a `<PLACEHOLDER>`, and the validator lists each one that is still unfilled.

## Repository layout

```
.claude-plugin/
  plugin.json            plugin manifest
  marketplace.json       lets Claude Code install straight from this repo
skills/
  saviynt-rest-json/     create skill + references/ (one note per JSON type, pitfalls, data types)
  validate-saviynt-json/
  format-saviynt-json/
scripts/savirest.py      validator / formatter / scaffolder CLI
templates/               starter JSONs
tests/                   run_tests.py + known-bad fixtures
.github/workflows/       CI (Linux + Windows, Python 3.8 and 3.12) and tag-based release
```

## Development

```bash
python3 tests/run_tests.py          # templates clean, pack/unpack round-trip, bad fixtures caught
```

Adding a rule:
1. Add the check in `scripts/savirest.py`.
2. Add a broken example to `tests/fixtures/` and its expected message to `CASES` in `tests/run_tests.py`.
3. Run the tests.

Releasing:
1. Bump `version` in `.claude-plugin/plugin.json` and `marketplace.json`, and update `CHANGELOG.md`.
2. Push a tag such as `v0.2.0`. The release workflow then builds `savirest-connector-validator.plugin` and attaches it
   to a GitHub release.

Issues and pull requests are welcome. Please include a minimal JSON that reproduces the problem, with secrets removed.

## Limitations

- The checks are structural and rule-based only. The tool never calls your target API, so it can't confirm that
  endpoints, field paths or status values match the live system.
- The handbook is not bundled. The reference notes are condensed summaries; the Saviynt documentation is authoritative.
- Never commit real ConnectionJSON secrets. `.gitignore` ignores `*.local.json` and `secrets/` for that purpose.

## Disclaimer

This is an independent community project. It is not affiliated with, endorsed by or supported by Saviynt Inc.
"Saviynt" and "EIC" are trademarks of their respective owner.

## License

[MIT](LICENSE) © 2026 Rakesh Vadnala
