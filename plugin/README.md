# SaviRest Connector Validator

Skills that create, validate, parse and format Saviynt EIC REST connector JSON, following Saviynt's
*Developers Handbook for REST Integration*.

| Skill | What it does |
|---|---|
| `saviynt-rest-json` | Builds connector JSON from your API details and sample responses, starting from a template. |
| `validate-saviynt-json` | Reviews connector JSON against the handbook rules and fixes the problems. |
| `format-saviynt-json` | Pretty-prints, minifies, repairs and explains connector JSON, including `httpParams`. |

## Using it

- "Create the ConnectionJSON and ImportAccountEntJSON for this API."
- "Validate these Saviynt JSONs."
- "Decode the httpParams in this CreateAccountJSON."

## Limitations

Checks are a rule-based review by Claude. The plugin never calls your target API. Keep real secrets out of the files
you share.

A standalone command-line validator is available in the
[source repository](https://github.com/rakeshvadnala/savirest-connector-validator).

## License

MIT
