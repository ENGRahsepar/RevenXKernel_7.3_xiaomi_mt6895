// SPDX-License-Identifier: GPL-2.0-only
/*
 * Copyright (c) 2020-2021, The Linux Foundation. All rights reserved.
 *
 * Asynchronous LRUVEC reclaim, ported from R54 to folio-based vmscan.
 */

#include <linux/cpufreq.h>
#include <linux/freezer.h>
#include <linux/gfp.h>
#include <linux/init.h>
#include <linux/kthread.h>
#include <linux/list.h>
#include <linux/memcontrol.h>
#include <linux/mm.h>
#include <linux/mm_inline.h>
#include <linux/module.h>
#include <linux/pagemap.h>
#include <linux/proc_fs.h>
#include <linux/rmap.h>
#include <linux/rwsem.h>
#include <linux/spinlock.h>
#include <linux/swap.h>
#include <linux/wait.h>
#include <trace/hooks/mm.h>
#include <trace/hooks/vmscan.h>

#include "../../../mm/internal.h"

static LIST_HEAD(lru_inactive);

#define SHRINK_LRUVECD_HIGH	0x1000	/* 16 MiB with 4 KiB base pages */
#define PG_nolockdelay		(__NR_PAGEFLAGS + 2)
#define PG_skiped_lock		(__NR_PAGEFLAGS + 3)

/* R54 stores these two atomic metadata bits in the head folio's flags word. */
static inline unsigned long *kshrink_folio_flags(const struct folio *folio)
{
	return (unsigned long *)&folio->flags.f;
}

#define SetFolioNoLockDelay(folio) \
	set_bit(PG_nolockdelay, kshrink_folio_flags(folio))
#define TestFolioNoLockDelay(folio) \
	test_bit(PG_nolockdelay, kshrink_folio_flags(folio))
#define TestClearFolioNoLockDelay(folio) \
	test_and_clear_bit(PG_nolockdelay, kshrink_folio_flags(folio))
#define ClearFolioNoLockDelay(folio) \
	clear_bit(PG_nolockdelay, kshrink_folio_flags(folio))

#define SetFolioSkipedLock(folio) \
	set_bit(PG_skiped_lock, kshrink_folio_flags(folio))
#define ClearFolioSkipedLock(folio) \
	clear_bit(PG_skiped_lock, kshrink_folio_flags(folio))
#define FolioSkipedLock(folio) \
	test_bit(PG_skiped_lock, kshrink_folio_flags(folio))
#define TestClearFolioSkipedLock(folio) \
	test_and_clear_bit(PG_skiped_lock, kshrink_folio_flags(folio))

static bool async_shrink_lruvec_setup;
static struct task_struct *shrink_lruvec_tsk;
static atomic_t shrink_lruvec_runnable = ATOMIC_INIT(0);
static unsigned long shrink_lruvec_pages;
static unsigned long shrink_lruvec_pages_max;
static unsigned long shrink_lruvec_handle_pages;
static wait_queue_head_t shrink_lruvec_wait;
static spinlock_t l_inactive_lock;

static inline bool process_is_shrink_lruvecd(struct task_struct *tsk)
{
	return shrink_lruvec_tsk == tsk;
}

/* l_inactive_lock must be held. */
static void add_to_lruvecd_inactive_list(struct folio *folio)
{
	list_move(&folio->lru, &lru_inactive);

	shrink_lruvec_pages += folio_nr_pages(folio);
	if (shrink_lruvec_pages > shrink_lruvec_pages_max)
		shrink_lruvec_pages_max = shrink_lruvec_pages;
}

static void set_shrink_lruvecd_cpus(void)
{
	struct cpumask mask;
	pg_data_t *pgdat = NODE_DATA(0);
	unsigned int cpu, max_freq = 0;
	struct cpufreq_policy *policy_max = NULL;
	static bool set_slabd_cpus_success;

	if (unlikely(!READ_ONCE(async_shrink_lruvec_setup)) ||
	    likely(set_slabd_cpus_success))
		return;

	for_each_possible_cpu(cpu) {
		struct cpufreq_policy *policy = cpufreq_cpu_get(cpu);

		if (!policy)
			continue;

		if (!policy_max || policy->cpuinfo.max_freq >= max_freq) {
			if (policy_max)
				cpufreq_cpu_put(policy_max);
			policy_max = policy;
			max_freq = policy->cpuinfo.max_freq;
		} else {
			cpufreq_cpu_put(policy);
		}
	}

	if (!policy_max)
		return;

	cpumask_copy(&mask, cpumask_of_node(pgdat->node_id));
	cpumask_andnot(&mask, &mask, policy_max->related_cpus);
	cpufreq_cpu_put(policy_max);

	if (!cpumask_empty(&mask)) {
		set_cpus_allowed_ptr(current, &mask);
		set_slabd_cpus_success = true;
	}
}

static int shrink_lruvecd(void *p)
{
	LIST_HEAD(tmp_lru_inactive);
	int ret;

	current->flags |= PF_MEMALLOC | PF_KSWAPD;
	set_freezable();

	while (!kthread_should_stop()) {
		struct folio *folio, *next;

		ret = wait_event_freezable(shrink_lruvec_wait,
				atomic_read(&shrink_lruvec_runnable) == 1 ||
				kthread_should_stop());
		if (ret < 0)
			continue;
		if (kthread_should_stop())
			break;

		/* Allow producers to queue the next batch while this one runs. */
		atomic_set(&shrink_lruvec_runnable, 0);
		set_shrink_lruvecd_cpus();

		spin_lock_irq(&l_inactive_lock);
		if (list_empty(&lru_inactive)) {
			spin_unlock_irq(&l_inactive_lock);
			continue;
		}
		list_for_each_entry_safe(folio, next, &lru_inactive, lru) {
			list_move(&folio->lru, &tmp_lru_inactive);
			shrink_lruvec_pages -= folio_nr_pages(folio);
			shrink_lruvec_handle_pages += folio_nr_pages(folio);
		}
		spin_unlock_irq(&l_inactive_lock);

		reclaim_pages(&tmp_lru_inactive);
	}

	current->flags &= ~(PF_MEMALLOC | PF_KSWAPD);
	return 0;
}

static void handle_failed_page_trylock(void *data, struct list_head *folio_list)
{
	struct folio *folio, *next;
	bool shrink_lruvecd_is_full = false;
	bool pages_should_be_reclaim = false;
	LIST_HEAD(tmp_lru_inactive);

	if (unlikely(!READ_ONCE(async_shrink_lruvec_setup)) ||
	    list_empty(folio_list))
		return;

	if (unlikely(READ_ONCE(shrink_lruvec_pages) > SHRINK_LRUVECD_HIGH))
		shrink_lruvecd_is_full = true;

	list_for_each_entry_safe(folio, next, folio_list, lru) {
		ClearFolioNoLockDelay(folio);
		if (unlikely(TestClearFolioSkipedLock(folio))) {
			folio_clear_active(folio);
			if (!shrink_lruvecd_is_full)
				list_move(&folio->lru, &tmp_lru_inactive);
		}
	}

	if (unlikely(!list_empty(&tmp_lru_inactive))) {
		spin_lock_irq(&l_inactive_lock);
		list_for_each_entry_safe(folio, next, &tmp_lru_inactive, lru) {
			if (likely(!shrink_lruvecd_is_full)) {
				pages_should_be_reclaim = true;
				add_to_lruvecd_inactive_list(folio);
			}
		}
		spin_unlock_irq(&l_inactive_lock);
	}

	if (shrink_lruvecd_is_full || !pages_should_be_reclaim)
		return;

	if (atomic_cmpxchg(&shrink_lruvec_runnable, 0, 1) == 0)
		wake_up_interruptible(&shrink_lruvec_wait);
}

static void page_trylock_set(void *data, struct folio *folio)
{
	if (unlikely(!READ_ONCE(async_shrink_lruvec_setup)))
		return;

	ClearFolioSkipedLock(folio);

	if (unlikely(process_is_shrink_lruvecd(current))) {
		ClearFolioNoLockDelay(folio);
		return;
	}

	SetFolioNoLockDelay(folio);
}

static void do_page_trylock(void *data, const struct folio *folio,
			    struct rw_semaphore *sem, bool *got_lock,
			    bool *success)
{
	if (got_lock)
		*got_lock = false;
	*success = false;

	if (unlikely(!READ_ONCE(async_shrink_lruvec_setup)))
		return;

	if (TestClearFolioNoLockDelay(folio)) {
		*success = true;

		if (!sem)
			return;

		if (down_read_trylock(sem)) {
			if (got_lock)
				*got_lock = true;
		} else {
			SetFolioSkipedLock(folio);
		}
	}
}

static void page_trylock_get_result(void *data, struct folio *folio,
				    bool *trylock_fail)
{
	ClearFolioNoLockDelay(folio);
	*trylock_fail = false;

	if (unlikely(!READ_ONCE(async_shrink_lruvec_setup)) ||
	    unlikely(process_is_shrink_lruvecd(current)))
		return;

	if (FolioSkipedLock(folio))
		*trylock_fail = true;
}

static void page_trylock_clear(void *data, struct folio *folio)
{
	ClearFolioNoLockDelay(folio);
	ClearFolioSkipedLock(folio);
}

static int kshrink_lruvecd_status_show(struct seq_file *m, void *arg)
{
	seq_printf(m,
		   "kshrink_lruvecd_setup:     %s\n"
		   "shrink_lruvec_pages:     %lu\n"
		   "shrink_lruvec_handle_pages:     %lu\n"
		   "shrink_lruvec_pages_max:     %lu\n",
		   READ_ONCE(async_shrink_lruvec_setup) ? "enable" : "disable",
		   READ_ONCE(shrink_lruvec_pages),
		   READ_ONCE(shrink_lruvec_handle_pages),
		   READ_ONCE(shrink_lruvec_pages_max));
	seq_putc(m, '\n');
	return 0;
}

static int register_shrink_lruvecd_vendor_hooks(void)
{
	int ret;

	ret = register_trace_android_vh_handle_failed_page_trylock(
		handle_failed_page_trylock, NULL);
	if (ret)
		return ret;
	ret = register_trace_android_vh_page_trylock_set(page_trylock_set,
							 NULL);
	if (ret)
		goto err_handle_failed;
	ret = register_trace_android_vh_page_trylock_clear(page_trylock_clear,
							   NULL);
	if (ret)
		goto err_set;
	ret = register_trace_android_vh_page_trylock_get_result(
		page_trylock_get_result, NULL);
	if (ret)
		goto err_clear;
	ret = register_trace_android_vh_do_page_trylock(do_page_trylock, NULL);
	if (ret)
		goto err_get_result;

	return 0;

err_get_result:
	unregister_trace_android_vh_page_trylock_get_result(
		page_trylock_get_result, NULL);
err_clear:
	unregister_trace_android_vh_page_trylock_clear(page_trylock_clear,
							NULL);
err_set:
	unregister_trace_android_vh_page_trylock_set(page_trylock_set, NULL);
err_handle_failed:
	unregister_trace_android_vh_handle_failed_page_trylock(
		handle_failed_page_trylock, NULL);
	return ret;
}

static void unregister_shrink_lruvecd_vendor_hooks(void)
{
	unregister_trace_android_vh_do_page_trylock(do_page_trylock, NULL);
	unregister_trace_android_vh_page_trylock_get_result(
		page_trylock_get_result, NULL);
	unregister_trace_android_vh_page_trylock_clear(page_trylock_clear,
							NULL);
	unregister_trace_android_vh_page_trylock_set(page_trylock_set, NULL);
	unregister_trace_android_vh_handle_failed_page_trylock(
		handle_failed_page_trylock, NULL);
}

static int __init kshrink_lruvec_init(void)
{
	int ret;

	init_waitqueue_head(&shrink_lruvec_wait);
	spin_lock_init(&l_inactive_lock);

	ret = register_shrink_lruvecd_vendor_hooks();
	if (ret)
		return ret;

	shrink_lruvec_tsk = kthread_run(shrink_lruvecd, NULL,
					 "kshrink_lruvecd");
	if (IS_ERR_OR_NULL(shrink_lruvec_tsk)) {
		ret = shrink_lruvec_tsk ? PTR_ERR(shrink_lruvec_tsk) : -ENOMEM;
		shrink_lruvec_tsk = NULL;
		unregister_shrink_lruvecd_vendor_hooks();
		pr_err("failed to start kshrink_lruvecd: %d\n", ret);
		return ret;
	}

	if (!proc_create_single("kshrink_lruvecd_status", 0, NULL,
				kshrink_lruvecd_status_show)) {
		kthread_stop(shrink_lruvec_tsk);
		shrink_lruvec_tsk = NULL;
		unregister_shrink_lruvecd_vendor_hooks();
		return -ENOMEM;
	}

	WRITE_ONCE(async_shrink_lruvec_setup, true);
	pr_info("kshrink_lruvecd initialized\n");
	return 0;
}

static void __exit kshrink_lruvec_exit(void)
{
	WRITE_ONCE(async_shrink_lruvec_setup, false);
	unregister_shrink_lruvecd_vendor_hooks();

	if (shrink_lruvec_tsk) {
		kthread_stop(shrink_lruvec_tsk);
		shrink_lruvec_tsk = NULL;
	}

	/* Drain queued isolated folios through normal, hook-free reclaim. */
	if (!list_empty(&lru_inactive))
		reclaim_pages(&lru_inactive);
	atomic_set(&shrink_lruvec_runnable, 0);
	shrink_lruvec_pages = 0;
	shrink_lruvec_pages_max = 0;
	shrink_lruvec_handle_pages = 0;

	remove_proc_entry("kshrink_lruvecd_status", NULL);
}

module_init(kshrink_lruvec_init);
module_exit(kshrink_lruvec_exit);

MODULE_LICENSE("GPL v2");
MODULE_DESCRIPTION("Asynchronous LRUVEC reclaim");
