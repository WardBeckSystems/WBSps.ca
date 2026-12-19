#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Release increment: one version number across the whole release, built for Linux, Windows and macOS.

The user (2026-12-06): "i would like to make a release 2.next one across the whole release and core audio... do a full
vst build and aax build and mac and windows and linux.... full full full build... this should be a skill ... call it
release increment". One run takes every shipped piece to the same version:

  TAP        Ward-Beck-Audio-Tap        [workspace.package] version  tag v<V>        release.yml: linux x86_64 + arm64,
                                                                                     windows x86_64, macos universal
  CORE       Ward-Beck-Plugin-Core      every member's version       tag v<V>        (the shared plugin kit, no build)
  PLUGINS    MODULES.<CAT>.<M> repos    SOFTWARE/plugin version      tag plugin-v<V> plugin.yml → plugin-release.yml:
             (every module with a plugin)                                            VST3 + CLAP + standalone, all 3 OS
  AAX        Ward-Beck-Pro-Tools (public)  aax/rust version          tag aax-v<V>    aax.yml: .aaxplugin, macOS + Windows
  XTM        XTM.WBSps.ca               package.json via deploy.py   (hosted)        deploy.py builds and uploads
  OBS        Ward-Beck-OBS-Plugin       core + plugin versions       tag v<V>        built by the TAP's release (submodule OBS/,
                                                                                 moved to this commit); --obs-assets V copies
                                                                                 the files to the plugin's own release

Steps, in order (each repo commits only its own version files: other sessions share these trees):
  1. gate     the Linux builds and tests here: cargo test of the TAP workspace, tools/build_plugins.py (every plugin
              tested, bundled VST3 + CLAP, deployed and loaded in REAPER), cargo check of the AAX crate for each
              module feature, the XTM's type check, then the Self-Test (Self-Test/self_test.py: a WAV through the
              whole chain, PL400 → MXL → AES67 → RX → router → the XTM's meters, and the CBC MXL test set, measured
              at every point; its own Tap on :18467). Any failure stops the release before anything is changed.
  2. bump     the versions (and each crate's own entry in its Cargo.lock)
  3. xtm      python3 deploy.py --set-version <V>, then its "Build <V> (deployed)" commit, pushed. This comes before
              the TAP tag: the TAP pins that commit in XTM_REF (Ward-Beck-Audio-Tap#4), and its release builds the
              site ("Tap with benefits") from the XTM at XTM_REF
  4. commit   each repo: `git commit -- <its version files>`, push main. The TAP's version files include XTM_REF
  5. tag      the tags above, pushed: GitHub Actions builds Windows, macOS and Linux and publishes the releases
  6. pointers each repo's superproject records its new commit (`git commit -- <gitlink>`)
  7. status   the CI runs each tag started, with their links (--status <V> any time after)

Reads:   the repos above (found under WBSps.ca with tools/modules_home.py and tools/wbs_home.py)
Writes:  version files, commits, tags and pushes in those repos; the hosted XTM (deploy.py)
Status:  active
Rerun:   a version already tagged in a repo is skipped there; --status only reads
Needs:   git, gh (logged in as WardBeckSystems), cargo, node/npx, REAPER (or --no-reaper), network

Usage:
    python3 tools/release_increment.py                 # the plan: what would change, nothing done (dry run)
    python3 tools/release_increment.py --go            # gate, bump, commit, tag, push, deploy (today's date: 26.12.7)
    python3 tools/release_increment.py --go --bump patch
    python3 tools/release_increment.py --go --version 2.5.0
    python3 tools/release_increment.py --go --skip-gate --no-reaper
    python3 tools/release_increment.py --status 2.4.0  # the CI runs of a release

Tutorial:
    1. Close REAPER (the plugin test starts its own). Run with no arguments and read the plan: the version, and per
       repo the files and tag. A repo with someone else's work staged is fine: only the version files are committed.
    2. --go. The gate takes a while (every plugin is built). A FAIL stops everything; fix it and run again.
    3. When it ends, --status <V> lists the Windows / macOS / Linux runs; a green run publishes its release. Signing
       (Windows cert, Apple notarize, PACE for AAX) happens only where the repo's secrets exist.
    4. AAX covers the modules in aax/rust's [features]; a plugin module without one is listed as "no AAX yet".

Related: tools/build_plugins.py, XTM.WBSps.ca/deploy.py, Ward-Beck-Audio-Tap/.github/workflows/release.yml,
         Ward-Beck-Plugin-Core/.github/workflows/plugin-release.yml, tools/skills/release-increment/SKILL.md
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAP = os.path.join(ROOT, 'Ward-Beck-Audio-Tap')
CORE = os.path.join(ROOT, 'Ward-Beck-Plugin-Core')
AAX = os.path.join(CORE, 'Pro Tools')
XTM = os.path.join(ROOT, 'XTM.WBSps.ca')
OBS = os.path.join(XTM, 'Ward-Beck-OBS-Plugin')   # the OBS Studio plugin's home; the TAP has it again as submodule OBS/
TRAILER = '\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'
SEMVER = re.compile(r'^(\d+)\.(\d+)\.(\d+)$')


def run(cmd, cwd, check=True, quiet=False, timeout=None):
    """A command; its output (stdout + stderr). Raises on failure when `check`."""
    p = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, timeout=timeout)
    out = (p.stdout or '') + (p.stderr or '')
    if check and p.returncode:
        tail = '\n'.join(out.strip().splitlines()[-25:])
        # the whole output kept: a test's panic is in stdout, long before the tail (the 26.12.21 gate showed only
        # "error: test failed")
        full = os.path.join('/tmp', f'release-fail-{os.getpid()}.log')
        try:
            write(full, out)
        except OSError:
            full = '(not kept)'
        fails = [l for l in out.splitlines() if l.startswith('---- ') or 'panicked at' in l][:12]
        raise SystemExit(f'FAIL  {" ".join(cmd)}  (in {cwd})\n' + '\n'.join(fails) + f'\n{tail}\n  the whole output: {full}')
    if not quiet and out.strip() and ARGS.verbose:
        print(out.strip())
    return out


def git(cwd, *a, check=True):
    return run(['git', *a], cwd, check=check, quiet=True).strip()


def read(p):
    with open(p) as f:
        return f.read()


def write(p, s):
    with open(p, 'w') as f:
        f.write(s)


# ── the pieces of a release ─────────────────────────────────────────────────────────────────────────────────────────
def toml_version(path, section=None):
    s = read(path)
    if section:
        m = re.search(rf'^\[{re.escape(section)}\][^\[]*?^version = "([^"]+)"', s, re.M | re.S)
    else:
        m = re.search(r'^\[package\][^\[]*?^version = "([^"]+)"', s, re.M | re.S)
    return m.group(1) if m else None


def set_toml_version(path, v, section='package'):
    s = read(path)
    s2 = re.sub(rf'(^\[{re.escape(section)}\][^\[]*?^version = ")[^"]+(")', rf'\g<1>{v}\g<2>', s, count=1, flags=re.M | re.S)
    write(path, s2)
    return s2 != s


def set_lock_version(lock, crate, v):
    """The crate's own entry in a Cargo.lock (no network: cargo would re-resolve the git deps)."""
    if not os.path.exists(lock):
        return False
    s = read(lock)
    s2 = re.sub(rf'(\[\[package\]\]\nname = "{re.escape(crate)}"\nversion = ")[^"]+(")', rf'\g<1>{v}\g<2>', s)
    write(lock, s2)
    return s2 != s


def crate_name(toml):
    m = re.search(r'^name = "([^"]+)"', read(toml), re.M)
    return m.group(1) if m else ''


def pieces():
    """Every repo of a release: name, dir, its version files (relative), the crates whose lock entries move, tag."""
    out = []
    # the OBS plugin first: the TAP's release builds it from the TAP's submodule OBS/, which main() moves to this
    # release's OBS commit before the TAP is committed (user, 2026-12-19: "new taps and new drivers that all match the
    # same revision. including the OBS plugin")
    if os.path.isdir(OBS):
        tomls = [t for t in ('core/Cargo.toml', 'plugin/Cargo.toml') if os.path.exists(os.path.join(OBS, t))]
        out.append({'kind': 'OBS', 'dir': OBS, 'files': tomls + ['Cargo.lock'], 'section': 'package', 'multi': tomls,
                    'lock_crates': [crate_name(os.path.join(OBS, t)) for t in tomls], 'tag': 'v{V}',
                    'version': toml_version(os.path.join(OBS, tomls[0])) if tomls else None})
    if os.path.isdir(TAP):
        # the crates that take the workspace's version
        crates = [crate_name(os.path.join(TAP, t)) for t in run(['git', 'ls-files', '*Cargo.toml'], TAP, quiet=True).split()
                  if os.path.exists(os.path.join(TAP, t)) and 'version.workspace = true' in read(os.path.join(TAP, t))]
        crates = [c for c in crates if c]
        # XTM_REF: the XTM commit whose build the Tap serves at / (Ward-Beck-Audio-Tap#4); main() writes it after the XTM deploy
        out.append({'kind': 'TAP', 'dir': TAP, 'files': ['Cargo.toml', 'Cargo.lock', 'XTM_REF', 'OBS'], 'section': 'workspace.package',
                    'lock_crates': crates, 'tag': 'v{V}', 'version': toml_version(os.path.join(TAP, 'Cargo.toml'), 'workspace.package')})
    if os.path.isdir(CORE):
        members = re.findall(r'"([^"]+)"', re.search(r'members = \[([^\]]*)\]', read(os.path.join(CORE, 'Cargo.toml'))).group(1))
        tomls = [f'{m}/Cargo.toml' for m in members if os.path.exists(os.path.join(CORE, m, 'Cargo.toml'))]
        out.append({'kind': 'CORE', 'dir': CORE, 'files': tomls + ['Cargo.lock'], 'section': 'package', 'multi': tomls,
                    'lock_crates': [crate_name(os.path.join(CORE, t)) for t in tomls], 'tag': 'v{V}',
                    'version': toml_version(os.path.join(CORE, tomls[0])) if tomls else None})
    core_crates = next((p['lock_crates'] for p in out if p['kind'] == 'CORE'), [])
    import modules_home
    for cat, code, d in modules_home.modules():
        t = os.path.join(d, 'SOFTWARE', 'plugin', 'Cargo.toml')
        if os.path.exists(t) and os.path.exists(os.path.join(d, '.github', 'workflows', 'plugin.yml')):
            out.append({'kind': 'PLUGIN', 'code': code, 'dir': d, 'files': ['SOFTWARE/plugin/Cargo.toml', 'SOFTWARE/plugin/Cargo.lock'],
                        'section': 'package', 'lock_crates': [crate_name(t), *core_crates], 'tag': 'plugin-v{V}', 'version': toml_version(t)})
    t = os.path.join(AAX, 'aax', 'rust', 'Cargo.toml')
    if os.path.exists(t):
        out.append({'kind': 'AAX', 'dir': AAX, 'files': ['aax/rust/Cargo.toml', 'aax/rust/Cargo.lock'], 'section': 'package',
                    'lock_crates': ['wbs-aax', *core_crates], 'tag': 'aax-v{V}', 'version': toml_version(t),
                    'features': re.findall(r'^(m\w+) = ', read(t), re.M)})
    if os.path.isdir(XTM):
        out.append({'kind': 'XTM', 'dir': XTM, 'files': [], 'tag': '', 'version': json.load(open(os.path.join(XTM, 'package.json')))['version']})
    return out


def next_version(ps):
    have = [tuple(map(int, SEMVER.match(p['version']).groups())) for p in ps if p.get('version') and SEMVER.match(p['version'])]
    top = max(have) if have else (2, 0, 0)
    if ARGS.version:
        if not SEMVER.match(ARGS.version):
            raise SystemExit(f'--version {ARGS.version}: want X.Y.Z')
        return ARGS.version
    # a release that stopped part way: the highest version is tagged in some repos, not all → finish that one
    vt = '.'.join(map(str, top))
    tags = [tagged(p, vt) for p in ps if p['tag']]
    if any(tags) and not all(tags):
        print(f'(resuming {vt}: tagged in {sum(tags)} of {len(tags)} repos)')
        return vt
    if ARGS.bump == 'date':
        # date-based releases (user, 2026-12-07: "bump all the releases to 26.12.7 … CICD date based"): YY.M.D
        d = datetime.date.today()
        return f'{d.year % 100}.{d.month}.{d.day}'
    major, minor, patch = top
    return {'major': f'{major + 1}.0.0', 'minor': f'{major}.{minor + 1}.0', 'patch': f'{major}.{minor}.{patch + 1}'}[ARGS.bump]


def label(p):
    return p.get('code') or os.path.basename(p['dir'])


def tagged(p, V):
    return bool(p['tag']) and bool(git(p['dir'], 'tag', '-l', p['tag'].format(V=V), check=False))


# ── the steps ───────────────────────────────────────────────────────────────────────────────────────────────────────
def gate(ps):
    print('── gate: Linux builds and tests')
    print('  TAP      cargo test --release --workspace')
    run(['cargo', 'test', '--release', '--workspace'], TAP, timeout=3600)
    print('  PLUGINS  tools/build_plugins.py' + (' --no-reaper' if ARGS.no_reaper else ' (every plugin loaded in REAPER)'))
    p = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'build_plugins.py'), *(['--no-reaper'] if ARGS.no_reaper else [])], cwd=ROOT)
    if p.returncode:
        raise SystemExit('FAIL  tools/build_plugins.py: see above')
    aax = next((x for x in ps if x['kind'] == 'AAX'), None)
    if aax:
        # one module per AAX binary (the features are exclusive), as aax.yml's matrix builds them
        for f in aax['features']:
            print(f'  AAX      cargo check --features {f}')
            run(['cargo', 'check', '--release', '--features', f], os.path.join(AAX, 'aax', 'rust'), timeout=3600)
    print('  XTM      tsc --noEmit')
    run(['npx', 'tsc', '--noEmit', '-p', '.'], XTM, timeout=900)
    if ARGS.no_self_test:
        print('  SELF-TEST skipped (--no-self-test)')
    else:
        # the signal chain itself, end to end, on the meters (user, 2026-12-11: "tested on the meters as a part of the release")
        print('  SELF-TEST  cargo build --release, then Self-Test/self_test.py')
        run(['cargo', 'build', '--release'], TAP, timeout=3600)
        p = subprocess.run([sys.executable, os.path.join(ROOT, 'Self-Test', 'self_test.py')], cwd=os.path.join(ROOT, 'Self-Test'))
        if p.returncode:
            raise SystemExit('FAIL  Self-Test: see above (report in Self-Test/report/self-test.md)')
    print('  gate passed')


def bump(p, V):
    d = p['dir']
    if p['kind'] in ('CORE', 'OBS'):
        for t in p['multi']:
            set_toml_version(os.path.join(d, t), V)
    else:
        set_toml_version(os.path.join(d, p['files'][0]), V, p['section'])
    lock = os.path.join(d, os.path.dirname(p['files'][0]) if p['kind'] in ('PLUGIN', 'AAX') else '', 'Cargo.lock')
    for c in p['lock_crates']:
        set_lock_version(lock, c, V)


def tap_obs_follow(sha):
    """The TAP's submodule OBS/ goes to the OBS plugin's release commit (the TAP's release builds the plugin from it)."""
    d = os.path.join(TAP, 'OBS')
    if not sha or not os.path.isdir(d):
        return
    git(d, 'fetch', '-q', 'origin')
    git(d, 'checkout', '-q', '--', 'Cargo.lock', check=False)   # a build inside the TAP leaves [[patch.unused]] here
    git(d, 'checkout', '-q', sha)
    print(f'  OBS/ → {sha[:7]}')


def obs_release(V):
    """The OBS plugin's GitHub release v<V>, with the plugin files the TAP's release v<V> built (the TAP builds them)."""
    slug, tap_slug = repo_slug(OBS), repo_slug(TAP)
    tmp = os.path.join('/tmp', f'obs-release-{V}')
    os.makedirs(tmp, exist_ok=True)
    run(['gh', 'release', 'download', f'v{V}', '-R', tap_slug, '-p', 'wbs-tap-obs-*', '-D', tmp, '--clobber'], ROOT)
    files = [os.path.join(tmp, f) for f in sorted(os.listdir(tmp))]
    if not files:
        raise SystemExit(f'the TAP release v{V} has no wbs-tap-obs-* files yet')
    have = run(['gh', 'release', 'view', f'v{V}', '-R', slug, '--json', 'tagName'], ROOT, check=False, quiet=True)
    if have:
        run(['gh', 'release', 'upload', f'v{V}', '-R', slug, '--clobber', *files], ROOT)
    else:
        run(['gh', 'release', 'create', f'v{V}', '-R', slug, '--verify-tag', '-t', f'WBS TAP for OBS {V}',
             '-n', f'The OBS Studio plugin of release {V}, built by the Tap\'s release (https://github.com/{tap_slug}/releases/tag/v{V}); '
                   'the Tap\'s installer puts it into OBS.', *files], ROOT)
    print(f'  OBS release v{V}: {", ".join(os.path.basename(f) for f in files)}')


def xtm_pin_now():
    """The XTM commit that the TAP's XTM_REF pins now, or ''. Why: the plan shows the old pin beside the new one."""
    try:
        return read(os.path.join(TAP, 'XTM_REF')).strip()
    except OSError:
        return ''


def xtm_build_commit(V):
    """The XTM's "Build <V> (deployed)" commit, or ''. Why: the TAP pins it in XTM_REF (Ward-Beck-Audio-Tap#4)."""
    return git(XTM, 'log', '-1', '--format=%H', '--fixed-strings', f'--grep=Build {V} (deployed)', check=False)


def xtm_deploy(V):
    """Deploys the XTM at version V and pushes its "Build <V> (deployed)" commit. Gives that commit (the TAP's new pin).

    Why: it runs before the TAP is bumped and tagged, so the TAP's XTM_REF and the release that builds its site from
    XTM_REF name an XTM commit that is already on GitHub (Ward-Beck-Audio-Tap#4).
    """
    sha = xtm_build_commit(V)
    if sha:
        print(f'── XTM Build {V} deployed already: {sha[:7]}')
        return sha
    print('── XTM deploy.py --set-version', V)
    # RELEASE_NO_DRIVE=1: skip the Google Drive copy (it ran past the timeout on 2026-12-18); send it later with
    # deploy.py --drive-only
    run([sys.executable, 'deploy.py', '--set-version', V, *(['--no-drive'] if os.environ.get('RELEASE_NO_DRIVE') else [])], XTM, timeout=1800)
    git(XTM, 'add', '-A', 'dist')
    git(XTM, 'commit', '-q', '-m', f'Build {V} (deployed){TRAILER}', '--', 'dist', 'index.html', 'package.json', 'package-lock.json')
    git(XTM, 'push', '-q', 'origin', git(XTM, 'rev-parse', '--abbrev-ref', 'HEAD'))
    pointer(XTM, f'release {V}')
    return git(XTM, 'rev-parse', 'HEAD')


def commit_push(p, V, msg):
    d = p['dir']
    # only the files git keeps (an ignored Cargo.lock moves on disk but is not committed)
    files = [f for f in p['files'] if os.path.exists(os.path.join(d, f)) and git(d, 'ls-files', '--', f, check=False)]
    if git(d, 'status', '--porcelain', '--', *files):
        git(d, 'commit', '-q', '-m', msg + TRAILER, '--', *files)
    branch = git(d, 'rev-parse', '--abbrev-ref', 'HEAD')
    git(d, 'push', '-q', 'origin', branch)


def tag_push(p, V):
    t = p['tag'].format(V=V)
    # --note: more lines of the tag message, such as "SIZE: <why>" for the TAP's size gate (Tap #24, #56)
    notes = [a for n in (ARGS.note or []) for a in ('-m', n)]
    git(p['dir'], 'tag', '-a', t, '-m', f'Release {V}', *notes)
    git(p['dir'], 'push', '-q', 'origin', t)
    return t


def pointer(d, why):
    """The superproject that has `d` as a submodule records its new commit (only that gitlink)."""
    sup = git(d, 'rev-parse', '--show-superproject-working-tree', check=False)
    if not sup:
        return
    rel = os.path.relpath(d, sup)
    if git(sup, 'status', '--porcelain', '--', rel, check=False):
        git(sup, 'commit', '-q', '-m', f'Submodule pointer: {os.path.basename(d)} ({why}){TRAILER}', '--', rel)
        git(sup, 'push', '-q', 'origin', git(sup, 'rev-parse', '--abbrev-ref', 'HEAD'))
        pointer(sup, why)


def repo_slug(d):
    url = git(d, 'remote', 'get-url', 'origin', check=False)
    m = re.search(r'github\.com[:/](.+?)(\.git)?$', url)
    return m.group(1) if m else ''


def status(ps, V):
    print(f'── CI for {V}')
    for p in ps:
        if not p['tag']:
            continue
        t, slug = p['tag'].format(V=V), repo_slug(p['dir'])
        out = run(['gh', 'run', 'list', '-R', slug, '-b', t, '-L', '3', '--json', 'workflowName,status,conclusion,url'], ROOT, check=False, quiet=True)
        try:
            runs = json.loads(out)
        except ValueError:
            runs = []
        if not runs:
            print(f'  {label(p):<12} {t:<16} no run (yet)')
        for r in runs:
            print(f'  {label(p):<12} {t:<16} {r["workflowName"]:<16} {r["status"]:<11} {r.get("conclusion") or "":<9} {r["url"]}')


def main():
    ps = pieces()
    if ARGS.status:
        status(ps, ARGS.status)
        return
    if ARGS.obs_assets:
        obs_release(ARGS.obs_assets)
        return
    V = next_version(ps)
    plugin_codes = {p['code'].lower() for p in ps if p['kind'] == 'PLUGIN'}
    aax = next((p for p in ps if p['kind'] == 'AAX'), None)
    print(f'Release {V}')
    for p in ps:
        state = 'tagged already, skipped' if tagged(p, V) else (p['tag'].format(V=V) if p['tag'] else 'deploy.py --set-version')
        print(f'  {p["kind"]:<7} {label(p):<26} {p.get("version") or "?":<9} → {V:<8} {state}')
    if aax:
        missing = sorted(plugin_codes - set(aax['features']))
        if missing:
            print(f'  no AAX yet: {", ".join(m.upper() for m in missing)} (not in aax/rust [features])')
    tap = next((p for p in ps if p['kind'] == 'TAP'), None)
    if tap:
        old, new = xtm_pin_now(), xtm_build_commit(V)
        print(f'  TAP files: {", ".join(tap["files"])}')
        print(f'  XTM_REF  {old[:7] or "(none)"} → {new[:7] if new else f"the XTM commit Build {V} (deployed), made first"}')
    if not ARGS.go:
        print('\n(dry run: nothing changed; --go to release)')
        return
    if not ARGS.skip_gate:
        gate(ps)
    xtm = next((p for p in ps if p['kind'] == 'XTM'), None)
    pin = xtm_deploy(V) if xtm else ''
    obs_sha = git(OBS, 'rev-parse', 'HEAD') if tagged(next((p for p in ps if p['kind'] == 'OBS'), {'tag': ''}), V) else ''
    for p in ps:
        if p['kind'] == 'XTM' or tagged(p, V):
            continue
        print(f'── {p["kind"]} {label(p)}')
        bump(p, V)
        if p['kind'] == 'TAP' and pin:
            write(os.path.join(TAP, 'XTM_REF'), pin + '\n')
            print(f'  XTM_REF → {pin[:7]}')
        if p['kind'] == 'TAP':
            tap_obs_follow(obs_sha)
        commit_push(p, V, f'Release {V}')
        if p['kind'] == 'OBS':
            obs_sha = git(OBS, 'rev-parse', 'HEAD')
        print(f'  tagged {tag_push(p, V)}')
        pointer(p['dir'], f'release {V}')
    status(ps, V)
    print(f'\nReleased {V}: python3 tools/release_increment.py --status {V} to follow the Windows / macOS / Linux builds')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='One version across the TAP, Plugin-Core, every module plugin, AAX and the '
                                 'XTM; Linux gate here, Windows / macOS / Linux builds by the tags in GitHub Actions.')
    ap.add_argument('--go', action='store_true', help='do it (without: the plan only)')
    ap.add_argument('--dry-run', action='store_true', help='the plan only (the default)')
    ap.add_argument('--bump', choices=['date', 'major', 'minor', 'patch'], default='date', help="date: today's YY.M.D (the default); else from the highest version now")
    ap.add_argument('--version', help='this version (X.Y.Z) instead')
    ap.add_argument('--skip-gate', action='store_true', help='no local builds and tests first')
    ap.add_argument('--no-reaper', action='store_true', help='plugins built and deployed but not loaded in REAPER')
    ap.add_argument('--no-self-test', action='store_true', help='leave the Self-Test (the signal chain on the meters) out of the gate')
    ap.add_argument('--note', action='append', metavar='TEXT', help='one more line of every tag message, e.g. "SIZE: why the archives grew" (the TAP size gate); may be given more than once')
    ap.add_argument('--obs-assets', metavar='V', help="once the TAP's release V is published: the OBS plugin's GitHub release V with the plugin files the TAP built")
    ap.add_argument('--status', metavar='V', help='the CI runs of release V, then stop')
    ap.add_argument('-v', '--verbose', action='store_true')
    ARGS = ap.parse_args()
    if ARGS.dry_run:
        ARGS.go = False
    main()
