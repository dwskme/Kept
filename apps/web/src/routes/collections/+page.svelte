<script lang="ts">
	import { onMount } from 'svelte';
	import { Download, Trash2, Plus } from 'lucide-svelte';
	import { api, type Collection, type ItemSummary } from '$lib/api';

	let collections = $state<Collection[]>([]);
	let selectedId = $state<string | null>(null);
	let collectionItems = $state<ItemSummary[]>([]);
	let newName = $state('');
	let newDesc = $state('');

	async function loadCollections() {
		collections = await api.listCollections();
		if (selectedId) {
			collectionItems = await api.listItems({ collection_id: selectedId });
		}
	}

	async function handleCreate(e: SubmitEvent) {
		e.preventDefault();
		if (!newName.trim()) return;
		const created = await api.createCollection(newName.trim(), newDesc.trim());
		newName = '';
		newDesc = '';
		selectedId = created.id;
		await loadCollections();
	}

	async function selectCollection(id: string) {
		selectedId = id;
		collectionItems = await api.listItems({ collection_id: id });
	}

	async function handleDelete(id: string) {
		if (!confirm('Delete this collection? (Items inside stay in your library.)')) return;
		await api.deleteCollection(id);
		if (selectedId === id) {
			selectedId = null;
			collectionItems = [];
		}
		await loadCollections();
	}

	onMount(loadCollections);
</script>

<div class="space-y-6">
	<div>
		<h1 class="text-2xl font-semibold tracking-tight">Collections</h1>
		<p class="text-sm mt-1" style="color: var(--text-muted);">
			Curated groups such as Things to Try, Football Drills, Recipes, or Technical Learning.
		</p>
	</div>

	<form class="surface-card p-4 flex flex-col sm:flex-row gap-3" onsubmit={handleCreate}>
		<input
			type="text"
			bind:value={newName}
			placeholder="New collection name..."
			class="flex-1 px-3 py-2 rounded-lg border text-sm"
			style="border-color: var(--border); background-color: var(--bg-canvas);"
		/>
		<input
			type="text"
			bind:value={newDesc}
			placeholder="Short description (optional)"
			class="flex-1 px-3 py-2 rounded-lg border text-sm"
			style="border-color: var(--border); background-color: var(--bg-canvas);"
		/>
		<button type="submit" class="btn-primary inline-flex items-center gap-1.5">
			<Plus size={15} /> Create
		</button>
	</form>

	<div class="grid grid-cols-1 md:grid-cols-3 gap-4">
		<div class="space-y-2">
			{#if collections.length === 0}
				<p class="text-sm" style="color: var(--text-muted);">No collections yet.</p>
			{:else}
				{#each collections as col}
					<div
						class="surface-card p-3 flex items-center justify-between gap-2 cursor-pointer"
						style="border-color: {selectedId === col.id ? 'var(--accent)' : 'var(--border)'};"
					>
						<button type="button" class="text-left flex-1 min-w-0 cursor-pointer" onclick={() => selectCollection(col.id)}>
							<div class="font-medium text-sm truncate">{col.name}</div>
							<div class="text-xs" style="color: var(--text-muted);">{col.item_count} item(s)</div>
						</button>
						<div class="flex items-center gap-1.5 shrink-0">
							<a
								href="/api/export/obsidian?collection_id={col.id}"
								class="p-1.5 rounded hover:bg-[var(--bg-subtle)]"
								title="Export collection as Obsidian ZIP"
								aria-label="Export collection"
							>
								<Download size={14} />
							</a>
							<button
								type="button"
								class="p-1.5 rounded hover:bg-[var(--bg-subtle)]"
								style="color: var(--danger);"
								onclick={() => handleDelete(col.id)}
								aria-label="Delete collection"
							>
								<Trash2 size={14} />
							</button>
						</div>
					</div>
				{/each}
			{/if}
		</div>

		<div class="md:col-span-2 surface-card p-5 space-y-3">
			{#if !selectedId}
				<p class="text-sm" style="color: var(--text-muted);">Select a collection to inspect its saved items.</p>
			{:else if collectionItems.length === 0}
				<p class="text-sm" style="color: var(--text-muted);">No items in this collection yet.</p>
			{:else}
				<ul class="divide-y" style="border-color: var(--border);">
					{#each collectionItems as item}
						<li class="py-2.5 flex items-center justify-between gap-3">
							<div class="min-w-0">
								<a href="/items/{item.id}" class="text-sm font-medium underline block truncate" style="color: var(--text-ink);">
									{item.title}
								</a>
								<span class="text-xs" style="color: var(--text-muted);">
									{item.category} · {item.platform}
								</span>
							</div>
							<a href="/items/{item.id}" class="btn-secondary text-xs shrink-0" style="text-decoration: none;">Open</a>
						</li>
					{/each}
				</ul>
			{/if}
		</div>
	</div>
</div>
