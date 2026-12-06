#!/usr/bin/env python3
"""Mechanical, line-ending-preserving Android 7.3 API name migrations."""
from pathlib import Path
import argparse
import re
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("mode", choices=["timer", "atomic-type", "iommu-feature", "remove-new", "v4l2-helpers", "av1-guard", "kcontrol-component", "hrtimer-setup", "alarm-api", "power-supply-ref", "dai-stream-flags", "gpio-request", "atomic-lifecycle", "drm-driver-date", "gpio-dir-input", "wakeup-register", "vma-noreserve", "page-movable", "page-movable-set"])
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

if args.mode == "timer":
    query = r'\b(from_timer|del_timer|del_timer_sync)\s*\('
    replacements = [
        (re.compile(rb'\bfrom_timer\s*\('), b'timer_container_of('),
        (re.compile(rb'\bdel_timer_sync\s*\('), b'timer_delete_sync('),
        (re.compile(rb'\bdel_timer\s*\('), b'timer_delete('),
    ]
    remaining_query = query
elif args.mode == "iommu-feature":
    query = r'enum iommu_dev_features'
    replacements = [(re.compile(rb'enum iommu_dev_features'), b'unsigned long')]
    remaining_query = query
elif args.mode == "atomic-type":
    query = r'struct drm_atomic_state'
    replacements = [(re.compile(rb'struct drm_atomic_state'), b'struct drm_atomic_commit')]
    remaining_query = query
elif args.mode == "remove-new":
    query = r'\.remove_new\b'
    replacements = [(re.compile(rb'\.remove_new\b'), b'.remove')]
    remaining_query = query
elif args.mode == "page-movable-set":
    query = r'\b__SetPageMovable\('
    replacements = [(re.compile(rb'\b__SetPageMovable\((p|new_page), [^)]+\);'), rb'SetPageMovableOps(\1);')]
    remaining_query = query
elif args.mode == "page-movable":
    query = r'__SetPageMovable|__ClearPageMovable|static const struct movable_operations movable_ops;'
    replacements = [
        (re.compile(rb'\b__SetPageMovable\(([^,]+),[^,]+\);'), rb'SetPageMovableOps(\1);'),
        (re.compile(rb'^[ \t]*__ClearPageMovable\([^)]+\);[ \t]*\r?\n', re.M), b''),
        (re.compile(rb'^[ \t]*static const struct movable_operations movable_ops;\r?\n', re.M), b''),
    ]
    remaining_query = query
elif args.mode == "vma-noreserve":
    query = r'\bVM_NORESERVE\b'
    replacements = [(re.compile(rb'\bVM_NORESERVE\b'), b'mk_vma_flags(VMA_NORESERVE_BIT)')]
    remaining_query = query
elif args.mode == "wakeup-register":
    query = r'wakeup_source_(create|add|remove)'
    replacements = [
        (re.compile(rb'\bwakeup_source_create\(([^;]+)\);'), rb'wakeup_source_register(NULL, \1);'),
        (re.compile(rb'^[ \t]*wakeup_source_add\([^;]+\);[ \t]*\r?\n', re.M), b''),
        (re.compile(rb'\bwakeup_source_remove\(([^;]+)\);'), rb'wakeup_source_unregister(\1);'),
    ]
    remaining_query = query
elif args.mode == "gpio-dir-input":
    query = r'\bGPIOF_DIR_IN\b'
    replacements = [(re.compile(rb'\bGPIOF_DIR_IN\b'), b'GPIOD_IN')]
    remaining_query = query
elif args.mode == "atomic-lifecycle":
    query = r'drm_atomic_state_(alloc|clear|put|get|init|default_clear|default_release|free)'
    replacements = [
        (re.compile(rb'\b__drm_atomic_state_free\b'), b'__drm_atomic_commit_free'),
        (re.compile(rb'\bdrm_atomic_state_alloc\b'), b'drm_atomic_commit_alloc'),
        (re.compile(rb'\bdrm_atomic_state_clear\b'), b'drm_atomic_commit_clear'),
        (re.compile(rb'\bdrm_atomic_state_put\b'), b'drm_atomic_commit_put'),
        (re.compile(rb'\bdrm_atomic_state_get\b'), b'drm_atomic_commit_get'),
        (re.compile(rb'\bdrm_atomic_state_init\b'), b'drm_atomic_commit_init'),
        (re.compile(rb'\bdrm_atomic_state_default_clear\b'), b'drm_atomic_commit_default_clear'),
        (re.compile(rb'\bdrm_atomic_state_default_release\b'), b'drm_atomic_commit_default_release'),
    ]
    remaining_query = query
elif args.mode == "drm-driver-date":
    query = r'\.date\s*=\s*DRIVER_DATE'
    replacements = [(re.compile(rb'^[ \t]*\.date\s*=\s*DRIVER_DATE,[ \t]*\r?\n', re.M), b'')]
    remaining_query = query
elif args.mode == "gpio-request":
    query = r'devm_gpio_request\s*\('
    replacements = [(re.compile(rb'\bdevm_gpio_request\s*\('), b'devm_gpio_request_one(')]
    remaining_query = query
elif args.mode == "dai-stream-flags":
    query = r'dpcm_playback|dpcm_capture'
    replacements = [
        (re.compile(rb'\bdpcm_playback\b'), b'playback_only'),
        (re.compile(rb'\bdpcm_capture\b'), b'capture_only'),
    ]
    remaining_query = query
elif args.mode == "power-supply-ref":
    query = r'devm_power_supply_get_by_phandle'
    replacements = [(re.compile(rb'\bdevm_power_supply_get_by_phandle\b'), b'devm_power_supply_get_by_reference')]
    remaining_query = query
elif args.mode == "alarm-api":
    query = r'alarm_start|alarmtimer_restart|ALARMTIMER_NORESTART'
    replacements = [
        (re.compile(rb'\balarm_start_relative\((&[^;]+)\);'), rb'alarm_start_timer(\1, true);'),
        (re.compile(rb'\balarm_start\((&[^;]+)\);'), rb'alarm_start_timer(\1, false);'),
        (re.compile(rb'\benum alarmtimer_restart\b'), b'enum hrtimer_restart'),
        (re.compile(rb'\bALARMTIMER_NORESTART\b'), b'HRTIMER_NORESTART'),
    ]
    remaining_query = r'\balarm_start(_relative)?\s*\(|enum alarmtimer_restart|ALARMTIMER_NORESTART'
elif args.mode == "hrtimer-setup":
    query = r'\bhrtimer_init\s*\('
    replacements = [(re.compile(rb'\bhrtimer_init\s*\('), b'hrtimer_setup(')]
    remaining_query = query
elif args.mode == "kcontrol-component":
    query = r'snd_soc_kcontrol_component'
    replacements = [(re.compile(rb'\bsnd_soc_kcontrol_component\b'), b'snd_kcontrol_chip')]
    remaining_query = query
elif args.mode == "av1-guard":
    query = r"#define V4L2_PIX_FMT_AV1.*'A', 'V', '1', '0'"
    replacements = [(
        re.compile(rb"#define V4L2_PIX_FMT_AV1[ \t]+v4l2_fourcc\('A', 'V', '1', '0'\)"),
        b"#ifndef V4L2_PIX_FMT_AV1\n#define V4L2_PIX_FMT_AV1 v4l2_fourcc('A', 'V', '0', '1')\n#endif",
    )]
    remaining_query = query
else:
    query = r'vb2_ops_wait_|v4l2_m2m_buf_copy_metadata'
    replacements = [
        (re.compile(rb'^[ \t]*\.wait_(?:prepare|finish)[ \t]*=[ \t]*vb2_ops_wait_(?:prepare|finish),[ \t]*\r?\n', re.M), b''),
        (re.compile(rb'(v4l2_m2m_buf_copy_metadata\([^;]*?),\s*(?:true|false|V4L2_BUF_FLAG_TSTAMP_SRC_MASK)\);'), rb'\1);'),
    ]
    remaining_query = r'\.wait_(prepare|finish)\s*=\s*vb2_ops_wait_'

query_files = subprocess.check_output([
    "git", "grep", "-z", "-l", "-E", query, "--", "*.c", "*.h"
])
files = [Path(item.decode()) for item in query_files.split(b"\0") if item]
changed = []
for relative in files:
    original = relative.read_bytes()
    updated = original
    count = 0
    for pattern, replacement in replacements:
        updated, current = pattern.subn(replacement, updated)
        count += current
    if count:
        changed.append((relative, count))
        if args.apply:
            relative.write_bytes(updated)

total = sum(count for _, count in changed)
print(f"{args.mode}: {'updated' if args.apply else 'would update'} {total} occurrences in {len(changed)} files")
for relative, count in changed[:25]:
    print(f"  {count:3d} {relative}")
if len(changed) > 25:
    print(f"  ... {len(changed) - 25} more files")
if args.apply:
    remaining = subprocess.run([
        "git", "grep", "-l", "-E", remaining_query, "--", "*.c", "*.h"
    ], stdout=subprocess.PIPE, check=False).stdout
    if remaining:
        raise SystemExit(f"{args.mode}: legacy names remain; review before building")
