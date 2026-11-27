# Ticket JSONs and STATUS_THRESHOLD_CONFIG

## CreateTicketJSON

Raises a ticket in an ITSM tool (typically for disconnected apps). Same call shape as provisioning JSONs.

- `ticketIdPath` – mandatory: path to the new ticket id in the response (`call1.message.ticket.id`). The handbook's
  samples also spell it `ticketidPath` and place it inside the call; it may be an expression such as
  `${(task.tasktype==3)?'call1.message.ticket.id':'1234'}`.
- `extraInfo` – extra properties (e.g. entitlement custom properties).
- Bindings: `user`, `account`, `task` (tasks), `reqAttrs`, `endpoints`, entitlement objects; plus `${taskIds}` (several
  tasks in one ticket), `${allEntitlementsValues}`, `${approvers}`, `${businessJustification}`.

## TicketStatusJSON

Polls ticket status.
- `ticketStatusPath` – mandatory: path to the status in the response (`result[0].state`).
- `ticketStatusValue` – mandatory: list of values meaning the ticket is done, e.g. `["Closed","closed","CLOSED"]`.
- Closed → tickets close automatically; Open → complete manually.
- Status-check url usually binds the ticket: `${task.ticketId}`.

## STATUS_THRESHOLD_CONFIG

Connection parameter (overrides `statusAndThresholdConfig` inside ImportAccountEntJSON).

```json
{
  "statusAndThresholdConfig": {
    "statusColumn": "customproperty30",
    "activeStatus": ["ENABLE", "PROVISIONED"],
    "accountThresholdValue": 50,
    "inactivateAccountsNotInFile": true,
    "correlateInactiveAccounts": true,
    "deleteLinks": true,
    "inactivateEntsNotInFeed": true,
    "entThresholdValue": { "entType": { "Group": { "ent": 100 }, "Role": { "ent": 100 } } }
  }
}
```

| Key | Meaning / default |
|---|---|
| `statusColumn` | account column holding the status – must be mapped in colsToPropsMap |
| `activeStatus` | values meaning active (strings); others → inactive; empty → everything active |
| `accountThresholdValue` | integer; if more accounts than this are missing from a full import their status is left unchanged. Default 1000; decimals/invalid → default. Keep low (e.g. 50 / daily terminations). Not checked for child endpoints. |
| `inactivateAccountsNotInFile` | true → missing accounts inactive; false (default) → SUSPENDED FROM IMPORT SERVICE |
| `inactivateEntsNotInFeed` | same for entitlements |
| `correlateInactiveAccounts` | true → keep user links on inactive accounts (default false) |
| `deleteLinks` | true → remove entitlements of missing accounts (default false) |
| `deleteAccEntForActiveAccounts` | seen in samples – removes stale mappings on active accounts |
| `accountsNotInImportAction` | seen in samples, e.g. `"Suspend"` |
| `entThresholdValue` | per entitlement type; breaching one type skips that type and the job ends Failed |

Booleans must be real JSON `true`/`false`; invalid values silently fall back to defaults. Malformed JSON in this
parameter fails the import job.
