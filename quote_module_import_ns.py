#!/usr/bin/env python3
"""Quote legacy MODULE_IMPORT_NS identifiers without touching comments."""
from pathlib import Path
import argparse
import re
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true", help="write changes; default is dry-run")
args = parser.parse_args()
root = Path.cwd()
pattern = re.compile(rb'^(?P<indent>[ \t]*)MODULE_IMPORT_NS\((?P<ns>[^"\s()]+)\);', re.M)
query = subprocess.check_output([
    "git", "grep", "-z", "-l", "-E", r'MODULE_IMPORT_NS\([^"].*\);', "--", "*.c"
])
files = [Path(item.decode()) for item in query.split(b"\0") if item]
changed = []
total = 0
for relative in files:
    path = root / relative
    original = path.read_bytes()
    updated, count = pattern.subn(
        lambda match: match.group("indent") + b'MODULE_IMPORT_NS("' + match.group("ns") + b'");',
        original,
    )
    if not count:
        continue
    changed.append((str(relative), count))
    total += count
    if args.apply:
        path.write_bytes(updated)

print(f"{'Updated' if args.apply else 'Would update'} {total} imports in {len(changed)} files")
for relative, count in changed[:30]:
    print(f"  {count:2d} {relative}")
if len(changed) > 30:
    print(f"  ... {len(changed) - 30} more files")
if args.apply:
    remaining = subprocess.run([
        "git", "grep", "-l", "-E", r'^[ \t]*MODULE_IMPORT_NS\([^"].*\);', "--", "*.c"
    ], stdout=subprocess.PIPE, check=False).stdout
    if remaining:
        raise SystemExit("unquoted imports remain; review them before building")
