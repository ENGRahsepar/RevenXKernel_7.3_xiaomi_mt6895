# Validation record

Date of source capture/final recheck: 2026-12-05.

## Static/source checks

- R54 HEAD rechecked as `9598a04349e616806c487bc772b9ec61ebac25f7`.
- RevenX HEAD and branch rechecked as `34544faf82043ffb7c5cd33bc25146008f38770a` on `revenx-main`.
- All 11 remote target files were re-streamed after patch preparation and compared byte-for-byte with `reference/current/`; all matched.
- `git diff --name-only` for those remote target paths remained empty. Unrelated worktree changes were not used or modified.
- Effective in-tree `gpuppm.h` was checked directly for the two-argument `gpuppm_init()` interface described in the AP analysis.
- Current active Mali UAPI was checked directly as UK 1.38; the resolved Kbuild retains `r54p1-11eac0`.
- Resolved defconfig retains `CONFIG_MALI_MIDGARD_DVFS=y` and all existing `# CONFIG_LRU_GEN* is not set` lines.

## Patch checks

The following completed successfully without touching the remote source:

1. `patch --dry-run --batch -p1` for each numbered patch against `reference/current/`.
2. `patch --dry-run --batch -p1` for `r54-pm-dvfs-csg-combined.patch` against `reference/current/`.
3. `git apply --check --whitespace=error-all` for the combined patch.
4. Real application of the combined patch to a temporary local copy under `/tmp/opencode`, followed by byte comparison of every resulting target file with `resolved/`; all 11 matched.
5. Patch path review: exactly 11 target files, 161 insertions, 6 deletions.

No compilation or hardware test was requested or performed. These checks establish patch integrity and source fidelity only, not boot/runtime correctness.
