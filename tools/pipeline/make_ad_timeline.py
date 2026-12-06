"""Write 2026/ADVERTISEMENTS/index.html: the ads, brochures and press as a timeline of pictures, oldest first.

Years come from the file name (build.py) or, for the 19xx files, from ad_dates.json, which also gives headlines and says why
each estimate was made (addresses, phone numbers, events in the copy). A brochure or magazine is one entry with its pages.
Pictures are 560 px copies in _previews/ADVERTISEMENTS/ (rebuilt only when stale); clicking one opens the page at full size
with previous / next and a ribbon of every page on the timeline.

usage: python3 -I make_ad_timeline.py ROOT_2026
"""
import html, json, multiprocessing, os, re, sys
from urllib.parse import quote

ROOT = os.path.abspath(sys.argv[1])
HERE = os.path.dirname(os.path.abspath(__file__))
ADS = os.path.join(ROOT, 'ADVERTISEMENTS')
PREV = os.path.join(ROOT, '_previews', 'ADVERTISEMENTS')
IMG = ('.jpg', '.jpeg', '.png')
CFG = json.load(open(os.path.join(HERE, 'ad_dates.json'), encoding='utf-8'))
FILES = {k.lower(): v for k, v in CFG['files'].items()}
KIND = {'PRESS': 'press', 'NAB photos': 'show', 'WBS ADS TO BE STICHED': 'pieces'}   # other folders are brochures
KIND_NAME = {'ad': 'Advertisement', 'brochure': 'Brochure', 'press': 'Press', 'show': 'Trade show', 'pieces': 'Ads in pieces'}


def wy(y, est=False):
    return ('c. ' if est else '') + f'{y}|{y - 1967}'


def natural(n):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r'(\d+)', n)]


def thumb(args):
    src, dst = args
    try:
        if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
            return
        from PIL import Image
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with Image.open(src) as im:
            im.draft('RGB', (1120, 1120))
            im = im.convert('RGB')
            im.thumbnail((560, 720))
            im.save(dst, 'JPEG', quality=78)
    except Exception as e:
        print('thumbnail failed:', src, e)


def ocr(rel):   # the first quoted line of the note is the recovered text in one paragraph
    try:
        for line in open(os.path.join(ROOT, rel + '.md'), encoding='utf-8'):
            if line.startswith('> '):
                return line[2:].strip()
    except OSError:
        pass
    return ''


def info(name):   # the ad_dates.json entry whose key ends this file name
    low = name.lower()
    return next((v for k, v in FILES.items() if low.endswith(k)), {})


def title_of(name):
    t = re.sub(r'^(\d{4}|19xx) - ', '', os.path.splitext(name)[0])
    t = re.sub(r'(?i)^(PRICE LIST|AD) - ', '', t)
    t = re.sub(r'(?i)^wbsps - (ad|promo) - ', '', t).replace('_', '’')
    return t[:1].upper() + t[1:]


def main():
    pages = []
    for d, dirs, fs in os.walk(ADS):
        dirs[:] = [x for x in dirs if not x.startswith(('.', '_'))]
        for f in fs:
            if f.lower().endswith(IMG):
                rel = os.path.relpath(os.path.join(d, f), ROOT).replace(os.sep, '/')
                folder = os.path.relpath(d, ADS).replace(os.sep, '/')
                m = re.match(r'(\d{4}) - ', f)
                i = info(f)
                y, est = (int(m.group(1)), False) if m else (i.get('year'), i.get('est', False))
                pages.append({'rel': rel, 'folder': '' if folder == '.' else folder, 'name': f, 'year': y, 'est': bool(est),
                              'title': i.get('title') or title_of(f), 'why': i.get('why', ''), 'text': ocr(rel),
                              'thumb': '_previews/' + rel + '.jpg'})
    with multiprocessing.Pool(4) as pool:
        pool.map(thumb, [(os.path.join(ROOT, p['rel']), os.path.join(ROOT, p['thumb'])) for p in pages])

    # entries: a loose ad is one entry; a brochure, a magazine issue or a folder of photos is one entry with its pages
    groups, entries = {}, []
    for p in sorted(pages, key=lambda p: natural(p['name'])):
        f = p['folder']
        if not f or (f == 'NAB photos' and p['year']):   # dated NAB pictures stand on their own
            entries.append({'kind': 'ad' if not f else 'show', 'title': p['title'], 'year': p['year'], 'est': p['est'], 'why': p['why'], 'pages': [p]})
            continue
        if f == 'PRESS':
            m = re.search(r' - AD - (.+? \d{4}) - ', p['name'])
            f = 'PRESS/' + (m.group(1) if m else 'other')
        groups.setdefault(f, []).append(p)
    for f, ps in groups.items():
        g = CFG['groups'].get(f, {})
        known = [p['year'] for p in ps if p['year'] and not p['est']]
        y, est = (g['year'], g.get('est', False)) if 'year' in g else ((min(known), False) if known else (None, False))
        entries.append({'kind': KIND.get(f.split('/')[0], 'brochure'), 'title': g.get('title') or title_of(f), 'year': y, 'est': est,
                        'why': g.get('why', ''), 'pages': ps})
    entries.sort(key=lambda e: (e['year'] is None, e['year'] or 0, e['est'], e['kind'] != 'ad', natural(e['title'])))

    flat = []   # every page in timeline order, for the full-size view's previous / next and ribbon
    for n, e in enumerate(entries):
        e['first'] = len(flat)
        for k, p in enumerate(e['pages']):
            flat.append({'e': n, 'f': p['rel'], 't': p['thumb'], 'title': p['title'], 'text': p['text'][:1600],
                         'pg': f'{k + 1} / {len(e["pages"])}' if len(e['pages']) > 1 else ''})

    esc = html.escape

    def render(n, e, side):
        p0, many = e['pages'][0], len(e['pages']) > 1
        date = 'undated' if e['year'] is None else wy(e['year'], e['est'])
        why = f'<span class="why">{"estimated: " if e["est"] else ""}{esc(e["why"])}</span>' if e['why'] else ''
        kind = KIND_NAME[e['kind']] + (f' \u00b7 {len(e["pages"])} pages' if many else '')
        strip = ''
        if many:
            strip = '<div class="mini">' + ''.join(f'<button data-i="{e["first"] + k}" aria-label="page {k + 1}"><img loading="lazy" src="../{quote(p["thumb"])}" alt=""></button>'
                                                   for k, p in enumerate(e['pages'][:12])) + \
                    (f'<span>+{len(e["pages"]) - 12}</span>' if len(e['pages']) > 12 else '') + '</div>'
        text = esc(p0['text'][:220] + ('\u2026' if len(p0['text']) > 220 else '')) if p0['text'] and not many else ''
        return (f'<article class="card {e["kind"]}{" est" if e["est"] else ""} {side}" data-kind="{e["kind"]}">'
                f'<button class="pic{" stack" if many else ""}" data-i="{e["first"]}" aria-label="Open {esc(e["title"])}">'
                f'<img loading="lazy" src="../{quote(p0["thumb"])}" alt="{esc(e["title"])}"></button>'
                f'<div class="cap"><p class="kind">{kind}</p><h3>{esc(e["title"])}</h3><p class="date"><b>{date}</b>{why}</p>'
                f'{f"<p class=ocr>{text}</p>" if text else ""}{strip}'
                f'<p class="links"><a href="../viewer.html?f={quote(p0["rel"])}">viewer</a> \u00b7 <a href="../{quote(p0["rel"])}.md">note</a></p></div></article>')

    body, decade, flip = [], None, 0
    years = {}
    for n, e in enumerate(entries):
        years.setdefault(e['year'], []).append((n, e))
    for y, es in years.items():
        dec = 'Undated' if y is None else f'{y // 10 * 10}s'
        if dec != decade:
            decade = dec
            body.append(f'<h2 class="dec" id="d-{dec}"><span>{dec}</span></h2>')
        if y is None:
            body.append('<div class="undated">' + ''.join(render(n, e, 'r') for n, e in es) + '</div>')
            continue
        cols = ([], [])
        for n, e in es:   # alternate sides, carrying on from the year before
            cols[flip].append(render(n, e, 'lr'[flip]))
            flip = 1 - flip
        body.append(f'<section class="year" id="y{y}"><div class="yr"><span>{wy(y)}</span></div>'
                    f'<div class="col l">{"".join(cols[0])}</div><div class="col r">{"".join(cols[1])}</div></section>')

    decs = [d for d in dict.fromkeys(('Undated' if e['year'] is None else f'{e["year"] // 10 * 10}s') for e in entries)]
    n_est = sum(1 for e in entries if e['est'])
    counts = {k: sum(1 for e in entries if e['kind'] == k) for k in KIND_NAME}
    page = open(os.path.join(HERE, 'ad_timeline_template.html'), encoding='utf-8').read()
    page = (page.replace('{{DECADES}}', ''.join(f'<a href="#d-{d}">{d}</a>' for d in decs))
                .replace('{{FILTERS}}', ''.join(f'<label><input type="checkbox" checked value="{k}"> {v} ({counts[k]})</label>' for k, v in KIND_NAME.items() if counts[k]))
                .replace('{{LEDE}}', f'{len(entries)} entries, {len(pages)} pictures, from {wy(min(e["year"] for e in entries if e["year"]))} to '
                                     f'{wy(max(e["year"] for e in entries if e["year"]))}. {n_est} dates are estimates (dashed): the reason is under each one.')
                .replace('{{BODY}}', '\n'.join(body))
                .replace('/*DATA*/null', json.dumps(flat, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')))
    with open(os.path.join(ADS, 'index.html'), 'w', encoding='utf-8') as fh:
        fh.write(page)
    print(f'ADVERTISEMENTS/index.html: {len(entries)} entries, {len(pages)} pictures ({n_est} estimated)')


if __name__ == '__main__':
    main()
