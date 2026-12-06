"""Read the text of every Word (.docx) document in the archive into the timeline database.

One `pages` row per document (method 'docx'). The document's own created/modified dates from
docProps/core.xml are kept in documents.pdf_creation_date as "created=… modified=…".
Resumable (documents already stored by SHA-256 are skipped).

usage: python3 extract_docs.py ARCHIVE_DIR DB_PATH
"""
import hashlib, html, os, re, sqlite3, sys, zipfile

ARCHIVE, DB = sys.argv[1], sys.argv[2]
SKIP = re.compile(r'/forum/|/attachments/|/gallery|/compiled/', re.I)


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def docx_text(path):
    z = zipfile.ZipFile(path)
    parts = [n for n in z.namelist() if re.match(r'word/(document|header\d*|footer\d*)\.xml$', n)]
    text = []
    for n in sorted(parts, key=lambda n: n != 'word/document.xml'):
        x = z.read(n).decode('utf-8', 'replace')
        x = re.sub(r'</w:p>|<w:br/>|<w:tab/>', '\n', x)
        text.append(html.unescape(re.sub(r'<[^>]+>', '', x)))
    meta = ''
    if 'docProps/core.xml' in z.namelist():
        core = z.read('docProps/core.xml').decode('utf-8', 'replace')
        got = {k: v for k, v in re.findall(r'<dcterms:(created|modified)[^>]*>([^<]*)<', core)}
        meta = ' '.join(f'{k}={v}' for k, v in sorted(got.items()))
    return '\n'.join(text), meta


def main():
    con = sqlite3.connect(DB)
    n = 0
    for root, _, files in os.walk(ARCHIVE):
        if SKIP.search('/' + os.path.relpath(root, ARCHIVE) + '/'):
            continue
        for fn in files:
            if not fn.lower().endswith('.docx') or fn.startswith('~$'):
                continue
            path = os.path.join(root, fn)
            h = sha(path)
            if con.execute('SELECT 1 FROM documents WHERE sha256=?', (h,)).fetchone():
                continue
            try:
                text, meta = docx_text(path)
            except (zipfile.BadZipFile, KeyError) as e:
                text, meta = f'[unreadable: {e}]', ''
            cur = con.execute('INSERT INTO documents (sha256, path, code, category, pages, has_text_layer, '
                              'pdf_creation_date) VALUES (?,?,?,?,?,?,?)',
                              (h, os.path.relpath(path, ARCHIVE), '', 'docx', 1, 1, meta))
            con.execute('INSERT INTO pages VALUES (?,?,?,?)', (cur.lastrowid, 1, 'docx', text))
            n += 1
    con.commit()
    print(n, 'Word documents read')


if __name__ == '__main__':
    main()
