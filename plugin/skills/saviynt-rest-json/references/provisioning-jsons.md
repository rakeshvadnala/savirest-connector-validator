# Provisioning JSONs

CreateAccountJSON, UpdateAccountJSON, EnableAccountJSON, DisableAccountJSON, RemoveAccountJSON, AddAccessJSON,
RemoveAccessJSON, ChangePassJSON share one shape; UpdateUserJSON wraps the same calls in `actions`.

```json
{
  "accountIdPath": "call1.message.id",          // CreateAccountJSON only, mandatory
  "dateFormat": "yyyy-MM-dd'T'HH:mm:ssXXX",       // parse dates in responseColsToPropsMap
  "responseColsToPropsMap": { "displayName": "call1.message.name~#~char" },  // CreateAccountJSON, optional
  "call": [
    {
      "name": "call1",
      "connection": "acctAuth",
      "url": "https://<host>/users/${account.accountID}",
      "httpMethod": "POST",
      "httpParams": "{\"login\":\"${user.email}\",\"name\":\"${user.firstname}\"}",
      "httpHeaders": { "Authorization": "YOUR_ACCESS_TOKEN", "Accept": "application/json" },
      "httpContentType": "application/json",
      "successResponses": { "statusCode": [200, 201] },
      "unsuccessResponses": { "statusCode": [400, 409, 500] },
      "showResponse": false
    }
  ]
}
```

## Per-JSON rules

| JSON | Rules |
|---|---|
| CreateAccountJSON | `accountIdPath` mandatory: `callN.message.<id path>`; if the API returns nothing use `"accountName"`; may be `#CONST#${expr}`. Only JSON supporting `callCondition` / `callListPath`. |
| UpdateAccountJSON | can use `arsTasks.*` (tasktype, id, ArsTasksDomainProperties) |
| EnableAccountJSON / DisableAccountJSON | identify the account via `${account.accountID}` / `${account.name}` |
| RemoveAccountJSON | typically DELETE `${account.accountID}` |
| AddAccessJSON / RemoveAccessJSON | each call's `name` = the entitlement type it handles (e.g. `"Group"`, `"Role"`); bind `${entitlementValue.entitlementID}` |
| ChangePassJSON | send `YOUR_PASSWORD` |
| UpdateUserJSON | `{ "actions": { "<Action Name>": { "call": [ ... ] } } }`; the handbook asks the call name to equal the action name |

## httpParams

In provisioning, `httpParams` is a **string containing JSON** – every inner quote escaped as `\"`.
Author it as a normal object and then escape it into a string; decode the string to read one.
Placeholders like `${user.firstname}` usually sit inside quoted JSON strings; numbers/booleans may be unquoted
(`"custom_role_id": ${entitlementValue.entitlementID}`).

## Success / failure

- `successResponses: { "statusCode": [200, 201] }` / `unsuccessResponses: { "statusCode": [400, 500] }`
- Message based: `"successResponses": [ { "message": "ProfileID Created Successfully" } ]`
- Body based (same status for both outcomes): `"unsuccessResponses": { "response.StatusCode": "1" }`

## Binding between calls

`${response.call1.message.id}` uses an earlier call's response body. Only earlier calls can be referenced. When several
calls share a name they become `<name>1`, `<name>2`, … (e.g. `response.Group1.message.result`).

## Expressions inside ${ }

Groovy/JS style: ternaries (`${user.firstname==null?'':user.firstname}`), string ops
(`.toString().replace('[','')`), loops (`${for (Map map : response.Group1.message.result){ if (...) {return map.sys_id;} }}`),
and expressions for `url`, `httpMethod` and `httpParams`.

Escape special characters in values (passwords too), e.g.:
`${user.lastname.replace('\\','\\\\').replace('"','\\"').replace('$','\\$')}` (as it appears after JSON decoding).

## callCondition / callListPath (CreateAccountJSON)

- `callCondition`: the call runs only when the expression is true.
- `callListPath`: path to a list in a previous response; the call iterates it and `${childresponse...}` binds each item
  in the url.

## Binding objects (case-sensitive)

- `user` – username, firstname, preferedFirstName, lastname, middlename, email, displayname, employeeid, systemUserName,
  manager, title, departmentname, departmentNumber, costcenter, companyname, location, city, country, phonenumber,
  startdate, enddate, statuskey, employeeType, jobcodedesc, locale, secondaryEmail, secondaryPhone, customproperty1–65 …
- `account` – name, accountID, displayName, description, comments, accounttype, accountclass, status, validfrom,
  validthrough, privileged, lastlogondate, customproperty1–56 …
- `userAccount` – `${userAccount.get('<endpoint>').<accountProperty>}` (another endpoint's account of the same user)
- `arsTasks` – tasktype, taskdate, status, comments, requestedBy, ticketId, source, provisioningComments, … (ticket
  JSONs call it `task`)
- `requestAccessAttributes` – dynamic attributes: `${requestAccessAttributes.get('Customproperty1')}` (ticket JSONs:
  `reqAttrs`)
- `endpoints` – endpointname, displayName, customproperty1–45, …
- `entitlementValue` – entitlement_value, entitlementID, displayname, description, status, customproperty1–40, …
- `account_entitlements` – startdate, enddate, access, …
- `YOUR_PASSWORD` – generated random password (email templates use `YOUR_RANDOM_PASSWORD`)
- `YOUR_ACCESS_TOKEN` – token from ConnectionJSON
