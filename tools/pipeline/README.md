# Ward-Beck timeline database

> **The archive online: https://likedotaudio.github.io/WBSps.ca/** (repository: https://github.com/LikeDotAudio/WBSps.ca)

Everything here is rebuilt from `WBSps.env` (never modified) by `run_all.sh`.

## Open
- **`timeline.html`** — the timeline. Open it in a browser. Click an item to see where its date came from and to jump to its folder.
- **`data/`** — the same data as CSV and JSON, for spreadsheets or other tools.
- **`wbs_timeline.db`** — the SQLite database (open with DB Browser for SQLite, `sqlite3`, or Python).

## How items are dated
| Item | Where the year comes from | Confidence |
|---|---|---|
| Job / serial numbers (73065, 76045, 790236 …) | First two digits are the year | certain |
| Later products (openGear, PODs, AMS …) | Rev / © dates in their Word manuals (to 2026) | high |
| Modules | Earliest date printed in their own manuals/drawings: title-block `DATE` fields, `MANUAL ISSUE … 1979`, ©, month + year | high / medium |
| Modules with a job-numbered drawing | Year of that job number | high |
| Modules with no printed date | Earliest job whose drawings reference them ("in use by") | low |
| Undated variants | Earliest dated sibling (M402 ← M402B) | family (estimate) |

PDF "creation dates" (2003–2018) are scan dates, not design dates; they are stored but never used for the timeline.

## Tables (`wbs_timeline.db`)
| Table | One row per |
|---|---|
| `documents` | PDF or image that was read (SHA-256, path, pages, has text layer, PDF creation date) |
| `pages` | page of text, from the PDF text layer (`text`) or OCR (`ocr`) |
| `dates` | date mention: kind, score (3 strong … 1 weak), year, month, raw text and surrounding context |
| `modules` | module or console model: category, chosen year, source, evidence, confidence, all years found |
| `jobs` | job / serial number: year, project name, file count |
| `job_modules` | module referenced by a job (by drawing number such as `463-02-007`, or by code) |
| `files` | file copied into `2026/`: destination, original path, SHA-256, kind, item, year, how the year was decided |
| `blobs` / view `file_history` | every JSON about a file, as a BLOB, in the order it happened: 10 archive catalogue → 20 `.meta.json` → 30 `.exif.json` → 40 `.ocr.json` → 50 manual inventory → 60 read → 70 page text/OCR → 80 dates found → 90 sorted into 2026 |

One file's story: `SELECT seq, stage, source, json(data) FROM file_history WHERE target = 'PUBLIC/…/file.pdf';`

## Scripts (run in this order; `run_all.sh` does 2–7 (plus `extract_docs.py` for Word manuals))
1. `extract_office.py` (WordPerfect, .doc, spreadsheets, web pages, email, text — no OCR) · `ocr_everything.sh` (every image and PDF in WBSps.env on the GPU) · `extract_text.py DB WORKERS [--all] DIR…` / `ocr_media.py` — text layer + EasyOCR (CPU) into `pages`. Scanned module PDFs: first 2 and last 4 pages, or every page with `--all`. Company sort folders: every page and image.
2. `find_dates.py` — finds and scores dates into `dates`.
3. `build.py` — sorts and copies files into `2026/Modules/<CATEGORY>/<Mxxx>/`, `2026/Consoles/<decade>/<job#>/`, `2026/Consoles/Models/`, `2026/ADVERTISEMENTS/`; names them `YEAR - CODE - title`; writes a `.md` note next to every file; fills the tables. Categories follow the folders in `PUBLIC/RAW Photos`.
4. `ingest_json.py` — stores all sidecar JSONs, catalogue records, inventory rows and pipeline steps as ordered blobs.
5. `make_timeline.py` — writes `data/*` and `timeline.html`.
   `make_ad_timeline.py` — writes `2026/ADVERTISEMENTS/index.html`, the ads, brochures and press as a timeline of pictures. Undated (19xx) ads are dated in `ad_dates.json`, each estimate with its evidence (address, phone, event).
6. `refresh_notes.py` — writes every file's full recovered text (page by page, with method) into its `.md` note. Needs only the database and `2026/`; re-run after more OCR.
7. `make_wiki.py` — writes the Markdown wiki: `2026/Home.md` and `2026/PAGES/*.md` (one page per device, job, year, category/series). It also stores each device's name in `modules.name` (manual covers, opening headings, front panels and title blocks; a product variant with none takes its family's); `data/names.json` holds names read by eye where no text layer has them.

OCR runs use the venv at `public/extractors/ocr_tool/venv` (`…/venv/bin/python extract_text.py …`). The GTX 1060 is too old for the installed PyTorch build, so OCR runs on the CPU.
