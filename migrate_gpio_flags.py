#!/usr/bin/env python3
"""Add GPIOF_DIR_IN to legacy three-argument devm_gpio_request_one calls."""
from pathlib import Path
import argparse
import re
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()
call_re = re.compile(r'\bdevm_gpio_request_one\s*\(')
query = subprocess.check_output(["git", "grep", "-z", "-l", "devm_gpio_request_one", "--", "*.c", "*.h"])
files = [Path(item.decode()) for item in query.split(b"\0") if item]
changed = []

def split_args(text):
    args, start, depth = [], 0, 0
    for index, char in enumerate(text):
        if char == '(':
            depth += 1
        elif char == ')':
            depth -= 1
        elif char == ',' and depth == 0:
            args.append(text[start:index])
            start = index + 1
    args.append(text[start:])
    return args

for path in files:
    with path.open("r", newline="", encoding="utf-8", errors="surrogateescape") as source:
        text = source.read()
    output, cursor, count = [], 0, 0
    for match in call_re.finditer(text):
        open_pos = text.find('(', match.start())
        depth, index = 1, open_pos + 1
        while depth and index < len(text):
            if text[index] == '(':
                depth += 1
            elif text[index] == ')':
                depth -= 1
            index += 1
        if depth or index >= len(text) or text[index] != ';':
            continue
        args_text = text[open_pos + 1:index - 1]
        arguments = split_args(args_text)
        if len(arguments) != 3:
            continue
        output.append(text[cursor:match.start()])
        output.append(f'devm_gpio_request_one({arguments[0]},{arguments[1]}, GPIOF_DIR_IN,{arguments[2]});')
        cursor = index + 1
        count += 1
    if count:
        output.append(text[cursor:])
        if args.apply:
            with path.open("w", newline="", encoding="utf-8", errors="surrogateescape") as destination:
                destination.write(''.join(output))
        changed.append((str(path), count))
print(f"{'Updated' if args.apply else 'Would update'} {sum(c for _, c in changed)} calls in {len(changed)} files")
for path, count in changed[:40]:
    print(f"  {count:2d} {path}")
