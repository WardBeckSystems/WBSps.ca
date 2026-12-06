"""Read the title blocks of turned drawings again, the right way up.

The first title-block pass read every scan as it lay, so a drawing on its side or upside down gave nonsense
("OOSL OOVL OOSL", "SUAAVJ LNDNI GNNDOW"). For every drawing the rotation audit says to turn, this turns the sheet
upright, reads its title-block corner as title_blocks.py does, and replaces its tb_ocr text. Then
`title_blocks.py parse` and the next build name the file from what the drawing really says.

usage: OCR_GPU=1 <ocr venv python> reread_turned.py DB_PATH ROOT_2026
"""
import os, sqlite3, sys, tempfile

DB, ROOT = sys.argv[1], os.path.abspath(sys.argv[2])


def corner_text(reader, path, deg):
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(path)
    im.draft('L', (4000, 4000))
    im = ImageOps.exif_transpose(im).convert('L').rotate(deg, expand=True)
    w, h = im.size
    if h > w:   # still portrait when upright: the title block is at the foot of the sheet
        boxes = [im.crop((0, int(h * 0.62), w, h))]
    else:       # landscape: Ward-Beck's title block sits bottom right
        boxes = [im.crop((int(w * 0.48), int(h * 0.66), w, h))]
    lines = []
    with tempfile.TemporaryDirectory() as tmp:
        for n, c in enumerate(boxes):
            c.thumbnail((1800, 1800))
            if c.width < 900:
                c = c.resize((c.width * 2, c.height * 2))
            p = os.path.join(tmp, f'{n}.png')
            c.save(p)
            lines += reader.readtext(p, detail=0, paragraph=False)
    return '\n'.join(lines)


def main():
    con = sqlite3.connect(DB, timeout=120)
    con.execute('CREATE TABLE IF NOT EXISTS tb_reread (sha256 TEXT PRIMARY KEY, rotate INTEGER)')
    con.execute('CREATE TABLE IF NOT EXISTS tb_ocr (sha256 TEXT PRIMARY KEY, path TEXT, text TEXT)')
    done = dict(con.execute('SELECT sha256, rotate FROM tb_reread'))
    dest_of = {}
    for d, h in con.execute('SELECT dest, sha256 FROM files'):
        dest_of.setdefault(h, d)
    todo = [(h, r) for h, r in con.execute("SELECT sha256, rotate FROM rotation_audit WHERE verdict LIKE 'rotate %'")
            if done.get(h) != r and h in dest_of and os.path.exists(os.path.join(ROOT, dest_of[h]))]
    print(f'{len(todo)} turned drawings to read again upright', flush=True)
    if not todo:
        return
    import easyocr
    reader = easyocr.Reader(['en'], gpu=os.environ.get('OCR_GPU') == '1', verbose=False)
    for i, (h, deg) in enumerate(todo, 1):
        dest = dest_of[h]
        try:
            text = corner_text(reader, os.path.join(ROOT, dest), deg)
        except Exception as e:
            print('skip', dest, e, flush=True)
            continue
        con.execute('INSERT OR REPLACE INTO tb_ocr VALUES (?,?,?)', (h, dest, text))
        con.execute('INSERT OR REPLACE INTO tb_reread VALUES (?,?)', (h, deg))
        if i % 25 == 0 or i == len(todo):
            con.commit()
            print(f'read upright {i}/{len(todo)}', flush=True)
    con.commit()


if __name__ == '__main__':
    main()
