#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Build, test and deploy every module plugin, then prove REAPER boots and loads each one.

Plugins come from three places: every module clone with a SOFTWARE/plugin crate (the clones in
WBSps.ca/Github.WardBeckSystems/MODULES/, listed by tools/modules_home.py), the plugin repos that are not a module's
(PLUGIN_REPOS: Ward-Beck-Watermark, found with tools/wbs_home.py), and members of Ward-Beck-Plugin-Core's own
workspace (CORE_PLUGINS: the MXL bridge, the LTC Generator, the wbs-modules bundle). For each:
  1. cargo test --no-default-features          the DSP's own tests
  2. cargo xtask bundle <crate> --release       target/bundled/<crate>.vst3 and .clap
  3. deploy                                     the VST3 into ~/.vst3 and the CLAP into ~/.clap, the folders on
                                                REAPER's plug-in path (reaper.ini vstpath)
  4. REAPER                                     REAPER starts (-nosplash, on an empty test project of its own), runs
                                                a ReaScript that puts every plugin on a track as VST3 and as CLAP,
                                                checks each loaded with its parameters, writes the result and quits.
                                                A REAPER that does not boot, or a plugin that does not load, fails.

Reads:   the plugin crates (Cargo.toml, src/*.rs), Ward-Beck-Plugin-Core (the submodule at the WBSps.ca root, which has
         the bridge member) and its build-shims/linux
Writes:  each crate's target/ (cargo), ~/.vst3/<crate>.vst3 and ~/.clap/<crate>.clap (replaced), a temporary REAPER
         project and script (removed after)
Status:  active
Rerun:   yes; rebuilds incrementally and replaces the deployed bundles. Exit status 0 only when every step passed
Needs:   cargo (Rust) with the nih-plug xtask, the Linux build shims of Ward-Beck-Plugin-Core, REAPER
         (~/opt/REAPER/reaper, /opt/REAPER/reaper or on /usr), network for cargo's first fetch

Usage:
    python3 tools/build_plugins.py --help
    python3 tools/build_plugins.py                  # everything
    python3 tools/build_plugins.py M464 M404        # some modules (codes; WATERMARK, MXLBRIDGE for the others)
    python3 tools/build_plugins.py --no-build       # deploy what is built and test it in REAPER
    python3 tools/build_plugins.py --no-reaper      # build and deploy only
    python3 tools/build_plugins.py --update-core    # cargo update -p wbs-panel first (new Plugin-Core)

Tutorial:
    1. Close REAPER first: the test refuses to run beside one that is open. If REAPER hangs on start, check that
       the default audio input is not the XTM bridge (pactl get-default-source).
    2. After a change to Plugin-Core, push it and run with --update-core: module crates take wbs-panel from GitHub.
    3. Run it and read the lines: "ok N tests, VST3 + CLAP bundled", "deployed", then one OK/FAIL line per plugin
       and format from REAPER. ALL PASSED at the end, or the count of failures.
    4. A FAIL shows the last 25 lines of cargo's output; fix the crate in its module repo and run that code alone.

Related: tools/modules_home.py, tools/wbs_home.py, Ward-Beck-Plugin-Core/
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import argparse
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modules_home  # noqa: E402  the module clones: (category, code, clone folder)
import wbs_home  # noqa: E402  where a repo's clone is

# Plugins that are not a module's: (code on the command line, repo; the crate is the repo's root)
# (code, repo[, the crate's folder in it]): SONIC's crate is DIST.WBSps.ca/plugin (an XTM submodule)
PLUGIN_REPOS = [('WATERMARK', 'Ward-Beck-Watermark'), ('SONIC', 'DIST.WBSps.ca', 'plugin')]
# Plugins in Ward-Beck-Plugin-Core's own workspace: (code, member folder). Bundles land in the core's target/.
CORE_PLUGINS = [
    ('MXLBRIDGE', 'bridge'),   # WBS MXL Bridge, the conduit to MXL (docs/MXL-BRIDGE.md)
    ('LTCGEN', 'ltc'),         # WBS LTC Generator: every LTC generator of the Tap's LTC rack (2026-12-14)
    ('MODULES', 'modules'),    # the newer modules, one bundle of eleven plugins (M466C … M406L, 2026-12-14)
]

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, 'Ward-Beck-Plugin-Core')   # the submodule at the WBSps.ca root (has the bridge member)
SHIMS = os.path.join(CORE, 'build-shims', 'linux')
HOME = os.path.expanduser('~')
VST3_DIR = os.path.join(HOME, '.vst3')
CLAP_DIR = os.path.join(HOME, '.clap')
REAPER = next((p for p in (os.path.join(HOME, 'opt', 'REAPER', 'reaper'), '/opt/REAPER/reaper', '/usr/local/bin/reaper',
                           '/usr/bin/reaper') if os.path.exists(p)), None)
ARGS = []      # the codes asked for (empty: all), set in main()
FLAGS = set()  # --no-build, --no-reaper, --update-core, set in main()


def read(path):
    with open(path) as fh:
        return fh.read()


def crates():
    out = []
    # (Cargo.toml, code, sort key): modules sort by <CAT>/<M> as before
    tomls = [(os.path.join(d, 'SOFTWARE', 'plugin', 'Cargo.toml'), m, f'{cat}/{m}') for cat, m, d in modules_home.modules()]
    for code, repo, *sub in PLUGIN_REPOS:
        d = next((x for x in [wbs_home.repo_dir(repo), os.path.join(ROOT, 'XTM.WBSps.ca', repo)] if x and os.path.isdir(x)), None)
        if d:
            tomls.append((os.path.join(d, *sub, 'Cargo.toml'), code, '~' + repo))   # after the modules, as before
    for toml, code, _ in sorted((t for t in tomls if os.path.exists(t[0])), key=lambda t: t[2]):
        d = os.path.dirname(toml)
        if ARGS and code not in ARGS:
            continue
        name = re.search(r'^name = "([^"]+)"', read(toml), re.M).group(1)
        lib = ''.join(read(f) for f in glob.glob(os.path.join(d, 'src', '*.rs')))
        title = re.search(r'const NAME: &\'static str = "([^"]+)"', lib).group(1)
        out.append({'code': code, 'dir': d, 'crate': name, 'title': title})
    for code, member in CORE_PLUGINS:
        d = os.path.join(CORE, member)
        if not os.path.exists(os.path.join(d, 'Cargo.toml')) or (ARGS and code not in ARGS):
            continue
        name = re.search(r'^name = "([^"]+)"', read(os.path.join(d, 'Cargo.toml')), re.M).group(1)
        lib = ''.join(read(f) for f in glob.glob(os.path.join(d, 'src', '*.rs')))
        m = re.search(r'const NAME: &\'static str = "([^"]+)"', lib)
        # a bundle of several plugins (wbs-modules): module_plugin!(Ty, "M466C", "m466c", "Compressor", …) each
        titles = [m.group(1)] if m else [f'WBS {i} {n}' for i, n in re.findall(r'module_plugin!\(\w+, "(\w+)", "\w+", "([^"]+)"', lib)]
        out.append({'code': code, 'dir': d, 'crate': name, 'title': titles[0], 'titles': titles, 'target': os.path.join(CORE, 'target')})
    return out


def env():
    e = dict(os.environ)
    lib = os.path.join(SHIMS, 'lib')
    if not os.path.isdir(lib) and os.path.exists(os.path.join(SHIMS, 'links.sh')):
        subprocess.run(['sh', os.path.join(SHIMS, 'links.sh')], check=False)
    e['PKG_CONFIG_PATH'] = SHIMS + (':' + e['PKG_CONFIG_PATH'] if e.get('PKG_CONFIG_PATH') else '')
    e['LIBRARY_PATH'] = lib + (':' + e['LIBRARY_PATH'] if e.get('LIBRARY_PATH') else '')
    return e


def run(cmd, cwd, e):
    r = subprocess.run(cmd, cwd=cwd, env=e, capture_output=True, text=True)
    tail = '\n'.join((r.stdout + r.stderr).strip().splitlines()[-25:])
    return r.returncode == 0, tail


def build(c, e):
    if '--update-core' in FLAGS:
        run(['cargo', 'update', '-p', 'wbs-panel'], c['dir'], e)
    ok, log = run(['cargo', 'test', '--no-default-features', '--quiet'], c['dir'], e)
    passed = sum(int(n) for n in re.findall(r'test result: ok\. (\d+) passed', log))
    if not ok:
        return f'tests failed\n{log}'
    c['tests'] = passed
    ok, log = run(['cargo', 'xtask', 'bundle', c['crate'], '--release'], c['dir'], e)
    if not ok:
        return f'bundle failed\n{log}'
    return None


def deploy(c):
    b = os.path.join(c.get('target') or os.path.join(c['dir'], 'target'), 'bundled')
    vst3, clap = os.path.join(b, c['crate'] + '.vst3'), os.path.join(b, c['crate'] + '.clap')
    if not (os.path.isdir(vst3) and os.path.exists(clap)):
        return 'not built'
    os.makedirs(VST3_DIR, exist_ok=True)
    os.makedirs(CLAP_DIR, exist_ok=True)
    dst = os.path.join(VST3_DIR, os.path.basename(vst3))
    if os.path.lexists(dst):
        shutil.rmtree(dst) if os.path.isdir(dst) and not os.path.islink(dst) else os.remove(dst)
    shutil.copytree(vst3, dst)
    shutil.copy2(clap, os.path.join(CLAP_DIR, os.path.basename(clap)))
    c['deployed'] = [dst, os.path.join(CLAP_DIR, os.path.basename(clap))]
    return None


LUA = r'''
local out = io.open(os.getenv("WBS_OUT"), "w")
out:write("BOOT ", reaper.GetAppVersion(), "\n")
reaper.InsertTrackAtIndex(0, false)
local tr = reaper.GetTrack(0, 0)
for line in io.lines(os.getenv("WBS_LIST")) do
  local i = reaper.TrackFX_AddByName(tr, line, false, -1)
  if i < 0 then
    out:write("FAIL\t", line, "\tnot found\n")
  else
    local _, name = reaper.TrackFX_GetFXName(tr, i, "")
    local np = reaper.TrackFX_GetNumParams(tr, i)
    out:write((np > 0) and "OK" or "FAIL", "\t", line, "\t", name, " (", np, " parameters)\n")
  end
end
out:write("END\n")
out:close()
-- the test's own project file: saving it leaves nothing unsaved, so REAPER quits without asking
reaper.Main_SaveProject(0, false)
reaper.Main_OnCommand(40004, 0) -- File: Quit
'''


def reaper_test(cs):
    if not REAPER:
        return {'boot': False, 'why': 'REAPER not found'}
    if subprocess.run(['pgrep', '-x', 'reaper'], capture_output=True).returncode == 0:
        return {'boot': False, 'why': 'REAPER is already running: close it and run again'}
    tmp = tempfile.mkdtemp(prefix='wbs_reaper_')
    lua, lst, out, rpp = (os.path.join(tmp, n) for n in ('probe.lua', 'list.txt', 'out.txt', 'test.RPP'))
    with open(lua, 'w') as fh:
        fh.write(LUA)
    with open(rpp, 'w') as fh:
        fh.write('<REAPER_PROJECT 0.1 "7.0" 0\n>\n')
    with open(lst, 'w') as fh:
        for c in cs:
            for t in c.get('titles') or [c['title']]:
                fh.write(f'VST3:{t}\nCLAP:{t}\n')
    e = dict(os.environ, WBS_OUT=out, WBS_LIST=lst)
    # REAPER (PulseAudio mode) hangs opening the XTM bridge as its input (2026-11-25, again 2026-12-07): this REAPER
    # alone takes another source
    try:
        src = subprocess.run(['pactl', 'get-default-source'], capture_output=True, text=True, timeout=5).stdout.strip()
        if src.startswith('XTM_'):
            names = [l.split('\t')[1] for l in subprocess.run(['pactl', 'list', 'short', 'sources'], capture_output=True, text=True, timeout=5).stdout.splitlines() if '\t' in l]
            alt = next((n for n in names if n == 'wbs_input_bus.monitor'), next((n for n in names if not n.startswith('XTM_')), ''))
            if alt:
                e['PULSE_SOURCE'] = alt
    except (OSError, subprocess.SubprocessError):
        pass
    t0 = time.time()
    proc = subprocess.Popen([REAPER, '-nosplash', rpp, lua], env=e, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    why, quit_s = None, None

    def done():
        return os.path.exists(out) and 'END' in read(out)
    while proc.poll() is None and not done() and time.time() - t0 < 240:
        time.sleep(0.5)
    if not done() and proc.poll() is None:
        why = 'REAPER did not finish loading the plugins within 240 s (hung?)'
    t1 = time.time()
    try:
        proc.wait(timeout=45)          # REAPER quits by itself after the test
        quit_s = round(time.time() - t1, 1)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    res = {'boot': False, 'why': why, 'secs': round(t1 - t0, 1), 'quit': quit_s, 'lines': []}
    if os.path.exists(out):
        text = read(out)
        res['boot'] = text.startswith('BOOT ')
        res['version'] = text.splitlines()[0][5:] if res['boot'] else ''
        res['lines'] = [l.split('\t') for l in text.splitlines() if l.startswith(('OK', 'FAIL'))]
        res['complete'] = 'END' in text
    elif not why:
        res['why'] = 'REAPER exited without running the test script'
    shutil.rmtree(tmp, ignore_errors=True)
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('codes', nargs='*', help='module codes (M464 ...), WATERMARK or MXLBRIDGE; default: all')
    ap.add_argument('--no-build', action='store_true', help='deploy what is built and test it in REAPER')
    ap.add_argument('--no-reaper', action='store_true', help='build and deploy only')
    ap.add_argument('--update-core', action='store_true', help='cargo update -p wbs-panel first (new Plugin-Core)')
    a = ap.parse_args()
    ARGS[:] = a.codes
    FLAGS.update(f for f, on in (('--no-build', a.no_build), ('--no-reaper', a.no_reaper),
                                 ('--update-core', a.update_core)) if on)
    cs = crates()
    if not cs:
        sys.exit('no plugin crates matched')
    e = env()
    bad = 0
    for c in cs:
        if '--no-build' not in FLAGS:
            print(f'build  {c["code"]:7} {c["crate"]} …', flush=True)
            err = build(c, e)
            if err:
                print(f'  FAIL {err}')
                bad += 1
                continue
            print(f'  ok   {c.get("tests", 0)} tests, VST3 + CLAP bundled')
        err = deploy(c)
        if err:
            print(f'  FAIL deploy: {err}')
            bad += 1
        else:
            print(f'  deployed to {VST3_DIR} and {CLAP_DIR}')
    if '--no-reaper' not in FLAGS:
        live = [c for c in cs if c.get('deployed')]
        print(f'\nREAPER: boot and load {len(live)} plugins × VST3 / CLAP …', flush=True)
        r = reaper_test(live)
        if not r['boot']:
            print(f'  FAIL REAPER did not boot: {r.get("why")}')
            bad += 1
        else:
            q = f'quit {r["quit"]} s later' if r['quit'] is not None else 'did NOT quit within 45 s (a dialog?): closed it'
            print(f'  REAPER {r["version"]} booted and loaded the plugins in {r["secs"]} s; {q}')
            for st, what, *rest in r['lines']:
                print(f'  {st:4} {what:48} {rest[0] if rest else ""}')
                bad += st != 'OK'
            # two lines (VST3 + CLAP) per plugin; a bundle (wbs-modules) holds several plugins
            if not r.get('complete') or len(r['lines']) != 2 * sum(len(c.get('titles') or [c['title']]) for c in live):
                print('  FAIL the test script did not finish')
                bad += 1
    print('\nALL PASSED' if not bad else f'\n{bad} FAILED')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
