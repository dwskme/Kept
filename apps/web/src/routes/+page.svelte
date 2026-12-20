<script lang="ts">
	import { onMount } from 'svelte';
	import { Search, Plus, SlidersHorizontal, ExternalLink } from 'lucide-svelte';
	import { api, type CategoryBucket, type ItemSummary } from '$lib/api';

	let items = $state<ItemSummary[]>([]);
	let categories = $state<CategoryBucket[]>([]);
	let loading = $state(true);
	let searchQuery = $state('');
	let selectedCategory = $state('');
	let selectedSubcategory = $state('');
	let selectedPlatform = $state('');
	let selectedUserStatus = $state('');
	let showFilters = $state(false);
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

	function openCapture() {
		window.dispatchEvent(new CustomEvent('kept:open-capture'));
	}

	onMount(() => {
		loadLibrary();
		const onRefresh = () => loadLibrary();
		window.addEventListener('kept:refresh', onRefresh);
		return () => window.removeEventListener('kept:refresh', onRefresh);
	});

	const activeBucket = $derived(categories.find((c) => c.name === selectedCategory));
</script>

<div class="space-y-5">
	<!-- Calm Search Bar with Subtle + Button -->
	<div class="flex items-center gap-2.5">
		<div
			class="relative flex-1 flex items-center rounded-full border px-3.5 py-2"
			style="background-color: var(--bg-surface); border-color: var(--border);"
		>
			<Search size={16} class="shrink-0 mr-2.5" style="color: var(--text-muted);" />
			<input
				type="search"
				bind:value={searchQuery}
				oninput={onSearchInput}
				placeholder="Search recipes, football drills, notes..."
				class="w-full bg-transparent text-sm outline-none border-none"
				style="color: var(--text-ink);"
			/>
			<button
				type="button"
				onclick={openCapture}
				class="ml-2 p-1.5 rounded-full shrink-0 cursor-pointer"
				style="background-color: var(--accent); color: var(--accent-ink);"
				title="Save link or note"
				aria-label="Save link or note"
			>
				<Plus size={15} />
			</button>
		</div>

		<button
			type="button"
			class="btn-secondary rounded-full inline-flex items-center gap-1.5 shrink-0"
			onclick={() => (showFilters = !showFilters)}
			aria-expanded={showFilters}
		>
			<SlidersHorizontal size={14} />
			<span class="hidden sm:inline">Filters</span>
		</button>
	</div>

	{#if showFilters}
		<div class="surface-card p-3 flex flex-wrap gap-3 items-center">
			<select
				bind:value={selectedPlatform}
				onchange={loadLibrary}
				class="px-3 py-1.5 rounded-lg border text-sm"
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
				class="px-3 py-1.5 rounded-lg border text-sm"
				style="border-color: var(--border); background-color: var(--bg-canvas);"
			>
				<option value="">All statuses</option>
				<option value="to_try">To try</option>
				<option value="tried">Tried</option>
				<option value="reference">Reference</option>
				<option value="archived">Archived</option>
			</select>
		</div>
	{/if}

	<!-- Horizontal Category Strip -->
	{#if categories.length > 0}
		<div class="space-y-2">
			<div class="flex items-center gap-2 overflow-x-auto pb-1">
				<button
					type="button"
					class="px-3.5 py-1.5 rounded-full text-xs font-medium shrink-0 border cursor-pointer"
					style="
						background-color: {selectedCategory === '' ? 'var(--text-ink)' : 'var(--bg-surface)'};
						color: {selectedCategory === '' ? 'var(--bg-surface)' : 'var(--text-ink)'};
						border-color: {selectedCategory === '' ? 'var(--text-ink)' : 'var(--border)'};
					"
					onclick={() => selectCategory('')}
				>
					All
				</button>
				{#each categories as cat}
					<button
						type="button"
						class="px-3.5 py-1.5 rounded-full text-xs font-medium shrink-0 border cursor-pointer"
						style="
							background-color: {selectedCategory === cat.name ? 'var(--text-ink)' : 'var(--bg-surface)'};
							color: {selectedCategory === cat.name ? 'var(--bg-surface)' : 'var(--text-ink)'};
							border-color: {selectedCategory === cat.name ? 'var(--text-ink)' : 'var(--border)'};
						"
						onclick={() => selectCategory(cat.name)}
					>
						{cat.name}
					</button>
				{/each}
			</div>

			{#if activeBucket && activeBucket.subcategories.length > 0}
				<div class="flex items-center gap-1.5 overflow-x-auto pb-1">
					{#each activeBucket.subcategories as sub}
						<button
							type="button"
							class="px-2.5 py-1 rounded-full text-xs shrink-0 border cursor-pointer"
							style="
								background-color: {selectedSubcategory === sub.name ? 'var(--accent-soft)' : 'transparent'};
								color: {selectedSubcategory === sub.name ? 'var(--accent)' : 'var(--text-muted)'};
								border-color: var(--border);
							"
							onclick={() => selectCategory(activeBucket.name, selectedSubcategory === sub.name ? '' : sub.name)}
						>
							{sub.name}
						</button>
					{/each}
				</div>
			{/if}
		</div>
	{/if}

	<!-- Warm Editorial Visual Masonry Feed -->
	{#if loading}
		<p class="text-sm py-12 text-center" style="color: var(--text-muted);">Loading feed...</p>
	{:else if items.length === 0}
		<div class="surface-card p-10 text-center space-y-3">
			<p class="text-base font-medium" style="color: var(--text-ink);">Nothing saved here yet</p>
			<p class="text-sm" style="color: var(--text-muted);">
				Tap + in the search bar or share a link from your phone.
			</p>
			<button type="button" class="btn-primary inline-flex items-center gap-1.5" onclick={openCapture}>
				<Plus size={15} /> Add first item
			</button>
		</div>
	{:else}
		<div class="columns-2 sm:columns-2 lg:columns-3 xl:columns-4 gap-3.5 sm:gap-4">
			{#each items as item}
				{@const isVertical = item.platform === 'instagram' || item.platform === 'tiktok'}
				{@const canOpenSource = Boolean(item.original_url) && (item.source_availability === 'available' || item.source_availability === 'not_checked')}
				<div
					class="break-inside-avoid mb-3.5 sm:mb-4 relative group rounded-2xl overflow-hidden border"
					style="background-color: var(--bg-surface); border-color: var(--border);"
				>
					{#if canOpenSource}
						<a
							href={item.original_url}
							target="_blank"
							rel="noopener noreferrer"
							class="absolute top-2.5 right-2.5 z-10 p-1.5 rounded-full"
							style="background-color: var(--overlay-scrim); color: var(--overlay-ink);"
							title="Open original source"
							aria-label="Open original source"
						>
							<ExternalLink size={13} />
						</a>
					{/if}

					<a
						href="/items/{item.id}"
						class="block"
						style="text-decoration: none; color: inherit;"
					>
						{#if item.thumbnail_url}
							<div class="relative w-full overflow-hidden" style="background-color: var(--bg-subtle);">
								<img
									src={item.thumbnail_url}
									alt={item.title}
									class="w-full object-cover {isVertical ? 'aspect-[4/5]' : 'aspect-video'}"
									loading="lazy"
								/>
								<span
									class="absolute top-2.5 left-2.5 px-2.5 py-0.5 rounded-full text-xs font-medium"
									style="background-color: var(--overlay-scrim); color: var(--overlay-ink);"
								>
									{item.category}
								</span>
							</div>
						{:else}
							<div class="px-3.5 pt-3.5 pb-1 flex items-center justify-between text-xs">
								<span class="font-medium" style="color: var(--accent);">
									{item.category}{item.subcategory ? ` / ${item.subcategory}` : ''}
								</span>
							</div>
						{/if}

						<div class="p-3.5 space-y-1">
							<h2 class="text-sm font-medium leading-snug break-words line-clamp-2" style="color: var(--text-ink); min-width: 0;">
								{item.title}
							</h2>
							{#if !item.thumbnail_url && item.summary}
								<p class="text-xs line-clamp-2" style="color: var(--text-muted);">
									{item.summary}
								</p>
							{/if}
							<p class="text-xs truncate" style="color: var(--text-muted);">
								{item.creator_handle || item.platform}
							</p>
						</div>
					</a>
				</div>
			{/each}
		</div>
	{/if}
</div>
