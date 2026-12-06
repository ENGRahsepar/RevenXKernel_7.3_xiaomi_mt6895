#!/usr/bin/env python3
"""Replace removed global IOMMU presence checks in MediaTek DRM drivers."""
from pathlib import Path
import argparse
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()
query = subprocess.check_output(["git", "grep", "-z", "-l", "iommu_present(&platform_bus_type)", "--", "**/mtk_drm_drv.c"])
files = [Path(item.decode()) for item in query.split(b"\0") if item]
for path in files:
    with path.open("r", newline="", encoding="utf-8", errors="surrogateescape") as source:
        text = source.read()
    updated = text.replace("iommu_present(&platform_bus_type)", "IS_ERR(iommu_get_domain_for_dev(drm->dev))")
    if updated == text:
        raise RuntimeError(f"No matching check in {path}")
    if args.apply:
        with path.open("w", newline="", encoding="utf-8", errors="surrogateescape") as destination:
            destination.write(updated)
    print(path)
print(f"{'Updated' if args.apply else 'Would update'} {len(files)} files")
