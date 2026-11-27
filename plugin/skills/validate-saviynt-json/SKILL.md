---
name: validate-saviynt-json
description: Validates Saviynt EIC REST connector JSON (ConnectionJSON, ImportAccountEntJSON, ImportUserJSON, STATUS_THRESHOLD_CONFIG, provisioning and ticket JSONs) against the REST Developers Handbook rules and fixes the problems. Use when the user says "validate/check/lint/review this Saviynt JSON", "why is my REST connector import failing", "is this ConnectionJSON correct", "find errors in my CreateAccountJSON", pastes a Saviynt connector JSON, or shares .json files from a Saviynt connection.
---

# Validate Saviynt REST connector JSON

## Workflow

1. **Identify each parameter** from the file name, the user's wording or the shape. UpdateAccount/Enable/Disable/
   RemoveAccount/AddAccess/RemoveAccess/ChangePass look alike, so ask if it is not clear.
2. **Read the matching reference** in `../saviynt-rest-json/references/` (and `common-pitfalls.md`) before judging.
   Compare with the matching file in `../../templates/` when unsure of the expected shape.
3. **Check syntax first**: curly quotes, non-breaking or zero-width spaces, comments, trailing commas, raw newlines in
   strings, duplicate keys, double-encoded JSON, unbalanced brackets, unescaped quotes in `httpParams`. Report line and
   column.
4. **Check the rules**:
   - ConnectionJSON: required attributes per authType, `#HEADERS#` token paths, `tokenType`, refresh and retry
     attributes, status-code lists, content-type typos.
   - Import JSONs: `processingType`; `callOrder` / `stageNumber` / `entTypeOrder` start at 0; `colsToPropsMap` values
     are `<path>~#~<dataType>`; `keyField` is mapped; required columns `name`, `entitlement_value`, `username`;
     `STORE#ACC#ENT#MAPPINGINFO` requirements; pagination stops; `statusColumn` is mapped; no obsolete flags.
   - Provisioning and ticket JSONs: required call fields, `accountIdPath`, `ticketIdPath`, `ticketStatusPath`;
     `httpParams` decodes to valid JSON; balanced `${...}`; binding names (case-sensitive); `response.<call>` points
     only to earlier calls; `YOUR_PASSWORD` in ChangePass; Add/RemoveAccess call name = entitlement type.
   - Everywhere: misspelled attribute names (Saviynt silently ignores them), `connection` names defined in
     ConnectionJSON, hard-coded tokens, URL typos, status-code typos, unreplaced `<PLACEHOLDER>`s.
5. **Check against the user's samples**: `listField` and source paths exist in the response, `activeStatus` values are
   right, the threshold is sensible, each HTTP method suits the API.
6. **Fix** (in place for the user's own files, keeping a note of each change), then re-check until there are 0 errors.
7. **Report** a table of what was wrong → what changed, grouped by file, then the placeholders still to fill. Mark each
   finding:
   - ERROR - EIC will reject it, ignore it, or the job/task will fail.
   - WARN - very likely wrong.
   - INFO - placeholders, undocumented-but-possibly-valid attributes, hygiene notes.

## Notes

- `YOUR_ACCESS_TOKEN` / `YOUR_PASSWORD` left in a user's file is an unfilled placeholder: it needs Saviynt's own
  server-side variable, which is correct usage and not a hard-coded secret.

- A snippet such as `"pagination": {...}` or a single call object is fine; wrap it in `{ }`.
- This is a review against documented rules, not a program run, and it cannot call the target API. Say so if the user asks whether the
  config "will work".
