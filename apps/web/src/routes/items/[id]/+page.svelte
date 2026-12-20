<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import {
		ArrowLeft,
		ExternalLink,
		RefreshCw,
		Trash2,
		Download,
		Upload,
		Link2,
		Save,
		AlertTriangle
	} from 'lucide-svelte';
	import { api, type ItemDetail, type ItemSummary } from '$lib/api';

	let item = $state<ItemDetail | null>(null);
	let allItems = $state<ItemSummary[]>([]);
	let loading = $state(true);
	let saving = $state(false);
	let statusMsg = $state<string | null>(null);

	// Editable fields
	let editTitle = $state('');
	let editCategory = $state('misc');
	let editSubcategory = $state('');
	let editDepth = $state<'full_capsule' | 'visual_tag_only' | 'link_only'>('full_capsule');
	let editSummary = $state('');
	let editNotes = $state('');
	let editTags = $state('');
	let editUserStatus = $state('to_try');
	let editPreservation = $state<'knowledge_capsule' | 'visual_snapshot' | 'link_only' | 'offline_archive'>('knowledge_capsule');

	// Manual recovery & linking
	let manualTranscript = $state('');
	let linkTargetId = $state('');
	let linkRelation = $state('related');
	let linkNote = $state('');
	let uploadFiles = $state<FileList | null>(null);

	const itemId = $derived($page.params.id ?? '');
	const canOpenOriginal = $derived(
		Boolean(item?.original_url) &&
			(item?.source_availability === 'available' || item?.source_availability === 'not_checked')
	);

	async function loadItem() {
		if (!itemId) return;
		loading = true;
		try {
			const [detail, list] = await Promise.all([api.getItem(itemId), api.listItems({ limit: '100' })]);
			item = detail;
			allItems = list.filter((i) => i.id !== itemId);
			editTitle = detail.knowledge?.title || detail.title;
			editCategory = detail.knowledge?.category || detail.category || 'misc';
			editSubcategory = detail.knowledge?.subcategory || '';
			editDepth = (detail.knowledge?.extraction_depth as typeof editDepth) || 'full_capsule';
			editSummary = detail.knowledge?.summary || '';
			editNotes = detail.personal_notes || '';
			editTags = detail.tags.join(', ');
			editUserStatus = detail.user_status;
			editPreservation = detail.preservation_mode as typeof editPreservation;
			manualTranscript = detail.transcript?.full_text || '';
		} catch (err) {
			console.error(err);
		} finally {
			loading = false;
		}
	}

	async function saveNotesOnly() {
		if (!item) return;
		saving = true;
		statusMsg = null;
		try {
			item = await api.updateItem(item.id, { personal_notes: editNotes });
			statusMsg = 'Notes saved.';
		} finally {
			saving = false;
		}
	}

	async function saveAllEdits(e: SubmitEvent) {
		e.preventDefault();
		if (!item) return;
		saving = true;
		statusMsg = null;
		try {
			const tags = editTags
				.split(',')
				.map((t) => t.trim())
				.filter(Boolean);
			item = await api.updateItem(item.id, {
				personal_notes: editNotes,
				user_status: editUserStatus,
				preservation_mode: editPreservation,
				tags,
				knowledge: {
					title: editTitle,
					category: editCategory,
					subcategory: editSubcategory,
					extraction_depth: editDepth,
					summary: editSummary
				}
			});
			statusMsg = 'Saved.';
		} finally {
			saving = false;
		}
	}

	async function handleReprocess() {
		if (!item) return;
		await api.processItem(item.id);
		await api.runNextJob();
		await loadItem();
		statusMsg = 'Reprocessed item.';
	}

	async function handleUpload(e: SubmitEvent) {
		e.preventDefault();
		if (!item || !uploadFiles || uploadFiles.length === 0) return;
		const file = uploadFiles[0];
		const kind = file.type.startsWith('video/')
			? 'video'
			: file.type.startsWith('audio/')
				? 'audio'
				: 'image';
		await api.uploadAsset(item.id, file, kind);
		uploadFiles = null;
		await loadItem();
		statusMsg = `Uploaded ${file.name}.`;
	}

	async function handleSaveTranscript() {
		if (!item || !manualTranscript.trim()) return;
		item = await api.upsertTranscript(item.id, manualTranscript.trim());
		statusMsg = 'Transcript saved.';
	}

	async function handleAddLink(e: SubmitEvent) {
		e.preventDefault();
		if (!item || !linkTargetId) return;
		await api.createLink(item.id, linkTargetId, linkRelation, linkNote);
		linkTargetId = '';
		linkNote = '';
		await loadItem();
	}

	async function handleDeleteLink(linkId: string) {
		await api.deleteLink(linkId);
		await loadItem();
	}

	async function handleDeleteItem() {
		if (!item) return;
		if (!confirm('Delete this item and its preserved assets?')) return;
		await api.deleteItem(item.id);
		goto('/');
	}

	onMount(loadItem);
</script>

{#if loading}
	<p class="text-sm py-12 text-center" style="color: var(--text-muted);">Loading...</p>
{:else if !item}
	<div class="surface-card p-8 text-center space-y-3 max-w-md mx-auto">
		<p class="text-base font-medium">Item not found</p>
		<a href="/" class="btn-secondary inline-flex items-center gap-1.5" style="text-decoration: none;">
			<ArrowLeft size={14} /> Back to Feed
		</a>
	</div>
{:else}
	<div class="max-w-2xl mx-auto space-y-6">
		<!-- Clean Top Bar with 1-Tap Open Original -->
		<div class="flex flex-wrap items-center justify-between gap-3">
			<a href="/" class="inline-flex items-center gap-1.5 text-sm" style="color: var(--text-muted); text-decoration: none;">
				<ArrowLeft size={16} /> Feed
			</a>

			<div class="flex items-center gap-2">
				{#if item.original_url}
					<a
						href={item.original_url}
						target="_blank"
						rel="noopener noreferrer"
						class="{canOpenOriginal ? 'btn-primary' : 'btn-secondary'} inline-flex items-center gap-1.5"
						style="text-decoration: none;"
					>
						<ExternalLink size={14} />
						<span>{canOpenOriginal ? 'Open Original' : 'Source Link'}</span>
					</a>
				{/if}
				<a
					href="/api/export/obsidian?item_id={item.id}"
					class="btn-secondary inline-flex items-center gap-1.5"
					style="text-decoration: none;"
					title="Export Obsidian ZIP"
				>
					<Download size={14} />
					<span class="hidden sm:inline">Export</span>
				</a>
			</div>
		</div>

		{#if statusMsg}
			<div
				class="px-4 py-2 rounded-xl border text-xs font-medium"
				style="background-color: var(--accent-soft); border-color: var(--accent); color: var(--accent);"
			>
				{statusMsg}
			</div>
		{/if}

		{#if item.source_availability !== 'available' && item.source_availability !== 'not_checked'}
			<div
				class="px-4 py-2.5 rounded-xl border text-xs flex items-center gap-2"
				style="background-color: var(--warning-soft); border-color: var(--border); color: var(--warning);"
			>
				<AlertTriangle size={14} class="shrink-0" />
				<span>Original source is {item.source_availability}. Your local capsule remains saved below.</span>
			</div>
		{/if}

		<!-- Hero Cover Thumbnail (if present) -->
		{#if item.thumbnail_url}
			<div class="rounded-2xl overflow-hidden border" style="border-color: var(--border); background-color: var(--bg-subtle);">
				<img
					src={item.thumbnail_url}
					alt={item.title}
					class="w-full max-h-[420px] object-contain mx-auto"
				/>
			</div>
		{/if}

		<!-- Dry, High-Signal Main Knowledge View -->
		<article class="surface-card p-6 space-y-5">
			<div class="space-y-2">
				<div class="flex flex-wrap items-center gap-2 text-xs" style="color: var(--text-muted);">
					<span class="px-2.5 py-0.5 rounded-full font-medium" style="background-color: var(--bg-subtle); color: var(--text-ink);">
						{item.category}{item.subcategory ? ` / ${item.subcategory}` : ''}
					</span>
					{#if item.creator_handle}
						<span>{item.creator_handle}</span>
					{:else}
						<span>{item.platform}</span>
					{/if}
				</div>

				<h1 class="text-xl sm:text-2xl font-semibold leading-snug" style="color: var(--text-ink);">
					{item.knowledge?.title || item.title}
				</h1>

				{#if item.tags.length > 0}
					<div class="flex flex-wrap gap-1.5 pt-1">
						{#each item.tags as tag}
							<span class="px-2 py-0.5 rounded-md text-xs" style="background-color: var(--bg-subtle); color: var(--text-muted);">
								#{tag}
							</span>
						{/each}
					</div>
				{/if}
			</div>

			{#if item.knowledge?.summary}
				<p class="text-sm sm:text-base leading-relaxed" style="color: var(--text-ink);">
					{item.knowledge.summary}
				</p>
			{/if}

			{#if item.knowledge && item.knowledge.key_points.length > 0}
				<div class="space-y-2">
					<h2 class="text-xs font-semibold" style="color: var(--text-muted);">Main points</h2>
					<ul class="space-y-1.5 text-sm pl-4 list-disc leading-relaxed">
						{#each item.knowledge.key_points as pt}
							<li>{pt.text}</li>
						{/each}
					</ul>
				</div>
			{/if}

			{#if item.knowledge && item.knowledge.steps.length > 0}
				<div class="space-y-2">
					<h2 class="text-xs font-semibold" style="color: var(--text-muted);">Steps</h2>
					<ol class="space-y-1.5 text-sm pl-4 list-decimal leading-relaxed">
						{#each item.knowledge.steps as st}
							<li>{st.text}</li>
						{/each}
					</ol>
				</div>
			{/if}

			{#if item.knowledge && item.knowledge.caveats.length > 0}
				<div class="space-y-1.5">
					<h2 class="text-xs font-semibold" style="color: var(--text-muted);">Caveats</h2>
					<ul class="space-y-1 text-sm pl-4 list-disc" style="color: var(--text-muted);">
						{#each item.knowledge.caveats as c}
							<li>{c.text}</li>
						{/each}
					</ul>
				</div>
			{/if}

			<!-- Quick Personal Notes -->
			<div class="pt-3 border-t space-y-2" style="border-color: var(--border);">
				<label class="block text-xs font-medium" style="color: var(--text-muted);" for="quick-notes">
					Your notes
				</label>
				<textarea
					id="quick-notes"
					rows={2}
					bind:value={editNotes}
					placeholder="Add your own takeaway or reminder..."
					class="w-full px-3 py-2 rounded-xl border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				></textarea>
				<div class="flex justify-end">
					<button type="button" class="btn-secondary text-xs inline-flex items-center gap-1.5" onclick={saveNotesOnly} disabled={saving}>
						<Save size={13} /> Save note
					</button>
				</div>
			</div>
		</article>

		<!-- Connected Knowledge (only shown when links exist) -->
		{#if item.links.length > 0}
			<section class="surface-card p-5 space-y-2.5">
				<h2 class="text-xs font-semibold" style="color: var(--text-muted);">Connected items</h2>
				<ul class="space-y-1.5 text-sm">
					{#each item.links as lnk}
						{@const targetId = lnk.source_item_id === item.id ? lnk.target_item_id : lnk.source_item_id}
						<li class="flex items-center justify-between gap-2">
							<div class="flex items-center gap-2 min-w-0">
								<Link2 size={14} style="color: var(--accent);" class="shrink-0" />
								<a href="/items/{targetId}" class="underline truncate" style="color: var(--text-ink);">
									{lnk.target_title || targetId}
								</a>
							</div>
							<button type="button" class="text-xs underline shrink-0" style="color: var(--danger);" onclick={() => handleDeleteLink(lnk.id)}>
								Remove
							</button>
						</li>
					{/each}
				</ul>
			</section>
		{/if}

		<!-- Secondary Details & Controls (Tucked Away Cleanly) -->
		<details class="surface-card p-5">
			<summary class="text-sm font-medium cursor-pointer select-none" style="color: var(--text-ink);">
				Edit, organize & link
			</summary>
			<form class="space-y-4 pt-4" onsubmit={saveAllEdits}>
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-title">Title</label>
					<input
						id="ed-title"
						type="text"
						bind:value={editTitle}
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				</div>

				<div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
					<div>
						<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-cat">Category</label>
						<input id="ed-cat" type="text" bind:value={editCategory} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);" />
					</div>
					<div>
						<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-sub">Subcategory</label>
						<input id="ed-sub" type="text" bind:value={editSubcategory} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);" />
					</div>
					<div>
						<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-depth">Depth</label>
						<select id="ed-depth" bind:value={editDepth} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);">
							<option value="full_capsule">Full capsule</option>
							<option value="visual_tag_only">Visual / tag only</option>
							<option value="link_only">Link only</option>
						</select>
					</div>
				</div>

				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-sum">Summary</label>
					<textarea id="ed-sum" rows={2} bind:value={editSummary} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);"></textarea>
				</div>

				<div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
					<div>
						<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-tags">Tags</label>
						<input id="ed-tags" type="text" bind:value={editTags} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);" />
					</div>
					<div>
						<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-status">Status</label>
						<select id="ed-status" bind:value={editUserStatus} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);">
							<option value="to_try">To try</option>
							<option value="tried">Tried</option>
							<option value="reference">Reference</option>
							<option value="archived">Archived</option>
						</select>
					</div>
					<div>
						<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-pres">Preservation</label>
						<select id="ed-pres" bind:value={editPreservation} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);">
							<option value="knowledge_capsule">Knowledge capsule</option>
							<option value="visual_snapshot">Visual snapshot</option>
							<option value="link_only">Link only</option>
							<option value="offline_archive">Offline archive</option>
						</select>
					</div>
				</div>

				<div class="flex flex-wrap items-center justify-between gap-2 pt-2">
					<div class="flex gap-2">
						<button type="button" class="btn-secondary text-xs inline-flex items-center gap-1" onclick={handleReprocess}>
							<RefreshCw size={13} /> Re-process
						</button>
						<button type="button" class="btn-secondary text-xs inline-flex items-center gap-1" style="color: var(--danger);" onclick={handleDeleteItem}>
							<Trash2 size={13} /> Delete
						</button>
					</div>
					<button type="submit" class="btn-primary text-xs inline-flex items-center gap-1.5" disabled={saving}>
						<Save size={13} /> Save Edits
					</button>
				</div>
			</form>

			{#if allItems.length > 0}
				<form class="flex flex-col sm:flex-row gap-2 pt-4 mt-4 border-t" style="border-color: var(--border);" onsubmit={handleAddLink}>
					<select bind:value={linkTargetId} class="flex-1 px-3 py-1.5 rounded-lg border text-xs" style="border-color: var(--border); background-color: var(--bg-canvas);">
						<option value="">Link to another saved item...</option>
						{#each allItems as cand}
							<option value={cand.id}>{cand.title} ({cand.category})</option>
						{/each}
					</select>
					<select bind:value={linkRelation} class="px-3 py-1.5 rounded-lg border text-xs" style="border-color: var(--border); background-color: var(--bg-canvas);">
						<option value="related">related</option>
						<option value="builds_on">builds_on</option>
						<option value="variation_of">variation_of</option>
					</select>
					<button type="submit" class="btn-secondary text-xs">Link</button>
				</form>
			{/if}
		</details>

		<details class="surface-card p-5">
			<summary class="text-sm font-medium cursor-pointer select-none" style="color: var(--text-ink);">
				Transcript, uploads & keyframes
			</summary>
			<div class="space-y-4 pt-4">
				{#if item.assets.length > 0}
					<div class="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
						{#each item.assets as asset}
							{#if asset.mime_type.startsWith('image/')}
								<a href={asset.url} target="_blank" rel="noopener noreferrer" class="block border rounded-lg overflow-hidden" style="border-color: var(--border);">
									<img src={asset.url} alt={asset.caption || asset.asset_type} class="w-full aspect-video object-cover" />
								</a>
							{/if}
						{/each}
					</div>
				{/if}

				<form class="flex flex-wrap items-center gap-2" onsubmit={handleUpload}>
					<input type="file" accept="image/*,video/*,audio/*" bind:files={uploadFiles} class="text-xs" />
					<button type="submit" class="btn-secondary text-xs inline-flex items-center gap-1.5">
						<Upload size={13} /> Upload
					</button>
				</form>

				<div class="space-y-2">
					<textarea
						rows={4}
						bind:value={manualTranscript}
						placeholder="No transcript captured yet — paste manually if needed..."
						class="w-full px-3 py-2 rounded-lg border text-xs"
						style="border-color: var(--border); background-color: var(--bg-canvas); font-family: var(--font-mono);"
					></textarea>
					<button type="button" class="btn-secondary text-xs" onclick={handleSaveTranscript}>
						Save Transcript
					</button>
				</div>
			</div>
		</details>

		<details class="surface-card p-5">
			<summary class="text-sm font-medium cursor-pointer select-none" style="color: var(--text-muted);">
				Source details & processing log ({item.events.length})
			</summary>
			<div class="space-y-2 pt-3 text-xs" style="color: var(--text-muted);">
				{#if item.original_caption}
					<p class="whitespace-pre-wrap">{item.original_caption}</p>
				{/if}
				<ul class="space-y-1 pt-2" style="font-family: var(--font-mono);">
					{#each item.events as ev}
						<li>[{ev.stage}] ({ev.status}) {ev.message}</li>
					{/each}
				</ul>
			</div>
		</details>
	</div>
{/if}
