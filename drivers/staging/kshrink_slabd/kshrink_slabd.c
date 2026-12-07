// SPDX-License-Identifier: GPL-2.0-only
/*
 * Copyright (C) 2024 Xiaomi Ltd.
 *
 * Asynchronous slab reclaim, ported from the R54 kshrink_slabd module.
 */
#define pr_fmt(fmt) "shrink_async: " fmt

#include <linux/cpufreq.h>
#include <linux/errno.h>
#include <linux/freezer.h>
#include <linux/gfp.h>
#include <linux/init.h>
#include <linux/jiffies.h>
#include <linux/kthread.h>
#include <linux/memcontrol.h>
#include <linux/module.h>
#include <linux/sched.h>
#include <linux/spinlock.h>
#include <linux/swap.h>
#include <linux/wait.h>
#include <trace/hooks/vmscan.h>

#define SHRINK_SLABD_NAME "kshrink_slabd"

extern unsigned long shrink_slab(gfp_t gfp_mask, int nid,
				 struct mem_cgroup *memcg, int priority);

static struct task_struct *shrink_slabd_tsk;
static bool async_shrink_slabd_setup;
static wait_queue_head_t shrink_slabd_wait;

static struct async_slabd_parameter {
	struct mem_cgroup *memcg;
	gfp_t gfp_mask;
	atomic_t runnable;
	int nid;
	int priority;
} asp;
static DEFINE_SPINLOCK(asp_lock);

static inline bool is_shrink_slabd_task(struct task_struct *tsk)
{
	return shrink_slabd_tsk == tsk;
}

static bool wakeup_shrink_slabd(gfp_t gfp_mask, int nid,
				struct mem_cgroup *memcg, int priority)
{
	unsigned long flags;
	bool queued = false;

	spin_lock_irqsave(&asp_lock, flags);
	if (!READ_ONCE(async_shrink_slabd_setup) ||
	    atomic_read(&asp.runnable))
		goto out_unlock;

	/* The worker can outlive the calling reclaim context. */
	if (!mem_cgroup_tryget(memcg))
		goto out_unlock;

	asp.gfp_mask = gfp_mask;
	asp.nid = nid;
	asp.memcg = memcg;
	asp.priority = priority;
	atomic_set(&asp.runnable, 1);
	queued = true;

out_unlock:
	spin_unlock_irqrestore(&asp_lock, flags);
	if (queued)
		wake_up_interruptible(&shrink_slabd_wait);

	return queued;
}

static void set_async_slabd_cpus(void)
{
	struct cpumask mask;
	pg_data_t *pgdat = NODE_DATA(0);
	unsigned int cpu, max_freq = 0;
	struct cpufreq_policy *policy_max = NULL;
	static bool set_slabd_cpus_success;

	if (likely(set_slabd_cpus_success))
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

static int kshrink_slabd_func(void *p)
{
	int ret;

	current->flags |= PF_MEMALLOC | PF_KSWAPD;
	set_freezable();

	while (!kthread_should_stop()) {
		struct mem_cgroup *memcg;
		gfp_t gfp_mask;
		unsigned long flags;
		int nid, priority;

		ret = wait_event_freezable(shrink_slabd_wait,
					atomic_read(&asp.runnable) == 1 ||
					kthread_should_stop());
		if (ret < 0)
			continue;
		if (kthread_should_stop())
			break;

		set_async_slabd_cpus();

		spin_lock_irqsave(&asp_lock, flags);
		nid = asp.nid;
		gfp_mask = asp.gfp_mask;
		priority = asp.priority;
		memcg = asp.memcg;
		asp.memcg = NULL;
		spin_unlock_irqrestore(&asp_lock, flags);

		shrink_slab(gfp_mask, nid, memcg, priority);
		mem_cgroup_put(memcg);

		spin_lock_irqsave(&asp_lock, flags);
		atomic_set(&asp.runnable, 0);
		spin_unlock_irqrestore(&asp_lock, flags);
	}

	current->flags &= ~(PF_MEMALLOC | PF_KSWAPD);
	return 0;
}

static void should_shrink_async(void *data, gfp_t gfp_mask, int nid,
				struct mem_cgroup *memcg, int priority,
				bool *bypass)
{
	static unsigned long prev_jiffies;
	unsigned long curr_jiffies;

	*bypass = false;
	if (unlikely(!READ_ONCE(async_shrink_slabd_setup)) ||
	    is_shrink_slabd_task(current))
		return;

	curr_jiffies = jiffies;
	if (curr_jiffies - prev_jiffies < HZ) {
		prev_jiffies = curr_jiffies;
		return;
	}
	prev_jiffies = curr_jiffies;

	/* If a job is already pending, retain synchronous reclaim instead. */
	*bypass = wakeup_shrink_slabd(gfp_mask, nid, memcg, priority);
}

static int register_shrink_async_vendor_hooks(void)
{
	return register_trace_android_vh_shrink_slab_bypass(
		should_shrink_async, NULL);
}

static void unregister_shrink_async_vendor_hooks(void)
{
	unregister_trace_android_vh_shrink_slab_bypass(
		should_shrink_async, NULL);
}

static int __init shrink_async_init(void)
{
	int ret;

	init_waitqueue_head(&shrink_slabd_wait);
	atomic_set(&asp.runnable, 0);

	ret = register_shrink_async_vendor_hooks();
	if (ret) {
		pr_err("register shrink_slab bypass hook failed: %d\n", ret);
		return ret;
	}

	shrink_slabd_tsk = kthread_run(kshrink_slabd_func, NULL,
				       SHRINK_SLABD_NAME);
	if (IS_ERR_OR_NULL(shrink_slabd_tsk)) {
		ret = shrink_slabd_tsk ? PTR_ERR(shrink_slabd_tsk) : -ENOMEM;
		shrink_slabd_tsk = NULL;
		unregister_shrink_async_vendor_hooks();
		pr_err("failed to start %s: %d\n", SHRINK_SLABD_NAME, ret);
		return ret;
	}

	WRITE_ONCE(async_shrink_slabd_setup, true);
	pr_info("kshrink_async initialized\n");
	return 0;
}

static void __exit shrink_async_exit(void)
{
	struct mem_cgroup *memcg;
	unsigned long flags;

	WRITE_ONCE(async_shrink_slabd_setup, false);
	unregister_shrink_async_vendor_hooks();

	if (shrink_slabd_tsk) {
		kthread_stop(shrink_slabd_tsk);
		shrink_slabd_tsk = NULL;
	}

	spin_lock_irqsave(&asp_lock, flags);
	memcg = asp.memcg;
	asp.memcg = NULL;
	atomic_set(&asp.runnable, 0);
	spin_unlock_irqrestore(&asp_lock, flags);
	mem_cgroup_put(memcg);

	pr_info("kshrink_async exited\n");
}

module_init(shrink_async_init);
module_exit(shrink_async_exit);

MODULE_LICENSE("GPL v2");
MODULE_DESCRIPTION("Asynchronous slab reclaim");
