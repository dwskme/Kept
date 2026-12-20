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
		Save
	} from 'lucide-svelte';
	import { api, type ItemDetail, type ItemSummary } from '$lib/api';

	let item = $state<ItemDetail | null>(null);
	let allItems = $state<ItemSummary[]>([]);
	let loading = $state(true);
	let saving = $state(false);
	let statusMsg = $state<string | null>(null);

	// Editable capsule & item fields
	let editTitle = $state('');
	let editCategory = $state('misc');
	let editSubcategory = $state('');
	let editDepth = $state<'full_capsule' | 'visual_tag_only' | 'link_only'>('full_capsule');
	let editSummary = $state('');
	let editNotes = $state('');
	let editTags = $state('');
	let editUserStatus = $state('to_try');
	let editReviewStatus = $state('unreviewed');
	let editPreservation = $state<'knowledge_capsule' | 'visual_snapshot' | 'link_only' | 'offline_archive'>('knowledge_capsule');

	// Manual recovery & linking
	let manualTranscript = $state('');
	let linkTargetId = $state('');
	let linkRelation = $state('related');
	let linkNote = $state('');
	let uploadFiles = $state<FileList | null>(null);

	const itemId = $derived($page.params.id ?? '');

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
			editReviewStatus = detail.review_status;
			editPreservation = detail.preservation_mode as typeof editPreservation;
			manualTranscript = detail.transcript?.full_text || '';
		} catch (err) {
			console.error(err);
		} finally {
			loading = false;
		}
	}

	async function saveChanges(e: SubmitEvent) {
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
				review_status: editReviewStatus,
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
			statusMsg = 'Saved changes (marked as user-edited so reprocessing will not overwrite).';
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
		statusMsg = 'Manual transcript saved.';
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
		if (!confirm('Delete this item and its preserved assets from Kept?')) return;
		await api.deleteItem(item.id);
		goto('/');
	}

	onMount(loadItem);
</script>

{#if loading}
	<p class="text-sm py-8 text-center" style="color: var(--text-muted);">Loading item...</p>
{:else if !item}
	<div class="surface-card p-8 text-center space-y-3">
		<p class="text-base font-medium">Item not found</p>
		<a href="/" class="btn-secondary inline-flex items-center gap-1.5">
			<ArrowLeft size={14} /> Back to Library
		</a>
	</div>
{:else}
	<div class="space-y-6">
		<div class="flex flex-wrap items-center justify-between gap-3">
			<a href="/" class="inline-flex items-center gap-1.5 text-sm" style="color: var(--text-muted);">
				<ArrowLeft size={16} /> Back to Library
			</a>

			<div class="flex flex-wrap items-center gap-2">
				<button type="button" class="btn-secondary inline-flex items-center gap-1.5" onclick={handleReprocess}>
					<RefreshCw size={14} /> Re-process
				</button>
				<a
					href="/api/export/obsidian?item_id={item.id}"
					class="btn-secondary inline-flex items-center gap-1.5"
					style="text-decoration: none;"
				>
					<Download size={14} /> Obsidian ZIP
				</a>
				<button
					type="button"
					class="btn-secondary inline-flex items-center gap-1.5"
					style="color: var(--danger);"
					onclick={handleDeleteItem}
				>
					<Trash2 size={14} /> Delete
				</button>
			</div>
		</div>

		{#if statusMsg}
			<div
				class="px-4 py-2.5 rounded-lg border text-sm"
				style="background-color: var(--accent-soft); border-color: var(--accent); color: var(--accent);"
			>
				{statusMsg}
			</div>
		{/if}

		<!-- Layer A: Source Record -->
		<section class="surface-card p-5 space-y-2">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<h2 class="text-sm font-semibold" style="color: var(--text-muted);">Source Record</h2>
				<span class="text-xs px-2 py-0.5 rounded-full border" style="border-color: var(--border);">
					{item.platform} · {item.source_availability}
				</span>
			</div>
			{#if item.original_url}
				<a
					href={item.original_url}
					target="_blank"
					rel="noopener noreferrer"
					class="inline-flex items-center gap-1.5 text-sm break-all underline"
					style="color: var(--accent);"
				>
					<span>{item.original_url}</span>
					<ExternalLink size={14} />
				</a>
			{/if}
			{#if item.source_availability_reason}
				<p class="text-xs" style="color: var(--warning);">
					Status note: {item.source_availability_reason}
				</p>
			{/if}
			{#if item.original_caption}
				<p class="text-xs pt-1 whitespace-pre-wrap" style="color: var(--text-muted);">
					{item.original_caption}
				</p>
			{/if}
		</section>

		<!-- Layer C: Knowledge Capsule (Editable) -->
		<form class="surface-card p-5 space-y-4" onsubmit={saveChanges}>
			<div class="flex items-center justify-between">
				<h2 class="text-sm font-semibold" style="color: var(--text-muted);">Knowledge Capsule</h2>
				{#if item.knowledge?.user_edited}
					<span class="text-xs px-2 py-0.5 rounded-full" style="background-color: var(--accent-soft); color: var(--accent);">
						User edited (protected)
					</span>
				{/if}
			</div>

			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-title">Title</label>
				<input
					id="ed-title"
					type="text"
					bind:value={editTitle}
					class="w-full px-3 py-2 rounded-lg border text-base font-medium"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				/>
			</div>

			<div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-cat">Category</label>
					<input
						id="ed-cat"
						type="text"
						bind:value={editCategory}
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				</div>
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-sub">Subcategory</label>
					<input
						id="ed-sub"
						type="text"
						bind:value={editSubcategory}
						placeholder="e.g. passing_drills"
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				</div>
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-depth">Extraction depth</label>
					<select
						id="ed-depth"
						bind:value={editDepth}
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					>
						<option value="full_capsule">Full capsule</option>
						<option value="visual_tag_only">Visual / tag only</option>
						<option value="link_only">Link only</option>
					</select>
				</div>
			</div>

			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-sum">
					Summary (optional for visual-only clips)
				</label>
				<textarea
					id="ed-sum"
					rows={3}
					bind:value={editSummary}
					class="w-full px-3 py-2 rounded-lg border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				></textarea>
			</div>

			{#if item.knowledge}
				{#each [
					{ title: 'Key Points', rows: item.knowledge.key_points },
					{ title: 'Steps', rows: item.knowledge.steps },
					{ title: 'Caveats', rows: item.knowledge.caveats },
					{ title: 'Missing / Unstated Info', rows: item.knowledge.missing_info },
					{ title: 'Suggested Actions', rows: item.knowledge.suggested_actions }
				] as section}
					{#if section.rows.length > 0}
						<div class="space-y-1.5 pt-1">
							<h3 class="text-xs font-semibold" style="color: var(--text-muted);">{section.title}</h3>
							<ul class="space-y-1 text-sm pl-4 list-disc">
								{#each section.rows as entry}
									<li>
										<span>{entry.text}</span>
										<span class="text-xs ml-1.5" style="color: var(--text-muted);">
											[{entry.provenance}{entry.evidence_ref ? ` · ${entry.evidence_ref}` : ''}]
										</span>
									</li>
								{/each}
							</ul>
						</div>
					{/if}
				{/each}
			{/if}

			<div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-tags">Tags</label>
					<input
						id="ed-tags"
						type="text"
						bind:value={editTags}
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				</div>
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-status">User status</label>
					<select
						id="ed-status"
						bind:value={editUserStatus}
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					>
						<option value="to_try">To try</option>
						<option value="tried">Tried</option>
						<option value="reference">Reference</option>
						<option value="archived">Archived</option>
					</select>
				</div>
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-pres">Preservation</label>
					<select
						id="ed-pres"
						bind:value={editPreservation}
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					>
						<option value="knowledge_capsule">Knowledge capsule</option>
						<option value="visual_snapshot">Visual snapshot</option>
						<option value="link_only">Link only</option>
						<option value="offline_archive">Offline archive</option>
					</select>
				</div>
			</div>

			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="ed-notes">Personal Notes</label>
				<textarea
					id="ed-notes"
					rows={3}
					bind:value={editNotes}
					class="w-full px-3 py-2 rounded-lg border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				></textarea>
			</div>

			<div class="flex justify-end">
				<button type="submit" class="btn-primary inline-flex items-center gap-1.5" disabled={saving}>
					<Save size={14} /> {saving ? 'Saving...' : 'Save Changes'}
				</button>
			</div>
		</form>

		<!-- Connected Knowledge Links -->
		<section class="surface-card p-5 space-y-3">
			<h2 class="text-sm font-semibold" style="color: var(--text-muted);">Connected Knowledge</h2>
			{#if item.links.length > 0}
				<ul class="space-y-1.5 text-sm">
					{#each item.links as lnk}
						{@const targetId = lnk.source_item_id === item.id ? lnk.target_item_id : lnk.source_item_id}
						<li class="flex items-center justify-between gap-2 py-1 border-b" style="border-color: var(--border);">
							<div class="flex items-center gap-2">
								<Link2 size={14} style="color: var(--accent);" />
								<span class="text-xs px-1.5 py-0.5 rounded" style="background-color: var(--bg-subtle);">{lnk.relation_type}</span>
								<a href="/items/{targetId}" class="underline" style="color: var(--text-ink);">
									{lnk.target_title || targetId}
								</a>
								{#if lnk.note}
									<span class="text-xs" style="color: var(--text-muted);">— {lnk.note}</span>
								{/if}
							</div>
							<button type="button" class="text-xs underline" style="color: var(--danger);" onclick={() => handleDeleteLink(lnk.id)}>
								Remove
							</button>
						</li>
					{/each}
				</ul>
			{/if}

			{#if allItems.length > 0}
				<form class="flex flex-col sm:flex-row gap-2 pt-1" onsubmit={handleAddLink}>
					<select
						bind:value={linkTargetId}
						class="flex-1 px-3 py-1.5 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					>
						<option value="">Link to another saved item...</option>
						{#each allItems as cand}
							<option value={cand.id}>{cand.title} ({cand.category})</option>
						{/each}
					</select>
					<select
						bind:value={linkRelation}
						class="px-3 py-1.5 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					>
						<option value="related">related</option>
						<option value="builds_on">builds_on</option>
						<option value="variation_of">variation_of</option>
					</select>
					<input
						type="text"
						bind:value={linkNote}
						placeholder="Optional note"
						class="px-3 py-1.5 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
					<button type="submit" class="btn-secondary">Link</button>
				</form>
			{/if}
		</section>

		<!-- Layer B: Preserved Evidence & Manual Recovery -->
		<section class="surface-card p-5 space-y-4">
			<h2 class="text-sm font-semibold" style="color: var(--text-muted);">Preserved Evidence & Recovery</h2>

			{#if item.assets.length > 0}
				<div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
					{#each item.assets as asset}
						{#if asset.mime_type.startsWith('image/')}
							<a href={asset.url} target="_blank" rel="noopener noreferrer" class="block border rounded-lg overflow-hidden" style="border-color: var(--border);">
								<img src={asset.url} alt={asset.caption || asset.asset_type} class="w-full aspect-video object-cover" />
								<div class="px-2 py-1 text-xs" style="color: var(--text-muted);">
									{asset.asset_type}{asset.timestamp_sec !== null && asset.timestamp_sec !== undefined ? ` @ ${asset.timestamp_sec.toFixed(0)}s` : ''}
								</div>
							</a>
						{/if}
					{/each}
				</div>
			{/if}

			<form class="flex flex-wrap items-center gap-2" onsubmit={handleUpload}>
				<input
					type="file"
					accept="image/*,video/*,audio/*"
					bind:files={uploadFiles}
					class="text-xs"
				/>
				<button type="submit" class="btn-secondary inline-flex items-center gap-1.5">
					<Upload size={14} /> Upload Screenshot / Media
				</button>
			</form>

			<div class="space-y-2">
				<label class="block text-xs font-medium" style="color: var(--text-muted);" for="ed-transcript">
					Transcript (English — paste manually for inaccessible videos)
				</label>
				<textarea
					id="ed-transcript"
					rows={4}
					bind:value={manualTranscript}
					placeholder="No transcript captured yet..."
					class="w-full px-3 py-2 rounded-lg border text-xs"
					style="border-color: var(--border); background-color: var(--bg-canvas); font-family: var(--font-mono);"
				></textarea>
				<button type="button" class="btn-secondary" onclick={handleSaveTranscript}>
					Save Transcript
				</button>
			</div>

			{#if item.events.length > 0}
				<details class="pt-2">
					<summary class="text-xs font-medium cursor-pointer" style="color: var(--text-muted);">
						Processing History ({item.events.length} events)
					</summary>
					<ul class="mt-2 space-y-1 text-xs" style="color: var(--text-muted); font-family: var(--font-mono);">
						{#each item.events as ev}
							<li>[{ev.stage}] ({ev.status}) {ev.message}</li>
						{/each}
					</ul>
				</details>
			{/if}
		</section>
	</div>
{/if}
