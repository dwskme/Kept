<script lang="ts">
	import { onMount } from 'svelte';
	import { Search, ExternalLink, AlertTriangle, CheckCircle2, Clock } from 'lucide-svelte';
	import { api, type CategoryBucket, type ItemSummary } from '$lib/api';

	let items = $state<ItemSummary[]>([]);
	let categories = $state<CategoryBucket[]>([]);
	let loading = $state(true);
	let searchQuery = $state('');
	let selectedCategory = $state('');
	let selectedSubcategory = $state('');
	let selectedPlatform = $state('');
	let selectedUserStatus = $state('');
	let searchTimer: ReturnType<typeof setTimeout> | null = null;

	async function loadLibrary() {
		loading = true;
		try {
			const [list, cats] = await Promise.all([
				api.listItems({
					q: searchQuery.trim() || undefined,
					category: selectedCategory || undefined,
					subcategory: selectedSubcategory || undefined,
					platform: selectedPlatform || undefined,
					user_status: selectedUserStatus || undefined
				}),
				api.listCategories()
			]);
			items = list;
			categories = cats.categories;
		} catch (err) {
			console.error(err);
		} finally {
			loading = false;
		}
	}

	function onSearchInput() {
		if (searchTimer) clearTimeout(searchTimer);
		searchTimer = setTimeout(loadLibrary, 220);
	}

	function selectCategory(cat: string, sub = '') {
		selectedCategory = cat;
		selectedSubcategory = sub;
		loadLibrary();
	}

	onMount(() => {
		loadLibrary();
		const onRefresh = () => loadLibrary();
		window.addEventListener('kept:refresh', onRefresh);
		return () => window.removeEventListener('kept:refresh', onRefresh);
	});

	const activeBucket = $derived(categories.find((c) => c.name === selectedCategory));
</script>

<div class="space-y-6">
	<div class="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
		<div>
			<h1 class="text-2xl font-semibold tracking-tight" style="color: var(--text-ink);">Library</h1>
			<p class="text-sm mt-1" style="color: var(--text-muted);">
				Preserved knowledge capsules, visual references, and personal notes.
			</p>
		</div>
		<div class="text-xs" style="color: var(--text-muted);">
			{items.length} item{items.length === 1 ? '' : 's'}
		</div>
	</div>

	<!-- Search & Filter Bar -->
	<div class="surface-card p-4 space-y-3">
		<div class="flex flex-col md:flex-row gap-3">
			<div class="relative flex-1">
				<Search
					size={16}
					class="absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
					style="color: var(--text-muted);"
				/>
				<input
					type="search"
					bind:value={searchQuery}
					oninput={onSearchInput}
					placeholder="Search titles, transcripts, captions, notes, or tags..."
					class="w-full pl-9 pr-3 py-2 rounded-lg border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				/>
			</div>

			<select
				bind:value={selectedPlatform}
				onchange={loadLibrary}
				class="px-3 py-2 rounded-lg border text-sm"
				style="border-color: var(--border); background-color: var(--bg-canvas);"
			>
				<option value="">All platforms</option>
				<option value="instagram">Instagram</option>
				<option value="tiktok">TikTok</option>
				<option value="youtube">YouTube</option>
				<option value="web">Web</option>
				<option value="manual">Manual</option>
			</select>

			<select
				bind:value={selectedUserStatus}
				onchange={loadLibrary}
				class="px-3 py-2 rounded-lg border text-sm"
				style="border-color: var(--border); background-color: var(--bg-canvas);"
			>
				<option value="">All statuses</option>
				<option value="to_try">To try</option>
				<option value="tried">Tried</option>
				<option value="reference">Reference</option>
				<option value="archived">Archived</option>
			</select>
		</div>

		<!-- Dynamic Category Chips -->
		{#if categories.length > 0}
			<div class="flex flex-wrap gap-1.5 pt-1">
				<button
					type="button"
					class="px-2.5 py-1 rounded-full text-xs font-medium border cursor-pointer"
					style="
						background-color: {selectedCategory === '' ? 'var(--accent)' : 'var(--bg-canvas)'};
						color: {selectedCategory === '' ? 'var(--bg-surface)' : 'var(--text-muted)'};
						border-color: {selectedCategory === '' ? 'var(--accent)' : 'var(--border)'};
					"
					onclick={() => selectCategory('')}
				>
					All categories
				</button>
				{#each categories as cat}
					<button
						type="button"
						class="px-2.5 py-1 rounded-full text-xs font-medium border cursor-pointer"
						style="
							background-color: {selectedCategory === cat.name ? 'var(--accent)' : 'var(--bg-canvas)'};
							color: {selectedCategory === cat.name ? 'var(--bg-surface)' : 'var(--text-ink)'};
							border-color: {selectedCategory === cat.name ? 'var(--accent)' : 'var(--border)'};
						"
						onclick={() => selectCategory(cat.name)}
					>
						{cat.name} ({cat.count})
					</button>
				{/each}
			</div>

			{#if activeBucket && activeBucket.subcategories.length > 0}
				<div class="flex flex-wrap gap-1.5">
					{#each activeBucket.subcategories as sub}
						<button
							type="button"
							class="px-2 py-0.5 rounded-md text-xs border cursor-pointer"
							style="
								background-color: {selectedSubcategory === sub.name ? 'var(--accent-soft)' : 'transparent'};
								color: {selectedSubcategory === sub.name ? 'var(--accent)' : 'var(--text-muted)'};
								border-color: var(--border);
							"
							onclick={() => selectCategory(activeBucket.name, selectedSubcategory === sub.name ? '' : sub.name)}
						>
							{sub.name} ({sub.count})
						</button>
					{/each}
				</div>
			{/if}
		{/if}
	</div>

	<!-- Items Grid -->
	{#if loading}
		<p class="text-sm py-8 text-center" style="color: var(--text-muted);">Loading library...</p>
	{:else if items.length === 0}
		<div class="surface-card p-10 text-center space-y-2">
			<p class="text-base font-medium" style="color: var(--text-ink);">No saved items match yet</p>
			<p class="text-sm" style="color: var(--text-muted);">
				Use Quick Capture to paste an Instagram Reel, TikTok, YouTube link, or personal note.
			</p>
		</div>
	{:else}
		<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4" style="grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr));">
			{#each items as item}
				<a
					href="/items/{item.id}"
					class="surface-card overflow-hidden flex flex-col justify-between hover:border-[var(--accent)]"
					style="text-decoration: none; color: inherit;"
				>
					<div>
						{#if item.thumbnail_url}
							<div class="aspect-video w-full overflow-hidden border-b" style="border-color: var(--border); background-color: var(--bg-subtle);">
								<img
									src={item.thumbnail_url}
									alt={item.title}
									class="w-full h-full object-cover"
									loading="lazy"
								/>
							</div>
						{/if}
						<div class="p-4 space-y-2">
							<div class="flex items-center justify-between gap-2 text-xs" style="color: var(--text-muted);">
								<span>
									{item.category}{item.subcategory ? ` / ${item.subcategory}` : ''}
								</span>
								<span>{item.platform}</span>
							</div>

							<h2 class="text-base font-semibold leading-snug break-words" style="color: var(--text-ink); min-width: 0;">
								{item.title}
							</h2>

							{#if item.summary}
								<p class="text-xs line-clamp-3" style="color: var(--text-muted);">
									{item.summary}
								</p>
							{/if}

							{#if item.tags.length > 0}
								<div class="flex flex-wrap gap-1 pt-1">
									{#each item.tags.slice(0, 4) as tag}
										<span
											class="px-2 py-0.5 rounded text-xs"
											style="background-color: var(--bg-subtle); color: var(--text-muted);"
										>
											#{tag}
										</span>
									{/each}
								</div>
							{/if}
						</div>
					</div>

					<div
						class="px-4 py-2.5 border-t flex items-center justify-between text-xs"
						style="border-color: var(--border); color: var(--text-muted);"
					>
						<span class="inline-flex items-center gap-1">
							{#if item.source_availability === 'available'}
								<CheckCircle2 size={13} style="color: var(--accent);" />
								<span>Available</span>
							{:else if item.source_availability === 'not_checked'}
								<Clock size={13} />
								<span>Not checked</span>
							{:else}
								<AlertTriangle size={13} style="color: var(--warning);" />
								<span>{item.source_availability}</span>
							{/if}
						</span>
						<span class="inline-flex items-center gap-1">
							{#if item.original_url}
								<ExternalLink size={12} />
							{/if}
							<span>{item.extraction_depth === 'visual_tag_only' ? 'Visual' : item.preservation_mode}</span>
						</span>
					</div>
				</a>
			{/each}
		</div>
	{/if}
</div>
