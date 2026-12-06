# Why the full R54 AP GPUFREQ fallback is not patched here

## Decision

No speculative `gpufreq_mt6895.c` wholesale replacement is supplied. The reduced current platform still has no usable AP mode, but restoring the 5,313-line working-R54 implementation is **not a minimal or interface-safe patch** against the current 7.3 GPUFREQ stack. A guessed conversion would risk power/clock/OPP corruption and could break native GPUEB. This is the entangled change for which the task requires documentation rather than guessing.

The supplied series restores the independently reviewable R54 PM/DVFS policy, timestamp, and bus-idle pieces. It does not claim to provide AP fallback.

## Current effective behavior

- Active xaga DTS sets `gpueb-support = <0x01>` for both GPUEB and the GPUFREQ wrapper.
- Active `mtk-gpufreq-mt6895/gpufreq_mt6895.c` registers only `platform_eb_fp`.
- Its probe explicitly rejects `!g_gpueb_support` with `GPUFREQ_EINVAL`; it does not silently select a working AP implementation.
- Several AP-only functions in that file are stubs, including `__gpufreq_power_control()` returning `1` and generic commit functions returning `GPUFREQ_EINVAL`.
- The active wrapper normally services EB requests through GPUEB IPI. It must not be replaced by R54's older 2,042-line wrapper: the current 2,730-line wrapper contains the platform's existing legacy/A16/native firmware handling, which this corrective series preserves.

Consequently, native EB boot and an AP-fallback port are separate work items. AP mode currently fails explicitly; it is not repaired by merely registering the existing stubs or by returning fake success.

## Concrete incompatibilities with the R54 AP donor

### 1. OPP structures and table semantics differ

R54 `struct gpufreq_opp_info` contains `vaging`; current contains `margin` at that position and has no `vaging`. R54's `struct gpufreq_adj_info` also carries `vaging`, while the current structure does not.

R54's platform header supplies `GPUOP`/`ADJOP` definitions, aging tables, VSTACK limits, and power-throttling policy that the reduced current header removed or changed. Copying either the C file or header alone therefore creates inconsistent initializers and behavior. Replacing the current public structure would also affect current wrapper/shared-status users and must not be presented as an isolated AP-only change.

### 2. The platform callback interface is different

R54's `platform_ap_fp` initializes callbacks that do not exist under the same names in the current `struct gpufreq_platform_fp`, including its older infrastructure/PDC/debug/table operations. Current has different external/internal/shared status callbacks and adds active-sleep and dual-domain operations.

Registering the R54 initializer against the current header is not valid. Adding the old fields wholesale would create a second, overlapping callback ABI rather than a deliberate AP adapter.

### 3. GPUPPM and dual-domain policy differ

- R54 calls `gpuppm_init(TARGET_STACK, g_gpueb_support, GPUFREQ_SAFE_VLOGIC)`.
- Current exposes `gpuppm_init(TARGET_STACK, g_gpueb_support)`.
- Current GPUPPM includes `limited_dual_commit()` and instant-DVFS arguments absent from R54's interface.

R54's separate generic GPU/STACK commit flow therefore needs an explicit, reviewed mapping to current dual commit and limiter behavior. Dropping the extra init argument or routing commits mechanically would be a policy guess, not a restoration.

### 4. AP power/clock initialization is genuinely absent

The R54 AP path includes OPP-table discovery/adjustment, clock and MTCMOS setup, buck control, shader-present initialization, frequency/voltage scaling, aging/AVS handling, and power-count sequencing. The reduced current file does not contain those routines. Restoring only `platform_ap_fp`, removing the AP probe rejection, or changing the power-control stub cannot supply these operations safely.

### 5. Power-state and infrastructure APIs must be translated deliberately

R54 uses `POWER_ON`/`POWER_OFF`; current uses `GPU_PWR_ON`/`GPU_PWR_OFF`. R54's PDC, infrastructure dump, power throttling, clock, and GPUPPM helper names also differ from the current wrapper/platform contract. These are adaptable in principle, but each adaptation belongs in the same reviewed AP series with static call-graph closure and runtime testing.

## Required future AP series

A defensible AP fallback port should be developed separately and should:

1. Start only from working R54 `drivers/gpu/mediatek/gpufreq/v2/gpufreq_mt6895.c` and its matching headers, already retained under `reference/r54/`.
2. Preserve current public/shared-memory structures. Add a narrow AP adaptation layer for `vaging` versus `margin`, rather than silently changing GPUEB-visible layouts.
3. Map every R54 AP callback to the current callback/GPUPPM/dual-commit interface, using current `GPU_PWR_*` names and real error returns.
4. Restore all clock, regulator, MTCMOS, OPP, aging, power-count, and error-unwind dependencies as one unit; leave no AP success stubs.
5. Keep the existing native GPUEB path and current legacy/A16/native wrapper handling intact.
6. Review module dependencies and demonstrate that AP mode is actually supported by the selected xaga firmware/hardware configuration before enabling it.
7. Validate both modes independently: native xaga EB must not regress, and an explicit AP-mode experiment must prove power sequencing and DVFS from cold boot through suspend/resume.

Until that work exists, the safe corrective action is to leave AP probe failure explicit and avoid claiming fallback support.
