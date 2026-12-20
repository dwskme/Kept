<script lang="ts">
	import { onMount } from 'svelte';
	import { Play, RotateCcw, AlertTriangle, CheckCircle2 } from 'lucide-svelte';
	import { api, type ItemSummary, type ProcessingJob } from '$lib/api';

	let inboxItems = $state<ItemSummary[]>([]);
	let counts = $state({ total: 0, queued_or_running: 0, failed: 0, needs_review: 0, unavailable: 0 });
	let jobs = $state<ProcessingJob[]>([]);
	let running = $state(false);

	async function loadInbox() {
		try {
			const [ib, j] = await Promise.all([api.getInbox(), api.listJobs()]);
			inboxItems = ib.items;
			counts = ib.counts;
			jobs = j;
		} catch (err) {
			console.error(err);
		}
	}

	async function runNext() {
		running = true;
		try {
			await api.runNextJob();
			await loadInbox();
		} finally {
			running = false;
		}
	}

	async function retry(jobId: string) {
		await api.retryJob(jobId);
		await loadInbox();
	}

	onMount(loadInbox);
</script>

<div class="space-y-6">
	<div class="flex flex-wrap items-center justify-between gap-3">
		<div>
			<h1 class="text-2xl font-semibold tracking-tight">Inbox & Processing</h1>
			<p class="text-sm mt-1" style="color: var(--text-muted);">
				Queued jobs, unavailable sources, and drafts awaiting review.
			</p>
		</div>
		<button type="button" class="btn-primary inline-flex items-center gap-1.5" onclick={runNext} disabled={running}>
			<Play size={14} /> {running ? 'Running...' : 'Run Next Queued Job'}
		</button>
	</div>

	<div class="grid grid-cols-2 md:grid-cols-4 gap-3">
		<div class="surface-card p-4">
			<div class="text-xs" style="color: var(--text-muted);">Queued / Running</div>
			<div class="text-2xl font-semibold mt-1">{counts.queued_or_running}</div>
		</div>
		<div class="surface-card p-4">
			<div class="text-xs" style="color: var(--text-muted);">Needs Review</div>
			<div class="text-2xl font-semibold mt-1">{counts.needs_review}</div>
		</div>
		<div class="surface-card p-4">
			<div class="text-xs" style="color: var(--text-muted);">Source Unavailable</div>
			<div class="text-2xl font-semibold mt-1" style="color: var(--warning);">{counts.unavailable}</div>
		</div>
		<div class="surface-card p-4">
			<div class="text-xs" style="color: var(--text-muted);">Failed Jobs</div>
			<div class="text-2xl font-semibold mt-1" style="color: var(--danger);">{counts.failed}</div>
		</div>
	</div>

	<section class="surface-card p-5 space-y-3">
		<h2 class="text-sm font-semibold" style="color: var(--text-muted);">Items Needing Attention</h2>
		{#if inboxItems.length === 0}
			<p class="text-sm flex items-center gap-2 py-4" style="color: var(--accent);">
				<CheckCircle2 size={16} /> Inbox is clear.
			</p>
		{:else}
			<div class="divide-y" style="border-color: var(--border);">
				{#each inboxItems as item}
					<div class="py-3 flex items-center justify-between gap-4">
						<div class="min-w-0">
							<a href="/items/{item.id}" class="font-medium text-sm underline block truncate" style="color: var(--text-ink);">
								{item.title}
							</a>
							<div class="text-xs mt-0.5 flex flex-wrap gap-2" style="color: var(--text-muted);">
								<span>{item.platform}</span>
								<span>processing: {item.processing_status}</span>
								<span>source: {item.source_availability}</span>
								<span>review: {item.review_status}</span>
							</div>
						</div>
						<a href="/items/{item.id}" class="btn-secondary text-xs shrink-0" style="text-decoration: none;">
							Inspect
						</a>
					</div>
				{/each}
			</div>
		{/if}
	</section>

	<section class="surface-card p-5 space-y-3">
		<h2 class="text-sm font-semibold" style="color: var(--text-muted);">Recent Background Jobs</h2>
		{#if jobs.length === 0}
			<p class="text-sm" style="color: var(--text-muted);">No jobs recorded yet.</p>
		{:else}
			<div class="divide-y" style="border-color: var(--border);">
				{#each jobs.slice(0, 20) as job}
					<div class="py-2.5 flex items-center justify-between gap-3 text-xs">
						<div class="min-w-0 space-y-0.5">
							<div class="font-medium flex items-center gap-2">
								<span>{job.status}</span>
								<span style="color: var(--text-muted);">attempt {job.attempts}/{job.max_attempts}</span>
								{#if job.error_code}
									<span class="inline-flex items-center gap-1" style="color: var(--warning);">
										<AlertTriangle size={12} /> {job.error_code}
									</span>
								{/if}
							</div>
							{#if job.error_message}
								<p class="truncate" style="color: var(--text-muted);">{job.error_message}</p>
							{/if}
						</div>
						<div class="flex items-center gap-2 shrink-0">
							<a href="/items/{job.item_id}" class="underline" style="color: var(--text-muted);">Item</a>
							{#if job.status === 'failed' || job.status === 'completed_with_warnings'}
								<button type="button" class="btn-secondary inline-flex items-center gap-1 text-xs" onclick={() => retry(job.id)}>
									<RotateCcw size={12} /> Retry
								</button>
							{/if}
						</div>
					</div>
				{/each}
			</div>
		{/if}
	</section>
</div>
