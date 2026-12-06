#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Merge the split Google Drive download folders (WBSps.ca-20260906T145600Z-1-*) into one WBSps.ca folder.

Google Drive delivered the archive as 35 zip parts, each unpacked into its own WBSps.ca-20260906T145600Z-1-NNN folder.
This walks each part (its inner WBSps.ca/ folder when it has one) and moves every file into the same relative path
under WBSps.ca/. When the file is already there the bigger copy wins: a bigger incoming file replaces it, otherwise
the incoming one is deleted. Each part folder is removed once merged.

Reads:   <repo root>/WBSps.ca-20260906T145600Z-1-*/ (the unpacked Drive parts; none are left now)
Writes:  <repo root>/WBSps.ca/ (the merged tree); deletes the merged part folders and the smaller duplicates
Status:  one-off (done 2026-11-18: the 35 parts of the 2026-09-06 Drive takeout merged into one archive folder;
         moved from the archive root to tools/ 2026-12-06)
Rerun:   harmless with no part folders present (it finds none and stops); with parts present it MOVES and DELETES files
         (smaller duplicates are unlinked, not sent to the Trash), so run --dry-run first
Needs:   standard library

Usage:
    python3 tools/merge_folders.py --help
    python3 tools/merge_folders.py --dry-run          # parts found and what each file would do; nothing written
    python3 tools/merge_folders.py                    # merge every part into WBSps.ca/ and remove the parts

Tutorial:
    1. Only for a new Drive takeout that arrives split: unpack every zip part beside the repo root, keeping the
       WBSps.ca-<timestamp>-1-NNN folder names, and set --pattern if the timestamp differs.
    2. Run --dry-run: "move" files are new, "replace" a smaller copy, "drop" an incoming copy that is not bigger.
    3. Run it, then check the counts it prints. RULEBOOK 5.2 says duplicates go to the Trash: this script predates
       that rule and deletes them, so keep the zips until the merge is checked.

Related: tools/apply_audit.py, tools/audit_images.py
"""
import argparse
import os
import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent   # the repo root (this script: tools/)
TARGET_DIR = BASE_DIR / 'WBSps.ca'
PATTERN = 'WBSps.ca-20260906T145600Z-1-*'


def merge_directories(pattern=PATTERN, dry_run=False):
    split_dirs = sorted(BASE_DIR.glob(pattern))
    print(f'Found {len(split_dirs)} split folders to merge into {TARGET_DIR.name}...')
    if not split_dirs:
        return
    if not dry_run:
        TARGET_DIR.mkdir(exist_ok=True)

    moved_files = 0
    skipped_files = 0
    merged_dirs = 0

    for idx, s_path in enumerate(split_dirs, 1):
        source_sub = s_path / 'WBSps.ca'
        # merge from the inner WBSps.ca folder when there is one, else from the part folder itself
        src_root = source_sub if source_sub.exists() else s_path
        print(f'[{idx}/{len(split_dirs)}] Merging: {s_path.name}...')

        for root, _dirs, files in os.walk(src_root):
            rel_path = Path(root).relative_to(src_root)
            dest_dir = TARGET_DIR / rel_path
            if not dry_run:
                dest_dir.mkdir(parents=True, exist_ok=True)

            for f in files:
                src_file = Path(root) / f
                dest_file = dest_dir / f
                if not dest_file.exists():
                    action = 'move'
                elif src_file.stat().st_size > dest_file.stat().st_size:
                    action = 'replace'   # the bigger copy wins
                else:
                    action = 'drop'
                if dry_run:
                    print(f'  {action:7} {rel_path / f}')
                elif action == 'drop':
                    src_file.unlink()
                else:
                    shutil.move(str(src_file), str(dest_file))
                if action == 'drop':
                    skipped_files += 1
                else:
                    moved_files += 1

        merged_dirs += 1
        if not dry_run:
            shutil.rmtree(s_path, ignore_errors=True)   # the part folder, now empty

    print('\n=======================================================')
    print(f" {'Would merge' if dry_run else 'Successfully merged'} {merged_dirs} split directories!")
    print(f'   • Total Files Moved/Merged : {moved_files}')
    print(f'   • Duplicate Files Handled  : {skipped_files}')
    print(f'   • Destination Master Path  : {TARGET_DIR}')
    print('=======================================================\n')


def main():
    ap = argparse.ArgumentParser(description='Merge split Google Drive download folders into WBSps.ca/.')
    ap.add_argument('--dry-run', action='store_true', help='print what each file would do, change nothing')
    ap.add_argument('--pattern', default=PATTERN, help=f'part folder names beside the repo root (default {PATTERN})')
    a = ap.parse_args()
    merge_directories(a.pattern, a.dry_run)


if __name__ == '__main__':
    main()
