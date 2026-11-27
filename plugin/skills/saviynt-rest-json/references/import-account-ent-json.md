# ImportAccountEntJSON

Maps target accounts, entitlements, account↔entitlement links, entitlement owners and entitlement hierarchies into IGA.

```json
{
  "accountParams":     { ... },   // accounts
  "entitlementParams": { ... },   // entitlement objects per type
  "acctEntParams":     { ... },   // which account has which entitlement
  "entOwnerParams":    { ... },   // entitlement owners
  "entMappingParams":  { ... },   // entitlement-to-entitlement (parent/child)
  "globalSettings":    { "dateFormat": "yyyy-MM-dd HH:mm:ss" }
}
```
Empty blocks (`"accountParams": {}`) are allowed.

## accountParams

| Key | Notes |
|---|---|
| `connection` | auth block name from ConnectionJSON |
| `processingType` | always `SequentialAndIterative` |
| `call` | object of named calls: `call1`, `call2`, … |
| `statusAndThresholdConfig` | see status-threshold-config.md (STATUS_THRESHOLD_CONFIG param wins if set) |
| `successResponses` / `unsuccessResponses` | `{ "statusCode": [200, 201] }` |
| `doNotChangeIfFailed` | `true` → don't delete/inactivate existing data when an API fails |
| `createUsers` / `adminName` | create users during account import; manager defaults to admin |
| `acctEntMappings` | entitlements embedded in the account response (no separate API) – see below |

## A call (accounts or entitlements)

```json
"call1": {
  "callOrder": 0, "stageNumber": 0,
  "http": { "url": "...", "httpMethod": "GET", "httpHeaders": {"Authorization": "YOUR_ACCESS_TOKEN"},
            "httpContentType": "application/json", "httpParams": "{}" },
  "listField": "users",
  "keyField": "accountID",
  "colsToPropsMap": { "accountID": "id~#~char", "name": "userName~#~char" },
  "statusConfig": { "active": "true", "inactive": "false" },
  "pagination": { ... },
  "inputParams": { "dependentCall": true },
  "nextApiKeyField": "accountID"
}
```
- `callOrder` – execution order, first is 0. `stageNumber` – 0 for the first call.
- `httpMethod`: GET, POST, PUT, DELETE, GETWITHBODY (body on a GET).
- Dependent call (per-account details): `inputParams.dependentCall: true`, url uses `${accountName}` (or the
  `nextApiKeyField` value). For entitlements: `inputParams.entitlementname: "<entType>"` and url uses `${entitlementID}`.
- `disableDeletedAccounts` / `disableDeletedEntitlements` are obsolete – set `false` and use statusAndThresholdConfig.
- `makeProcessingStatus: true` on the first of several calls for one entitlement type keeps the entitlement "in process"
  until later calls finish.

## entitlementParams

```json
"entitlementParams": {
  "connection": "acctAuth", "processingType": "SequentialAndIterative",
  "entTypes": {
    "Group": { "entTypeOrder": 0, "entTypeLabels": {"customproperty3": "Tags"}, "call": { "call1": { ... } } },
    "Role":  { "entTypeOrder": 1, "call": { ... } }
  }
}
```
Entitlement calls map at least `entitlementID` and `entitlement_value`; `keyField` is normally `entitlementID`. Map the
target status to a customproperty and reference it in STATUS_THRESHOLD_CONFIG rather than mapping `status` directly.

## acctEntParams – processing types

| processingType | When | Needs |
|---|---|---|
| `acctToEntMapping` | entitlements are listed inside each account (accountParams.acctEntMappings) | nothing else – no http/listField/keyField; set at block level |
| `entToAcctMapping` | accounts listed inside each entitlement (acctEntMappings inside an entitlementParams type) | `acctEntMappingInfoColumnFromEnt: STORE#ACC#ENT#MAPPINGINFO~#~char` in the entitlement call |
| `httpEntToAcct` | one API call per entitlement returns its members | url with `${id}`, `listField`, `acctIdPath`, `acctKeyField`, `entKeyField` |
| `httpAcctToEnt` | one API call per account returns its entitlements | url with `${id}`, `entIdPath`, `acctKeyField`, `entKeyField` |
| `http` | a single API returns all memberships | `listField`, `acctIdPath`, `entIdPath`, `acctKeyField`, `entKeyField` |

`processingType` may be on the acctEntParams block or on each call.

### accountParams.acctEntMappings

```json
"acctEntMappings": { "Role": { "listPath": "", "idPath": "custom_role_id", "keyField": "entitlementID",
                               "importAsEntitlement": false } }
```
Requires an account call to map `"customproperty31": "STORE#ACC#ENT#MAPPINGINFO~#~char"`. With
`importAsEntitlement: true` supply `colsToPropsMap` (and optionally `statusConfig`) for the entitlement objects.

## entOwnerParams

Per entType call with `http`, `listField`, `entIdPath`, `ownerIdPath`, `entKeyField`, `ownerKeyField` (e.g. `email`,
`username`). Owners can also come from `entOwnerMappings` inside an entitlement type.

## entMappingParams

Per entType call with `ent1IdPath` (parent), `ent2IdPath` (child), `ent1KeyField`, `ent2KeyField`, `targetEntType`
(child type name, must exist in entitlementParams) and `mappingTypes`: `ENTMAP` (bi-directional via entitlementmap) or
`ENT2` (target becomes child).

## Pagination (any call, also ImportUserJSON)

Pick ONE style.

**nextUrl – from body**
```json
"pagination": { "nextUrl": { "nextUrlPath":
  "${response?.completeResponseMap?.next_page==null?null:response.completeResponseMap.next_page}" } }
```
Always go through `response.completeResponseMap`, return `null` to stop.

**nextUrl – from Link header**: parse `headers.Link` with split/replace in the expression; check `contains('next')` so
the last page stops.

**nextUrl – page params**: build the next URL with
`Math.addExact(response.completeResponseMap.pagination.page,1)` while `response.objectList.size()>0`.

**page**
```json
"pagination": { "page": { "pageSizeParam": "per_page", "pageSize": 50, "pageRecordCount": "completeResponseMap.meta.count",
  "pageNumberParam": "page", "totalCountPath": "completeResponseMap.meta.total_count", "firstPageNumber": 1 } }
```
Paths start with `completeResponseMap.` (body) or `headers.` (e.g. `headers.x-total-count`). `firstPageNumber` 0 or 1.

**offset**
```json
"pagination": { "offset": { "offsetParam": "offset", "startOffsetIndex": 1, "batchParam": "limit", "batchSize": 50,
  "paramOrder": "batchParam, offsetParam", "paramPosition": "url,httpHeaders,httpParams", "totalCountPath": 5000 } }
```
`totalCountPath` may be a number (approximate), a response path, or an object with its own `connection` + `http` call to
fetch the count. `paramPosition` values: url, httpHeaders, httpParams.

## Dates

`globalSettings.dateFormat` (or the call's) – Saviynt stores only `yyyy-MM-dd HH:mm:ss`.
