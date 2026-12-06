#!/usr/bin/env python3
"""Restore the RevenX vendor-hook headers and exports removed by ACK 7.3."""
from pathlib import Path
import re

root = Path(__file__).resolve().parent
headers = [
    "binder.h",
    "compaction.h",
    "creds.h",
    "fuse.h",
    "futex.h",
    "gzvm.h",
    "hung_task.h",
    "rwsem.h",
]

names = []
for header in headers:
    text = (root / "original-headers" / header).read_text()
    names.extend(re.findall(r"\bDECLARE_(?:RESTRICTED_)?HOOK\(([^,\s]+)", text))

assert len(names) == len(set(names)), "duplicate tracepoint names"
assert not any("mglru" in name or "lru_gen" in name for name in names)

path = root / "drivers/android/vendor_hooks.c"
lines = path.read_text().splitlines()
starts = [i for i, line in enumerate(lines) if line == "/* keep-sorted start */"]
ends = [i for i, line in enumerate(lines) if line == "/* keep-sorted end */"]
assert len(starts) == len(ends) == 2

include_additions = [f"#include <trace/hooks/{header}>" for header in headers]
export_additions = [f"EXPORT_TRACEPOINT_SYMBOL_GPL({name});" for name in names]

for start, end, additions in reversed(list(zip(starts, ends, [include_additions, export_additions]))):
    block = lines[start + 1:end]
    missing = [line for line in additions if line not in block]
    assert len(missing) == len(additions), f"unexpected existing additions in block at {start}"
    lines[start + 1:end] = sorted(block + additions)

result = "\n".join(lines) + "\n"
assert len(re.findall(r"^EXPORT_TRACEPOINT_SYMBOL_GPL\(", result, re.M)) == 133 + len(names)
assert "mglru" not in result and "lru_gen" not in result
path.write_text(result)
print(f"Restored {len(headers)} headers and {len(names)} exports; total exports: {133 + len(names)}")
