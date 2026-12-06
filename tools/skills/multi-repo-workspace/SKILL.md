---
name: multi-repo-workspace
description: Work safely in a workspace of many git repos and submodules shared with other sessions — commit only explicit paths, record a submodule pointer only after its clone is pushed, keep private repos out of public submodules, find a repo's clone by name, create / move / verify repos. Use when committing in a shared tree, touching submodules or gitlinks, creating or distributing files into repos, or when a git lock / someone else's staged work shows up.
---

# Multi-repo workspace

## Rules (each learned the hard way)

1. **Commit explicit paths only:** `git commit -m "…" -- <paths>`. A bare `git commit` takes whatever another
   session staged. Check `git diff --cached --stat` first; leave others' staged work alone.
2. **A `.git/index.lock` that isn't yours:** another session is committing. Wait; don't delete it. To restore one
   file without the index: `git show HEAD:<path> > <path>`.
3. **Record a gitlink only when its clone is pushed** (0 ahead of upstream), and only for repos you changed.
4. **Public repos only as submodules** of a public repo: a private submodule breaks a GitHub Pages build. Check
   with `gh repo view OWNER/NAME --json visibility`.
5. **Never hand-build a clone path.** Look it up by repo name.
6. **Leave uncommitted work you don't understand alone;** ask its owner or the user.
7. **Bulk tools write into submodules too.** Snapshot `git diff --name-only` (and in submodules) before running
   one; afterwards revert only what it changed outside your target.
8. **One checkout per repository, where git says it is.** An index repo (a repo of submodules) is the home of its
   projects: clone them inside it at its paths, and have the parent reference the index, not each project again. A repo
   that several repos build on is a submodule of each (a reference). Before retiring a stray clone, prove it holds
   nothing unique: no commits off any remote, no changed or untracked file that is not identical in the kept copy.
9. **Push as the right account** (`gh auth status`); for one command use that account's token, don't switch for
   everyone.

## WBSps.ca (`T=/home/anthony/Documents/GitProjects/WBSps.ca/tools`)

- Every clone lives under `WBSps.ca/Github.WardBeckSystems/`, nested by family (`MODULES/<CAT>/…`, `SUBASSEMBLY/…`,
  `PRODUCTS/…`); console and intercom projects inside their index repos (`CONSOLE/Console/<job folder>`,
  `INTERCOM/Intercom/<job folder>`). Audit: `$T/one_copy.py` (duplicates, not home, double references). In Python:
  `sys.path.insert(0, T); from wbs_home import repo_dir, nest, repos, HOME`.
- New console / intercom project: `$T/make_project_repos.py` (cloned inside its index; `--index` registers it).
- Move a folder's files into its repo, commit, push: `$T/distribute_to_repo.py`. Create queued repos:
  `$T/create_repos.py`. Re-file clones when a family reaches ten: `$T/nest_home.py`. Everything pushed?
  `$T/verify_repos.py`.
- Owners: WardBeckSystems (archive, XTM, Tap), LikeDotAudio. Private: Pro Tools SDK repo, PRODUCTS.*,
  ENGINEERING.*, RECOVERY.*, the site-building tools repo.
- The site repo is pushed from `main`; never push the local `site/` folder (same remote, other history).
