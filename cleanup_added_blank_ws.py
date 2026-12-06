#!/usr/bin/env python3
"""Remove only newly added whitespace-only lines reported by git diff --check."""
from pathlib import Path
import re
import subprocess

report = subprocess.run(["git", "diff", "--check"], stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, check=False).stdout.decode("utf-8", "surrogateescape")
lines = report.splitlines()
targets = {}
for index, line in enumerate(lines[:-1]):
    match = re.match(r"(.+):(\d+): trailing whitespace\.$", line)
    if not match:
        continue
    following = lines[index + 1]
    if not re.fullmatch(r"\+[ \t]*\r?", following):
        continue
    path, number = match.group(1), int(match.group(2))
    targets.setdefault(Path(path), []).append(number)

removed = 0
for path, numbers in targets.items():
    with path.open("r", newline="", encoding="utf-8", errors="surrogateescape") as source:
        content = source.readlines()
    for number in sorted(numbers, reverse=True):
        if number <= len(content) and re.fullmatch(r"[ \t]*(?:\r?\n)?", content[number - 1]):
            del content[number - 1]
            removed += 1
    with path.open("w", newline="", encoding="utf-8", errors="surrogateescape") as destination:
        destination.write("".join(content))
print(f"Removed {removed} newly added whitespace-only lines in {len(targets)} files")
