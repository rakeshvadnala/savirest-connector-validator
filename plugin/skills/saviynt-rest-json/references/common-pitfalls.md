# Common pitfalls (many appear in the handbook's own samples)

| Symptom | Cause | Fix |
|---|---|---|
| EIC rejects the JSON on save | curly quotes, non-breaking spaces, trailing commas from copying web pages / Word | repair with the `format-saviynt-json` skill |
| Body sent to target is broken | unescaped `"` inside `httpParams`, extra/missing `}` | author as object → `format --pack-params` |
| Attribute silently ignored | misspelled key (`colsToPropMap`, `callorder`, `expiryErorr`) | validator flags near-miss keys |
| Mapping not populated | missing `~#~type` (`"username": "username"`), `#` instead of `~#~`, unknown type (`string`) | `"username": "username~#~char"` |
| Account import fails / duplicates | `keyField` not mapped in colsToPropsMap, or case mismatch (`accountId` vs `accountID`) | map the keyField column |
| Pagination never stops | nextUrlPath doesn't return `null`; body not read via `completeResponseMap` | `${response?.completeResponseMap?.next==null?null:response.completeResponseMap.next}` |
| Mass inactivation after a bad import | no / high `accountThresholdValue` | set a low threshold (≈ daily terminations) |
| Threshold flags ignored | `"deleteLinks": "true"` (string) | JSON boolean `true` |
| Token never refreshed | `Authorization` hard-coded instead of `YOUR_ACCESS_TOKEN`; wrong `tokenResponsePath` | use `YOUR_ACCESS_TOKEN`; check the token response |
| Header token ignored | `tokenResponsePath` without `#HEADERS#` prefix | `#HEADERS#Set-Cookie` + `authHeaderName` |
| Wrong value bound | binding attribute case (`user.firstName`) | `user.firstname` (see provisioning-jsons.md) |
| `response.callX` empty | references a call that runs later or a misspelled call name | only earlier calls; same-name calls become name1, name2 |
| Typos in URLs | `https:/host`, `{org} /path`, `api//users` | validator flags these |
| Status code never matches | typo such as `2014` | `204` |
| Add/Remove access does nothing | call `name` ≠ entitlement type | name the call exactly as the entitlement type |
| Fragment won't parse | snippet like `"pagination": {...}` | wrap in `{ }` (the validator does this automatically) |
