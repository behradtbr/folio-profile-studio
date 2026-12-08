"""Transactionally consistent SQLite backup including photo blobs."""
import argparse
import sqlite3
from pathlib import Path

parser=argparse.ArgumentParser()
parser.add_argument('source',type=Path)
parser.add_argument('destination',type=Path)
args=parser.parse_args()
if not args.source.is_file():parser.error('Source database does not exist')
if args.destination.exists():parser.error('Destination already exists; choose a new filename')
args.destination.parent.mkdir(parents=True,exist_ok=True)
with sqlite3.connect(f'file:{args.source.resolve()}?mode=ro',uri=True) as source:
    with sqlite3.connect(args.destination) as destination:
        source.backup(destination)
        if destination.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise RuntimeError('Backup integrity check failed')
print('Backup created and integrity checked.')
