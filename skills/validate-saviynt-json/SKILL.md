---
name: validate-saviynt-json
description: Validates Saviynt EIC REST connector JSON (ConnectionJSON, ImportAccountEntJSON, ImportUserJSON, STATUS_THRESHOLD_CONFIG, provisioning and ticket JSONs) against the REST Developers Handbook rules and fixes the problems. Use when the user says "validate/check/lint/review this Saviynt JSON", "why is my REST connector import failing", "is this ConnectionJSON correct", "find errors in my CreateAccountJSON", pastes a Saviynt connector JSON, or shares .json files from a Saviynt connection.
---

# Validate Saviynt REST connector JSON

## Tool

`scripts/savirest.py` in the plugin root (two directories above this skill's base directory, or
`${CLAUDE_PLUGIN_ROOT}/scripts/savirest.py`):

```bash
SR="${CLAUDE_PLUGIN_ROOT:-$(cd "<this skill's base directory>/../.." && pwd)}/scripts/savirest.py"
python3 "$SR" validate FILE...                     # auto-detects the JSON type
python3 "$SR" validate -t CreateAccountJSON FILE   # force a type (see `types`)
python3 "$SR" validate -c ConnectionJSON.json FILE...   # check every "connection" name exists
python3 "$SR" validate --ent-types Group,Role -t AddAccess FILE
python3 "$SR" validate --repair FILE               # fix paste damage first (curly quotes, nbsp, trailing commas)
python3 "$SR" validate --json FILE                 # machine-readable findings
```

Exit code 0 = no errors, 1 = errors, 2 = unparseable / type unknown.

## Workflow

1. **Get the JSON into files.** If pasted in chat, write each parameter to its own file (e.g. `ImportAccountEntJSON.json`).
   If the user names the parameter, pass `-t`; types like UpdateAccount/Enable/Disable/RemoveAccount/AddAccess/
   RemoveAccess/ChangePass are indistinguishable by shape, so always pass `-t` for them when known. When a
   ConnectionJSON is available, always pass it with `-c`.
2. **Run the validator.** If it reports a JSON syntax error, show the line/column snippet, then re-run with `--repair`
   when the hint says that fixes it; otherwise fix the syntax by hand (usually unescaped quotes in `httpParams`).
3. **Interpret the findings** - severity meaning:
   - ERROR - EIC will reject it, ignore it, or the job/task will fail. Must fix.
   - WARN - very likely wrong (typo'd attribute, hard-coded token, missing name mapping, obsolete flag). Fix unless the
     user has a reason.
   - INFO - placeholders left to fill, undocumented-but-possibly-valid attributes, hygiene notes. Mention briefly.
   For context on a finding, consult `../saviynt-rest-json/references/` (start with `common-pitfalls.md`).
4. **Go beyond the tool** with a quick manual review the script cannot do: does `listField` match the sample response
   the user gave, do mapping source paths exist in that response, are the right status values in `activeStatus`, is the
   threshold sensible, does pagination actually stop, is each provisioning call's HTTP method right for the API.
5. **Fix.** Produce corrected JSON (edit the files in place when they are the user's files, keeping a note of each
   change). For `httpParams` edits: `format --unpack-params`, edit the object, then `format --pack-params`.
   Re-run the validator until there are 0 errors.
6. **Report** concisely: a table of what was wrong → what changed, grouped by file, followed by the remaining INFO items
   the user must fill in. Do not paste the whole validator output unless asked.

## Notes

- A snippet such as `"pagination": {...}` or a single call object is accepted; the tool wraps it automatically.
- `--strict` treats warnings as errors (useful before go-live / in CI).
- The tool checks structure and documented rules; it cannot call the target API. Say so if the user asks whether the
  config "will work".
