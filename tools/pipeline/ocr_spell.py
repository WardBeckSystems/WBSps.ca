#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Spell-check every OCR page: a corrected copy beside the text as read, never in place of it.

The dictionary is the archive's own clean text (PDF text layers, Word and Office documents: words seen at least 3
times), the system word lists, and the archive's codes (modules, jobs). A word is changed, in this order, only when the
result is a known word: joins (a word the scanner split: "s igna ]" -> "signal", "0 f" -> "of"), look-alikes (1/l/I,
0/o, ]/[/|/!/l, $/s, rn/m, vv/w), and one slip (one letter wrong, missing or extra, in words of 5 letters or more, the
most common candidate). Numbers, codes (M460A, 460-04-023, +8dBm), short capitals and anything not confidently fixed
are left as read.

Reads:   DB tables pages (method 'ocr' to fix; 'text', 'docx', 'office' for the vocabulary), modules, jobs;
         /usr/share/dict/american-english and british-english when installed
Writes:  DB table pages_spell(doc_id, page, text, fixes) (created if missing; rows replaced); nothing with --sample
Status:  active (by hand after an OCR pass; refresh_notes.py and make_io.py read pages_spell)
Rerun:   safe; every OCR page's corrected copy is written again, the OCR text itself is never changed
Needs:   standard library only (the wamerican / wbritish word lists help)

Usage:
    python3 tools/pipeline/ocr_spell.py --help
    python3 tools/pipeline/ocr_spell.py --sample 40    # print 40 corrected lines to check, nothing written
    python3 tools/pipeline/ocr_spell.py [DB_PATH]      # write pages_spell for every OCR page

Tutorial:
    1. After an OCR pass (ocr_media.py), run it with --sample 40 and read the "before -> after" lines.
    2. If the fixes look right, run it without --sample; it reports progress every 2,000 pages.
    3. Then run refresh_notes.py (or run_all.sh) so the corrected text shows beside the OCR in each file's note.

Related: tools/pipeline/ocr_media.py, tools/pipeline/refresh_notes.py, tools/pipeline/make_io.py
"""
import argparse, os, re, sqlite3
from collections import Counter
from itertools import product

HERE = os.path.dirname(os.path.abspath(__file__))
DICTS = ['/usr/share/dict/american-english', '/usr/share/dict/british-english']
LOOK = {'1': 'li', '0': 'o', ']': 'l', '[': 'l', '|': 'l', '!': 'l', '$': 's', 'I': 'l', 'l': 'i'}
TOKEN = re.compile(r'(\W*)(.*?)(\W*)$', re.S)
CODE = re.compile(r'^([A-Z]{1,4}\d[\w\-./]*|[A-Z][A-Za-z]{0,2}\d+[A-Za-z]?|\d[\d\w\-./,:+%]*|[+\-±]?\d.*|[A-Z]{1,3})$')
SHORT = {'of', 'to', 'in', 'on', 'at', 'is', 'it', 'or', 'an', 'as', 'be', 'by', 'no', 'so', 'up', 'we', 'if', 'do'}
WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*[A-Za-z]|[A-Za-z]")


def vocabulary(con):
    freq = Counter()
    for (text,) in con.execute("SELECT text FROM pages WHERE method IN ('text', 'docx', 'office') AND text IS NOT NULL"):
        freq.update(w.lower() for w in WORD.findall(text))
    vocab = {w for w, n in freq.items() if n >= 3 and len(w) > 1}
    clean = Counter(freq)          # how often the archive's own clean text uses a word
    for path in DICTS:
        try:
            for w in open(path, encoding='utf-8', errors='ignore'):
                w = w.strip().lower()
                if w and "'" not in w:
                    vocab.add(w)
                    freq[w] += 1
        except OSError:
            pass
    english = set()
    for path in DICTS:
        try:
            english |= {w.strip().lower() for w in open(path, encoding='utf-8', errors='ignore') if w.strip()}
        except OSError:
            pass
    vocab |= {'a', 'i'}
    for table, col in (('modules', 'code'), ('jobs', 'name')):
        try:
            for (v,) in con.execute(f'SELECT {col} FROM {table}'):
                vocab.update(w.lower() for w in WORD.findall(v or ''))
        except sqlite3.Error:
            pass
    return vocab, freq, clean, english


class Speller:
    def __init__(self, vocab, freq, clean, english):
        self.vocab, self.freq, self.clean, self.english = vocab, freq, clean, english
        self.letters = 'abcdefghijklmnopqrstuvwxyz'

    def known(self, w):
        return w.lower() in self.vocab

    def protected(self, core):
        return not core or CODE.match(core) or self.known(core)

    def lookalikes(self, core):
        """Known words reachable by swapping OCR look-alike characters (and rn->m, vv->w)."""
        base = core.replace('rn', 'm').replace('vv', 'w')
        spots = [i for i, c in enumerate(base) if c in LOOK][:5]
        found = []
        for combo in product(*[(base[i],) + tuple(LOOK[base[i]]) for i in spots]):
            w = list(base)
            for i, c in zip(spots, combo):
                w[i] = c
            w = ''.join(w)
            if w.isalpha() and self.known(w):
                found.append(w)
        return max(found, key=lambda w: self.freq[w.lower()]) if found else None

    def one_slip(self, w):
        lw = w.lower()
        if len(lw) < 5 or not lw.isalpha() or len(set(lw)) < 3:
            return None
        splits = [(lw[:i], lw[i:]) for i in range(len(lw) + 1)]
        cands = {a + b[1:] for a, b in splits if b} | {a + c + b[1:] for a, b in splits if b for c in self.letters} | \
                {a + b[1] + b[0] + b[2:] for a, b in splits if len(b) > 1} | {a + c + b for a, b in splits for c in self.letters}
        good = [c for c in cands if self.clean[c] >= 5 and c in self.english]   # a real word the archive's clean text uses
        return max(good, key=lambda c: self.freq[c]) if good else None

    def fix_word(self, core):
        """The corrected word, or None to leave it."""
        if len(core) == 2 and core[0] == '0' and ('o' + core[1].lower()) in SHORT:
            return 'o' + core[1]       # 0r, 0f, 0n: a zero read for an o
        if self.protected(core):
            return None
        if not any(c.isalpha() for c in core):
            return None   # a number: never changed
        w = self.lookalikes(core)    # look-alikes may fix digits inside a word: a11 -> all, 0r -> or
        if w and (len(w) >= 3 or w.lower() in SHORT):
            return w
        return self.one_slip(core) if core.isalpha() else None

    def joinable(self, parts):
        """Pieces a scanner split from one word: none is a word or code of two letters or more, punctuation only where
        it stands for an l, and the whole has at least as many letters as digits."""
        for p in parts:
            core = p.strip('.,;:!?"()')
            if not core or (len(core) >= 2 and (self.known(core) or CODE.match(core))):
                return False
            if not any(c.isalnum() or c in ']|[' for c in core):
                return False
        whole = ''.join(parts)
        letters, digits = sum(c.isalpha() for c in whole), sum(c.isdigit() for c in whole)
        return letters >= max(1, digits) and len(whole) >= 2

    @staticmethod
    def cased(new, old):
        letters = [c for c in old if c.isalpha()]
        if letters and sum(c.isupper() for c in letters) > len(letters) * .6 and len(letters) > 1:
            return new.upper()
        if old[:1].isupper():
            return new[:1].upper() + new[1:].lower()
        return new.lower()

    def line(self, text):
        toks = text.split(' ')
        out, fixes, i = [], 0, 0
        while i < len(toks):
            done = False
            # joins: up to three pieces the scanner split, when neither piece is a word but the whole is
            for n in (3, 2):
                if i + n > len(toks):
                    continue
                parts = toks[i:i + n]
                if not all(parts) or not self.joinable(parts):
                    continue
                lead = TOKEN.match(parts[0]).group(1)
                tail = TOKEN.match(parts[-1]).group(3)
                core = ''.join(parts)[len(lead):len(''.join(parts)) - len(tail) if tail else None]
                if len(core) < 2:
                    continue
                w = core if self.known(core) and core.isalpha() else self.lookalikes(core)
                if w and ((len(w) >= 3 and w.lower() in self.english) or w.lower() in SHORT):
                    out.append(lead + self.cased(w, core) + tail); fixes += 1; i += n; done = True
                    break
            if done:
                continue
            lead, core, tail = TOKEN.match(toks[i]).groups()
            w = self.fix_word(core)
            if w and w.lower() != core.lower():
                out.append(lead + self.cased(w, core) + tail); fixes += 1
            else:
                out.append(toks[i])
            i += 1
        return ' '.join(out), fixes

    def text(self, text):
        lines, fixes = [], 0
        for ln in text.split('\n'):
            new, f = self.line(ln)
            lines.append(new); fixes += f
        return '\n'.join(lines), fixes


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'), help='the timeline database')
    ap.add_argument('--sample', type=int, default=0, metavar='N', help='print N corrected lines to check, write nothing')
    ap.add_argument('--dry-run', action='store_true', help='the same as --sample 40')
    args = ap.parse_args()
    SAMPLE = args.sample or (40 if args.dry_run else 0)
    con = sqlite3.connect(f'file:{args.db}?mode=ro', uri=True) if SAMPLE else sqlite3.connect(args.db, timeout=60)
    vocab, freq, clean, english = vocabulary(con)
    sp = Speller(vocab, freq, clean, english)
    rows = con.execute("SELECT doc_id, page, text FROM pages WHERE method = 'ocr' AND text IS NOT NULL").fetchall()
    if SAMPLE:
        shown = 0
        for _, _, text in rows[::max(1, len(rows) // 400)]:
            for ln in text.split('\n'):
                new, f = sp.line(ln)
                if f and shown < SAMPLE:
                    print('  ' + ln[:110] + '\n→ ' + new[:110] + '\n'); shown += 1
        return
    con.execute('CREATE TABLE IF NOT EXISTS pages_spell (doc_id INTEGER, page INTEGER, text TEXT, fixes INTEGER, PRIMARY KEY (doc_id, page))')
    total = 0
    for k, (doc, page, text) in enumerate(rows, 1):
        new, f = sp.text(text)
        total += f
        con.execute('INSERT OR REPLACE INTO pages_spell VALUES (?, ?, ?, ?)', (doc, page, new, f))
        if k % 2000 == 0:
            con.commit(); print(f'  {k}/{len(rows)} pages, {total} fixes')
    con.commit()
    print(f'{len(rows)} OCR pages spell-checked: {total} words fixed (vocabulary {len(vocab)} words)')


if __name__ == '__main__':
    main()
