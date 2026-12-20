<script lang="ts">
	import { onMount } from 'svelte';
	import {
		Download,
		KeyRound,
		Play,
		RotateCcw,
		Plus,
		RefreshCw,
		AlertTriangle,
		CheckCircle2,
		Cpu,
		Save
	} from 'lucide-svelte';
	import { api, type ItemSummary, type ModelsResponse, type ProcessingJob } from '$lib/api';

	let runtime = $state<Record<string, unknown> | null>(null);
	let models = $state<ModelsResponse | null>(null);
	let inboxItems = $state<ItemSummary[]>([]);
	let counts = $state({ total: 0, queued_or_running: 0, failed: 0, needs_review: 0, unavailable: 0 });
	let jobs = $state<ProcessingJob[]>([]);

	let selectedAiProvider = $state('ollama');
	let selectedAiModel = $state('gemma3:4b');
	let selectedSttProvider = $state('mlx_whisper');
	let customPromptNotes = $state('');

	let apiToken = $state('');
	let savedMsg = $state<string | null>(null);
	let aiSavedMsg = $state<string | null>(null);
	let syncMsg = $state<string | null>(null);
	let running = $state(false);

	async function loadAll() {
		try {
			const [rt, md, ib, j] = await Promise.all([
				api.settings(),
				api.models(),
				api.getInbox(),
				api.listJobs()
			]);
			runtime = rt;
			models = md;
			selectedAiProvider = md.active_ai_provider;
			selectedAiModel = md.active_ai_model;
			selectedSttProvider = md.active_stt_provider;
			customPromptNotes = String(rt.master_prompt_notes || '');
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

	async function saveAiConfig(e: SubmitEvent) {
		e.preventDefault();
		aiSavedMsg = null;
		await api.updateSettings({
			ai_provider: selectedAiProvider,
			ai_model: selectedAiModel,
			stt_provider: selectedSttProvider,
			master_prompt_notes: customPromptNotes
		});
		aiSavedMsg = 'AI & prompt settings saved (stored in SQLite, .env untouched).';
		await loadAll();
	}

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
		if (n < 1024 * 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
		return `${(n / (1024 * 1024 * 1024)).toFixed(1)} GB`;
	}
</script>

<div class="space-y-6 max-w-3xl">
	<div class="flex flex-wrap items-center justify-between gap-3">
		<div>
			<h1 class="text-2xl font-semibold tracking-tight">Settings</h1>
			<p class="text-sm mt-1" style="color: var(--text-muted);">
				Switch local AI models, customize extraction rules, manage the queue, and export your library.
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

	<!-- In-App AI Model Switcher & Master Prompt -->
	<form class="surface-card p-5 space-y-4" onsubmit={saveAiConfig}>
		<div class="flex items-center gap-2">
			<Cpu size={16} style="color: var(--accent);" />
			<h2 class="text-sm font-semibold" style="color: var(--text-ink);">Local AI & Extraction Prompt</h2>
		</div>

		<div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cfg-provider">
					AI Provider
				</label>
				<select
					id="cfg-provider"
					bind:value={selectedAiProvider}
					class="w-full px-3 py-2 rounded-lg border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				>
					{#each models?.ai_providers || ['ollama', 'mock'] as p}
						<option value={p}>{p}</option>
					{/each}
				</select>
			</div>

			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cfg-model">
					Model
				</label>
				{#if selectedAiProvider === 'ollama' && models && models.ollama_models.length > 0}
					<select
						id="cfg-model"
						bind:value={selectedAiModel}
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					>
						{#each models.ollama_models as m}
							<option value={m.name}>{m.name} ({formatBytes(m.size_bytes)})</option>
						{/each}
					</select>
				{:else}
					<input
						id="cfg-model"
						type="text"
						bind:value={selectedAiModel}
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				{/if}
			</div>

			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cfg-stt">
					Speech-to-Text
				</label>
				<select
					id="cfg-stt"
					bind:value={selectedSttProvider}
					class="w-full px-3 py-2 rounded-lg border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				>
					{#each models?.stt_providers || ['mlx_whisper', 'mock'] as s}
						<option value={s}>{s}</option>
					{/each}
				</select>
			</div>
		</div>

		<div>
			<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cfg-prompt">
				Custom Master Prompt Preferences (anti-hook & prompt-injection guardrails are always active)
			</label>
			<textarea
				id="cfg-prompt"
				rows={2}
				bind:value={customPromptNotes}
				placeholder="e.g. Keep summaries to 1 sentence. Always tag football drills by skill."
				class="w-full px-3 py-2 rounded-lg border text-sm"
				style="border-color: var(--border); background-color: var(--bg-canvas);"
			></textarea>
		</div>

		<div class="flex items-center justify-between gap-2">
			{#if aiSavedMsg}
				<span class="text-xs font-medium" style="color: var(--accent);">{aiSavedMsg}</span>
			{:else}
				<span></span>
			{/if}
			<button type="submit" class="btn-primary inline-flex items-center gap-1.5 text-xs">
				<Save size={13} /> Apply Model Settings
			</button>
		</div>
	</form>

	<!-- Processing Queue & Sync -->
	<section class="surface-card p-5 space-y-4">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<h2 class="text-sm font-semibold" style="color: var(--text-ink);">Processing Queue & Phone Sync</h2>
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
				<CheckCircle2 size={15} /> All items processed.
			</p>
		{:else}
			<div class="divide-y" style="border-color: var(--border);">
				{#each inboxItems.slice(0, 12) as item}
					<div class="py-2.5 flex items-center justify-between gap-3">
						<div class="min-w-0">
							<a href="/items/{item.id}" class="text-sm font-medium underline block truncate" style="color: var(--text-ink);">
								{item.title}
							</a>
							<div class="text-xs flex flex-wrap gap-2" style="color: var(--text-muted);">
								<span>{item.platform}</span>
								<span>{item.processing_status}</span>
								<span>{item.source_availability}</span>
							</div>
						</div>
						<a href="/items/{item.id}" class="btn-secondary text-xs shrink-0" style="text-decoration: none;">Open</a>
					</div>
				{/each}
			</div>
		{/if}

		{#if jobs.some((j) => j.status === 'failed' || j.status === 'completed_with_warnings')}
			<div class="pt-2 space-y-2">
				{#each jobs.filter((j) => j.status === 'failed' || j.status === 'completed_with_warnings').slice(0, 6) as job}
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

	<!-- Export & Remote Access -->
	<section class="surface-card p-5 space-y-3">
		<h2 class="text-sm font-semibold" style="color: var(--text-ink);">Export Obsidian Vault</h2>
		<p class="text-sm" style="color: var(--text-muted);">
			Download all notes, categories, wikilinks, and preserved thumbnails as an Obsidian-ready .zip.
		</p>
		<div>
			<a href="/api/export/obsidian" class="btn-primary inline-flex items-center gap-2 text-xs" style="text-decoration: none;">
				<Download size={14} /> Download Obsidian Vault (.zip)
			</a>
		</div>
	</section>

	<form class="surface-card p-5 space-y-3" onsubmit={saveToken}>
		<div class="flex items-center gap-2">
			<KeyRound size={15} style="color: var(--accent);" />
			<h2 class="text-sm font-semibold" style="color: var(--text-ink);">Private Access Token (Tailscale)</h2>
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
			<button type="submit" class="btn-secondary text-xs">Save Token</button>
		</div>
	</form>

	{#if runtime}
		<section class="surface-card p-5 space-y-2">
			<h2 class="text-sm font-semibold" style="color: var(--text-muted);">Storage & Integrations</h2>
			<dl class="grid grid-cols-2 gap-y-1.5 text-xs">
				<dt style="color: var(--text-muted);">Preserved Asset Storage</dt>
				<dd>{formatBytes(runtime.asset_storage_bytes)}</dd>
				<dt style="color: var(--text-muted);">Telegram Bot</dt>
				<dd>{runtime.telegram_configured ? 'Configured' : 'Not configured'}</dd>
				<dt style="color: var(--text-muted);">Cloudflare Relay</dt>
				<dd>{runtime.capture_relay_configured ? 'Configured' : 'Not configured'}</dd>
			</dl>
		</section>
	{/if}
</div>
