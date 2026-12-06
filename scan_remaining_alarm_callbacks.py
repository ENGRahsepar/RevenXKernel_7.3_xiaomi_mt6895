#!/usr/bin/env python3
"""Find and fix any remaining enum-returning callbacks taking struct alarm."""
from pathlib import Path
import argparse
import re
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()
query = subprocess.check_output(["git", "grep", "-z", "-l", "enum hrtimer_restart", "--", "*.c", "*.h"])
files = [Path(item.decode()) for item in query.split(b"\0") if item]
signature_re = re.compile(r"\benum hrtimer_restart\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)", re.S)
converted = []
for path in files:
    with path.open("r", newline="", encoding="utf-8", errors="surrogateescape") as source:
        text = source.read()
    for match in reversed(list(signature_re.finditer(text))):
        name, arguments = match.group(1), match.group(2)
        if "struct alarm *" not in arguments:
            continue
        body_start = text.find("{", match.end())
        if body_start < 0:
            continue
        depth, index = 1, body_start + 1
        while depth and index < len(text):
            if text[index] == "{":
                depth += 1
            elif text[index] == "}":
                depth -= 1
            index += 1
        if depth:
            raise RuntimeError(f"Unbalanced callback {path}:{name}")
        body = text[body_start:index]
        new_body, returns = re.subn(r"\breturn\s+[^;]+;", "return;", body)
        type_start = match.start()
        text = text[:type_start] + "void " + text[match.start(1):body_start] + new_body + text[index:]
        converted.append((str(path), name, returns))
    if args.apply:
        with path.open("w", newline="", encoding="utf-8", errors="surrogateescape") as destination:
            destination.write(text)
print(f"{'Updated' if args.apply else 'Would update'} {len(converted)} remaining alarm callbacks")
for path, name, returns in converted[:80]:
    print(f"  {path}:{name} ({returns} return sites)")
