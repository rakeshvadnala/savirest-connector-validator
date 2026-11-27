# Attribute mapping syntax and data types

Applies to `colsToPropsMap` (ImportAccountEntJSON, ImportUserJSON) and `responseColsToPropsMap` (CreateAccountJSON).

## Format

```
"<IGA column>": "<source path>~#~<dataType>"
```

- The separator is exactly `~#~`. `id#char`, `id~#char`, or a bare `id` are errors.
- `<IGA column>` is the Saviynt table column: accounts (`accountID`, `name`, `displayName`, `status`, `customproperty1..`),
  entitlements (`entitlementID`, `entitlement_value`, `displayname`, `description`, `customproperty1..`),
  users (`username` – mandatory and unique, `systemUserName`, `firstname`, `lastname`, `email`, `customproperty1..`).
- `<source path>` uses the target application's exact field names and case.
  - Nested: `address.home.city`
  - Array index: `address.home[1].city`
  - A field whose own name contains a dot: write the dot as `~dot#`, e.g. `odata~dot#type`.
  - For responseColsToPropsMap the path starts with the call name and `message`: `call1.message.user.id`.
- Constant / computed value: prefix with `#CONST#`, e.g. `"accounttype": "#CONST#Internal~#~char"`, or
  `"#CONST#${ <Groovy/JS expression using response.*> }~#~char"`.
- Account–entitlement mapping storage: `"customproperty31": "STORE#ACC#ENT#MAPPINGINFO~#~char"` (in an account call,
  required with `accountParams.acctEntMappings`), or
  `"acctEntMappingInfoColumnFromEnt": "STORE#ACC#ENT#MAPPINGINFO~#~char"` (in an entitlement call, required with
  `acctEntMappings` inside an entitlement type / processingType `entToAcctMapping`).

## Data types

| Type | Stores |
|---|---|
| `char` | any string |
| `date` | date, normalised to `yyyy-MM-dd HH:mm:ss` (input format set via globalSettings / dateFormat) |
| `epochdate` | Unix epoch, auto-detected and normalised to `yyyy-MM-dd HH:mm:ss` |
| `bool` | true / false |
| `listAsString` | a list flattened to a string |
| `boolList` | `true` if the list has any values, else `false` |
| `json` | a map/JSON object stored as a string |
| `ufjson` | unformatted / unparsed JSON as a string |
| `ufchar` | string kept exactly as received (square brackets preserved) |

Type names are case-sensitive (`listAsString`, `boolList`).

## keyField rule

`keyField` names the IGA column that uniquely identifies the object (`accountID`, `entitlementID`). It must also be a key
in the same call's `colsToPropsMap`.

## listField

Path to the array of objects in the response (`users`, `data.items`, `Rsp.Result`). Use `""` when the response itself is
the array / the object is at the top.
