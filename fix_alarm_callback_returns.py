#!/usr/bin/env python3
"""Make only the callbacks converted from alarmtimer_restart return void."""
from pathlib import Path
import argparse
import re
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()
diff = subprocess.check_output(["git", "diff", "a2ba878ba179^", "a2ba878ba179", "--", "*.c", "*.h"], text=True, errors="surrogateescape")
functions = {}
current = None
for line in diff.splitlines():
    if line.startswith("--- a/"):
        current = line[6:]
        continue
    if current and line.startswith("-") and "enum alarmtimer_restart" in line:
        match = re.search(r"enum alarmtimer_restart\s+([A-Za-z_][A-Za-z0-9_]*)", line)
        if match:
            functions.setdefault(Path(current), set()).add(match.group(1))

converted = []
for path, names in functions.items():
    with path.open("r", newline="", encoding="utf-8", errors="surrogateescape") as source:
        text = source.read()
    for name in sorted(names):
        signature = re.search(r"\benum hrtimer_restart(?=\s+" + re.escape(name) + r"\s*\()", text)
        if not signature:
            raise RuntimeError(f"Cannot find converted callback {path}:{name}")
        body_start = text.find("{", signature.end())
        if body_start < 0:
            raise RuntimeError(f"Cannot find callback body {path}:{name}")
        depth, index = 1, body_start + 1
        while depth and index < len(text):
            if text[index] == "{":
                depth += 1
            elif text[index] == "}":
                depth -= 1
            index += 1
        if depth:
            raise RuntimeError(f"Unbalanced callback body {path}:{name}")
        body = text[body_start:index]
        new_body, returns = re.subn(r"\breturn\s+[^;]+;", "return;", body)
        text = text[:signature.start()] + "void" + text[signature.end():body_start] + new_body + text[index:]
        converted.append((str(path), name, returns))
    if args.apply:
        with path.open("w", newline="", encoding="utf-8", errors="surrogateescape") as destination:
            destination.write(text)

print(f"{'Updated' if args.apply else 'Would update'} {len(converted)} alarm callbacks")
for path, name, returns in converted[:60]:
    print(f"  {path}:{name} ({returns} return sites)")
