---
name: tool-docs
description: Write or modernise a script so the next person can use it — a tutorial docstring in a fixed shape (purpose, function, Reads, Writes, Status, Rerun, Needs, Usage, Tutorial, Related), argparse with --help and --dry-run, nothing at import time — and regenerate a catalogue of a tools folder from those docstrings. Use when creating a new tool, cleaning up old scripts, or asked to document / catalogue / audit tools.
---

# Tool docs

A tool nobody can rerun safely is lost. Each script documents itself; the catalogue is generated from that.

## The docstring shape (Python docstring; `#` block in shell; `/** */` in JS)

```
"""<One line: the purpose — why this tool exists.>

<A short paragraph: its function — how it does it.>

Reads:   <inputs>
Writes:  <the result: files / pages / repos it makes or changes>
Status:  active | library (imported by …) | runtime (served on the site) | one-off (done YYYY-MM-DD: what) | broken (why)   — retired tools leave the folder
Rerun:   <safe? idempotent? what it overwrites>
Needs:   <programs, packages, credentials — or "standard library only">

Usage:
    python3 tools/x.py --help
    python3 tools/x.py --dry-run      # what it would change, nothing written
    python3 tools/x.py                # what happens

Tutorial:
    1. When to run it, what to check before, what to look at after.

Related: tools/y.py
"""
```

## Modern by default

- `argparse`; `--dry-run` for anything that writes (an honest one: it writes nothing, not even logs).
- All work in `main()` under `if __name__ == '__main__':` — importing must not touch files.
- Keep public names when others import it (`grep -rn "import x\|from x" tools`). Keep old positional arguments.
- Paths from the project's helper, never hand-built (WBSps.ca: `tools/wbs_home.py` `repo_dir(name)`).
- Commits name their paths (`git commit -- <paths>`) — other sessions share the index.
- A one-off still worth rerunning stays, marked `one-off (done DATE: what)`. One whose work is done and whose inputs are
  gone is retired: removed, and listed (path, last commit, purpose, what it did) so `git show <commit>:<path>` restores it
  (WBSps.ca: `tools/RETIRED.tsv`, shown in the catalogue).
- Read the code and `git log -- <file>` for the facts; never invent behaviour in the docstring.

## The catalogue

WBSps.ca: `python3 tools/make_tools_readme.py [--dry-run]` writes `tools/README.md` — a table per folder (status,
purpose, result, history) and a folding tutorial per tool, from these docstrings plus git history. For another
project, copy it and change its `GROUPS`.
