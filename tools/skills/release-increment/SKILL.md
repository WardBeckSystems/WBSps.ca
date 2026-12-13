---
name: release-increment
description: Cut one release version across the whole Ward-Beck release — the Audio Tap (core audio), Plugin-Core, every module plugin (VST3 + CLAP + standalone), AAX and the XTM — gate it with the Linux builds and REAPER test, then tag so GitHub Actions builds Windows, macOS and Linux. Use when asked to "release", "release increment", "2.next", "full build", "bump the version everywhere", or to check how a release's builds are going.
---

# Release increment

One command takes every shipped piece to the same version (default: the next minor above the highest version now).

```sh
T=/home/anthony/Documents/GitProjects/WBSps.ca/tools
python3 $T/release_increment.py                   # the plan, nothing changed
python3 $T/release_increment.py --go              # gate → XTM deploy → bump (XTM_REF) → commit → tag → push → pointers
python3 $T/release_increment.py --status 2.4.0    # the Windows / macOS / Linux CI runs of a release
```

| Piece | Repo | Tag | Built by |
|---|---|---|---|
| TAP (core audio) | Ward-Beck-Audio-Tap (pins the XTM by `XTM_REF`) | `v<V>` | release.yml: linux x86_64/arm64, windows, macos universal; the site = the XTM at `XTM_REF` |
| Plugin kit | Ward-Beck-Plugin-Core | `v<V>` | (library) |
| Module plugins | every MODULES.<CAT>.<M> with SOFTWARE/plugin | `plugin-v<V>` | plugin.yml → plugin-release.yml: VST3 + CLAP + standalone ×3 OS |
| AAX | Ward-Beck-Pro-Tools (public; Avid SDKs in private Ward-Beck-Pro-Tools-SDK, `Plugin-Core/Pro Tools`) | `aax-v<V>` | aax.yml: macOS + Windows |
| XTM | XTM.WBSps.ca | — | deploy.py --set-version (hosted) |

## Rules

- **Gate first.** `--go` runs the TAP's `cargo test --workspace`, `tools/build_plugins.py` (every plugin bundled and
  loaded in REAPER: close REAPER first), `cargo check` of the AAX crate per module feature and the XTM's
  `tsc`, then the **Self-Test** (`Self-Test/self_test.py`: a WAV through PL400 → MXL → AES67 → RX → router → the
  XTM meters, plus the CBC MXL test set; its own Tap on :18467, never the live one). A failure stops before
  anything changes. `--skip-gate` / `--no-self-test` only when the user says so.
- **XTM first, then the TAP.** The XTM's `Build <V> (deployed)` commit is made and pushed before the TAP is tagged;
  its SHA goes into `Ward-Beck-Audio-Tap/XTM_REF` with the TAP's version files (Tap#4). The plan shows the old pin and
  the new one. After a release, `git log -1 -- XTM_REF` in the TAP is the release commit.
- **Only version files are committed** (`git commit -- <files>`): these trees are shared with other sessions.
- **Tags publish.** Pushing a tag starts public release builds; that is the point of the run, but say what was tagged.
- **Windows and macOS build in CI only** (no local toolchains). Signing runs only where the repo has the secrets
  (Windows cert, Apple notarization, PACE sign-only for AAX); unsigned otherwise — report that, never add licensing.
- **AAX covers only the modules in `aax/rust` [features]**; the plan lists the plugin modules with no AAX yet.
- When the CI is green, `python3 tools/plugin_bundle.py` rebuilds the one-zip-per-OS bundle the XTM SETTINGS links to
  (Plugin-Core release `plugins`: VST3, CLAP, AAX, apps, uninstallers).
- After `--go`, follow with `--status <V>` and report each run's result and link. A failed run: read its log with
  `gh run view <id> --log-failed -R <repo>`, fix, and re-run that workflow (the version stays; tagged repos are skipped).
