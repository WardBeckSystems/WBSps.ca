"""The binder spines: every Ward-Beck job binder photographed on the shelf, its spine read and written into the file name
("860401 - RNZ WELLINGTON - R1400 RADIO CONSOLE (02).jpg", in WBSps.env/Binder Spines), added to the project list.

For each job number on a spine (a spine can name two: "890220 & 890221"):
  jobs     the job gets the spine's words as its name (the customer and what was built: what Ward-Beck called it), and
           its year from the job number (86xxxx → 1986) when it has none; a job not yet known is added. So it is on
           the timeline, in the index and has its wiki page.
  files    the photos are filed (copied: WBSps.env stays as it is) into the job's folder under Consoles/<decade>/, named
           "<year> - <job> - Binder spine - <words> (n).jpg" with a note each, as files of that job.
  models   the console or system the spine names (R1000, MicroCOM II, MiniCOM, Renaissance …) is linked to the job.
Spines that could not be read ("Unreadable spine", the logo close-up) are filed under Consoles/Binder spines.
Run right after build.py (it rebuilds the jobs and files tables) on every rebuild.

usage: python3 -I make_binders.py ARCHIVE_DIR ROOT_2026 DB_PATH
"""
import hashlib, os, re, shutil, sqlite3, sys

ARCHIVE, ROOT, DB = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3]
SRC = os.path.join(ARCHIVE, 'Binder Spines')
NAME = re.compile(r'^(?P<jobs>\d{6}(?:\s*(?:&|and|,)\s*\d{6})*)\s+-\s+(?P<words>.+?)(?:\s+\((?P<n>[^)]*)\))?$')
# what the spines call the products (matched to the archive's console / product models)
SYSTEMS = [(r'\bR\s?(\d{3,4})\b', lambda m: f'R{m.group(1)}'), (r'MICRO\s?COM\s?II|MicroCOM II', 'MicroCOM II'),
           (r'MICRO\s?COM|MicroCOM', 'microCOM'), (r'MINI\s?COM|MiniCOM', 'MiniCOM'),
           (r'RENAISSANCE\s+MK\s?II', 'Renaissance MKII'), (r'RENAISSANCE\s+MK\s?I\b', 'Renaissance MKI'), (r'RENAISSANCE', 'Renaissance')]


def year_of(job):
    y = 1900 + int(job[:2])
    return y if 1967 <= y <= 1999 else (2000 + int(job[:2]) if int(job[:2]) < 30 else None)


def decade_dir(y):
    d = y // 10 * 10
    return f'{d}-{d + 9}'


def main():
    if not os.path.isdir(SRC):
        print('no Binder Spines folder')
        return
    con = sqlite3.connect(DB, timeout=120)
    jobs = {j: (y, n, f) for j, y, n, f in con.execute('SELECT job, year, name, files FROM jobs')}
    models = {c for c, in con.execute('SELECT code FROM modules')}
    lower = {c.lower(): c for c in models}
    have = {d for d, in con.execute('SELECT dest FROM files')}
    added = named = filed = 0
    for f in sorted(os.listdir(SRC)):
        p = os.path.join(SRC, f)
        if not os.path.isfile(p) or not f.lower().endswith(('.jpg', '.jpeg', '.png')):
            continue
        stem = os.path.splitext(f)[0]
        m = NAME.match(stem)
        data = open(p, 'rb').read()
        sha = hashlib.sha256(data).hexdigest()
        if not m:   # unreadable spines, the logo
            dest = f'Consoles/Binder spines/{f}'
            job_list, words, year = [], stem, None
        else:
            job_list = re.findall(r'\d{6}', m.group('jobs'))
            words = re.sub(r'\s+', ' ', m.group('words')).strip(' -')
            year = year_of(job_list[0])
            n = m.group('n')
            first = job_list[0]
            dec = os.path.join(ROOT, 'Consoles', decade_dir(year)) if year else os.path.join(ROOT, 'Consoles', 'Binder spines')
            existing = next((d for d in (os.listdir(dec) if os.path.isdir(dec) else []) if d.startswith(first)), None)
            safe = re.sub(r'[^\w .&+,()-]+', '_', words)[:80]
            folder = existing or f'{first} - {safe}'
            rel_dir = os.path.relpath(os.path.join(dec, folder), ROOT).replace(os.sep, '/')
            name = f'{year or "19xx"} - {" & ".join(job_list)} - Binder spine - {words[:90]}{f" ({n})" if n else ""}.jpg'
            dest = rel_dir + '/' + re.sub(r'[\\/:*?"<>|]', '_', name)
        full = os.path.join(ROOT, dest)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        if not os.path.exists(full):
            open(full, 'wb').write(data)
        src_rel = os.path.relpath(p, ARCHIVE)
        if not os.path.exists(full + '.md'):
            lines = [f'# {os.path.basename(dest)}', '']
            if job_list:
                lines += [' · '.join(f'Wiki page: [Job-{j}](../../../PAGES/Job-{j}.md)' for j in job_list), '',
                          f'- **Year:** {year} (job number)', f'- **Job / serial number:** {", ".join(job_list)}',
                          f'- **On the spine:** {words}', '- **What it is:** a photograph of the job\'s binder on the shelf']
            lines += ['', f'- **Original file:** `WBSps.env/{src_rel}`', f'- **SHA-256:** `{sha}`', f'- **Size:** {len(data):,} bytes']
            open(full + '.md', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
        if dest not in have:
            con.execute('INSERT OR REPLACE INTO files VALUES (?,?,?,?,?,?,?,?)',
                        (dest, src_rel, sha, 'job' if job_list else 'doc', ','.join(job_list), year, 'job number' if year else None, words if job_list else ''))
            have.add(dest)
            filed += 1
        for j in job_list:
            y0, n0, f0 = jobs.get(j, (None, None, 0))
            if j not in jobs:
                added += 1
            named += (n0 or '') != words
            jobs[j] = (y0 or year_of(j), words, (f0 or 0) + 1)
            con.execute('INSERT OR REPLACE INTO jobs VALUES (?,?,?,?)', (j, jobs[j][0], words, jobs[j][2]))
            for pat, code in SYSTEMS:   # the system it names, when the archive has it as a model
                mm = re.search(pat, words, re.I)
                if mm:
                    c = code(mm) if callable(code) else code
                    c = c if c in models else lower.get(c.lower())
                    if c:
                        con.execute('INSERT OR IGNORE INTO job_modules VALUES (?,?)', (j, c))
                    break
    con.commit()
    print(f'binder spines: {filed} photos filed, {added} jobs added to the project list, {named} named from their spine')


if __name__ == '__main__':
    main()
