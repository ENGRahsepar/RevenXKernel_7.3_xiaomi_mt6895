# gen4m Linux 7.3 crypto namespace fix

This is a local-only, source-level fix for the four conflicting SHA-2 declarations in `vendor-modules-081.log`. The remote source, remote git state, and build outputs were not modified. No build, commit, or push was performed.

## Patch

Apply from the kernel repository root after review:

```sh
patch -p1 < /home/ubuntu/Projects/RevenX-android18-port/wlan-crypto-7.3/patches/0001-gen4m-crypto-7.3-namespace.patch
```

Patch SHA-256:

```text
829d11c4813447ee937f35aac355e227976672db38fb4b665e5fbf30c463d918
```

`original/` contains the unmodified remote snapshots. `resolved/` contains the complete post-patch files. `references/` contains the Linux 7.3 SHA-2 header and the corresponding R54 driver sources used for review.

## Root cause and fix

Linux 7.3 `include/crypto/sha2.h` declares one-shot prepared-key HMAC interfaces and SHA-384/SHA-512 context initializers. Their types are incompatible with the gen4m private LibTomCrypt/wpa_supplicant-derived interfaces:

| Legacy gen4m symbol | Linux 7.3 core declaration | Private gen4m replacement |
|---|---|---|
| `hmac_sha256` | `void hmac_sha256(const struct hmac_sha256_key *, ...)` | `gen4m_hmac_sha256` |
| `hmac_sha384` | `void hmac_sha384(const struct hmac_sha384_key *, ...)` | `gen4m_hmac_sha384` |
| `sha384_init` | `void sha384_init(struct sha384_ctx *)` | `gen4m_sha384_init` |
| `sha512_init` | `void sha512_init(struct sha512_ctx *)` | `gen4m_sha512_init` |

The patch only namespaces these four driver-private symbols at their declarations, definitions, and callers. The two HMAC kernel-doc names are updated with their definitions. It does not substitute the core crypto API, alter prototypes within the gen4m implementation, change state layouts or constants, disable crypto, or change any algorithm/caller behavior. None of these gen4m symbols is exported or part of UAPI. The core header is unchanged.

The R54 driver uses the same legacy algorithms and private state representations. Its source was used as the hardware/UAPI reference; no R54 source was substituted and no algorithm behavior was changed. The separate `gen4-mt79xx` driver and unrelated static RPMB HMAC implementation are outside this active gen4m fix and were not changed.

## All changed files and hunks

Root abbreviations below are used only to keep the table readable:

- **P**: `vendor/mediatek/kernel_modules/platform/mt6895/wlan-drv-gen4m-6895`
- **C**: `vendor/mediatek/kernel_modules/connectivity/wlan/core/gen4m`
- **R**: `vendor/mediatek/kernel_modules/compat/stack-integrated-modules/reference-vendor-modules-connectivity-wlan-core-gen4m`

| Repository-relative file beneath each listed root | Roots | Hunks per file | Hunk contents |
|---|---|---:|---|
| `include/wpa_supp/src/crypto/sha256.h` | P, C, R | 1 | Rename the `hmac_sha256` declaration. |
| `include/wpa_supp/src/crypto/sha384.h` | P, C, R | 1 | Rename the `hmac_sha384` declaration. |
| `include/wpa_supp/src/crypto/sha384_i.h` | P, C, R | 1 | Rename the `sha384_init` declaration. |
| `include/wpa_supp/src/crypto/sha512_i.h` | P, C, R | 1 | Rename the `sha512_init` declaration. |
| `mgmt/fils.c` | P, C | 2 | Rename both FILS ERP HMAC-SHA256 callers (original lines 220 and 917). |
| `nan/nan_sec.c` | P, C | 2 | Rename the NAN HMAC-SHA384 and HMAC-SHA256 callers (original lines 1480 and 1491); diagnostic strings remain unchanged. |
| `wpa_supp/src/crypto/sha256.c` | P, C | 3 | Rename the kernel-doc title, `hmac_sha256` definition, and PMKID caller. |
| `wpa_supp/src/crypto/sha384.c` | P, C | 2 | Rename the kernel-doc title and `hmac_sha384` definition. |
| `wpa_supp/src/crypto/sha384-internal.c` | P, C | 2 | Rename the vector initializer call and `sha384_init` definition. |
| `wpa_supp/src/crypto/sha512-internal.c` | P, C | 2 | Rename the vector initializer call and `sha512_init` definition. |

Total: **24 file instances, 38 hunks, 38 insertions, and 38 deletions**. There are 10 unique driver paths, duplicated at P and C, plus the four matching R header copies. All 24 input files matched remote HEAD `a2713e5ad9f62f09f8ba9c6f308ec317b3834cdf`; corresponding P/C/R HEAD blobs matched, so all copies are kept byte-synchronized.

## Validation completed locally/read-only

- Reviewed all four build errors and their Linux 7.3 previous-declaration notes in `evidence/vendor-modules-081.log`.
- Searched the active P/C/R declarations, implementations, function references, and callers, plus the whole-tree C/H symbol references. No exported or external gen4m callers were found.
- `evidence/source-head-equivalence.json` records the HEAD/worktree blob equality and SHA-256 for every input file.
- `patch --dry-run -p1` passed.
- Local `git apply --check --whitespace=error` passed. A fresh local application matched `resolved/` byte-for-byte.
- The same read-only `git apply --check --whitespace=error` passed against the remote source through standard input; see `evidence/remote-git-apply-check.txt`.
- Static checks confirmed that reversing only the four identifier substitutions reproduces every original byte, all callers are covered, no legacy callable token remains in active P/C code, and all mirrors match. See `evidence/static-validation.txt`.

Compilation, linking, modpost, and runtime testing were deliberately **not run** under the task constraints.

## Required follow-up validation

1. Apply the patch to the integration source and run the builder preflight (`./build.sh check` where supported), then the normal vendor-module build with `JOBS=8 ./build.sh modules`.
2. Confirm successful compilation of `nanDiscovery.o` and the active driver's `fils.o`, `nan_sec.o`, `sha256.o`, `sha384.o`, `sha384-internal.o`, and `sha512-internal.o`; the four conflicting-type errors must be gone. Also recheck that the canonical and compat mirror copies remain synchronized.
3. Complete the gen4m module link/modpost and verify there are no missing `gen4m_hmac_sha256`, `gen4m_hmac_sha384`, `gen4m_sha384_init`, or `gen4m_sha512_init` references and no unintended exported-symbol changes.
4. When hardware testing is permitted, exercise NAN secured NDP MIC generation for both CCM-128/SHA-256 and GCM-256/SHA-384 paths and FILS ERP reauthentication. Source-level validation alone does not establish device interoperability.
