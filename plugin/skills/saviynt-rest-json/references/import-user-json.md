# ImportUserJSON

Maps target users into the IGA users table. `username` must be mapped and unique.

## Single call
```json
{
  "connection": "acctAuth",
  "successResponses": { "statusCode": [200] },
  "url": "https://<host>/api/v2/users.json",
  "httpMethod": "GET",
  "httpHeaders": { "Authorization": "YOUR_ACCESS_TOKEN" },
  "userResponsePath": "users",
  "colsToPropsMap": { "username": "id~#~char", "systemUserName": "id~#~char", "displayname": "name~#~char",
                      "email": "email~#~char" },
  "pagination": { ... }
}
```

## Multiple calls
```json
{ "type": "multiCall",
  "call": [ { "name": "call1", "connection": "acctAuth", "url": "...", "httpMethod": "GET",
              "httpHeaders": {...}, "colsToPropsMap": { "username": "id~#~char", ... }, "userResponsePath": "users" },
            { "name": "call2", ... } ] }
```

## Attributes

| Key | Notes |
|---|---|
| `connection` | auth block from ConnectionJSON |
| `url`, `httpMethod`, `httpHeaders`, `httpContentType`, `httpParams` | the API call; GETWITHBODY for a body on GET |
| `userResponsePath` | path to the user list, e.g. `response.users`; `""` if root |
| `colsToPropsMap` | `<users column>: <path>~#~<type>`; see mapping-and-datatypes.md |
| `statusConfig` | `{ "active": "...", "inactive": "..." }` (can also be set in UserImportJob) |
| `errorCode`, `errorCodePath` | failure code and where it is |
| `pagination` | same styles as ImportAccountEntJSON |
| `globalSettings.userSourceList` | (in ImportAccountEntJSON samples) restrict by user source |
