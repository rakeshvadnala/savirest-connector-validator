---
name: format-saviynt-json
description: Parses, pretty-prints, minifies, repairs and explains Saviynt EIC REST connector JSON, and converts httpParams between escaped strings and readable objects. Use when the user asks to "format/beautify/pretty print/minify this Saviynt JSON", "fix this JSON so EIC accepts it", "unescape/decode httpParams", "escape this body for httpParams", "parse this connector JSON", or "explain what this ImportAccountEntJSON does".
---

# Format and parse Saviynt REST connector JSON

## Workflow

Keep key order and every value unchanged unless the user asked for a fix.

- "format / beautify / readable" → pretty-print with 2-space indent; decode `httpParams` into objects only if the user
  wants to read request bodies.
- "minify / one line / for EIC" → single line, with provisioning `httpParams` as escaped strings.
- "fix / EIC won't accept it / invalid JSON" → repair curly quotes, non-breaking and zero-width spaces, comments,
  trailing commas, raw newlines in strings; then look for unescaped `"` inside `httpParams` or an extra `}`.
- "decode / unescape httpParams" or "escape this body" → convert between string and object. ConnectionJSON
  `httpParams` are always real objects.
- "what does this do / explain / parse" → in a few sentences: auth used, each call in order, how pagination works,
  what gets mapped where, and any `${...}` expressions in plain words.

After a repair or conversion, check the result with the `validate-saviynt-json` skill, then return it (in place for the
user's own files, or a new `*.formatted.json`) and state which repairs were applied.

## Escaping reference

Inside an httpParams string every `"` is `\"` and every `\` is `\\`. `${...}` placeholders stay as-is; unquoted
placeholders are fine for numbers/booleans (`"id": ${entitlementValue.entitlementID}`). If a body cannot be unpacked,
it is not valid JSON once placeholders are ignored - the validator pinpoints the character position.
