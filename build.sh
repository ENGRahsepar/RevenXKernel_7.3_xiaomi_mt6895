#!/usr/bin/env bash
set -euo pipefail
export XAGA_ROOT=$(cd -- "$(dirname -- "$0")" && pwd)
export ARCH=arm64 LLVM=1 LLVM_IAS=1
export XAGA_VCP_FIRMWARE=${XAGA_VCP_FIRMWARE:-native}
case "$XAGA_VCP_FIRMWARE" in
    native|aristotle) ;;
    *) echo "XAGA_VCP_FIRMWARE must be native or aristotle" >&2; exit 2 ;;
esac
export CROSS_COMPILE=aarch64-linux-gnu- CROSS_COMPILE_COMPAT=arm-linux-gnueabi-
export KBUILD_BUILD_USER=${KBUILD_BUILD_USER:-lordkryzen}
export KBUILD_BUILD_HOST=${KBUILD_BUILD_HOST:-kurukurunel}
export KBUILD_BUILD_VERSION=${KBUILD_BUILD_VERSION:-17}
export LOCALVERSION=${LOCALVERSION:--KuruKurunel4Xaga-Alpha}
export KCONFIG_EXT_PREFIX="$XAGA_ROOT/"
export MALI_KCONFIG_EXT_PREFIX="$XAGA_ROOT/vendor/mediatek/kernel_modules/gpu/gpu_mali/mali_avalon/a16w/"
OUT_DIR=${OUT_DIR:-"$XAGA_ROOT/out"}
JOBS=${JOBS:-$(nproc)}
mkdir -p "$OUT_DIR"
OUT_DIR=$(cd "$OUT_DIR" && pwd)
KERNEL_OUT="$OUT_DIR/kernel"
MODULES_SRC="$XAGA_ROOT/vendor/mediatek/kernel_modules/platform/mt6895"
MODULES_OUT="$OUT_DIR/vendor-modules"
args=(-C "$XAGA_ROOT" O="$KERNEL_OUT" HOSTCC='clang -std=gnu11' HOSTCXX=clang++ LOCALVERSION="$LOCALVERSION" DEVICE_MODULES_PATH="$XAGA_ROOT" DEVICE_MODULES_REL_DIR="$XAGA_ROOT" MTK_PLATFORM=mt6895)
case "${1:-all}" in
    config) make "${args[@]}" xaga_defconfig ;;
    prepare)
        make "${args[@]}" xaga_defconfig
        make "${args[@]}" -j"$JOBS" modules_prepare
        ;;
    kernel)
        make "${args[@]}" xaga_defconfig
        extra_symbols=()
        [[ -s "$MODULES_OUT/Module.symvers" ]] && \
            extra_symbols=(KBUILD_EXTRA_SYMBOLS="$MODULES_OUT/Module.symvers")
        make "${args[@]}" -j"$JOBS" "${extra_symbols[@]}" Image.gz modules
        ;;
    modules)
        [[ -s "$KERNEL_OUT/Module.symvers" ]] || { echo 'Build the kernel first: ./build.sh kernel' >&2; exit 1; }
        make "${args[@]}" xaga_defconfig
        make "${args[@]}" -j"$JOBS" modules_prepare
        mkdir -p "$MODULES_OUT"
        if [[ ! -f "$MODULES_OUT/.auto.conf" ]] || \
            ! cmp -s "$KERNEL_OUT/include/config/auto.conf" "$MODULES_OUT/.auto.conf"; then
            if [[ -e "$MODULES_OUT/Kbuild" || -e "$MODULES_OUT/Makefile" ]]; then
                make "${args[@]}" -j"$JOBS" M="$MODULES_OUT" clean
            fi
        fi
        cp -aL "$MODULES_SRC/." "$MODULES_OUT/"
        cp "$KERNEL_OUT/include/config/auto.conf" "$MODULES_OUT/.auto.conf"
        make "${args[@]}" -j"$JOBS" M="$MODULES_OUT" KBUILD_EXTRA_SYMBOLS= modules
        python3 "$XAGA_ROOT/scripts/stage_modules.py" "$OUT_DIR"
        ;;
    dtbs)
        mkdir -p "$OUT_DIR/dtb"
        dtc -I dts -O dtb -o "$OUT_DIR/dtb/xaga.dtb" "$XAGA_ROOT/arch/arm64/boot/dts/mediatek/xaga.dts"
        if [[ "${BOOT_DEBUG:-0}" == "1" ]]; then
            fdtput -p -t s "$OUT_DIR/dtb/xaga.dtb" /chosen enforcing 0
            fdtput -p -t s "$OUT_DIR/dtb/xaga.dtb" /chosen androidboot.selinux permissive
            fdtput -p -t s "$OUT_DIR/dtb/xaga.dtb" /chosen printk.devkmsg on
        fi
        ;;
    all)
        "$0" kernel
        "$0" modules
        "$0" dtbs
        ;;
    *) echo "Usage: $0 [config|prepare|kernel|modules|dtbs|all]" >&2; exit 2 ;;
esac
