/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * ARM LPAE decoder types for the MediaTek raw page-table debug walkers.
 *
 * Copyright (C) 2014 ARM Limited
 *
 * Linux 7.3 keeps these implementation details in drivers/iommu/io-pgtable-arm.c.
 * Keep the raw CD/STE debug decoder local instead of exporting allocator internals.
 */
#ifndef MTK_IOMMU_DEBUG_ARM_LPAE_H_
#define MTK_IOMMU_DEBUG_ARM_LPAE_H_

#include <linux/io-pgtable.h>

#define ARM_LPAE_MAX_LEVELS		4

/* Struct accessors */
#define io_pgtable_to_data(x)						\
	container_of((x), struct arm_lpae_io_pgtable, iop)

#define io_pgtable_ops_to_data(x)					\
	io_pgtable_to_data(io_pgtable_ops_to_pgtable(x))

/*
 * Calculate the right shift amount to get to the portion describing level l
 * in a virtual address mapped by the pagetable in d.
 */
#define ARM_LPAE_LVL_SHIFT(l, d)					\
	(((ARM_LPAE_MAX_LEVELS - (l)) * (d)->bits_per_level) +		\
	 ilog2(sizeof(arm_lpae_iopte)))

#define ARM_LPAE_GRANULE(d)						\
	(sizeof(arm_lpae_iopte) << (d)->bits_per_level)
#define ARM_LPAE_PGD_SIZE(d)						\
	(sizeof(arm_lpae_iopte) << (d)->pgd_bits)

#define ARM_LPAE_PTES_PER_TABLE(d)					\
	(ARM_LPAE_GRANULE(d) >> ilog2(sizeof(arm_lpae_iopte)))

/* Calculate the index at level l used to map virtual address a in d. */
#define ARM_LPAE_PGD_IDX(l, d)						\
	((l) == (d)->start_level ? (d)->pgd_bits - (d)->bits_per_level : 0)

#define ARM_LPAE_LVL_IDX(a, l, d)					\
	(((u64)(a) >> ARM_LPAE_LVL_SHIFT(l, d)) &			\
	 ((1 << ((d)->bits_per_level + ARM_LPAE_PGD_IDX(l, d))) - 1))

#define ARM_LPAE_BLOCK_SIZE(l, d)	(1ULL << ARM_LPAE_LVL_SHIFT(l, d))

/* Page table bits used by the debug decoder. */
#define ARM_LPAE_PTE_TYPE_SHIFT		0
#define ARM_LPAE_PTE_TYPE_MASK		0x3
#define ARM_LPAE_PTE_TYPE_BLOCK		1
#define ARM_LPAE_PTE_TYPE_TABLE		3
#define ARM_LPAE_PTE_TYPE_PAGE		3
#define ARM_LPAE_PTE_ADDR_MASK		GENMASK_ULL(47, 12)
#define ARM_LPAE_PTE_VALID		(((arm_lpae_iopte)1) << 0)

#define iopte_type(pte)					\
	(((pte) >> ARM_LPAE_PTE_TYPE_SHIFT) & ARM_LPAE_PTE_TYPE_MASK)

struct arm_lpae_io_pgtable {
	struct io_pgtable	iop;
	int			pgd_bits;
	int			start_level;
	int			bits_per_level;
	void			*pgd;
};

typedef u64 arm_lpae_iopte;

struct io_pgtable_walk_common {
	void (*visit_leaf)(phys_addr_t paddr, size_t size,
			   struct io_pgtable_walk_common *data,
			   void *wd);
	void *data;
};

struct io_pgtable_walk_data {
	struct io_pgtable		*iop;
	struct io_pgtable_walk_common	*data;
	int (*visit)(struct io_pgtable_walk_data *walk_data, int lvl,
		     arm_lpae_iopte *ptep, size_t size);
	unsigned long			flags;
	u64				addr;
	const u64			end;
};

static inline bool iopte_leaf(arm_lpae_iopte pte, int lvl,
			      enum io_pgtable_fmt fmt)
{
	if (lvl == (ARM_LPAE_MAX_LEVELS - 1) && fmt != ARM_MALI_LPAE)
		return iopte_type(pte) == ARM_LPAE_PTE_TYPE_PAGE;

	return iopte_type(pte) == ARM_LPAE_PTE_TYPE_BLOCK;
}

static inline bool iopte_table(arm_lpae_iopte pte, int lvl)
{
	if (lvl == (ARM_LPAE_MAX_LEVELS - 1))
		return false;
	return iopte_type(pte) == ARM_LPAE_PTE_TYPE_TABLE;
}

static inline bool iopte_valid(arm_lpae_iopte pte)
{
	return pte & ARM_LPAE_PTE_VALID;
}

#define __arm_lpae_phys_to_virt		phys_to_virt

#endif /* MTK_IOMMU_DEBUG_ARM_LPAE_H_ */
