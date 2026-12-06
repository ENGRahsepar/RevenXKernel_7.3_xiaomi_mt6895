#!/bin/bash
set -u
base=$(cd "$(dirname "$0")/.." && pwd)
clang="$base/toolchain/clang/bin/clang-real"
mirror="$base/mirror"
source_file=$1
shift
mkdir -p "$base/validation/syntax"
name=$(basename "$source_file")
log="$base/validation/syntax/$name.log"
"$clang" \
  -nostdinc \
  -I"$mirror/include/mediatek" \
  -I"$mirror/include/mediatek/uapi" \
  -I"$mirror/arch/arm64/include" \
  -I"$mirror/out/kernel/arch/arm64/include/generated" \
  -I"$mirror/include" \
  -I"$mirror/out/kernel/include" \
  -I"$mirror/arch/arm64/include/uapi" \
  -I"$mirror/out/kernel/arch/arm64/include/generated/uapi" \
  -I"$mirror/include/uapi" \
  -I"$mirror/out/kernel/include/generated/uapi" \
  -I"$mirror/drivers/iommu" \
  -I"$mirror/drivers/misc/mediatek/iommu" \
  -I"$mirror/drivers/misc/mediatek/include" \
  -I"$mirror/drivers/misc/mediatek/smi" \
  -I"$mirror/drivers/misc/mediatek/aee/aed" \
  -I"$mirror/drivers/misc/mediatek/aee/mrdump" \
  -I"$mirror/drivers/misc/mediatek/mminfra" \
  -I"$mirror/drivers/misc/mediatek/hwccf" \
  -I"$mirror/drivers/misc/mediatek/hwccf/include" \
  -I"$mirror/drivers/soc/mediatek" \
  -I"$mirror/drivers/misc/mediatek/vcp/rv" \
  -I"$mirror/drivers/misc/mediatek/vcp/include" \
  -I"$mirror/drivers/memory" \
  -I"$mirror/drivers/memory/mediatek" \
  -I"$mirror/drivers/hooks/geniezone_vendor_hooks" \
  -I"$mirror/drivers/misc/mediatek/trusted_mem" \
  -I"$mirror/drivers/clk/mediatek" \
  -include "$mirror/include/linux/compiler-version.h" \
  -include "$mirror/include/linux/kconfig.h" \
  -include "$mirror/include/linux/compiler_types.h" \
  -D__KERNEL__ -DMODULE -DKBUILD_MODNAME='"arm_smmu_v3"' \
  --target=aarch64-linux-gnu -fintegrated-as -mlittle-endian \
  -DARM64_S390_COMMON=1 \
  -mgeneral-regs-only -DCONFIG_CC_HAS_K_CONSTRAINT=1 \
  -std=gnu11 -fms-extensions -Wno-gnu -Wno-microsoft-anon-tag \
  -fshort-wchar -funsigned-char -fno-common -fno-PIE \
  -fno-strict-aliasing -fstrict-flex-arrays=3 \
  -mbranch-protection=pac-ret -Wa,-march=armv8.5-a \
  -DARM64_ASM_ARCH='"armv8.5-a"' -ffixed-x18 \
  -fno-delete-null-pointer-checks -fno-strict-overflow \
  -fsyntax-only "$@" "$source_file" > "$log" 2>&1
status=$?
printf '%s: status %d; %s\n' "$source_file" "$status" "$log"
if test "$status" -ne 0; then
  grep -n -m 30 -E 'error:|fatal error:' "$log" || head -80 "$log"
fi
exit "$status"
