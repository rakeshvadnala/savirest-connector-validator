# ConnectionJSON

Defines how the connector authenticates. Each named block (e.g. `acctAuth`, `userAuth`) is referenced by `connection`
in every other JSON. Several blocks are allowed when different APIs need different auth (e.g. Azure graph.windows.net vs
graph.microsoft.com).

```json
{ "authentications": { "<name>": { "authType": "...", ... }, "<name2>": { ... } } }
```

## authType and what it needs

| authType | Required |
|---|---|
| `oauth2` | `url`, `httpMethod`, `httpParams` (object), `httpHeaders`, `httpContentType`, `tokenResponsePath`, `accessToken` (dummy ok initially) |
| `Basic` | `properties.username` (or `userName`) + `properties.password`; `tokenType: "Basic"`; `accessToken` as `Basic <base64>`; `url` may be blank |
| `BasicWithAccessToken` | a valid `accessToken` (static API token) |
| `BasicWithHmac` | `properties.IKEY`, `properties.SKEY` |
| `HMAC` (+ `hmacType: "veracode"`) | `properties.IKEY`, `properties.SKEY` |
| `cookies` | `properties.apiKey` |
| `SignedHeaders` | `properties.userId`, `properties.keyFilePath` |
| `Jwt` | `jwtConfig.jwtHeader` (alg, typ, kid), `jwtConfig.jwtPayload` (iss, sub, aud, scope), `signedAlgorithm` (HMAC/RSA/ECDSA e.g. RS256), `key`, `jwtExpiryDuration` (these last three may sit inside jwtConfig) |

## Token handling

- `tokenResponsePath` – where the token is in the token response, e.g. `access_token`. If the token comes back in a
  response header, prefix with `#HEADERS#`, e.g. `#HEADERS#Set-Cookie` (mandatory prefix, upper-case).
- `tokenType` – `Bearer`, `Basic`, or `""` (empty is needed for some cookie/header-token targets).
- `accessToken` – current token; any dummy at first, overwritten on refresh.
- `authHeaderName` – when the target expects the token in a header other than `Authorization` (e.g. `Cookie`).
- Other JSONs reference the token as `"Authorization": "YOUR_ACCESS_TOKEN"`.

## Error / retry attributes

| Attribute | Meaning |
|---|---|
| `expiryError` | error text meaning "token expired" → refresh |
| `authError` | list of auth-failure strings → refresh / re-auth |
| `timeOutError` | timeout error text |
| `errorPath` | path to the error in the response (JSON/XML/HTML); empty if in headers; dotted names use `~dot#` |
| `maxRefreshTryCount` | integer, how many times to refresh |
| `retryFailureStatusCode` | list of HTTP codes (e.g. `[401]`) that force token regeneration |
| `apiRateLimitConfig` | `{ "retryAfterCalls": 100, "retryWaitSeconds": 60 }` |
| `cleanUpTextContent` | `true` to strip special characters that break response traversal |

## Refresh tokens

`refreshType`, `refreshToken`, `refreshTokenResponsePath`, `refreshTokenAuthError` (handbook table also spells it
`refrshTokenAuthError`), `refreshTokenErrorPath`, `refreshTokenCall` (`url`, `httpMethod`, `httpParams`, `httpHeaders`,
`httpContentType`).

## mTLS / keystore

`keyFile` (file name uploaded to Admin > Settings > File Directory > Connector Files, or absolute path),
`keyFilePassword`, `keyManagerAlgorithm`, `keyStoreType`, `sslAlgorithmName`. `url` is the mTLS endpoint.

## Log masking

`maskInLogs` – list of attribute names whose values are masked. Defaults already include password, access_token,
refresh_token, client_secret, SKEY, Set-Cookie and similar. `maskTillLogs` variant also exists.

## Test connection

`testConnectionParams: { "http": { url, httpMethod, httpHeaders, httpContentType }, "successResponses": {"statusCode":[200]} }`

## Pitfalls

- Literal secrets are normal inside EIC (encrypted at rest) but never commit them to git; use `<PLACEHOLDER>` in files.
- `httpContentType` must be a clean MIME type – `application /x-www-form-urlencoded` (with a space) fails.
- Header keys in the token call: prefer the real header name `Content-Type`.
