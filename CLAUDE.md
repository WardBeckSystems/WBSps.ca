# WBSps.ca workspace

## Naming rule: full expanded names (standing rule, 2026-12-19)

All back-end code in every repository here (XTM, Audio Tap, Plugin-Core, tools, Self-Test,
module repositories) SHALL NEVER use abbreviations or tiny shorthand names: no single letters
(`i`, `e`, `x`), no clipped words (`idx`, `buf`, `cfg`, `msg`, `ctx`, `prev`, `coeff`,
`ms`, `db`), in names **and** in comments. Spell everything out.

- Real English words of any length are fine: `mix`, `bus`, `pan`, `row`, `key`, `gain`.
- A standard's acronym (SDP, PTP, MXL, AES67) is fine only with its meaning in brackets the
  first time a file's comments use it: `SDP (Session Description Protocol)`.
- Public-facing text and wire / file formats (representation) are not renamed.

Full rule, tool and process: the `full-expanded-variable-sweep` skill and
`"PRIVATE - SITE BUILDING TOOLS/expanded_variable_sweep.py" --check <changed files>` (must exit 0 before code work is done).

## Complexity rule: checked on this computer

GitHub CI is avoided, so before code work is done run
`python3 "PRIVATE - SITE BUILDING TOOLS/complexity_check.py"` (must exit 0): no new or grown complex function
(XTM #300).
