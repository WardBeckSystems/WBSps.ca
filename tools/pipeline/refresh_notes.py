"""Put the full recovered text of each file into its .md note (section "## Full text").
OCR pages that ocr_spell.py corrected show the spell-checked text, with the text as read folded beneath it.

Uses only the database and 2026/ (not WBSps.env). Re-runnable: the section is replaced, never duplicated.
Pages are listed in order, marked with how the text was obtained (PDF text layer, Word, or OCR).

usage: python3 refresh_notes.py DB_PATH ROOT_2026
"""
import os, sqlite3, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from module_layout import note_for   # module files: note in <M>/OCR/, files in kind folders; elsewhere beside the file

DB, ROOT = sys.argv[1], sys.argv[2]
MARK = '\n## Full text\n'
METHOD = {'text': 'PDF text layer', 'docx': 'Word document', 'ocr': 'OCR'}


def main():
    con = sqlite3.connect(DB)
    spell = {}   # ocr_spell.py: the OCR spell-checked, beside the text as read
    if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'pages_spell'").fetchone():
        spell = {(d, pg): (t, n) for d, pg, t, n in con.execute('SELECT doc_id, page, text, fixes FROM pages_spell')}
    pages_of = {}
    for h, pages, doc, page, method, text in con.execute(
            'SELECT d.sha256, d.pages, p.doc_id, p.page, p.method, p.text FROM pages p JOIN documents d ON d.id = p.doc_id '
            'ORDER BY d.sha256, p.page'):
        pages_of.setdefault(h, (pages, []))[1].append((page, method, text or '', spell.get((doc, page))))
    done = partial = 0
    for dest, h in con.execute('SELECT dest, sha256 FROM files').fetchall():
        note = note_for(os.path.join(ROOT, dest))
        if h not in pages_of or not os.path.exists(note):
            continue
        total, pages = pages_of[h]
        with open(note, encoding='utf-8') as f:
            body = f.read().split(MARK)[0].rstrip('\n')
        have = len(pages)
        lines = [MARK.strip(), '']
        if total and have < total:
            lines += [f'_Text recovered for {have} of {total} pages so far._', '']
            partial += 1
        for page, method, text, fixed in pages:
            if fixed and fixed[1]:
                lines += [f'### Page {page} (OCR, spell-checked: {fixed[1]} words corrected)', '', '```text', fixed[0].strip(), '```', '',
                          '<details><summary>As read by the OCR</summary>', '', '```text', text.strip(), '```', '', '</details>', '']
            else:
                lines += [f'### Page {page} ({METHOD.get(method, method)})', '', '```text', text.strip() or '(no text found)', '```', '']
        with open(note, 'w', encoding='utf-8') as f:
            f.write(body + '\n\n' + '\n'.join(lines))
        done += 1
    print(f'{done} notes now carry their full text ({partial} still partial)')


if __name__ == '__main__':
    main()
