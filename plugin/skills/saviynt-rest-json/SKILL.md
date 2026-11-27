---
name: saviynt-rest-json
description: Builds Saviynt EIC REST connector JSON from a target application's API details - ConnectionJSON, ImportAccountEntJSON, ImportUserJSON, STATUS_THRESHOLD_CONFIG, CreateAccountJSON, UpdateAccountJSON, Enable/Disable/RemoveAccountJSON, AddAccessJSON, RemoveAccessJSON, ChangePassJSON, UpdateUserJSON, CreateTicketJSON and TicketStatusJSON. Use when the user asks to "create a Saviynt REST connector", "write the ConnectionJSON/ImportAccountEntJSON for <app>", "build provisioning JSON", "map these API fields into Saviynt", "add pagination to the import", or asks how any REST connector attribute works.
---

# Saviynt REST connector JSON - create

Produce connector JSON that pastes straight into Saviynt EIC (Admin > Connections > REST) and passes the
`validate-saviynt-json` checklist with zero errors.

## Templates

Starter files are in `../../templates/` (relative to this skill's base directory), one per parameter:
`connection-oauth2`, `connection-basic`, `connection-bearer-token`, `connection-jwt`, `import-account-ent`,
`import-user`, `status-threshold-config`, `create-account`, `update-account`, `enable-account`, `disable-account`,
`remove-account`, `add-access`, `remove-access`, `change-pass`, `update-user`, `create-ticket`, `ticket-status`
(each `<name>.json`).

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
In templates and references, `YOUR_ACCESS_TOKEN` and `YOUR_PASSWORD` are stand-ins. In the files you deliver,
replace each with Saviynt's own server-side variable for the connection token or the account password, as named in the
REST Developers Handbook. Never put a real token or password there.

3. **Start from a template** (read `../../templates/<name>.json`) and fill it in. Rules that matter most:
   - Every call's `connection` must be an auth name defined in ConnectionJSON.
   - Headers use `"Authorization": "YOUR_ACCESS_TOKEN"` - never paste a real token into import/provisioning JSON.
   - Mappings are `"<IGA column>": "<source path>~#~<dataType>"`; `keyField` must be one of the mapped columns.
   - Accounts map `accountID` + `name`; entitlements map `entitlementID` + `entitlement_value`; users map `username`.
   - `processingType` is `SequentialAndIterative` for account/entitlement blocks.
   - First `callOrder` / `stageNumber` / `entTypeOrder` is 0.
   - AddAccess/RemoveAccess call `name` = entitlement type name.
   - CreateAccountJSON needs `accountIdPath` (`call1.message.<id>` or `accountName`).
   - Binding attribute names are case-sensitive (`user.firstname`, `account.accountID`).
4. **Write httpParams as objects while authoring**, then turn each provisioning `httpParams` object into an escaped
   string (every `"` becomes `\"`, every `\` becomes `\\`). ConnectionJSON `httpParams` stay real objects.
5. **Validate every file** with the `validate-saviynt-json` checklist, including that every `connection` name exists in
   ConnectionJSON. Fix every ERROR; fix WARNs unless there is a stated reason; leave INFO placeholders only where the
   user must supply a value.
6. **Deliver** one file per Saviynt parameter, named after the parameter (`ConnectionJSON.json`,
   `ImportAccountEntJSON.json`, `CreateAccountJSON.json`, …), plus a short table: parameter → file → what the user still
   has to fill in (every remaining `<PLACEHOLDER>`). Save into the user's project folder when one is connected.
   When it helps the user review, summarise what each JSON does call by call.

## Style

- Keep secrets as `<PLACEHOLDER>` in files; mention that values entered in EIC are stored encrypted.
- Prefer the simplest construct that works (one call before multi-call, page/offset pagination before expressions).
- When unsure whether the target returns a field, say so and leave a clearly named placeholder rather than guessing.
- Explain any Groovy/JS `${...}` expression written for the user in one line.
