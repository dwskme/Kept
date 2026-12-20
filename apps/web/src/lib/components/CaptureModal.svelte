<script lang="ts">
	import { X, Sparkles, Plus } from 'lucide-svelte';
	import { api, type CapturePayload, type SuggestResponse } from '$lib/api';
	import { enqueueOfflineCapture } from '$lib/offlineQueue';

	let { onclose, oncaptured }: { onclose: () => void; oncaptured: () => void } = $props();

	let mainInput = $state('');
	let title = $state('');
	let category = $state('');
	let subcategory = $state('');
	let selectedTags = $state<string[]>([]);
	let customTagsInput = $state('');
	let personalNotes = $state('');
	let preservationMode = $state<'knowledge_capsule' | 'visual_snapshot' | 'link_only' | 'offline_archive'>('knowledge_capsule');

	let submitting = $state(false);
	let feedback = $state<string | null>(null);
	let existingItemId = $state<string | null>(null);
	let errorMsg = $state<string | null>(null);
	let suggestions = $state<SuggestResponse | null>(null);
	let suggestTimer: ReturnType<typeof setTimeout> | null = null;

	const detectedUrl = $derived.by(() => {
		const m = mainInput.trim().match(/https?:\/\/[^\s<>"]+/);
		return m ? m[0] : undefined;
	});

	function scheduleSuggest() {
		if (suggestTimer) clearTimeout(suggestTimer);
		if (!mainInput.trim() && !title.trim() && !personalNotes.trim()) return;
		suggestTimer = setTimeout(async () => {
			try {
				suggestions = await api.suggest({
					url: detectedUrl,
					title: title.trim() || (!detectedUrl ? mainInput.trim() : undefined),
					notes: personalNotes.trim() || undefined
				});
			} catch {
				// Offline fallback: skip suggestions
			}
		}, 240);
	}

	function toggleTag(tag: string) {
		if (selectedTags.includes(tag)) {
			selectedTags = selectedTags.filter((t) => t !== tag);
		} else {
			selectedTags = [...selectedTags, tag];
		}
	}

	async function handleSubmit(e: SubmitEvent) {
		e.preventDefault();
		errorMsg = null;
		feedback = null;
		existingItemId = null;

		const raw = mainInput.trim();
		const url = detectedUrl;
		const noteFromMain = url ? raw.replace(url, '').trim() : raw;
		const mergedNotes = [noteFromMain, personalNotes.trim()].filter(Boolean).join('\n\n');

		const extraTags = customTagsInput
			.split(',')
			.map((t) => t.trim())
			.filter(Boolean);
		const tags = [...new Set([...selectedTags, ...extraTags])];

		const payload: CapturePayload = {
			url,
			title: title.trim() || undefined,
			category: category.trim() || undefined,
			subcategory: subcategory.trim() || undefined,
			tags,
			personal_notes: mergedNotes,
			preservation_mode: preservationMode,
			enqueue_processing: true
		};

		if (!payload.url && !payload.title && !payload.personal_notes) {
			errorMsg = 'Paste a link or type a quick note.';
			return;
		}

		submitting = true;
		try {
			const res = await api.captureItem(payload);
			oncaptured();
			if (res.already_exists) {
				existingItemId = res.item.id;
				feedback = 'Already in your library — merged any new notes or tags.';
			} else {
				feedback = 'Saved! Processing in background.';
				setTimeout(() => onclose(), 550);
			}
		} catch {
			enqueueOfflineCapture(payload);
			feedback = 'Mac unreachable — queued offline to sync automatically.';
			oncaptured();
			setTimeout(() => onclose(), 900);
		} finally {
			submitting = false;
		}
	}
</script>

<div
	class="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4"
	style="background-color: var(--overlay-scrim);"
	role="dialog"
	aria-modal="true"
	aria-label="Quick Save"
>
	<div class="surface-card w-full sm:max-w-md p-5 sm:p-6 space-y-4 rounded-t-3xl sm:rounded-2xl max-h-[88vh] overflow-y-auto">
		<div class="sm:hidden w-10 h-1 rounded-full mx-auto mb-1" style="background-color: var(--border);"></div>
		<div class="flex items-center justify-between">
			<h2 class="text-base font-semibold" style="color: var(--text-ink);">Save to Kept</h2>
			<button type="button" class="p-1.5 rounded-lg cursor-pointer" onclick={onclose} aria-label="Close">
				<X size={18} />
			</button>
		</div>

		<form class="space-y-4" onsubmit={handleSubmit}>
			<div>
				<input
					type="text"
					bind:value={mainInput}
					oninput={scheduleSuggest}
					placeholder="Paste Instagram, TikTok, YouTube link or note..."
					class="w-full px-3.5 py-3 rounded-xl border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas); color: var(--text-ink);"
				/>
			</div>

			<!-- 1-Tap Recommended Categories & Tags (with +) -->
			{#if suggestions}
				<div class="space-y-2.5">
					<div class="flex items-center gap-1.5 text-xs" style="color: var(--text-muted);">
						<Sparkles size={13} style="color: var(--accent);" />
						<span>Recommended (tap to add, or let AI pick)</span>
					</div>

					<div class="flex flex-wrap gap-1.5">
						<button
							type="button"
							class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs border cursor-pointer"
							style="
								background-color: {category === suggestions.suggested_category ? 'var(--accent)' : 'var(--bg-subtle)'};
								color: {category === suggestions.suggested_category ? 'var(--accent-ink)' : 'var(--text-ink)'};
								border-color: {category === suggestions.suggested_category ? 'var(--accent)' : 'var(--border)'};
							"
							onclick={() => {
								category = category === suggestions!.suggested_category ? '' : suggestions!.suggested_category;
								subcategory = category ? suggestions!.suggested_subcategory || '' : '';
							}}
						>
							<Plus size={12} />
							<span>{suggestions.suggested_category}{suggestions.suggested_subcategory ? ` / ${suggestions.suggested_subcategory}` : ''}</span>
						</button>

						{#each suggestions.existing_categories.filter((c) => c !== suggestions!.suggested_category).slice(0, 4) as cat}
							<button
								type="button"
								class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs border cursor-pointer"
								style="
									background-color: {category === cat ? 'var(--accent)' : 'var(--bg-canvas)'};
									color: {category === cat ? 'var(--accent-ink)' : 'var(--text-muted)'};
									border-color: {category === cat ? 'var(--accent)' : 'var(--border)'};
								"
								onclick={() => (category = category === cat ? '' : cat)}
							>
								<Plus size={11} />
								<span>{cat}</span>
							</button>
						{/each}
					</div>

					{#if suggestions.suggested_tags.length > 0 || suggestions.existing_tags.length > 0}
						<div class="flex flex-wrap gap-1.5">
							{#each [...new Set([...suggestions.suggested_tags, ...suggestions.existing_tags.slice(0, 5)])] as tag}
								{@const active = selectedTags.includes(tag)}
								<button
									type="button"
									class="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-xs border cursor-pointer"
									style="
										background-color: {active ? 'var(--accent-soft)' : 'transparent'};
										color: {active ? 'var(--accent)' : 'var(--text-muted)'};
										border-color: {active ? 'var(--accent)' : 'var(--border)'};
									"
									onclick={() => toggleTag(tag)}
								>
									<span>{active ? '✓' : '+'} #{tag}</span>
								</button>
							{/each}
						</div>
					{/if}
				</div>
			{/if}

			<!-- Everything else tucked under Advanced -->
			<details class="pt-1">
				<summary class="text-xs font-medium cursor-pointer select-none" style="color: var(--text-muted);">
					Advanced options
				</summary>
				<div class="space-y-3 pt-3">
					<input
						type="text"
						bind:value={title}
						oninput={scheduleSuggest}
						placeholder="Custom title (optional)"
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
					<div class="grid grid-cols-2 gap-2.5">
						<input
							type="text"
							bind:value={category}
							placeholder="Category"
							class="w-full px-3 py-2 rounded-lg border text-sm"
							style="border-color: var(--border); background-color: var(--bg-canvas);"
						/>
						<input
							type="text"
							bind:value={subcategory}
							placeholder="Subcategory"
							class="w-full px-3 py-2 rounded-lg border text-sm"
							style="border-color: var(--border); background-color: var(--bg-canvas);"
						/>
					</div>
					<div class="grid grid-cols-2 gap-2.5">
						<input
							type="text"
							bind:value={customTagsInput}
							placeholder="Extra tags (comma-sep)"
							class="w-full px-3 py-2 rounded-lg border text-sm"
							style="border-color: var(--border); background-color: var(--bg-canvas);"
						/>
						<select
							bind:value={preservationMode}
							class="w-full px-3 py-2 rounded-lg border text-sm"
							style="border-color: var(--border); background-color: var(--bg-canvas);"
						>
							<option value="knowledge_capsule">Knowledge capsule</option>
							<option value="visual_snapshot">Visual snapshot</option>
							<option value="link_only">Link only</option>
							<option value="offline_archive">Offline archive</option>
						</select>
					</div>
					<textarea
						rows={2}
						bind:value={personalNotes}
						oninput={scheduleSuggest}
						placeholder="Personal note..."
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					></textarea>
				</div>
			</details>

			{#if errorMsg}
				<p class="text-xs font-medium" style="color: var(--danger);">{errorMsg}</p>
			{/if}
			{#if feedback}
				<div class="text-xs font-medium flex items-center justify-between gap-2" style="color: var(--accent);">
					<span>{feedback}</span>
					{#if existingItemId}
						<a href="/items/{existingItemId}" class="underline shrink-0" onclick={onclose}>Open existing</a>
					{/if}
				</div>
			{/if}

			<div class="flex justify-end gap-2 pt-1">
				<button type="button" class="btn-secondary" onclick={onclose}>Cancel</button>
				<button type="submit" class="btn-primary" disabled={submitting}>
					{submitting ? 'Saving...' : 'Save'}
				</button>
			</div>
		</form>
	</div>
</div>
