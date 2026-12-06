"""Read the text of every non-PDF document in the archive into the timeline database (no OCR needed).

  WordPerfect .wp/.wpd, Word .doc, .rtf, Excel .xls  -> text via LibreOffice (headless, batched)
  .xlsx                                               -> all sheets via xlsx_read
  .txt/.csv                                           -> as is;  .htm/.html -> tags stripped;  .eml -> headers + body
One `pages` row per file (method 'office'); identical files are read once. Resumable.

usage: python3 extract_office.py ARCHIVE_DIR DB_PATH   (also run on timelines/data/unzipped)
"""
import email, hashlib, html, os, re, shutil, sqlite3, subprocess, sys, tempfile
from email import policy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xlsx_read

ARCHIVE, DB = sys.argv[1], sys.argv[2]
SKIP = re.compile(r'/forum/|/attachments/|/gallery|/compiled/', re.I)
LO = {'.wp', '.wpd', '.doc', '.rtf', '.xls'}
# plain text, plus engineering text files: PIC/8051 assembler, listings, configs, netlists, reports, BASIC/C source
CODE = {'.asm', '.lst', '.inf', '.bat', '.cfg', '.c', '.h', '.bas', '.err', '.src', '.inc', '.net', '.rep', '.log', '.doc_', '.pic'}
MARKUP = {'.svg', '.xml'}
DIRECT = {'.txt', '.csv', '.htm', '.html', '.eml', '.xlsx', '.md'} | CODE | MARKUP   # .md: notes written beside archive files


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def read_text(path):
    raw = open(path, 'rb').read()
    for enc in ('utf-8', 'cp1252', 'latin-1'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode('latin-1', 'replace')


def direct(path, ext):
    if ext in ('.txt', '.csv', '.md') or ext in CODE:
        t = read_text(path)
        return t if sum(c.isprintable() or c in '\r\n\t' for c in t[:2000]) > 0.9 * len(t[:2000]) else ''   # skip binary
    if ext in MARKUP:   # SVG labels, XML data: the text between tags
        return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', read_text(path)))).strip()
    if ext in ('.htm', '.html'):
        t = re.sub(r'(?is)<(script|style).*?</\1>', ' ', read_text(path))
        t = re.sub(r'(?i)<br\s*/?>|</p>|</tr>|</h\d>|</li>', '\n', t)
        return re.sub(r'[ \t]+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t)))
    if ext == '.eml':
        m = email.message_from_bytes(open(path, 'rb').read(), policy=policy.default)
        body = m.get_body(preferencelist=('plain', 'html'))
        text = body.get_content() if body else ''
        if body and body.get_content_type() == 'text/html':
            text = html.unescape(re.sub(r'<[^>]+>', ' ', text))
        return '\n'.join(f'{k}: {m.get(k, "")}' for k in ('From', 'To', 'Date', 'Subject')) + '\n\n' + text
    if ext == '.xlsx':
        return '\n\n'.join(f'## {name}\n' + '\n'.join(' | '.join(r) for r in rows) for name, rows in xlsx_read.read(path))
    return ''


def libreoffice(batch):
    """batch: [(path, ext)] -> {path: text}; WordPerfect needs a .wpd name, spreadsheets go to csv."""
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        names = {}
        for n, (p, ext) in enumerate(batch):
            name = f'f{n}' + ('.wpd' if ext == '.wp' else ext)
            shutil.copy(p, os.path.join(tmp, name))
            names[f'f{n}'] = (p, ext)
        docs = [os.path.join(tmp, f) for f in os.listdir(tmp) if not f.endswith('.xls')]
        sheets = [os.path.join(tmp, f) for f in os.listdir(tmp) if f.endswith('.xls')]
        if docs:
            subprocess.run(['libreoffice', '--headless', '--convert-to', 'txt:Text', '--outdir', os.path.join(tmp, 'o')] + docs,
                           capture_output=True, timeout=1800)
        if sheets:
            subprocess.run(['libreoffice', '--headless', '--convert-to', 'csv', '--outdir', os.path.join(tmp, 'o')] + sheets,
                           capture_output=True, timeout=1800)
        for stem, (p, ext) in names.items():
            for suffix in ('.txt', '.csv'):
                f = os.path.join(tmp, 'o', stem + suffix)
                if os.path.exists(f):
                    out[p] = read_text(f)
    return out


def main():
    con = sqlite3.connect(DB, timeout=60)
    todo_lo, n = [], 0
    meta = {}
    for root, _, files in os.walk(ARCHIVE):
        if SKIP.search('/' + os.path.relpath(root, ARCHIVE) + '/'):
            continue
        for fn in files:
            ext = os.path.splitext(fn)[1].lower()
            if ext not in LO and ext not in DIRECT:
                continue
            p = os.path.join(root, fn)
            h = sha(p)
            if h in meta or con.execute('SELECT 1 FROM documents WHERE sha256=?', (h,)).fetchone():
                continue
            meta[h] = (p, ext)
    store = []
    for h, (p, ext) in meta.items():
        if ext in DIRECT:
            try:
                store.append((h, p, direct(p, ext)))
            except Exception as e:
                store.append((h, p, f'[unreadable: {e}]'))
        else:
            todo_lo.append((h, p, ext))
    for i in range(0, len(todo_lo), 40):
        chunk = todo_lo[i:i + 40]
        texts = libreoffice([(p, ext) for _, p, ext in chunk])
        store += [(h, p, texts.get(p, '[LibreOffice could not read this file]')) for h, p, _ in chunk]
    for h, p, text in store:
        con.execute('INSERT OR IGNORE INTO documents (sha256, path, code, category, pages, has_text_layer, pdf_creation_date) '
                    'VALUES (?,?,?,?,?,?,?)', (h, os.path.relpath(p, ARCHIVE), '', 'office', 1, 1, ''))
        doc_id = con.execute('SELECT id FROM documents WHERE sha256=?', (h,)).fetchone()[0]
        con.execute('INSERT OR REPLACE INTO pages VALUES (?,?,?,?)', (doc_id, 1, 'office', text))
        n += 1
    con.commit()
    print(f'{n} documents read ({len(todo_lo)} through LibreOffice)')


if __name__ == '__main__':
    main()
