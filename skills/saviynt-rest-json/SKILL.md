---
name: saviynt-rest-json
description: Builds Saviynt EIC REST connector JSON from a target application's API details - ConnectionJSON, ImportAccountEntJSON, ImportUserJSON, STATUS_THRESHOLD_CONFIG, CreateAccountJSON, UpdateAccountJSON, Enable/Disable/RemoveAccountJSON, AddAccessJSON, RemoveAccessJSON, ChangePassJSON, UpdateUserJSON, CreateTicketJSON and TicketStatusJSON. Use when the user asks to "create a Saviynt REST connector", "write the ConnectionJSON/ImportAccountEntJSON for <app>", "build provisioning JSON", "map these API fields into Saviynt", "add pagination to the import", or asks how any REST connector attribute works.
---

# Saviynt REST connector JSON - create

Produce connector JSON that pastes straight into Saviynt EIC (Admin > Connections > REST) and passes the bundled
validator with zero errors.

## Toolkit

All work goes through `savirest.py`, located at `scripts/savirest.py` in the plugin root (two directories above this
skill's base directory; `${CLAUDE_PLUGIN_ROOT}/scripts/savirest.py` when that variable is set). Resolve the path once:

```bash
SR="${CLAUDE_PLUGIN_ROOT:-$(cd "<this skill's base directory>/../.." && pwd)}/scripts/savirest.py"
python3 "$SR" types                 # supported JSON types
python3 "$SR" scaffold --list       # starter templates
python3 "$SR" scaffold import-account-ent -o import.json
python3 "$SR" format --pack-params import.json --in-place
python3 "$SR" validate -c connection.json import.json create-account.json
```

Standard library only; needs Python 3.8+. If `python3` is missing try `python`.

## Workflow

1. **Pin down the scope.** Identify which JSON parameters are needed (a full connector is usually ConnectionJSON +
   ImportAccountEntJSON + STATUS_THRESHOLD_CONFIG + the provisioning JSONs). Ask only for what is missing:
   - auth method and token endpoint (or a sample token response),
   - API base URL and the endpoints for list users/accounts, list each entitlement type, memberships, create/update/
     enable/disable/delete, add/remove membership, password change,
   - one **sample JSON response** per list endpoint - this determines `listField`, mapping paths and pagination,
   - pagination style of the API (next link in body, Link header, page/limit, offset/limit),
   - which status field/value means active, and the entitlement type names to use.
   Accept an OpenAPI/Postman file or API docs URL as the source of these details when offered.
2. **Read the matching references** before writing (load only what is needed):
   - `references/connection-json.md` - authTypes and required attributes
   - `references/import-account-ent-json.md` - accounts, entitlements, acctEntParams processing types, pagination
   - `references/import-user-json.md`
   - `references/provisioning-jsons.md` - call shape, httpParams, binding objects, expressions
   - `references/ticket-and-threshold.md` - CreateTicket/TicketStatus and STATUS_THRESHOLD_CONFIG
   - `references/mapping-and-datatypes.md` - `colsToPropsMap` syntax and data types
   - `references/common-pitfalls.md`
3. **Start from a template** (`scaffold <name>`) and fill it in. Rules that matter most:
   - Every call's `connection` must be an auth name defined in ConnectionJSON.
   - Headers use `"Authorization": "${access_token}"` - never paste a real token into import/provisioning JSON.
   - Mappings are `"<IGA column>": "<source path>~#~<dataType>"`; `keyField` must be one of the mapped columns.
   - Accounts map `accountID` + `name`; entitlements map `entitlementID` + `entitlement_value`; users map `username`.
   - `processingType` is `SequentialAndIterative` for account/entitlement blocks.
   - First `callOrder` / `stageNumber` / `entTypeOrder` is 0.
   - AddAccess/RemoveAccess call `name` = entitlement type name.
   - CreateAccountJSON needs `accountIdPath` (`call1.message.<id>` or `accountName`).
   - Binding attribute names are case-sensitive (`user.firstname`, `account.accountID`).
4. **Write httpParams as objects while authoring**, then run `format --pack-params --in-place` so provisioning
   `httpParams` become correctly escaped strings. ConnectionJSON `httpParams` stay objects (the tool skips them).
5. **Validate every file**, cross-checking connection names:
   `python3 "$SR" validate -c connection.json <other files>` (add `--ent-types Group,Role` for Add/RemoveAccess).
   Fix every ERROR; fix WARNs unless there is a stated reason; leave INFO placeholders only where the user must supply
   a value. Re-run until clean.
6. **Deliver** one file per Saviynt parameter, named after the parameter (`ConnectionJSON.json`,
   `ImportAccountEntJSON.json`, `CreateAccountJSON.json`, …), plus a short table: parameter → file → what the user still
   has to fill in (every remaining `<PLACEHOLDER>`). Save into the user's project folder when one is connected.
   Show `summary` output when it helps the user review what each JSON does.

## Style

- Keep secrets as `<PLACEHOLDER>` in files; mention that values entered in EIC are stored encrypted.
- Prefer the simplest construct that works (one call before multi-call, page/offset pagination before expressions).
- When unsure whether the target returns a field, say so and leave a clearly named placeholder rather than guessing.
- Explain any Groovy/JS `${...}` expression written for the user in one line.
