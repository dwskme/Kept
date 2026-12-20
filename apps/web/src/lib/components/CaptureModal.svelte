<script lang="ts">
	import { X, Sparkles } from 'lucide-svelte';
	import { api, type CapturePayload, type SuggestResponse } from '$lib/api';
	import { enqueueOfflineCapture } from '$lib/offlineQueue';

	let { onclose, oncaptured }: { onclose: () => void; oncaptured: () => void } = $props();

	let url = $state('');
	let title = $state('');
	let category = $state('');
	let subcategory = $state('');
	let tagsInput = $state('');
	let personalNotes = $state('');
	let preservationMode = $state<'knowledge_capsule' | 'visual_snapshot' | 'link_only' | 'offline_archive'>('knowledge_capsule');
	let submitting = $state(false);
	let feedback = $state<string | null>(null);
	let existingItemId = $state<string | null>(null);
	let errorMsg = $state<string | null>(null);
	let suggestions = $state<SuggestResponse | null>(null);
	let suggestTimer: ReturnType<typeof setTimeout> | null = null;

	function scheduleSuggest() {
		if (suggestTimer) clearTimeout(suggestTimer);
		if (!url.trim() && !title.trim() && !personalNotes.trim()) return;
		suggestTimer = setTimeout(async () => {
			try {
				suggestions = await api.suggest({
					url: url.trim() || undefined,
					title: title.trim() || undefined,
					notes: personalNotes.trim() || undefined
				});
			} catch {
				// Ignore suggestion errors when offline
			}
		}, 280);
	}

	function addTagChip(tag: string) {
		const current = tagsInput
			.split(',')
			.map((t) => t.trim())
			.filter(Boolean);
		if (!current.includes(tag)) {
			tagsInput = [...current, tag].join(', ');
		}
	}

	async function handleSubmit(e: SubmitEvent) {
		e.preventDefault();
		errorMsg = null;
		feedback = null;
		existingItemId = null;

		const tags = tagsInput
			.split(',')
			.map((t) => t.trim())
			.filter(Boolean);

		const payload: CapturePayload = {
			url: url.trim() || undefined,
			title: title.trim() || undefined,
			category: category.trim() || undefined,
			subcategory: subcategory.trim() || undefined,
			tags,
			personal_notes: personalNotes.trim(),
			preservation_mode: preservationMode,
			enqueue_processing: true
		};

		if (!payload.url && !payload.title && !payload.personal_notes) {
			errorMsg = 'Enter a URL, title, or note.';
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
				feedback = 'Saved to Kept and queued for processing.';
				setTimeout(() => onclose(), 650);
			}
		} catch {
			enqueueOfflineCapture(payload);
			feedback = 'Mac unreachable — saved to local offline queue for automatic sync.';
			oncaptured();
			setTimeout(() => onclose(), 900);
		} finally {
			submitting = false;
		}
	}
</script>

<div
	class="fixed inset-0 z-50 flex items-center justify-center p-4"
	style="background-color: var(--overlay-scrim);"
	role="dialog"
	aria-modal="true"
	aria-label="Quick Capture"
>
	<div class="surface-card w-full max-w-lg p-6 space-y-4 max-h-[90vh] overflow-y-auto">
		<div class="flex items-center justify-between">
			<h2 class="text-lg font-semibold" style="color: var(--text-ink);">Add to Feed</h2>
			<button type="button" class="p-1 rounded-md cursor-pointer" onclick={onclose} aria-label="Close">
				<X size={18} />
			</button>
		</div>

		<form class="space-y-3" onsubmit={handleSubmit}>
			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cap-url">
					URL (Instagram, TikTok, YouTube, or article)
				</label>
				<input
					id="cap-url"
					type="url"
					bind:value={url}
					oninput={scheduleSuggest}
					placeholder="https://www.instagram.com/reel/..."
					class="w-full px-3 py-2 rounded-lg border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				/>
			</div>

			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cap-title">
					Title (optional)
				</label>
				<input
					id="cap-title"
					type="text"
					bind:value={title}
					oninput={scheduleSuggest}
					placeholder="e.g. One-touch passing triangle drill"
					class="w-full px-3 py-2 rounded-lg border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				/>
			</div>

			{#if suggestions}
				<div class="p-3 rounded-lg border space-y-2" style="border-color: var(--border); background-color: var(--bg-subtle);">
					<div class="flex items-center gap-1.5 text-xs font-medium" style="color: var(--accent);">
						<Sparkles size={13} />
						<span>Suggested from your taxonomy (tap to apply)</span>
					</div>
					<div class="flex flex-wrap gap-1.5">
						<button
							type="button"
							class="px-2 py-0.5 rounded-full text-xs border cursor-pointer"
							style="background-color: var(--bg-surface); border-color: var(--accent); color: var(--accent);"
							onclick={() => {
								category = suggestions!.suggested_category;
								if (suggestions!.suggested_subcategory) {
									subcategory = suggestions!.suggested_subcategory;
								}
							}}
						>
							+ {suggestions.suggested_category}{suggestions.suggested_subcategory ? ` / ${suggestions.suggested_subcategory}` : ''}
						</button>
						{#each suggestions.existing_categories.filter((c) => c !== suggestions!.suggested_category).slice(0, 5) as cat}
							<button
								type="button"
								class="px-2 py-0.5 rounded-full text-xs border cursor-pointer"
								style="background-color: var(--bg-surface); border-color: var(--border); color: var(--text-muted);"
								onclick={() => (category = cat)}
							>
								{cat}
							</button>
						{/each}
					</div>
					{#if suggestions.suggested_tags.length > 0 || suggestions.existing_tags.length > 0}
						<div class="flex flex-wrap gap-1">
							{#each [...new Set([...suggestions.suggested_tags, ...suggestions.existing_tags.slice(0, 6)])] as tag}
								<button
									type="button"
									class="px-2 py-0.5 rounded text-xs cursor-pointer"
									style="background-color: var(--bg-surface); color: var(--text-muted);"
									onclick={() => addTagChip(tag)}
								>
									#{tag}
								</button>
							{/each}
						</div>
					{/if}
				</div>
			{/if}

			<div class="grid grid-cols-2 gap-3">
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cap-cat">
						Category
					</label>
					<input
						id="cap-cat"
						type="text"
						bind:value={category}
						placeholder="football, recipe..."
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				</div>
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cap-sub">
						Subcategory
					</label>
					<input
						id="cap-sub"
						type="text"
						bind:value={subcategory}
						placeholder="passing_drills..."
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				</div>
			</div>

			<div class="grid grid-cols-2 gap-3">
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cap-tags">
						Tags (comma-separated)
					</label>
					<input
						id="cap-tags"
						type="text"
						bind:value={tagsInput}
						placeholder="soccer, drills"
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				</div>
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cap-mode">
						Preservation
					</label>
					<select
						id="cap-mode"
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
			</div>

			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cap-notes">
					Personal notes
				</label>
				<textarea
					id="cap-notes"
					rows={2}
					bind:value={personalNotes}
					oninput={scheduleSuggest}
					placeholder="Why you saved this, or key details..."
					class="w-full px-3 py-2 rounded-lg border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				></textarea>
			</div>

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

			<div class="flex justify-end gap-2 pt-2">
				<button type="button" class="btn-secondary" onclick={onclose}>Cancel</button>
				<button type="submit" class="btn-primary" disabled={submitting}>
					{submitting ? 'Saving...' : 'Save'}
				</button>
			</div>
		</form>
	</div>
</div>
