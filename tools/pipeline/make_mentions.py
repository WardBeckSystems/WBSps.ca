"""Modules named inside other files: a drawing, scan or manual page whose text names a module that is not its own.

Table mentions(sha256, page, code, owner): the file's pages mention module `code`; owner is the folder it is filed in
(blank when unfiled).
Table connected(job, code, dest, page): a job's / console's own drawing or document names the module, so the console
uses it; these are also added to job_modules. Used for "shown in other drawings" on device pages and for the viewer's hover links.

usage: python3 make_mentions.py DB_PATH
"""
import re, sqlite3, sys
from collections import defaultdict

DB = sys.argv[1]
CODE = re.compile(r'(?<![A-Z0-9])(R?M\s?[0-9OIl]{3,4}[A-Z]{0,2})(?![a-z0-9])')


def canon(t):
    t = t.replace(' ', '').upper()
    head, num = ('RM', t[2:]) if t.startswith('RM') else ('M', t[1:])
    m = re.match(r'[0-9OIL]+', num)
    if not m:
        return ''
    digits = m.group(0)
    return head + digits.translate(str.maketrans('OIL', '011')) + num[len(digits):]


def main():
    con = sqlite3.connect(DB, timeout=120)
    known = {c for (c,) in con.execute('SELECT code FROM modules')}
    owners = defaultdict(set)
    for dest, h in con.execute('SELECT dest, sha256 FROM files'):
        p = dest.split('/')
        if len(p) > 3:
            owners[h].add(p[2])
    rows = set()
    for h, page, text in con.execute('SELECT d.sha256, p.page, p.text FROM pages p JOIN documents d ON d.id = p.doc_id'):
        for m in CODE.finditer(text or ''):
            c = canon(m.group(1))
            if c not in known:
                c = re.sub(r'[A-Z]+$', '', c)   # M466A not a module of its own: M466
            if c in known and c not in owners.get(h, ()):
                rows.add((h, page, c, ','.join(sorted(owners.get(h, ())))))
    con.executescript('DROP TABLE IF EXISTS mentions; CREATE TABLE mentions (sha256 TEXT, page INTEGER, code TEXT, owner TEXT);')
    con.executemany('INSERT INTO mentions VALUES (?,?,?,?)', sorted(rows))
    # a console drawing that names M470A: the job uses an M470A
    files_of = defaultdict(list)
    for dest, h, kind, item in con.execute("SELECT dest, sha256, kind, item FROM files WHERE kind IN ('job', 'console')"):
        files_of[h].append((dest, kind, item))
    con.executescript('DROP TABLE IF EXISTS connected; CREATE TABLE connected (job TEXT, code TEXT, dest TEXT, page INTEGER);')
    links = set()
    for h, page, code, _ in rows:
        for dest, kind, item in files_of.get(h, []):
            p = dest.split('/')
            owner = item if kind == 'job' else (p[2] if p[:2] == ['Consoles', 'Models'] and len(p) > 3 else item)
            for job in (owner or '').replace(' ', '').split(','):
                if job:
                    links.add((job, code, dest, page))
    con.executemany('INSERT INTO connected VALUES (?,?,?,?)', sorted(links))
    con.executemany('INSERT OR IGNORE INTO job_modules VALUES (?,?)', sorted({(j, c) for j, c, _, _ in links}))
    con.commit()
    print(con.execute('SELECT COUNT(DISTINCT job), COUNT(DISTINCT code), COUNT(*) FROM connected').fetchone(),
          'consoles/jobs → modules named in their drawings (jobs, modules, links)')
    n, f, c = con.execute('SELECT COUNT(*), COUNT(DISTINCT sha256), COUNT(DISTINCT code) FROM mentions').fetchone()
    print(f'{n} mentions of {c} modules on pages of {f} files that are not their own')


if __name__ == '__main__':
    main()
