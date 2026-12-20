<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import { CheckCircle2, WifiOff } from 'lucide-svelte';
	import { api } from '$lib/api';
	import { enqueueOfflineCapture } from '$lib/offlineQueue';

	let status = $state('Saving to Kept...');
	let offlineSaved = $state(false);
	let targetItemId = $state<string | null>(null);

	onMount(async () => {
		const sp = $page.url.searchParams;
		const rawUrl = (sp.get('url') || '').trim();
		const rawText = (sp.get('text') || '').trim();
		const rawTitle = (sp.get('title') || '').trim();

		const urlMatch = (rawUrl || rawText).match(/https?:\/\/[^\s<>"]+/);
		const extractedUrl = urlMatch ? urlMatch[0] : undefined;
		const notes = rawText.replace(extractedUrl || '', '').trim();

		if (!extractedUrl && !rawTitle && !notes) {
			goto('/');
			return;
		}

		const payload = {
			url: extractedUrl,
			title: rawTitle || undefined,
			personal_notes: notes,
			import_method: 'share_sheet',
			enqueue_processing: true
		};

		try {
			const res = await api.captureItem(payload);
			targetItemId = res.item.id;
			status = res.already_exists
				? 'Already in your library — merged any new notes.'
				: 'Saved to Kept! Queued for processing.';
			setTimeout(() => goto(`/items/${res.item.id}`), 900);
		} catch {
			enqueueOfflineCapture(payload);
			offlineSaved = true;
			status = 'Mac unreachable — saved to local offline queue for automatic sync.';
			setTimeout(() => goto('/'), 1400);
		}
	});
</script>

<div class="max-w-md mx-auto py-16 text-center space-y-4">
	<div class="surface-card p-6 space-y-3">
		<div class="flex justify-center">
			{#if offlineSaved}
				<WifiOff size={28} style="color: var(--warning);" />
			{:else}
				<CheckCircle2 size={28} style="color: var(--accent);" />
			{/if}
		</div>
		<p class="text-base font-medium" style="color: var(--text-ink);">{status}</p>
		{#if targetItemId}
			<a href="/items/{targetItemId}" class="btn-secondary inline-block text-sm" style="text-decoration: none;">
				Open Item
			</a>
		{/if}
	</div>
</div>
