---
name: format-saviynt-json
description: Parses, pretty-prints, minifies, repairs and explains Saviynt EIC REST connector JSON, and converts httpParams between escaped strings and readable objects. Use when the user asks to "format/beautify/pretty print/minify this Saviynt JSON", "fix this JSON so EIC accepts it", "unescape/decode httpParams", "escape this body for httpParams", "parse this connector JSON", or "explain what this ImportAccountEntJSON does".
---

# Format and parse Saviynt REST connector JSON

## Tool

`scripts/savirest.py` in the plugin root (two directories above this skill's base directory, or
`${CLAUDE_PLUGIN_ROOT}/scripts/savirest.py`):

```bash
SR="${CLAUDE_PLUGIN_ROOT:-$(cd "<this skill's base directory>/../.." && pwd)}/scripts/savirest.py"
python3 "$SR" format FILE                      # pretty-print (2-space indent) to stdout
python3 "$SR" format FILE --indent 4 -o OUT    # other indent, write to OUT
python3 "$SR" format FILE --minify             # single line, for pasting into an EIC field
python3 "$SR" format FILE --repair --in-place  # fix curly quotes, nbsp, zero-width chars, comments,
                                               # trailing commas, raw newlines inside strings
python3 "$SR" format FILE --unpack-params      # httpParams "{\"a\":\"${user.email}\"}" -> real objects
python3 "$SR" format FILE --pack-params        # httpParams objects -> correctly escaped strings
python3 "$SR" summary FILE                     # plain-language breakdown: calls, methods, URLs, mappings
```

Key order is preserved. `--pack-params` never touches ConnectionJSON (its httpParams are real objects).

## Workflow

1. Save pasted JSON to a file first (one file per Saviynt parameter).
2. Pick the operation from the user's wording:
   - "format / beautify / readable" → `format` (add `--unpack-params` if they want to read request bodies).
   - "minify / one line / for EIC" → `format --minify` (pack params first if any are objects).
   - "fix / EIC won't accept it / invalid JSON" → `format --repair`; if it still fails, read the error snippet and fix the
     cause by hand (most often an unescaped `"` inside an `httpParams` string, or an extra `}`).
   - "decode / unescape httpParams" → `--unpack-params`; "escape this body" → put the body object under `httpParams`
     and run `--pack-params`.
   - "what does this do / explain / parse" → `summary`, then explain in a few sentences: auth used, each call in order,
     how pagination works, what gets mapped where, and any `${...}` expressions in plain words.
3. After any repair or pack, run `python3 "$SR" validate FILE` and mention any errors it finds (the
   `validate-saviynt-json` skill covers fixing them).
4. Return the result: the file (written in place for the user's own files, or a new `*.formatted.json`) and, for short
   JSON, the formatted text in a code block. State which repairs were applied.

## Escaping reference

Inside an httpParams string every `"` is `\"` and every `\` is `\\`. `${...}` placeholders stay as-is; unquoted
placeholders are fine for numbers/booleans (`"id": ${entitlementValue.entitlementID}`). If a body cannot be unpacked,
it is not valid JSON once placeholders are ignored - the validator pinpoints the character position.
