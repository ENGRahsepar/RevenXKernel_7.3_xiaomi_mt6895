#!/usr/bin/env python3
"""Wrap legacy RESERVEDMEM_OF_DECLARE(..._of_init) functions in 7.3 ops tables."""
from pathlib import Path
import argparse
import re
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()
query = subprocess.check_output(["git", "grep", "-z", "-l", "RESERVEDMEM_OF_DECLARE", "--", "*.c"])
files = [Path(item.decode()) for item in query.split(b"\0") if item]
macro_re = re.compile(r"^[ \t]*RESERVEDMEM_OF_DECLARE\(\s*([^,]+),\s*([^,]+),\s*([A-Za-z_][A-Za-z0-9_]*_of_init)\s*\)", re.M)
changed = []
for path in files:
    with path.open("r", newline="", encoding="utf-8", errors="surrogateescape") as source:
        text = source.read()
    for match in reversed(list(macro_re.finditer(text))):
        function = match.group(3)
        base = function[:-len("_of_init")]
        ops = base + "_ops"
        node_init = base + "_node_init"
        wrapper = (
            f"static int {node_init}(unsigned long fdt_node, struct reserved_mem *rmem)\n"
            "{\n"
            "\t(void)fdt_node;\n"
            f"\treturn {function}(rmem);\n"
            "}\n\n"
            f"static const struct reserved_mem_ops {ops} = {{\n"
            f"\t.node_init = {node_init},\n"
            "};\n\n"
        )
        new_macro = match.group(0)[:match.group(0).rfind(function)] + "&" + ops + ")"
        text = text[:match.start()] + wrapper + new_macro + text[match.end():]
        changed.append((str(path), function, ops))
    if args.apply:
        with path.open("w", newline="", encoding="utf-8", errors="surrogateescape") as destination:
            destination.write(text)
print(f"{'Updated' if args.apply else 'Would update'} {len(changed)} reserved-memory declarations")
for path, function, ops in changed[:60]:
    print(f"  {path}: {function} -> &{ops}")
