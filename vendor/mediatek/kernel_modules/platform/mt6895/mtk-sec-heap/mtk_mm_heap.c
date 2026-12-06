// SPDX-License-Identifier: GPL-2.0
/*
 * DMA-BUF mtk_mm heap exporter
 *
 * The buffer implementation and its identity ops remain in system_heap.ko.
 * This module owns the mtk_mm heap allocation ops and registration lifetime.
 */

#define pr_fmt(fmt) "dma_heap: mtk_mm "fmt

#include <linux/module.h>

#include "mtk_heap_priv.h"

static struct dma_buf *mtk_mm_heap_allocate(struct dma_heap *heap,
					    unsigned long len,
					    u32 fd_flags,
					    u64 heap_flags)
{
	struct mtk_heap_priv_info *heap_priv = dma_heap_get_drvdata(heap);

	return system_heap_do_allocate(heap, len, fd_flags, heap_flags,
				       heap_priv ? heap_priv->uncached : false,
				       &mtk_mm_heap_buf_ops);
}

static const struct dma_heap_ops mtk_mm_heap_ops = {
	.allocate = mtk_mm_heap_allocate,
};

static int __init mtk_mm_heap_init(void)
{
	int ret;

	ret = mtk_heap_create("mtk_mm", &mtk_mm_heap_ops, true, true, true);
	if (ret)
		pr_err("multimedia heaps incomplete: %d\n", ret);

	/* Complete the former aggregate module's initialization in order. */
	ret = mtk_system_heap_post_mm_init(&mtk_mm_heap_ops);
	if (ret)
		pr_err("multimedia post-init failed: %d\n", ret);

	/* Published heap callbacks and backing pools have kernel lifetime. */
	return 0;
}

module_init(mtk_mm_heap_init);
/* No exit: registered heaps and their callbacks have kernel lifetime. */
MODULE_LICENSE("GPL");
MODULE_IMPORT_NS("DMA_BUF");
MODULE_IMPORT_NS("DMA_BUF_HEAP");
