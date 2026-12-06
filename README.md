# RevenX Android 18 / Linux 7.3 porting references

This branch preserves the source-level reference material used for the Xiaomi POCO X4 GT / Redmi Note 11T Pro (`xaga`, MT6895) RevenX port.

## Contents

- R54 hardware/userspace-ABI comparisons and audit reports
- Focused corrective patch series and pristine/resolved source copies
- Build and static-validation evidence
- Display, GPU, UFS, WLAN/BT, camera, fingerprint/FOD, VCP/codec, sensor, modem, module-inventory, SMMUv3, and packaging references

The working Linux 5.10.274/R54 implementation is the hardware and userspace-ABI baseline. RevenX/KuruKurunel 6.12 is only an unbooted API reference. The authoritative kernel source is published on `main`.

## Exclusions

Generated kernel images, modules, packages, build logs, temporary output trees, and large local mirror/toolchain binaries are intentionally excluded. They are not source references and can be regenerated from the actual kernel/builder sources and documented build steps.

No boot, runtime hardware compatibility, or release claim is implied by this reference material.
