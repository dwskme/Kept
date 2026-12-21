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
		SlidersHorizontal,
		PanelRightClose,
		PanelRightOpen,
		Plus,
		X,
		AlertTriangle,
		ShieldCheck,
		ChevronDown,
		ChevronUp,
		Copy,
		Check
	} from 'lucide-svelte';
	import { api, withAuthToken, type Collection, type ItemDetail, type ItemSummary } from '$lib/api';
	import { pushToast } from '$lib/toast.svelte';

	let item = $state<ItemDetail | null>(null);
	let related = $state<ItemSummary[]>([]);
	let allItems = $state<ItemSummary[]>([]);
	let allCollections = $state<Collection[]>([]);

	let loading = $state(true);
	let loadingRelated = $state(true);
	let showRelated = $state(true);
	let showSettingsSheet = $state(false);
	let saving = $state(false);
	let factChecking = $state(false);
	let recheckingClaimId = $state<string | null>(null);
	let factCheckExpanded = $state(false);
	let copiedSummary = $state(false);
	let noteSaveState = $state<'idle' | 'saving' | 'saved'>('idle');
	let noteSaveTimer: ReturnType<typeof setTimeout> | null = null;
	let fcNowMs = $state(Date.now());
	let statusMsg = $state<string | null>(null);

	// Inline quick tag & board editing
	let newTagInput = $state('');
	let selectedBoardId = $state('');

	// Post Settings Drawer fields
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
	let uploadFiles = $state<FileList | null>(null);

	const itemId = $derived($page.params.id ?? '');
	const canOpenOriginal = $derived(
		Boolean(item?.original_url) &&
			(item?.source_availability === 'available' || item?.source_availability === 'not_checked')
	);
	const isProcessing = $derived(
		item?.processing_status === 'queued' || item?.processing_status === 'running'
	);

	interface MentionedProduct {
		name: string;
		description?: string;
		url?: string | null;
		verified?: boolean;
	}

	const mentionedProducts = $derived.by((): MentionedProduct[] => {
		const raw = item?.knowledge?.category_fields?.mentioned_products;
		return Array.isArray(raw) ? (raw as MentionedProduct[]) : [];
	});

	function splitWithBoldProducts(text: string): { text: string; bold: boolean; url?: string | null }[] {
		if (!text || mentionedProducts.length === 0) return [{ text, bold: false }];
		const names = mentionedProducts
			.map((p) => p.name.trim())
			.filter((n) => n.length >= 2)
			.sort((a, b) => b.length - a.length);
		if (names.length === 0) return [{ text, bold: false }];

		const escaped = names.map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
		const regex = new RegExp(`\\b(${escaped.join('|')})\\b`, 'gi');
		const parts: { text: string; bold: boolean; url?: string | null }[] = [];
		let lastIndex = 0;
		for (const match of text.matchAll(regex)) {
			const idx = match.index ?? 0;
			if (idx > lastIndex) {
				parts.push({ text: text.slice(lastIndex, idx), bold: false });
			}
			const matchedText = match[0];
			const prod = mentionedProducts.find((p) => p.name.toLowerCase() === matchedText.toLowerCase());
			parts.push({
				text: matchedText,
				bold: true,
				url: prod?.verified && prod.url ? prod.url : null
			});
			lastIndex = idx + matchedText.length;
		}
		if (lastIndex < text.length) {
			parts.push({ text: text.slice(lastIndex), bold: false });
		}
		return parts.length > 0 ? parts : [{ text, bold: false }];
	}

	async function loadItem() {
		if (!itemId) return;
		loading = true;
		loadingRelated = true;
		try {
			const [detail, rel, list, cols] = await Promise.all([
				api.getItem(itemId),
				api.getRelatedItems(itemId, 8),
				api.listItems({ limit: '100' }),
				api.listCollections()
			]);
			item = detail;
			related = rel;
			allItems = list.filter((i) => i.id !== itemId);
			allCollections = cols;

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
			loadingRelated = false;
		}
	}

	async function addInlineTag(e: SubmitEvent) {
		e.preventDefault();
		if (!item || !newTagInput.trim()) return;
		const clean = newTagInput.trim().toLowerCase().replace(/\s+/g, '_');
		newTagInput = '';
		if (!item.tags.includes(clean)) {
			const prevTags = [...item.tags];
			const nextTags = [...prevTags, clean];
			item = { ...item, tags: nextTags };
			editTags = nextTags.join(', ');
			try {
				item = await api.updateItem(item.id, { tags: nextTags });
				editTags = item.tags.join(', ');
			} catch {
				item = { ...item, tags: prevTags };
				editTags = prevTags.join(', ');
				pushToast({ message: 'Failed to add tag', tone: 'danger' });
			}
		}
	}

	async function removeInlineTag(tag: string) {
		if (!item) return;
		const prevTags = [...item.tags];
		const nextTags = prevTags.filter((t) => t !== tag);
		item = { ...item, tags: nextTags };
		editTags = nextTags.join(', ');
		try {
			item = await api.updateItem(item.id, { tags: nextTags });
			editTags = item.tags.join(', ');
		} catch {
			item = { ...item, tags: prevTags };
			editTags = prevTags.join(', ');
			pushToast({ message: 'Failed to remove tag', tone: 'danger' });
		}
	}

	async function assignBoard() {
		if (!item || !selectedBoardId) return;
		await api.addItemToCollection(selectedBoardId, item.id);
		selectedBoardId = '';
		await loadItem();
	}

	async function unassignBoard(colId: string) {
		if (!item) return;
		await api.removeItemFromCollection(colId, item.id);
		await loadItem();
	}

	async function saveNotesOnly(silent = false) {
		if (!item) return;
		saving = true;
		noteSaveState = 'saving';
		try {
			item = await api.updateItem(item.id, { personal_notes: editNotes });
			noteSaveState = 'saved';
			if (!silent) pushToast({ message: 'Note saved.' });
		} catch {
			noteSaveState = 'idle';
			pushToast({ message: 'Failed to save note', tone: 'danger' });
		} finally {
			saving = false;
		}
	}

	function onNotesInput() {
		noteSaveState = 'idle';
		if (noteSaveTimer) clearTimeout(noteSaveTimer);
		noteSaveTimer = setTimeout(() => {
			if (item && editNotes !== (item.personal_notes || '')) {
				saveNotesOnly(true);
			}
		}, 900);
	}

	async function copySummaryMarkdown() {
		if (!item) return;
		const lines: string[] = [`# ${item.knowledge?.title || item.title}`];
		if (item.original_url) lines.push(`Source: ${item.original_url}`);
		if (item.knowledge?.summary) lines.push('', item.knowledge.summary);
		if (item.knowledge?.key_points?.length) {
			lines.push('', '## Key Points', ...item.knowledge.key_points.map((p) => `- ${p.text}`));
		}
		if (item.knowledge?.fact_check?.claims?.length) {
			lines.push(
				'',
				'## Fact Check',
				...item.knowledge.fact_check.claims.map((c) => `- [${c.verdict.toUpperCase()}] ${c.claim}`)
			);
		}
		try {
			await navigator.clipboard.writeText(lines.join('\n'));
			copiedSummary = true;
			pushToast({ message: 'Summary copied to clipboard' });
			setTimeout(() => (copiedSummary = false), 2000);
		} catch {
			pushToast({ message: 'Clipboard copy failed', tone: 'danger' });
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
			statusMsg = 'Post updated.';
			showSettingsSheet = false;
		} finally {
			saving = false;
		}
	}

	async function handleReprocess() {
		if (!item) return;
		await api.processItem(item.id);
		window.dispatchEvent(new CustomEvent('kept:processing-started'));
		statusMsg = 'Queued for reprocessing...';
		await loadItem();
	}

	async function handleFactCheck() {
		if (!item || factChecking || item.knowledge?.fact_check?.status === 'running') return;
		factChecking = true;
		statusMsg = null;
		try {
			item = await api.factCheckItem(item.id);
			factCheckExpanded = true;
			if (item.knowledge?.fact_check?.status === 'running') {
				window.dispatchEvent(new CustomEvent('kept:fact-check-started'));
			}
		} catch (err) {
			pushToast({ message: err instanceof Error ? err.message : 'Fact-check failed.', tone: 'danger' });
		} finally {
			factChecking = false;
		}
	}

	async function handleRecheckClaim(claimId: string) {
		if (!item || recheckingClaimId) return;
		recheckingClaimId = claimId;
		try {
			item = await api.recheckFactClaim(item.id, claimId);
			pushToast({ message: 'Claim re-checked' });
		} catch (err) {
			pushToast({ message: err instanceof Error ? err.message : 'Recheck failed.', tone: 'danger' });
		} finally {
			recheckingClaimId = null;
		}
	}

	function formatFcElapsed(startedAt?: string | null): string {
		if (!startedAt) return '0:00';
		const sec = Math.max(0, Math.floor((fcNowMs - Date.parse(startedAt)) / 1000));
		return `${Math.floor(sec / 60)}:${(sec % 60).toString().padStart(2, '0')}`;
	}

	const isFcRunning = $derived(factChecking || item?.knowledge?.fact_check?.status === 'running');

	const fcButtonMeta = $derived.by(() => {
		const fc = item?.knowledge?.fact_check;
		if (factChecking || fc?.status === 'running') {
			const countPart = fc?.total_claims ? ` ${fc.completed_claims ?? 0}/${fc.total_claims}` : '';
			return {
				label: `Checking${countPart} · ${formatFcElapsed(fc?.started_at)}`,
				bg: 'var(--accent-soft)',
				fg: 'var(--accent)',
				border: 'var(--accent)'
			};
		}
		if (!fc || fc.status === 'idle') {
			return { label: 'Fact Check', bg: 'var(--bg-surface)', fg: 'var(--text-ink)', border: 'var(--border)' };
		}
		const c = fc.summary_counts || {};
		if ((c.contradicted ?? 0) > 0) {
			return { label: 'Recheck', bg: 'var(--danger-soft)', fg: 'var(--danger)', border: 'var(--danger)' };
		}
		if ((c.disputed ?? 0) > 0) {
			return { label: 'Recheck', bg: 'var(--warning-soft)', fg: 'var(--warning)', border: 'var(--warning)' };
		}
		if ((c.supported ?? 0) > 0) {
			return { label: 'Recheck', bg: 'var(--accent-soft)', fg: 'var(--accent)', border: 'var(--accent)' };
		}
		return { label: 'Recheck', bg: 'var(--bg-subtle)', fg: 'var(--text-muted)', border: 'var(--border)' };
	});

	function verdictStyle(verdict: string): { label: string; bg: string; fg: string } {
		if (verdict === 'supported') return { label: 'Supported', bg: 'var(--accent-soft)', fg: 'var(--accent)' };
		if (verdict === 'disputed') return { label: 'Disputed', bg: 'var(--warning-soft)', fg: 'var(--warning)' };
		if (verdict === 'contradicted') return { label: 'Contradicted', bg: 'var(--danger-soft)', fg: 'var(--danger)' };
		return { label: 'Unverified', bg: 'var(--bg-subtle)', fg: 'var(--text-muted)' };
	}

	async function handleDeleteItem() {
		if (!item) return;
		if (!confirm('Delete this post and its preserved assets?')) return;
		await api.deleteItem(item.id);
		goto('/');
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
		await api.createLink(item.id, linkTargetId, linkRelation);
		linkTargetId = '';
		await loadItem();
	}

	async function handleDeleteLink(linkId: string) {
		await api.deleteLink(linkId);
		await loadItem();
	}

	$effect(() => {
		if (itemId) {
			loadItem();
		}
	});

	$effect(() => {
		if (item?.knowledge?.fact_check?.status !== 'running') return;
		fcNowMs = Date.now();
		const tick = setInterval(() => {
			fcNowMs = Date.now();
		}, 1000);
		const poller = setInterval(async () => {
			if (!itemId) return;
			try {
				const fresh = await api.getItem(itemId);
				item = fresh;
				if (fresh.knowledge?.fact_check?.status !== 'running') {
					factCheckExpanded = true;
				}
			} catch {
				// Ignore transient poll errors
			}
		}, 1500);
		return () => {
			clearInterval(tick);
			clearInterval(poller);
		};
	});

	onMount(() => {
		const onFcDone = (e: Event) => {
			const detail = (e as CustomEvent<{ itemId?: string }>).detail;
			if (detail?.itemId && detail.itemId === itemId) {
				loadItem();
			}
		};
		window.addEventListener('kept:fact-check-done', onFcDone);
		return () => window.removeEventListener('kept:fact-check-done', onFcDone);
	});

	onMount(() => {
		const onRefresh = () => loadItem();
		window.addEventListener('kept:refresh', onRefresh);
		return () => window.removeEventListener('kept:refresh', onRefresh);
	});
</script>

{#if loading}
	<!-- Shimmer Skeleton Loader -->
	<div class="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_340px] gap-6">
		<div class="space-y-4">
			<div class="h-8 w-40 rounded-full shimmer-box"></div>
			<div class="h-72 w-full rounded-2xl shimmer-box"></div>
			<div class="h-8 w-3/4 rounded-lg shimmer-box"></div>
			<div class="h-24 w-full rounded-xl shimmer-box"></div>
		</div>
		<div class="space-y-3 hidden lg:block">
			{#each [1, 2, 3, 4] as _}
				<div class="h-20 w-full rounded-xl shimmer-box"></div>
			{/each}
		</div>
	</div>
{:else if !item}
	<div class="tactile-card p-8 text-center space-y-3 max-w-md mx-auto">
		<p class="text-base font-medium">Post not found</p>
		<a href="/" class="btn-secondary inline-flex items-center gap-1.5" style="text-decoration: none;">
			<ArrowLeft size={14} /> Back to Feed
		</a>
	</div>
{:else}
	<!-- Top Action Bar -->
	<div class="flex flex-wrap items-center justify-between gap-2 mb-5">
		<a href="/" class="inline-flex items-center gap-1.5 text-sm font-medium" style="color: var(--text-muted); text-decoration: none;">
			<ArrowLeft size={16} /> Feed
		</a>

		<div class="flex flex-wrap items-center gap-2">
			{#if item.original_url}
				<a
					href={item.original_url}
					target="_blank"
					rel="noopener noreferrer"
					class="{canOpenOriginal ? 'btn-primary' : 'btn-secondary'} inline-flex items-center gap-1.5 text-xs"
					style="text-decoration: none;"
				>
					<ExternalLink size={14} />
					<span>{canOpenOriginal ? 'Open Original' : 'Source Link'}</span>
				</a>
			{/if}

			<button
				type="button"
				class="btn-secondary inline-flex items-center gap-1.5 text-xs"
				style="background-color: {fcButtonMeta.bg}; color: {fcButtonMeta.fg}; border-color: {fcButtonMeta.border};"
				onclick={handleFactCheck}
				disabled={isFcRunning}
				title="Fact-check verifiable claims"
			>
				<ShieldCheck size={13} class={isFcRunning ? 'animate-pulse' : ''} />
				<span>{fcButtonMeta.label}</span>
			</button>

			<button
				type="button"
				class="btn-secondary inline-flex items-center gap-1.5 text-xs"
				onclick={copySummaryMarkdown}
				title="Copy summary as Markdown"
			>
				{#if copiedSummary}
					<Check size={13} style="color: var(--accent);" />
					<span class="hidden sm:inline">Copied</span>
				{:else}
					<Copy size={13} />
					<span class="hidden sm:inline">Copy</span>
				{/if}
			</button>

			<button
				type="button"
				class="btn-secondary inline-flex items-center gap-1.5 text-xs"
				onclick={handleReprocess}
				title="Reprocess"
			>
				<RefreshCw size={13} class={isProcessing ? 'animate-spin' : ''} />
				<span class="hidden sm:inline">Reprocess</span>
			</button>

			<button
				type="button"
				class="btn-secondary inline-flex items-center gap-1.5 text-xs"
				style="color: var(--danger);"
				onclick={handleDeleteItem}
				title="Delete"
			>
				<Trash2 size={13} />
				<span class="hidden sm:inline">Delete</span>
			</button>

			<button
				type="button"
				class="btn-secondary inline-flex items-center gap-1.5 text-xs"
				onclick={() => (showSettingsSheet = true)}
				title="Post settings & details"
			>
				<SlidersHorizontal size={13} />
				<span>Settings</span>
			</button>

			<button
				type="button"
				class="hidden lg:inline-flex btn-secondary p-2"
				onclick={() => (showRelated = !showRelated)}
				title={showRelated ? 'Hide related sidebar' : 'Show related sidebar'}
				aria-label="Toggle related sidebar"
			>
				{#if showRelated}
					<PanelRightClose size={15} />
				{:else}
					<PanelRightOpen size={15} />
				{/if}
			</button>
		</div>
	</div>

	<div class={showRelated ? 'grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_340px] gap-6 items-start' : 'max-w-3xl mx-auto'}>
		<!-- Main Clean Post Column -->
		<div class="space-y-5 min-w-0">
			{#if isProcessing}
				<div class="tactile-card p-4 space-y-2">
					<div class="flex items-center justify-between text-xs font-medium">
						<span style="color: var(--accent);">Processing ({item.processing_stage || 'queued'})...</span>
						<span>{item.processing_progress}%</span>
					</div>
					<div class="w-full h-1.5 rounded-full overflow-hidden" style="background-color: var(--bg-subtle);">
						<div class="h-full rounded-full" style="width: {item.processing_progress}%; background-color: var(--accent);"></div>
					</div>
				</div>
			{/if}

			{#if statusMsg}
				<div
					class="px-4 py-2 rounded-xl text-xs font-medium"
					style="background-color: var(--accent-soft); color: var(--accent);"
				>
					{statusMsg}
				</div>
			{/if}

			{#if item.source_availability !== 'available' && item.source_availability !== 'not_checked'}
				<div
					class="px-4 py-2.5 rounded-xl text-xs flex items-center gap-2"
					style="background-color: var(--warning-soft); color: var(--warning);"
				>
					<AlertTriangle size={14} class="shrink-0" />
					<span>Original source is {item.source_availability}. Your local capsule is preserved below.</span>
				</div>
			{/if}

			{#if item.thumbnail_url}
				<div class="rounded-2xl overflow-hidden tactile-card" style="background-color: var(--bg-subtle);">
					<img
						src={withAuthToken(item.thumbnail_url)}
						alt={item.title}
						class="w-full aspect-video max-h-[380px] object-cover mx-auto"
					/>
				</div>
			{/if}

			<!-- Dry Signal-Only Post Card -->
			<article class="tactile-card p-5 sm:p-6 space-y-5">
				<div class="space-y-2.5">
					<div class="flex flex-wrap items-center gap-2 text-xs" style="color: var(--text-muted);">
						<span class="px-2.5 py-0.5 rounded-full font-medium" style="background-color: var(--accent-soft); color: var(--accent);">
							{item.category}{item.subcategory ? ` / ${item.subcategory}` : ''}
						</span>
						<span>{item.creator_handle || item.platform}</span>
					</div>

					<h1 class="text-xl sm:text-2xl font-semibold leading-snug" style="color: var(--text-ink);">
						{item.knowledge?.title || item.title}
					</h1>

					<!-- Inline Easy Tag & Board Editor -->
					<div class="flex flex-wrap items-center gap-1.5 pt-1">
						{#each item.tags as tag}
							<span
								class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs"
								style="background-color: var(--bg-subtle); color: var(--text-ink);"
							>
								<span>#{tag}</span>
								<button
									type="button"
									class="cursor-pointer opacity-70 hover:opacity-100"
									onclick={() => removeInlineTag(tag)}
									aria-label="Remove tag {tag}"
								>
									<X size={11} />
								</button>
							</span>
						{/each}
						<form class="inline-flex items-center" onsubmit={addInlineTag}>
							<input
								type="text"
								bind:value={newTagInput}
								placeholder="+ tag"
								class="w-20 px-2.5 py-0.5 rounded-full text-xs border bg-transparent"
								style="border-color: var(--border); color: var(--text-ink);"
							/>
						</form>
					</div>

					<div class="flex flex-wrap items-center gap-1.5 pt-1">
						{#each item.collection_ids as cid}
							{@const col = allCollections.find((c) => c.id === cid)}
							{#if col}
								<span
									class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs border"
									style="border-color: var(--accent); color: var(--accent);"
								>
									<span>{col.name}</span>
									<button type="button" class="cursor-pointer" onclick={() => unassignBoard(cid)} aria-label="Remove from {col.name}">
										<X size={11} />
									</button>
								</span>
							{/if}
						{/each}
						{#if allCollections.length > 0}
							<select
								bind:value={selectedBoardId}
								onchange={assignBoard}
								class="px-2.5 py-0.5 rounded-full text-xs border bg-transparent"
								style="border-color: var(--border); color: var(--text-muted);"
							>
								<option value="">+ board</option>
								{#each allCollections.filter((c) => !item!.collection_ids.includes(c.id)) as col}
									<option value={col.id}>{col.name}</option>
								{/each}
							</select>
						{/if}
					</div>
				</div>

				{#if item.knowledge?.summary}
					<p class="text-sm sm:text-base leading-relaxed" style="color: var(--text-ink);">
						{#each splitWithBoldProducts(item.knowledge.summary) as seg}
							{#if seg.bold && seg.url}
								<a href={seg.url} target="_blank" rel="noopener noreferrer" class="font-semibold underline" style="color: var(--accent);">{seg.text}</a>
							{:else if seg.bold}
								<strong class="font-semibold">{seg.text}</strong>
							{:else}
								{seg.text}
							{/if}
						{/each}
					</p>
				{/if}

				{#if factChecking || item.knowledge?.fact_check}
					{@const fc = item.knowledge?.fact_check}
					<div class="rounded-xl border p-3.5 space-y-2.5" style="border-color: var(--border); background-color: var(--bg-canvas);">
						<button
							type="button"
							class="w-full flex items-center justify-between gap-2 text-left cursor-pointer"
							onclick={() => (factCheckExpanded = !factCheckExpanded)}
						>
							<div class="flex flex-wrap items-center gap-2 text-xs min-w-0">
								<ShieldCheck size={14} style="color: var(--accent);" class="shrink-0" />
								<span class="font-semibold" style="color: var(--text-ink);">Fact Check</span>
								{#if isFcRunning}
									{@const pct = fc?.total_claims ? Math.round(((fc.completed_claims ?? 0) / fc.total_claims) * 100) : 15}
									<span style="color: var(--accent);">
										{fc?.total_claims ? `Checking ${fc.completed_claims ?? 0}/${fc.total_claims}` : 'Extracting claims'} · {formatFcElapsed(fc?.started_at)}
									</span>
								{:else if fc?.status === 'no_claims'}
									<span style="color: var(--text-muted);">No checkable factual claims found</span>
								{:else if fc}
									{#each Object.entries(fc.summary_counts || {}).filter(([, count]) => count > 0) as [verdict, count]}
										{@const st = verdictStyle(verdict)}
										<span class="px-2 py-0.5 rounded-full font-medium" style="background-color: {st.bg}; color: {st.fg};">
											{count} {st.label}
										</span>
									{/each}
									{#if fc.status === 'ai_offline'}
										<span class="px-2 py-0.5 rounded-full" style="background-color: var(--warning-soft); color: var(--warning);">
											Local AI offline
										</span>
									{/if}
								{/if}
							</div>
							{#if fc && fc.claims.length > 0}
								<span class="shrink-0" style="color: var(--text-muted);">
									{#if factCheckExpanded}
										<ChevronUp size={14} />
									{:else}
										<ChevronDown size={14} />
									{/if}
								</span>
							{/if}
						</button>

						{#if isFcRunning}
							{@const pct = fc?.total_claims ? Math.max(12, Math.round(((fc.completed_claims ?? 0) / fc.total_claims) * 100)) : 18}
							<div class="w-full h-1.5 rounded-full overflow-hidden" style="background-color: var(--bg-subtle);">
								<div class="h-full rounded-full" style="width: {pct}%; background-color: var(--accent); transition: width 0.25s ease;"></div>
							</div>
						{/if}

						{#if fc?.note && (factCheckExpanded || fc.claims.length === 0)}
							<p class="text-xs" style="color: var(--text-muted);">{fc.note}</p>
						{/if}

						{#if factCheckExpanded && fc && fc.claims.length > 0}
							<div class="space-y-2.5 pt-1">
								{#each fc.claims as claim (claim.id)}
									{@const st = verdictStyle(claim.verdict)}
									<div class="p-3 rounded-xl space-y-1.5" style="background-color: var(--bg-subtle);">
										<div class="flex items-start justify-between gap-2">
											<p class="text-xs font-medium leading-snug" style="color: var(--text-ink);">{claim.claim}</p>
											<div class="flex items-center gap-1.5 shrink-0">
												<span class="px-2 py-0.5 rounded-full text-[11px] font-medium" style="background-color: {st.bg}; color: {st.fg};">
													{st.label}
												</span>
												<button
													type="button"
													class="p-1 rounded-full cursor-pointer opacity-70 hover:opacity-100"
													style="color: var(--text-muted);"
													onclick={() => handleRecheckClaim(claim.id)}
													disabled={recheckingClaimId === claim.id}
													title="Re-check this claim"
													aria-label="Re-check claim"
												>
													<RefreshCw size={12} class={recheckingClaimId === claim.id ? 'animate-spin' : ''} />
												</button>
											</div>
										</div>
										{#if claim.explanation}
											<p class="text-xs leading-relaxed" style="color: var(--text-muted);">{claim.explanation}</p>
										{/if}
										{#if claim.sources.length > 0}
											<div class="flex flex-wrap gap-1.5 pt-0.5">
												{#each claim.sources as src}
													<a
														href={src.url}
														target="_blank"
														rel="noopener noreferrer"
														class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] border"
														style="border-color: var(--border); background-color: var(--bg-surface); color: var(--text-ink); text-decoration: none;"
														title={src.title}
													>
														<span class="uppercase text-[10px] font-semibold" style="color: var(--accent);">{src.source_type}</span>
														<span class="truncate max-w-[140px]">{src.domain}</span>
													</a>
												{/each}
											</div>
										{/if}
									</div>
								{/each}
							</div>
						{/if}
					</div>
				{/if}

				{#if mentionedProducts.length > 0}
					<div class="p-3.5 rounded-xl border space-y-2" style="border-color: var(--border); background-color: var(--bg-canvas);">
						<h2 class="text-xs font-semibold" style="color: var(--text-muted);">Mentioned Tools &amp; Products</h2>
						<div class="space-y-2">
							{#each mentionedProducts as prod}
								<div class="flex items-start justify-between gap-2 text-xs">
									<div class="min-w-0">
										<strong class="font-semibold" style="color: var(--text-ink);">{prod.name}</strong>
										{#if prod.description}
											<span style="color: var(--text-muted);"> — {prod.description}</span>
										{/if}
									</div>
									{#if prod.verified && prod.url}
										<a
											href={prod.url}
											target="_blank"
											rel="noopener noreferrer"
											class="btn-secondary px-2.5 py-1 text-xs inline-flex items-center gap-1 shrink-0"
											style="text-decoration: none; color: var(--accent);"
										>
											<span>Visit</span>
											<ExternalLink size={11} />
										</a>
									{/if}
								</div>
							{/each}
						</div>
					</div>
				{/if}

				{#if item.knowledge && item.knowledge.key_points.length > 0}
					<div class="space-y-2">
						<h2 class="text-xs font-semibold" style="color: var(--text-muted);">Main points</h2>
						<ul class="space-y-1.5 text-sm pl-4 list-disc leading-relaxed">
							{#each item.knowledge.key_points as pt}
								<li>
									{#each splitWithBoldProducts(pt.text) as seg}
										{#if seg.bold && seg.url}
											<a href={seg.url} target="_blank" rel="noopener noreferrer" class="font-semibold underline" style="color: var(--accent);">{seg.text}</a>
										{:else if seg.bold}
											<strong class="font-semibold">{seg.text}</strong>
										{:else}
											{seg.text}
										{/if}
									{/each}
								</li>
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

				<div class="pt-3 border-t space-y-2" style="border-color: var(--border);">
					<textarea
						rows={2}
						bind:value={editNotes}
						oninput={onNotesInput}
						placeholder="Add a personal note (auto-saves)..."
						class="w-full px-3 py-2 rounded-xl border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					></textarea>
					<div class="flex items-center justify-between">
						<span class="text-[11px]" style="color: var(--text-muted);">
							{#if noteSaveState === 'saving'}
								Saving...
							{:else if noteSaveState === 'saved'}
								Saved
							{/if}
						</span>
						<button type="button" class="btn-secondary text-xs inline-flex items-center gap-1.5" onclick={() => saveNotesOnly(false)} disabled={saving}>
							<Save size={13} /> Save note
						</button>
					</div>
				</div>
			</article>
		</div>

		<!-- Collapsible YouTube-Style Related / Up Next Sidebar -->
		{#if showRelated}
			<aside class="space-y-3">
				<div class="flex items-center justify-between">
					<h2 class="text-sm font-semibold" style="color: var(--text-ink);">Related</h2>
					<button
						type="button"
						class="lg:hidden text-xs underline"
						style="color: var(--text-muted);"
						onclick={() => (showRelated = false)}
					>
						Hide
					</button>
				</div>

				{#if loadingRelated}
					{#each [1, 2, 3, 4] as _}
						<div class="h-20 rounded-xl shimmer-box"></div>
					{/each}
				{:else if related.length === 0}
					<p class="text-xs" style="color: var(--text-muted);">No related items yet.</p>
				{:else}
					<div class="space-y-2.5">
						{#each related as rel}
							<a
								href="/items/{rel.id}"
								class="tactile-card p-2 flex gap-3 items-center hover:scale-[1.01]"
								style="text-decoration: none; color: inherit;"
							>
								<div class="w-24 h-16 rounded-lg overflow-hidden shrink-0" style="background-color: var(--bg-subtle);">
									{#if rel.thumbnail_url}
										<img src={withAuthToken(rel.thumbnail_url)} alt={rel.title} class="w-full h-full object-cover" loading="lazy" />
									{:else}
										<div class="w-full h-full flex items-center justify-center text-xs px-1 text-center" style="color: var(--accent);">
											{rel.category}
										</div>
									{/if}
								</div>
								<div class="min-w-0 flex-1 space-y-1">
									<h3 class="text-xs font-semibold line-clamp-2 leading-snug" style="color: var(--text-ink);">
										{rel.title}
									</h3>
									<p class="text-xs truncate" style="color: var(--text-muted);">
										{rel.category}{rel.subcategory ? ` · ${rel.subcategory}` : ''}
									</p>
								</div>
							</a>
						{/each}
					</div>
				{/if}
			</aside>
		{/if}
	</div>

	<!-- Slide-Over / Mobile Bottom Sheet: Post Settings & Technical Details -->
	{#if showSettingsSheet}
		<div
			class="fixed inset-0 z-50 flex items-end md:items-stretch md:justify-end"
			style="background-color: var(--overlay-scrim);"
			role="dialog"
			aria-modal="true"
			aria-label="Post Settings"
		>
			<div class="surface-card w-full md:w-[440px] max-h-[88vh] md:max-h-screen rounded-t-3xl md:rounded-none md:rounded-l-2xl p-5 sm:p-6 overflow-y-auto space-y-6">
				<div class="md:hidden w-10 h-1 rounded-full mx-auto" style="background-color: var(--border);"></div>

				<div class="flex items-center justify-between">
					<h2 class="text-base font-semibold" style="color: var(--text-ink);">Post Settings & Details</h2>
					<button type="button" class="p-1.5 rounded-lg cursor-pointer" onclick={() => (showSettingsSheet = false)} aria-label="Close settings">
						<X size={18} />
					</button>
				</div>

				<form class="space-y-3.5" onsubmit={saveAllEdits}>
					<div>
						<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="sh-title">Title</label>
						<input id="sh-title" type="text" bind:value={editTitle} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);" />
					</div>
					<div class="grid grid-cols-2 gap-2.5">
						<div>
							<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="sh-cat">Category</label>
							<input id="sh-cat" type="text" bind:value={editCategory} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);" />
						</div>
						<div>
							<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="sh-sub">Subcategory</label>
							<input id="sh-sub" type="text" bind:value={editSubcategory} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);" />
						</div>
					</div>
					<div class="grid grid-cols-2 gap-2.5">
						<div>
							<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="sh-depth">Depth</label>
							<select id="sh-depth" bind:value={editDepth} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);">
								<option value="full_capsule">Full capsule</option>
								<option value="visual_tag_only">Visual / tag only</option>
								<option value="link_only">Link only</option>
							</select>
						</div>
						<div>
							<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="sh-pres">Preservation</label>
							<select id="sh-pres" bind:value={editPreservation} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);">
								<option value="knowledge_capsule">Knowledge capsule</option>
								<option value="visual_snapshot">Visual snapshot</option>
								<option value="link_only">Link only</option>
								<option value="offline_archive">Offline archive</option>
							</select>
						</div>
					</div>
					<div>
						<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="sh-sum">Summary</label>
						<textarea id="sh-sum" rows={3} bind:value={editSummary} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);"></textarea>
					</div>
					<div>
						<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="sh-tags">Tags (comma-separated)</label>
						<input id="sh-tags" type="text" bind:value={editTags} class="w-full px-3 py-2 rounded-lg border text-sm" style="border-color: var(--border); background-color: var(--bg-canvas);" />
					</div>
					<button type="submit" class="btn-primary w-full inline-flex items-center justify-center gap-1.5" disabled={saving}>
						<Save size={14} /> Save Post Settings
					</button>
				</form>

				<!-- Connect to Another Item -->
				{#if allItems.length > 0}
					<div class="pt-4 border-t space-y-2.5" style="border-color: var(--border);">
						<h3 class="text-xs font-semibold" style="color: var(--text-muted);">Link to another post</h3>
						<form class="flex gap-2" onsubmit={handleAddLink}>
							<select bind:value={linkTargetId} class="flex-1 px-2.5 py-1.5 rounded-lg border text-xs" style="border-color: var(--border); background-color: var(--bg-canvas);">
								<option value="">Select post...</option>
								{#each allItems as cand}
									<option value={cand.id}>{cand.title}</option>
								{/each}
							</select>
							<button type="submit" class="btn-secondary text-xs inline-flex items-center gap-1">
								<Plus size={12} /> Link
							</button>
						</form>
					</div>
				{/if}

				<!-- Transcript & Media Recovery -->
				<div class="pt-4 border-t space-y-3" style="border-color: var(--border);">
					<h3 class="text-xs font-semibold" style="color: var(--text-muted);">Transcript & Media</h3>
					<form class="flex flex-wrap items-center gap-2" onsubmit={handleUpload}>
						<input type="file" accept="image/*,video/*,audio/*" bind:files={uploadFiles} class="text-xs flex-1" />
						<button type="submit" class="btn-secondary text-xs inline-flex items-center gap-1">
							<Upload size={12} /> Upload
						</button>
					</form>
					<textarea
						rows={4}
						bind:value={manualTranscript}
						placeholder="Transcript (English)..."
						class="w-full px-3 py-2 rounded-lg border text-xs"
						style="border-color: var(--border); background-color: var(--bg-canvas); font-family: var(--font-mono);"
					></textarea>
					<button type="button" class="btn-secondary text-xs" onclick={handleSaveTranscript}>
						Save Transcript
					</button>
				</div>

				<!-- Export & Source Metadata -->
				<div class="pt-4 border-t space-y-2.5 text-xs" style="border-color: var(--border); color: var(--text-muted);">
					<a href={withAuthToken(`/api/export/obsidian?item_id=${item.id}`)} class="btn-secondary w-full inline-flex items-center justify-center gap-1.5" style="text-decoration: none;">
						<Download size={13} /> Export Obsidian ZIP
					</a>
					{#if item.original_caption}
						<p class="whitespace-pre-wrap pt-1">{item.original_caption}</p>
					{/if}
					<ul class="space-y-1 pt-1" style="font-family: var(--font-mono);">
						{#each item.events.slice(0, 12) as ev}
							<li>[{ev.stage}] ({ev.status}) {ev.message}</li>
						{/each}
					</ul>
				</div>
			</div>
		</div>
	{/if}
{/if}
