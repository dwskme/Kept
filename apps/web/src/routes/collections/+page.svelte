<script lang="ts">
	import { onMount } from 'svelte';
	import {
		Download,
		Trash2,
		Plus,
		Sparkles,
		Pencil,
		Check,
		X,
		GripVertical
	} from 'lucide-svelte';
	import { api, withAuthToken, type Collection, type ItemSummary } from '$lib/api';

	let collections = $state<Collection[]>([]);
	let allItems = $state<ItemSummary[]>([]);
	let selectedId = $state<string | null>(null);
	let loading = $state(true);
	let organizing = $state(false);
	let newName = $state('');

	// Inline rename state
	let editingColId = $state<string | null>(null);
	let editingName = $state('');

	// Drag-and-drop state
	let draggingItemId = $state<string | null>(null);
	let dragOverColId = $state<string | null>(null);

	async function loadBoards() {
		loading = true;
		try {
			const [cols, items] = await Promise.all([
				api.listCollections(),
				api.listItems({ limit: '150' })
			]);
			collections = cols;
			allItems = items;
			if (!selectedId && cols.length > 0) {
				selectedId = cols[0].id;
			}
		} finally {
			loading = false;
		}
	}

	async function handleAutoOrganize() {
		organizing = true;
		try {
			const res = await api.autoCollections();
			collections = res.collections;
			if (!selectedId && collections.length > 0) {
				selectedId = collections[0].id;
			}
		} finally {
			organizing = false;
		}
	}

	async function handleCreate(e: SubmitEvent) {
		e.preventDefault();
		if (!newName.trim()) return;
		const created = await api.createCollection(newName.trim());
		newName = '';
		selectedId = created.id;
		await loadBoards();
	}

	function startRename(col: Collection) {
		editingColId = col.id;
		editingName = col.name;
	}

	async function commitRename(colId: string) {
		if (!editingName.trim()) {
			editingColId = null;
			return;
		}
		await api.updateCollection(colId, { name: editingName.trim() });
		editingColId = null;
		await loadBoards();
	}

	async function handleDelete(id: string) {
		if (!confirm('Delete this board? (Items inside stay in your library.)')) return;
		await api.deleteCollection(id);
		if (selectedId === id) selectedId = null;
		await loadBoards();
	}

	async function handleDropOnBoard(e: DragEvent, targetColId: string) {
		e.preventDefault();
		dragOverColId = null;
		const droppedId = e.dataTransfer?.getData('text/plain') || draggingItemId;
		if (!droppedId) return;
		await api.addItemToCollection(targetColId, droppedId);
		draggingItemId = null;
		await loadBoards();
	}

	async function moveItemToBoard(itemId: string, colId: string) {
		if (!colId) return;
		await api.addItemToCollection(colId, itemId);
		await loadBoards();
	}

	async function removeItemFromSelected(itemId: string) {
		if (!selectedId) return;
		await api.removeItemFromCollection(selectedId, itemId);
		await loadBoards();
	}

	onMount(loadBoards);

	const selectedBoard = $derived(collections.find((c) => c.id === selectedId) ?? null);
	const selectedBoardItems = $derived(
		selectedId ? allItems.filter((it) => it.collection_ids.includes(selectedId!)) : []
	);
	const unassignedItems = $derived(
		allItems.filter((it) => it.collection_ids.length === 0)
	);
</script>

<div class="space-y-6">
	<div class="flex flex-wrap items-center justify-between gap-3">
		<div>
			<h1 class="text-2xl font-semibold tracking-tight">Boards</h1>
			<p class="text-sm mt-0.5" style="color: var(--text-muted);">
				Drag items onto any board, rename inline, or auto-organize by category.
			</p>
		</div>

		<button
			type="button"
			class="btn-primary inline-flex items-center gap-1.5 text-xs"
			onclick={handleAutoOrganize}
			disabled={organizing}
		>
			<Sparkles size={14} />
			<span>{organizing ? 'Organizing...' : 'Auto-Organize Boards'}</span>
		</button>
	</div>

	<form class="flex gap-2 max-w-md" onsubmit={handleCreate}>
		<input
			type="text"
			bind:value={newName}
			placeholder="New board name..."
			class="flex-1 px-3.5 py-2 rounded-full border text-sm"
			style="border-color: var(--border); background-color: var(--bg-surface);"
		/>
		<button type="submit" class="btn-secondary inline-flex items-center gap-1 text-xs">
			<Plus size={14} /> Create
		</button>
	</form>

	{#if loading}
		<div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
			{#each [1, 2, 3, 4] as _}
				<div class="h-48 rounded-2xl shimmer-box"></div>
			{/each}
		</div>
	{:else}
		<!-- Pinterest 2x2 Mosaic Board Grid (Drop Targets) -->
		<div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
			{#each collections as col (col.id)}
				{@const isSelected = selectedId === col.id}
				{@const isDragOver = dragOverColId === col.id}
				<div
					role="region"
					aria-label="Board {col.name}"
					ondragover={(e) => {
						e.preventDefault();
						dragOverColId = col.id;
					}}
					ondragleave={() => {
						if (dragOverColId === col.id) dragOverColId = null;
					}}
					ondrop={(e) => handleDropOnBoard(e, col.id)}
					class="tactile-card overflow-hidden cursor-pointer"
					style="box-shadow: {isDragOver ? '0 0 0 2px var(--accent), var(--card-shadow-hover)' : isSelected ? 'var(--card-shadow-hover)' : 'var(--card-shadow)'}; transform: {isDragOver ? 'scale(1.015)' : 'scale(1)'}; transition: transform 0.15s ease, box-shadow 0.15s ease;"
				>
					<!-- 2x2 Visual Thumbnail Collage -->
					<button
						type="button"
						class="w-full grid grid-cols-2 gap-0.5 h-32 sm:h-36 cursor-pointer overflow-hidden"
						style="background-color: var(--bg-subtle);"
						onclick={() => (selectedId = col.id)}
					>
						{#each [0, 1, 2, 3] as idx}
							{#if col.preview_thumbnails[idx]}
								<img
									src={withAuthToken(col.preview_thumbnails[idx])}
									alt={col.name}
									class="w-full h-full object-cover"
									loading="lazy"
								/>
							{:else}
								<div class="w-full h-full" style="background-color: var(--bg-subtle);"></div>
							{/if}
						{/each}
					</button>

					<div class="p-3 space-y-1.5">
						{#if editingColId === col.id}
							<form
								class="flex items-center gap-1"
								onsubmit={(e) => {
									e.preventDefault();
									commitRename(col.id);
								}}
							>
								<input
									type="text"
									bind:value={editingName}
									class="flex-1 min-w-0 px-2 py-0.5 rounded border text-xs"
									style="border-color: var(--accent); background-color: var(--bg-canvas);"
								/>
								<button type="submit" class="p-1" style="color: var(--accent);" aria-label="Save name">
									<Check size={13} />
								</button>
								<button type="button" class="p-1" style="color: var(--text-muted);" onclick={() => (editingColId = null)} aria-label="Cancel">
									<X size={13} />
								</button>
							</form>
						{:else}
							<div class="flex items-center justify-between gap-1">
								<button
									type="button"
									class="text-sm font-semibold truncate text-left cursor-pointer"
									style="color: var(--text-ink);"
									onclick={() => (selectedId = col.id)}
								>
									{col.name}
								</button>
								<div class="flex items-center gap-0.5 shrink-0">
									<button type="button" class="p-1 opacity-70 hover:opacity-100 cursor-pointer" onclick={() => startRename(col)} aria-label="Rename board">
										<Pencil size={12} />
									</button>
									<a href={withAuthToken(`/api/export/obsidian?collection_id=${col.id}`)} class="p-1 opacity-70 hover:opacity-100" aria-label="Export board">
										<Download size={12} />
									</a>
									<button type="button" class="p-1 opacity-70 hover:opacity-100 cursor-pointer" style="color: var(--danger);" onclick={() => handleDelete(col.id)} aria-label="Delete board">
										<Trash2 size={12} />
									</button>
								</div>
							</div>
						{/if}
						<p class="text-xs" style="color: var(--text-muted);">
							{col.item_count} item{col.item_count === 1 ? '' : 's'}
						</p>
					</div>
				</div>
			{/each}
		</div>

		<!-- Selected Board Items + Draggable Unassigned Tray -->
		<div class="grid grid-cols-1 lg:grid-cols-2 gap-6 pt-2">
			<section class="tactile-card p-5 space-y-3">
				<h2 class="text-sm font-semibold" style="color: var(--text-ink);">
					{selectedBoard ? `${selectedBoard.name} (${selectedBoardItems.length})` : 'Select a board'}
				</h2>
				{#if selectedBoardItems.length === 0}
					<p class="text-xs py-4" style="color: var(--text-muted);">
						Drag items from the right onto this board, or tap Move on mobile.
					</p>
				{:else}
					<div class="space-y-2">
						{#each selectedBoardItems as item (item.id)}
							<div
								role="listitem"
								draggable="true"
								ondragstart={(e) => {
									draggingItemId = item.id;
									e.dataTransfer?.setData('text/plain', item.id);
								}}
								class="flex items-center justify-between gap-2.5 p-2 rounded-xl"
								style="background-color: var(--bg-subtle);"
							>
								<div class="flex items-center gap-2.5 min-w-0">
									<GripVertical size={14} class="hidden sm:block shrink-0 cursor-grab" style="color: var(--text-muted);" />
									{#if item.thumbnail_url}
										<img src={withAuthToken(item.thumbnail_url)} alt={item.title} class="w-10 h-10 rounded-lg object-cover shrink-0" />
									{/if}
									<a href="/items/{item.id}" class="text-xs font-medium truncate underline" style="color: var(--text-ink);">
										{item.title}
									</a>
								</div>
								<button
									type="button"
									class="text-xs px-2 py-1 rounded-full shrink-0 cursor-pointer"
									style="color: var(--danger);"
									onclick={() => removeItemFromSelected(item.id)}
								>
									Remove
								</button>
							</div>
						{/each}
					</div>
				{/if}
			</section>

			<section class="tactile-card p-5 space-y-3">
				<h2 class="text-sm font-semibold" style="color: var(--text-ink);">
					Unsorted Saves ({unassignedItems.length})
				</h2>
				{#if unassignedItems.length === 0}
					<p class="text-xs py-4" style="color: var(--text-muted);">Every saved item is organized into a board.</p>
				{:else}
					<div class="space-y-2 max-h-96 overflow-y-auto">
						{#each unassignedItems as item (item.id)}
							<div
								role="listitem"
								draggable="true"
								ondragstart={(e) => {
									draggingItemId = item.id;
									e.dataTransfer?.setData('text/plain', item.id);
								}}
								class="flex items-center justify-between gap-2.5 p-2 rounded-xl"
								style="background-color: var(--bg-subtle);"
							>
								<div class="flex items-center gap-2.5 min-w-0">
									<GripVertical size={14} class="hidden sm:block shrink-0 cursor-grab" style="color: var(--text-muted);" />
									{#if item.thumbnail_url}
										<img src={withAuthToken(item.thumbnail_url)} alt={item.title} class="w-10 h-10 rounded-lg object-cover shrink-0" />
									{/if}
									<a href="/items/{item.id}" class="text-xs font-medium truncate underline" style="color: var(--text-ink);">
										{item.title}
									</a>
								</div>

								{#if collections.length > 0}
									<select
										onchange={(e) => {
											const val = (e.target as HTMLSelectElement).value;
											if (val) moveItemToBoard(item.id, val);
										}}
										class="px-2 py-1 rounded-full border text-xs shrink-0"
										style="border-color: var(--border); background-color: var(--bg-surface);"
									>
										<option value="">Move to...</option>
										{#each collections as col}
											<option value={col.id}>{col.name}</option>
										{/each}
									</select>
								{/if}
							</div>
						{/each}
					</div>
				{/if}
			</section>
		</div>
	{/if}
</div>
