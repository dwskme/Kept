<script lang="ts">
	import { onMount } from 'svelte';
	import { Download, KeyRound, Play, RotateCcw, Plus, RefreshCw, AlertTriangle, CheckCircle2 } from 'lucide-svelte';
	import { api, type ItemSummary, type ProcessingJob } from '$lib/api';

	let runtime = $state<Record<string, unknown> | null>(null);
	let inboxItems = $state<ItemSummary[]>([]);
	let counts = $state({ total: 0, queued_or_running: 0, failed: 0, needs_review: 0, unavailable: 0 });
	let jobs = $state<ProcessingJob[]>([]);
	let apiToken = $state('');
	let savedMsg = $state<string | null>(null);
	let syncMsg = $state<string | null>(null);
	let running = $state(false);

	async function loadAll() {
		try {
			const [rt, ib, j] = await Promise.all([api.settings(), api.getInbox(), api.listJobs()]);
			runtime = rt;
			inboxItems = ib.items;
			counts = ib.counts;
			jobs = j;
		} catch (err) {
			console.error(err);
		}
	}

	onMount(() => {
		if (typeof localStorage !== 'undefined') {
			apiToken = localStorage.getItem('kept_api_token') || '';
		}
		loadAll();
	});

	function saveToken(e: SubmitEvent) {
		e.preventDefault();
		if (typeof localStorage !== 'undefined') {
			if (apiToken.trim()) {
				localStorage.setItem('kept_api_token', apiToken.trim());
			} else {
				localStorage.removeItem('kept_api_token');
			}
		}
		savedMsg = 'API token saved in browser.';
	}

	async function runNext() {
		running = true;
		try {
			await api.runNextJob();
			await loadAll();
		} finally {
			running = false;
		}
	}

	async function syncTelegram() {
		syncMsg = null;
		const res = await api.syncTelegram();
		syncMsg = `Telegram synced: ${res.ingested} message(s) ingested.`;
		await loadAll();
	}

	async function syncRelay() {
		syncMsg = null;
		const res = await api.syncRelay();
		syncMsg = `Relay synced: ${res.ingested} item(s) ingested.`;
		await loadAll();
	}

	async function retry(jobId: string) {
		await api.retryJob(jobId);
		await loadAll();
	}

	function formatBytes(bytes: unknown): string {
		const n = Number(bytes || 0);
		if (n < 1024) return `${n} B`;
		if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
		return `${(n / (1024 * 1024)).toFixed(1)} MB`;
	}
</script>

<div class="space-y-6 max-w-3xl">
	<div class="flex flex-wrap items-center justify-between gap-3">
		<div>
			<h1 class="text-2xl font-semibold tracking-tight">Settings & Queue</h1>
			<p class="text-sm mt-1" style="color: var(--text-muted);">
				Processing queue, phone capture sync, Obsidian export, and local runtime configuration.
			</p>
		</div>
		<button
			type="button"
			class="btn-primary inline-flex items-center gap-1.5"
			onclick={() => window.dispatchEvent(new CustomEvent('kept:open-capture'))}
		>
			<Plus size={15} /> Manual Add
		</button>
	</div>

	<!-- Processing Queue / Inbox (tucked inside Settings) -->
	<section class="surface-card p-5 space-y-4">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<h2 class="text-sm font-semibold" style="color: var(--text-muted);">Processing Queue & Review</h2>
			<div class="flex flex-wrap gap-2">
				<button type="button" class="btn-secondary inline-flex items-center gap-1.5 text-xs" onclick={syncTelegram}>
					<RefreshCw size={12} /> Sync Telegram
				</button>
				<button type="button" class="btn-secondary inline-flex items-center gap-1.5 text-xs" onclick={syncRelay}>
					<RefreshCw size={12} /> Sync Relay
				</button>
				<button type="button" class="btn-primary inline-flex items-center gap-1.5 text-xs" onclick={runNext} disabled={running}>
					<Play size={12} /> {running ? 'Running...' : 'Run Next Job'}
				</button>
			</div>
		</div>

		{#if syncMsg}
			<p class="text-xs font-medium" style="color: var(--accent);">{syncMsg}</p>
		{/if}

		<div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
			<div class="p-3 rounded-lg border" style="border-color: var(--border);">
				<div class="text-xs" style="color: var(--text-muted);">Queued</div>
				<div class="text-xl font-semibold mt-0.5">{counts.queued_or_running}</div>
			</div>
			<div class="p-3 rounded-lg border" style="border-color: var(--border);">
				<div class="text-xs" style="color: var(--text-muted);">Needs Review</div>
				<div class="text-xl font-semibold mt-0.5">{counts.needs_review}</div>
			</div>
			<div class="p-3 rounded-lg border" style="border-color: var(--border);">
				<div class="text-xs" style="color: var(--text-muted);">Unavailable</div>
				<div class="text-xl font-semibold mt-0.5" style="color: var(--warning);">{counts.unavailable}</div>
			</div>
			<div class="p-3 rounded-lg border" style="border-color: var(--border);">
				<div class="text-xs" style="color: var(--text-muted);">Failed</div>
				<div class="text-xl font-semibold mt-0.5" style="color: var(--danger);">{counts.failed}</div>
			</div>
		</div>

		{#if inboxItems.length === 0}
			<p class="text-sm flex items-center gap-2 pt-1" style="color: var(--accent);">
				<CheckCircle2 size={15} /> All items processed and clear.
			</p>
		{:else}
			<div class="divide-y" style="border-color: var(--border);">
				{#each inboxItems.slice(0, 15) as item}
					<div class="py-2.5 flex items-center justify-between gap-3">
						<div class="min-w-0">
							<a href="/items/{item.id}" class="text-sm font-medium underline block truncate" style="color: var(--text-ink);">
								{item.title}
							</a>
							<div class="text-xs flex flex-wrap gap-2" style="color: var(--text-muted);">
								<span>{item.platform}</span>
								<span>processing: {item.processing_status}</span>
								<span>source: {item.source_availability}</span>
							</div>
						</div>
						<a href="/items/{item.id}" class="btn-secondary text-xs shrink-0" style="text-decoration: none;">Inspect</a>
					</div>
				{/each}
			</div>
		{/if}

		{#if jobs.some((j) => j.status === 'failed' || j.status === 'completed_with_warnings')}
			<div class="pt-2 space-y-2">
				<h3 class="text-xs font-semibold" style="color: var(--text-muted);">Jobs with Warnings / Errors</h3>
				{#each jobs.filter((j) => j.status === 'failed' || j.status === 'completed_with_warnings').slice(0, 8) as job}
					<div class="flex items-center justify-between gap-2 text-xs py-1">
						<span class="truncate inline-flex items-center gap-1.5" style="color: var(--warning);">
							<AlertTriangle size={12} /> {job.error_message || job.status}
						</span>
						<button type="button" class="btn-secondary inline-flex items-center gap-1 text-xs shrink-0" onclick={() => retry(job.id)}>
							<RotateCcw size={12} /> Retry
						</button>
					</div>
				{/each}
			</div>
		{/if}
	</section>

	<section class="surface-card p-5 space-y-3">
		<h2 class="text-sm font-semibold" style="color: var(--text-muted);">Export Full Knowledge Library</h2>
		<p class="text-sm" style="color: var(--text-muted);">
			Download your entire library as an Obsidian-compatible Markdown vault (YAML frontmatter, category Maps of Content, [[wikilinks]], and preserved keyframes).
		</p>
		<div>
			<a href="/api/export/obsidian" class="btn-primary inline-flex items-center gap-2" style="text-decoration: none;">
				<Download size={15} /> Download Obsidian Vault (.zip)
			</a>
		</div>
	</section>

	<form class="surface-card p-5 space-y-3" onsubmit={saveToken}>
		<div class="flex items-center gap-2">
			<KeyRound size={16} style="color: var(--accent);" />
			<h2 class="text-sm font-semibold" style="color: var(--text-muted);">Private Access Token (for Tailscale)</h2>
		</div>
		<input
			type="password"
			bind:value={apiToken}
			placeholder="Optional bearer token matching API_AUTH_TOKEN in .env"
			class="w-full px-3 py-2 rounded-lg border text-sm"
			style="border-color: var(--border); background-color: var(--bg-canvas);"
		/>
		<div class="flex items-center justify-between">
			{#if savedMsg}
				<span class="text-xs" style="color: var(--accent);">{savedMsg}</span>
			{:else}
				<span></span>
			{/if}
			<button type="submit" class="btn-secondary">Save Token</button>
		</div>
	</form>

	{#if runtime}
		<section class="surface-card p-5 space-y-2">
			<h2 class="text-sm font-semibold" style="color: var(--text-muted);">Mac Backend Runtime</h2>
			<dl class="grid grid-cols-2 gap-y-2 text-sm">
				<dt style="color: var(--text-muted);">Environment</dt>
				<dd>{runtime.app_env}</dd>
				<dt style="color: var(--text-muted);">AI Provider / Model</dt>
				<dd>{runtime.ai_provider} ({runtime.ai_model})</dd>
				<dt style="color: var(--text-muted);">STT Provider / Model</dt>
				<dd>{runtime.stt_provider} ({runtime.stt_model})</dd>
				<dt style="color: var(--text-muted);">Preserved Asset Storage</dt>
				<dd>{formatBytes(runtime.asset_storage_bytes)}</dd>
				<dt style="color: var(--text-muted);">Telegram Bot Capture</dt>
				<dd>{runtime.telegram_configured ? 'Configured' : 'Not configured'}</dd>
				<dt style="color: var(--text-muted);">Cloudflare Relay</dt>
				<dd>{runtime.capture_relay_configured ? 'Configured' : 'Not configured'}</dd>
			</dl>
		</section>
	{/if}
</div>
