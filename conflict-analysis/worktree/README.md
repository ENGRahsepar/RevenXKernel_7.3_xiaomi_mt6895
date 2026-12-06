# RevenX Kernel for xaga (MT6895)

RevenX is an independent kernel project for the Xiaomi Redmi Note 11T Pro / POCO X4 GT (`xaga`, MediaTek MT6895 / Dimensity 8100), focused on Linux 6.12, r54 graphics, Vulkan 1.3, and practical Infinity X/AOSP compatibility.

## Current source

- Kernel version: **6.12.119** (Android 16 common LTS update)
- Branch: **`17.0-6.12`**
- Base import: `7212e60f413f`
- RGB888 AFBC legacy-pitch correction: `4bf51f0c4bd7`
- Kernel and module build: **316 modules**, with 169 vendor_boot files and 147 vendor_dlkm files; normal boot loads 161 first-stage modules and recovery loads 168
- Variant: **VNL (vanilla, non-rooted)**

The RevenX base uses KuruKurunel 6.12.38 as a reference. RevenX is a separate project with its own builder, package identity, AOSP compatibility work, and validation process.

See [AOSP_COMPATIBILITY.md](AOSP_COMPATIBILITY.md) for the native xaga init/GPUEB/camera profile, the legacy Infinity X HWC adapter, completed local checks, and remaining runtime work. See [UPSTREAM.md](UPSTREAM.md) for exact 6.12.119 Android/Linux LTS provenance and update policy.

## RevenX goals

<<<<<<< HEAD
- Boot and operate correctly on **Infinity X/AOSP**, not only on the reference vendor configuration.
- Preserve the **r54 UK 1.38** Mali userspace ABI and **Vulkan 1.3** support.
- Retain the guarded **RGB888 AFBC legacy pitch** correction without changing mapper capabilities or unrelated formats.
- Keep vanilla and future rooted variants separate.
- Add BakaSU with in-kernel `gki-android16-6.12` SUSFS, LXC, and NoMount only after the vanilla AOSP path is validated.
- Do not reintroduce MGLRU.
=======
- If the patch is a cherry-pick from Linux mainline with no changes at all
    - tag the patch subject with `UPSTREAM:`.
    - add upstream commit information with a `(cherry picked from commit ...)` line
    - if applicable, prefer to cherry-pick the commit from the corresponding LTS branch.
    - append new signature tags (e.g. `Bug:`, `Change-Id:`, etc.) at the end to keep the
      chronological order.
    - Example:
        - if the upstream commit message is
```
        important patch from upstream
>>>>>>> upstream-android18-7.3-import

## Build and package

Use the dedicated builder and AnyKernel3 repositories:

- <https://github.com/ENGRahsepar/revenx-builder>
- <https://github.com/ENGRahsepar/RevenX-AnyKernel3>

```bash
./build.sh check
./build.sh all
```

The builder uses `JOBS=8`, AOSP Clang, and the isolated `kernel-build-tools` libelf headers/libraries. It creates `out/RevenX-6.12.119-VNL-AnyKernel3.zip` and records its SHA-256 in `out/SHA256SUMS`.

The current AnyKernel3 package includes:

- RevenX recovery ASCII logo
- `Image.zst` and its checksum
- `module.tar.xz` with depmod metadata
- `dt/dtb` containing the 6.12 base
- `dt/dtbo.img` retaining the current stock overlay

## Validation status

Completed locally:

<<<<<<< HEAD
- Kernel and module compilation
- Device-tree compilation
- Module splitting and depmod generation
- AnyKernel3 package creation and archive-integrity verification
- Normal-boot and recovery symbol/order checks with zero unresolved or ordering errors
- Stock DTBO extraction and successful merge with the 6.12 base
- Local boot, vendor_boot, and vendor_dlkm repack rehearsal using Infinity X images
=======
- If the patch has been merged into an upstream maintainer tree, but has not yet
been merged into Linux mainline
    - tag the patch subject with `FROMGIT:`
    - add info on where the patch came from as `(cherry picked from commit <sha1> <repo> <branch>)`.
This must be a branch on a tree which is normally merged into Linus's tree and is not rebased. For
example, don't use `linux-next` which is rebased and never directly merged into Linus's tree, but
you *can* use SHAs from `net` *or* `net-next`, which are merged into Linus's tree at various points
in the release.
    - if changes were required, use `BACKPORT: FROMGIT:`
    - Example:
        - if the commit message in the maintainer tree is
```
        important patch from upstream
>>>>>>> upstream-android18-7.3-import

Still required:

- Optional PQ feature compatibility and runtime DisplayFeature validation
- Infinity X boot and hardware validation, including native GPUEB, display, GPU, charging, touch, camera, and IMS
- Separate rooted-variant integration and validation

**Do not treat a successful build as proof of AOSP boot compatibility.** No OTA or flashable release is published automatically, and nothing should be flashed without explicit user confirmation.

## Credits and attribution

RevenX retains the applicable upstream licenses and copyright notices.

- Linux and Android Common Kernel contributors
- KuruKurunel / LordKryzen for the 6.12.38 reference implementation
- BkaNeko and ESK-Project for xaga bring-up, DT, packaging, and AOSP references
- MediaTek and Xiaomi for platform and vendor sources
- osm0sis, cyberknight777, and bachnxuan for AnyKernel3 work

<<<<<<< HEAD
RevenX-specific changes are maintained by **ENGRahsepar**.
=======
- If the patch has been submitted to LKML, but not accepted into any maintainer tree
    - tag the patch subject with `FROMLIST:`
    - add a `Link:` tag with a link to the submittal on lore.kernel.org
    - add a `Bug:` tag with the Android bug (required for patches not accepted into
a maintainer tree)
    - if changes were required, use `BACKPORT: FROMLIST:`
    - Example:
```
        FROMLIST: important patch from upstream

        This is the detailed description of the important patch

        Signed-off-by: Fred Jones <fred.jones@foo.org>

        Bug: 135791357
        Link: https://lore.kernel.org/lkml/20190619171517.GA17557@someone.com/
        Change-Id: I4caaaa566ea080fa148c5e768bb1a0b6f7201c01
        Signed-off-by: Joe Smith <joe.smith@foo.org>
```

- If a patch has been submitted to the community, but rejected, do NOT use the
  `FROMLIST:` tag to try to hide this fact.  Use the `ANDROID:` tag as
  described below as this must be considered as an Android-specific submission,
  not an upstream submission as the community will not accept these changes
  as-is.

## Requirements for Android-specific patches: `ANDROID:`

- If the patch is fixing a bug to Android-specific code
    - tag the patch subject with `ANDROID:`
    - add a `Fixes:` tag that cites the patch with the bug
    - Example:
```
        ANDROID: fix android-specific bug in foobar.c

        This is the detailed description of the important fix

        Fixes: 1234abcd2468 ("foobar: add cool feature")
        Change-Id: I4caaaa566ea080fa148c5e768bb1a0b6f7201c01
        Signed-off-by: Joe Smith <joe.smith@foo.org>
```

- If the patch is a new feature
    - tag the patch subject with `ANDROID:`
    - add a `Bug:` tag with the Android bug (required for android-specific features)

## Requirements for revert patches:

- Add a reason for the revert
- Do not delete or modify the revert information that is generated when using
`git revert`
- If modifications have been made after creating the revert, include a list of
these in the commit message
- Example:
```
        Revert "ANDROID: fix android-specific bug in foobar.c"

        This reverts commit a57a7913f53e34c8a8d905444b126b3316146e69.

        Reason for revert: Breaks a lot of internal tests

        Additional modifications: Resolved merge conflicts

        Bug: 135791357
        Change-Id: I4caaaa566ea080fa148c5e768bb1a0b6f7201c01
        Signed-off-by: Joe Smith <joe.smith@foo.org>
```
>>>>>>> upstream-android18-7.3-import
