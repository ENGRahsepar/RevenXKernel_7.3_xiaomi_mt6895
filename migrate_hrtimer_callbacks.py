#!/usr/bin/env python3
"""Move legacy adjacent hrtimer .function assignments into hrtimer_setup()."""
from pathlib import Path
import argparse
import re
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()
call_re = re.compile(r'\bhrtimer_setup\s*\(')
query = subprocess.check_output([
    "git", "grep", "-z", "-l", "-E", r'hrtimer_setup\s*\([^;]*\);', "--", "*.c", "*.h"
])
files = [Path(item.decode()) for item in query.split(b"\0") if item]
converted = []
unmatched = []

def split_args(text):
    args, start, depth = [], 0, 0
    for i, char in enumerate(text):
        if char == '(':
            depth += 1
        elif char == ')':
            depth -= 1
        elif char == ',' and depth == 0:
            args.append(text[start:i].strip())
            start = i + 1
    args.append(text[start:].strip())
    return args

for path in files:
    with path.open("r", newline="", encoding="utf-8", errors="surrogateescape") as source:
        text = source.read()
    output = []
    cursor = 0
    count = 0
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
        timer, clock, mode = arguments
        if timer.startswith('&'):
            base = timer[1:]
        else:
            base = timer + '->'
        after_start = index + 1
        after = text[after_start:]
        assignment = re.match(r'(\s+)' + re.escape(base) + r'\.function\s*=\s*([^;]+);', after)
        location = text.count('\n', 0, match.start()) + 1
        if not assignment:
            unmatched.append((str(path), location, timer))
            continue
        callback = assignment.group(2).strip()
        output.append(text[cursor:match.start()])
        output.append(f'hrtimer_setup({timer}, {callback}, {clock}, {mode});')
        output.append(assignment.group(1))
        cursor = after_start + assignment.end()
        count += 1
    if count:
        output.append(text[cursor:])
        if args.apply:
            with path.open("w", newline="", encoding="utf-8", errors="surrogateescape") as destination:
                destination.write(''.join(output))
        converted.append((str(path), count))

print(f"{'Updated' if args.apply else 'Would update'} {sum(c for _, c in converted)} setups in {len(converted)} files")
for path, count in converted[:25]:
    print(f"  {count:3d} {path}")
if len(converted) > 25:
    print(f"  ... {len(converted) - 25} more files")
print(f"Unmatched three-argument setups: {len(unmatched)}")
for path, line, timer in unmatched[:80]:
    print(f"  {path}:{line}: {timer}")
