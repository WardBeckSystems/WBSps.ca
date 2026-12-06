"""Minimal .xlsx reader (no openpyxl here): yields (sheet_name, [rows as lists of strings])."""
import html, re, zipfile


def _col(ref):
    n = 0
    for ch in re.match(r'[A-Z]+', ref).group():
        n = n * 26 + ord(ch) - 64
    return n - 1


def read(path):
    z = zipfile.ZipFile(path)
    strings = []
    if 'xl/sharedStrings.xml' in z.namelist():
        x = z.read('xl/sharedStrings.xml').decode('utf-8')
        strings = [html.unescape(''.join(re.findall(r'<t[^>]*>(.*?)</t>', si, re.S)))
                   for si in re.findall(r'<si>(.*?)</si>', x, re.S)]
    wb = z.read('xl/workbook.xml').decode('utf-8')
    rels = z.read('xl/_rels/workbook.xml.rels').decode('utf-8')
    target = {m.group(1): m.group(2) for m in re.finditer(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels)}
    target.update({m.group(2): m.group(1) for m in re.finditer(r'Target="([^"]+)"[^>]*Id="([^"]+)"', rels)})
    for m in re.finditer(r'<sheet [^>]*name="([^"]+)"[^>]*r:id="([^"]+)"', wb):
        name, rid = html.unescape(m.group(1)), m.group(2)
        t = target[rid].lstrip('/')
        t = t if t.startswith('xl/') else 'xl/' + t
        x = z.read(t).decode('utf-8')
        rows = []
        for rm in re.finditer(r'<row [^>]*>(.*?)</row>', x, re.S):
            row = {}
            for c in re.finditer(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)', rm.group(1), re.S):
                ref, attrs, inner = c.groups()
                inner = inner or ''
                v = re.search(r'<v>(.*?)</v>', inner, re.S)
                if 't="s"' in attrs and v:
                    val = strings[int(v.group(1))]
                elif 't="inlineStr"' in attrs:
                    val = html.unescape(''.join(re.findall(r'<t[^>]*>(.*?)</t>', inner, re.S)))
                elif v:
                    val = html.unescape(v.group(1))
                else:
                    continue
                row[_col(ref)] = val.strip()
            if row:
                rows.append([row.get(i, '') for i in range(max(row) + 1)])
        yield name, rows
