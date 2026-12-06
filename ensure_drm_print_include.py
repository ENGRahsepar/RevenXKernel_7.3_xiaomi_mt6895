#!/usr/bin/env python3
"""Add drm_print.h to MediaTek DRM sources that use its logging macros."""
from pathlib import Path
import argparse
import re
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()
query = subprocess.check_output(["git", "grep", "-z", "-l", "-E", "DRM_ERROR|DRM_INFO|DRM_DEBUG_DRIVER", "--", "*.c"])
files = [Path(item.decode()) for item in query.split(b"\0") if item]
changed = []
for path in files:
    if "mediatek" not in str(path):
        continue
    with path.open("r", newline="", encoding="utf-8", errors="surrogateescape") as source:
        text = source.read()
    if "#include <drm/drm_print.h>" in text:
        continue
    for anchor in ("#include <drm/drm_crtc_helper.h>\n", "#include <drm/drm_atomic_helper.h>\n"):
        if anchor in text:
            updated = text.replace(anchor, anchor + "#include <drm/drm_print.h>\n", 1)
            break
    else:
        fallback = re.search(r"#include <drm/[^\n]+\n", text)
        if not fallback:
            continue
        updated = text[:fallback.end()] + "#include <drm/drm_print.h>\n" + text[fallback.end():]
    if args.apply:
        with path.open("w", newline="", encoding="utf-8", errors="surrogateescape") as destination:
            destination.write(updated)
    changed.append(str(path))
print(f"{'Updated' if args.apply else 'Would update'} {len(changed)} files")
for path in changed[:60]:
    print(f"  {path}")
