<script lang="ts">
	import { onMount } from 'svelte';
	import {
		Search,
		Plus,
		SlidersHorizontal,
		ExternalLink,
		RefreshCw,
		Trash2
	} from 'lucide-svelte';
	import { api, withAuthToken, type CategoryBucket, type ItemSummary } from '$lib/api';
	import { pushToast } from '$lib/toast.svelte';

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
	let searchInputEl = $state<HTMLInputElement | null>(null);
	const LIBRARY_STATE_KEY = 'kept_library_state';

	function saveLibraryState() {
		if (typeof sessionStorage === 'undefined') return;
		sessionStorage.setItem(
			LIBRARY_STATE_KEY,
			JSON.stringify({
				searchQuery,
				selectedCategory,
				selectedSubcategory,
				selectedPlatform,
				selectedUserStatus,
				scrollY: typeof window !== 'undefined' ? window.scrollY : 0
			})
		);
	}

	const shimmerHeights = ['h-56', 'h-72', 'h-48', 'h-64', 'h-60', 'h-72', 'h-52', 'h-64'];

	async function loadLibrary(silent = false) {
		if (!silent) loading = true;
		saveLibraryState();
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
		searchTimer = setTimeout(() => loadLibrary(), 220);
	}

	function selectCategory(cat: string, sub = '') {
		selectedCategory = cat;
		selectedSubcategory = sub;
		loadLibrary();
	}

	function openCapture() {
		window.dispatchEvent(new CustomEvent('kept:open-capture'));
	}

	async function quickReprocess(e: MouseEvent, itemId: string) {
		e.preventDefault();
		e.stopPropagation();
		await api.processItem(itemId);
		window.dispatchEvent(new CustomEvent('kept:processing-started'));
		pushToast({ message: 'Queued for reprocessing' });
		await loadLibrary(true);
	}

	async function quickDelete(e: MouseEvent, itemId: string) {
		e.preventDefault();
		e.stopPropagation();
		if (!confirm('Delete this item from Kept?')) return;
		await api.deleteItem(itemId);
		items = items.filter((i) => i.id !== itemId);
		pushToast({ message: 'Item deleted' });
	}

	onMount(() => {
		let restoreY = 0;
		if (typeof sessionStorage !== 'undefined') {
			try {
				const raw = sessionStorage.getItem(LIBRARY_STATE_KEY);
				if (raw) {
					const st = JSON.parse(raw);
					searchQuery = st.searchQuery ?? '';
					selectedCategory = st.selectedCategory ?? '';
					selectedSubcategory = st.selectedSubcategory ?? '';
					selectedPlatform = st.selectedPlatform ?? '';
					selectedUserStatus = st.selectedUserStatus ?? '';
					restoreY = Number(st.scrollY) || 0;
				}
			} catch {
				// Ignore malformed session state
			}
		}

		loadLibrary().then(() => {
			if (restoreY > 0) {
				requestAnimationFrame(() => window.scrollTo(0, restoreY));
			}
		});

		const onRefresh = () => loadLibrary(true);
		const onScroll = () => saveLibraryState();
		const onFocusSearch = () => {
			requestAnimationFrame(() => searchInputEl?.focus());
		};
		window.addEventListener('kept:refresh', onRefresh);
		window.addEventListener('scroll', onScroll, { passive: true });
		window.addEventListener('kept:focus-search', onFocusSearch);
		return () => {
			saveLibraryState();
			window.removeEventListener('kept:refresh', onRefresh);
			window.removeEventListener('scroll', onScroll);
			window.removeEventListener('kept:focus-search', onFocusSearch);
		};
	});

	const activeBucket = $derived(categories.find((c) => c.name === selectedCategory));
</script>

<div class="space-y-4">
	<!-- Mobile-First Floating Pill Search + Quick Add -->
	<div class="flex items-center gap-2">
		<div
			class="flex-1 flex items-center rounded-full px-3.5 py-2 border"
			style="background-color: var(--bg-surface); border-color: var(--border); box-shadow: var(--card-shadow);"
		>
			<Search size={16} class="shrink-0 mr-2.5" style="color: var(--text-muted);" />
			<input
				bind:this={searchInputEl}
				type="search"
				bind:value={searchQuery}
				oninput={onSearchInput}
				placeholder="Search recipes, football drills, notes... (/)"
				class="w-full bg-transparent text-sm outline-none border-none"
				style="color: var(--text-ink);"
			/>
			<button
				type="button"
				onclick={openCapture}
				class="hidden md:inline-flex ml-2 p-1.5 rounded-full shrink-0 cursor-pointer"
				style="background-color: var(--accent); color: var(--accent-ink);"
				title="Save link or note"
				aria-label="Save link or note"
			>
				<Plus size={15} />
			</button>
		</div>

		<button
			type="button"
			class="btn-secondary inline-flex items-center gap-1.5 shrink-0 min-h-[40px]"
			onclick={() => (showFilters = !showFilters)}
			aria-expanded={showFilters}
		>
			<SlidersHorizontal size={14} />
			<span class="hidden sm:inline">Filters</span>
		</button>
	</div>

	{#if showFilters}
		<div class="tactile-card p-3 flex flex-wrap gap-2.5 items-center">
			<select
				bind:value={selectedPlatform}
				onchange={() => loadLibrary()}
				class="px-3 py-1.5 rounded-full border text-xs"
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
				onchange={() => loadLibrary()}
				class="px-3 py-1.5 rounded-full border text-xs"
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

	<!-- Horizontal Scrollable Category Chips -->
	{#if categories.length > 0}
		<div class="space-y-2">
			<div class="flex items-center gap-2 overflow-x-auto no-scrollbar pb-0.5">
				<button
					type="button"
					class="px-3.5 py-1.5 rounded-full text-xs font-medium shrink-0 cursor-pointer"
					style="
						background-color: {selectedCategory === '' ? 'var(--text-ink)' : 'var(--bg-surface)'};
						color: {selectedCategory === '' ? 'var(--bg-canvas)' : 'var(--text-ink)'};
						box-shadow: var(--card-shadow);
					"
					onclick={() => selectCategory('')}
				>
					All
				</button>
				{#each categories as cat}
					<button
						type="button"
						class="px-3.5 py-1.5 rounded-full text-xs font-medium shrink-0 cursor-pointer"
						style="
							background-color: {selectedCategory === cat.name ? 'var(--text-ink)' : 'var(--bg-surface)'};
							color: {selectedCategory === cat.name ? 'var(--bg-canvas)' : 'var(--text-ink)'};
							box-shadow: var(--card-shadow);
						"
						onclick={() => selectCategory(cat.name)}
					>
						{cat.name}
					</button>
				{/each}
			</div>

			{#if activeBucket && activeBucket.subcategories.length > 0}
				<div class="flex items-center gap-1.5 overflow-x-auto no-scrollbar">
					{#each activeBucket.subcategories as sub}
						<button
							type="button"
							class="px-3 py-1 rounded-full text-xs shrink-0 cursor-pointer"
							style="
								background-color: {selectedSubcategory === sub.name ? 'var(--accent-soft)' : 'var(--bg-subtle)'};
								color: {selectedSubcategory === sub.name ? 'var(--accent)' : 'var(--text-muted)'};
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

	<!-- Skeleton Shimmer Grid (when loading) -->
	{#if loading}
		<div class="columns-2 sm:columns-3 lg:columns-4 xl:columns-5 gap-3 sm:gap-4">
			{#each shimmerHeights as h}
				<div class="break-inside-avoid mb-3.5 sm:mb-4 rounded-2xl overflow-hidden tactile-card">
					<div class="w-full {h} shimmer-box"></div>
					<div class="p-3 space-y-2">
						<div class="h-3.5 w-4/5 rounded shimmer-box"></div>
						<div class="h-3 w-2/5 rounded shimmer-box"></div>
					</div>
				</div>
			{/each}
		</div>
	{:else if items.length === 0}
		<div class="tactile-card p-10 text-center space-y-3 max-w-md mx-auto my-8">
			<p class="text-base font-semibold" style="color: var(--text-ink);">Nothing saved yet</p>
			<p class="text-sm" style="color: var(--text-muted);">
				Tap + to paste an Instagram Reel, TikTok, YouTube link, or note.
			</p>
			<button type="button" class="btn-primary inline-flex items-center gap-1.5" onclick={openCapture}>
				<Plus size={15} /> Save first item
			</button>
		</div>
	{:else}
		<!-- Borderless Pinterest / Cosmos Visual Masonry Feed -->
		<div class="columns-2 sm:columns-3 lg:columns-4 xl:columns-5 gap-3 sm:gap-4">
			{#each items as item (item.id)}
				{@const isActive = item.processing_status === 'queued' || item.processing_status === 'running'}
				{@const canOpenSource = Boolean(item.original_url) && (item.source_availability === 'available' || item.source_availability === 'not_checked')}
				<div
					class="break-inside-avoid mb-3.5 sm:mb-4 relative group tactile-card overflow-hidden"
				>
					<!-- Floating Action Pills (1-tap Open Original always visible on mobile; Reprocess/Delete on hover) -->
					<div class="absolute top-2.5 right-2.5 z-10 flex items-center gap-1.5">
						<button
							type="button"
							onclick={(e) => quickReprocess(e, item.id)}
							class="hidden md:inline-flex opacity-0 group-hover:opacity-100 p-1.5 rounded-full cursor-pointer"
							style="background-color: var(--overlay-scrim); color: var(--overlay-ink); transition: opacity 140ms ease;"
							title="Reprocess"
							aria-label="Reprocess item"
						>
							<RefreshCw size={12} />
						</button>
						<button
							type="button"
							onclick={(e) => quickDelete(e, item.id)}
							class="hidden md:inline-flex opacity-0 group-hover:opacity-100 p-1.5 rounded-full cursor-pointer"
							style="background-color: var(--overlay-scrim); color: var(--overlay-ink); transition: opacity 140ms ease;"
							title="Delete"
							aria-label="Delete item"
						>
							<Trash2 size={12} />
						</button>
						{#if canOpenSource}
							<a
								href={item.original_url}
								target="_blank"
								rel="noopener noreferrer"
								class="inline-flex p-1.5 rounded-full opacity-100 md:opacity-0 md:group-hover:opacity-100"
								style="background-color: var(--overlay-scrim); color: var(--overlay-ink); transition: opacity 140ms ease;"
								title="Open original"
								aria-label="Open original source"
							>
								<ExternalLink size={13} />
							</a>
						{/if}
					</div>

					<a
						href="/items/{item.id}"
						class="block"
						style="text-decoration: none; color: inherit;"
					>
						{#if item.thumbnail_url}
							<div class="relative w-full overflow-hidden" style="background-color: var(--bg-subtle);">
								<img
									src={withAuthToken(item.thumbnail_url)}
									alt={item.title}
									class="w-full object-cover aspect-[4/3] group-hover:scale-[1.03]"
									style="transition: transform 240ms ease;"
									loading="lazy"
								/>
								<span
									class="absolute top-2.5 left-2.5 px-2.5 py-0.5 rounded-full text-xs font-medium"
									style="background-color: var(--overlay-scrim); color: var(--overlay-ink);"
								>
									{item.category}
								</span>
								{#if isActive}
									<div class="absolute inset-x-0 bottom-0 h-1" style="background-color: var(--overlay-scrim);">
										<div
											class="h-full"
											style="width: {item.processing_progress}%; background-color: var(--accent);"
										></div>
									</div>
								{/if}
							</div>
						{:else}
							<div class="px-3.5 pt-3.5 pb-1 flex items-center justify-between text-xs">
								<span class="px-2 py-0.5 rounded-full font-medium" style="background-color: var(--accent-soft); color: var(--accent);">
									{item.category}
								</span>
							</div>
						{/if}

						<div class="p-3 sm:p-3.5 space-y-1">
							<h2 class="text-sm font-medium leading-snug break-words line-clamp-2" style="color: var(--text-ink); min-width: 0;">
								{item.title}
							</h2>
							{#if !item.thumbnail_url && item.summary}
								<p class="text-xs line-clamp-3" style="color: var(--text-muted);">
									{item.summary}
								</p>
							{/if}
							<div class="flex items-center justify-between gap-2 text-xs" style="color: var(--text-muted);">
								<span class="truncate">{item.creator_handle || item.platform}</span>
								{#if isActive}
									<span class="shrink-0 font-medium" style="color: var(--accent);">{item.processing_progress}%</span>
								{/if}
							</div>
						</div>
					</a>
				</div>
			{/each}
		</div>
	{/if}
</div>
