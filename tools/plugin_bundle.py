#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Plugin bundle: every Ward-Beck plug-in in one download per OS, at a link that never changes.

The user (2026-12-06): "what are the links to the vst and AAX ... those should be bundled in the download as a second
link below [the Audio Tap's Linux / macOS / Windows buttons] ... mac and PC". Each module repo publishes its own
plugin-v<V> release (VST3, CLAP, standalone ×3 OS) and Ward-Beck-Pro-Tools publishes aax-v<V> (macOS +
Windows). This gathers the latest of each into three zips:

  ward-beck-plugins-linux.zip     VST3/ CLAP/ Apps/ Uninstall/ README.txt
  ward-beck-plugins-macos.zip     VST3/ CLAP/ AAX/ Apps/ Uninstall/ README.txt
  ward-beck-plugins-windows.zip   VST3/ CLAP/ AAX/ Apps/ Uninstall/ README.txt

and uploads them to the release "plugins" of the public Ward-Beck-Plugin-Core:
  https://github.com/WardBeckSystems/Ward-Beck-Plugin-Core/releases/download/plugins/ward-beck-plugins-<os>.zip
(the XTM's SETTINGS links there). Run here after a release (every source release is public;
the AAX is free, PACE sign-only).

Reads:   gh releases of every module plugin repo + Ward-Beck-Pro-Tools (found by tools/release_increment.py)
Writes:  the "plugins" release of WardBeckSystems/Ward-Beck-Plugin-Core (three zips, replaced)
Status:  active
Rerun:   any time; each run replaces the three zips with the latest releases
Needs:   gh logged in as WardBeckSystems (uploads to Plugin-Core), unzip/zip (python zipfile)

Usage:
    python3 tools/plugin_bundle.py             # build and upload
    python3 tools/plugin_bundle.py --dry-run   # what would go in, nothing uploaded

Tutorial:
    1. After a release's CI is green (tools/release_increment.py --status <V>), run this.
    2. A plug-in whose release has not published yet is skipped with a note; run again later.
    3. TDM / RTAS are not built (Pro Tools 9-10 era toolchains, see Ward-Beck-Pro-Tools README).

Related: tools/release_increment.py, Ward-Beck-Plugin-Core/uninstall/, XTM.WBSps.ca/index.html (SETTINGS links)
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
CORE_SLUG = 'WardBeckSystems/Ward-Beck-Plugin-Core'
TAG = 'plugins'
OSES = {'linux': 'linux-x86_64', 'macos': 'macos-universal', 'windows': 'windows-x86_64'}
AAX_OS = {'macos': 'macos-universal', 'windows': 'windows-x64'}
KIND_DIR = {'vst3': 'VST3', 'clap': 'CLAP', 'standalone': 'Apps'}
README = {
    'linux': 'Copy VST3/* to ~/.vst3 and CLAP/* to ~/.clap. Apps/ are standalone programs.\nUninstall: bash Uninstall/<plugin>/uninstall.sh',
    'macos': 'Copy VST3/* to /Library/Audio/Plug-Ins/VST3, CLAP/* to /Library/Audio/Plug-Ins/CLAP,\nAAX/* to /Library/Application Support/Avid/Audio/Plug-Ins, Apps/*.app to /Applications.\n'
             'Not notarised yet: if macOS blocks one, xattr -dr com.apple.quarantine <it>.\nUninstall: double-click Uninstall/<plugin>/uninstall.command',
    'windows': 'Copy VST3\\* to C:\\Program Files\\Common Files\\VST3, CLAP\\* to C:\\Program Files\\Common Files\\CLAP,\n'
               'AAX\\* to C:\\Program Files\\Common Files\\Avid\\Audio\\Plug-Ins. Apps\\ are standalone programs.\nUninstall: double-click Uninstall\\<plugin>\\uninstall.cmd',
}


def gh(*a, check=True):
    p = subprocess.run(['gh', *a], text=True, capture_output=True)
    if check and p.returncode:
        raise SystemExit(f'FAIL gh {" ".join(a)}\n{p.stderr.strip()}')
    return p.stdout if p.returncode == 0 else ''


def latest(slug, prefix):
    """The newest published (not nightly) release whose tag starts with prefix: (tag, [asset names])."""
    rels = json.loads(gh('release', 'list', '-R', slug, '-L', '20', '--json', 'tagName,isPrerelease,isDraft', check=False) or '[]')
    for r in rels:
        if r['tagName'].startswith(prefix) and not r['isPrerelease'] and not r['isDraft']:
            v = json.loads(gh('release', 'view', r['tagName'], '-R', slug, '--json', 'assets'))
            return r['tagName'], [a['name'] for a in v['assets']]
    return None, []


def unpack(zpath, into, crate):
    """Unzip; the uninstaller files go to Uninstall/<crate>/, the licence once at the top."""
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            name = info.filename
            base = os.path.basename(name.rstrip('/'))
            if base.startswith('uninstall'):
                dest = os.path.join(into, 'Uninstall', crate, base)
            elif base == 'LICENSE.txt' and '/' not in name.rstrip('/'):
                dest = os.path.join(into, 'LICENSE.txt')
            else:
                dest = os.path.join(into, '_kind_', name)
            if info.is_dir():
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with z.open(info) as src, open(dest, 'wb') as out:
                shutil.copyfileobj(src, out)
            mode = info.external_attr >> 16
            if mode:
                os.chmod(dest, mode & 0o777 or 0o644)


def main():
    import release_increment as ri
    ri.ARGS = argparse.Namespace(verbose=False)
    ps = ri.pieces()
    plugins = [(p['lock_crates'][0], ri.repo_slug(p['dir'])) for p in ps if p['kind'] == 'PLUGIN']
    aax = next((ri.repo_slug(p['dir']) for p in ps if p['kind'] == 'AAX'), None)
    work = tempfile.mkdtemp(prefix='wbs-bundle-')
    got = {os_: [] for os_ in OSES}
    for crate, slug in plugins:
        tag, assets = latest(slug, 'plugin-v')
        if not tag:
            print(f'  skip {crate}: no plugin release yet')
            continue
        for os_, mx in OSES.items():
            for kind, folder in KIND_DIR.items():
                a = f'{crate}-{mx}-{kind}.zip'
                if a not in assets:
                    continue
                got[os_].append(f'{folder}/{crate} ({tag})')
                if ARGS.dry_run:
                    continue
                dl = os.path.join(work, 'dl', os_)
                gh('release', 'download', tag, '-R', slug, '-p', a, '-D', dl, '--clobber')
                root = os.path.join(work, os_)
                unpack(os.path.join(dl, a), root, crate)
                kd = os.path.join(root, '_kind_')
                os.makedirs(os.path.join(root, folder), exist_ok=True)
                for item in os.listdir(kd):
                    t = os.path.join(root, folder, item)
                    if os.path.exists(t):
                        shutil.rmtree(t) if os.path.isdir(t) else os.remove(t)
                    shutil.move(os.path.join(kd, item), t)
                shutil.rmtree(kd)
    if aax:
        tag, assets = latest(aax, 'aax-v')
        for a in assets:
            for os_, suffix in AAX_OS.items():
                if a.endswith(f'-aax-{suffix}.zip'):
                    crate = a.split('-aax-')[0]
                    got[os_].append(f'AAX/{crate} ({tag})')
                    if ARGS.dry_run:
                        continue
                    dl = os.path.join(work, 'dl', os_)
                    gh('release', 'download', tag, '-R', aax, '-p', a, '-D', dl, '--clobber')
                    root = os.path.join(work, os_)
                    unpack(os.path.join(dl, a), root, crate)
                    kd = os.path.join(root, '_kind_')
                    os.makedirs(os.path.join(root, 'AAX'), exist_ok=True)
                    for item in os.listdir(kd):
                        shutil.move(os.path.join(kd, item), os.path.join(root, 'AAX', item))
                    shutil.rmtree(kd)
        if not tag:
            print('  skip AAX: no aax release yet')
    for os_, items in got.items():
        print(f'{os_}: {len(items)} items')
        for i in items:
            print(f'   {i}')
    if ARGS.dry_run:
        print('(dry run: nothing uploaded)')
        return
    zips = []
    for os_ in OSES:
        root = os.path.join(work, os_)
        if not os.path.isdir(root):
            continue
        with open(os.path.join(root, 'README.txt'), 'w') as f:
            f.write(f'Ward-Beck plug-ins for {os_}: free, nothing locked (no licence key, no iLok, no activation).\n\n{README[os_]}\n\n'
                    'Every plug-in: https://github.com/WardBeckSystems/Ward-Beck-Plugin-Core#plugins\n')
        z = os.path.join(work, f'ward-beck-plugins-{os_}.zip')
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as out:
            for d, _, files in os.walk(root):
                for fn in files:
                    p = os.path.join(d, fn)
                    zi = zipfile.ZipInfo.from_file(p, os.path.join(f'ward-beck-plugins-{os_}', os.path.relpath(p, root)))
                    zi.compress_type = zipfile.ZIP_DEFLATED
                    with open(p, 'rb') as src:
                        out.writestr(zi, src.read())
        zips.append(z)
        print(f'  {os.path.basename(z)}  {os.path.getsize(z) // 1024} KB')
    if not gh('release', 'view', TAG, '-R', CORE_SLUG, check=False):
        gh('release', 'create', TAG, '-R', CORE_SLUG, '--title', 'Ward-Beck plug-ins (every one, per OS)', '--latest=false',
           '--notes', 'Every Ward-Beck plug-in in one zip per OS: VST3, CLAP, AAX (macOS, Windows) and the standalone apps, '
           'with an uninstaller for each. Free, nothing locked. Replaced by tools/plugin_bundle.py after every release.')
    gh('release', 'upload', TAG, *zips, '-R', CORE_SLUG, '--clobber')
    for z in zips:
        print(f'https://github.com/{CORE_SLUG}/releases/download/{TAG}/{os.path.basename(z)}')
    shutil.rmtree(work)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Every Ward-Beck plug-in (VST3, CLAP, AAX, apps) in one zip per OS, uploaded to Plugin-Core release "plugins".')
    ap.add_argument('--dry-run', action='store_true', help='list what would go in; nothing downloaded or uploaded')
    ARGS = ap.parse_args()
    main()
