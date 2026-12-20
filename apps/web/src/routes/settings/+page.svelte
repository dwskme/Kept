<script lang="ts">
	import { onMount } from 'svelte';
	import { Download, KeyRound } from 'lucide-svelte';
	import { api } from '$lib/api';

	let runtime = $state<Record<string, unknown> | null>(null);
	let apiToken = $state('');
	let savedMsg = $state<string | null>(null);

	onMount(async () => {
		if (typeof localStorage !== 'undefined') {
			apiToken = localStorage.getItem('kept_api_token') || '';
		}
		try {
			runtime = await api.settings();
		} catch (err) {
			console.error(err);
		}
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

	function formatBytes(bytes: unknown): string {
		const n = Number(bytes || 0);
		if (n < 1024) return `${n} B`;
		if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
		return `${(n / (1024 * 1024)).toFixed(1)} MB`;
	}
</script>

<div class="space-y-6 max-w-2xl">
	<div>
		<h1 class="text-2xl font-semibold tracking-tight">Settings & Export</h1>
		<p class="text-sm mt-1" style="color: var(--text-muted);">
			Local runtime configuration, Obsidian vault export, and remote Tailscale authentication.
		</p>
	</div>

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
				<dt style="color: var(--text-muted);">Max Frames / Item</dt>
				<dd>{runtime.max_frames_per_item}</dd>
				<dt style="color: var(--text-muted);">Cloudflare Relay</dt>
				<dd>{runtime.capture_relay_configured ? 'Configured' : 'Not configured'}</dd>
			</dl>
		</section>
	{/if}
</div>
