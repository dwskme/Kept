<script lang="ts">
	import { X } from 'lucide-svelte';
	import { api, type CapturePayload } from '$lib/api';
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
	let errorMsg = $state<string | null>(null);

	async function handleSubmit(e: SubmitEvent) {
		e.preventDefault();
		errorMsg = null;
		feedback = null;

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
			feedback = res.duplicate_of_id
				? 'Saved! (Flagged as possible duplicate of an existing item.)'
				: 'Saved to Kept and queued for processing.';
			oncaptured();
			setTimeout(() => onclose(), 650);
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
	style="background-color: rgba(24, 23, 21, 0.45);"
	role="dialog"
	aria-modal="true"
	aria-label="Quick Capture"
>
	<div class="surface-card w-full max-w-lg p-6 space-y-4">
		<div class="flex items-center justify-between">
			<h2 class="text-lg font-semibold" style="color: var(--text-ink);">Capture to Library</h2>
			<button type="button" class="p-1 rounded-md" onclick={onclose} aria-label="Close">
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
					placeholder="https://www.instagram.com/reel/..."
					class="w-full px-3 py-2 rounded-lg border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				/>
			</div>

			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cap-title">
					Title (optional — auto-filled if blank)
				</label>
				<input
					id="cap-title"
					type="text"
					bind:value={title}
					placeholder="e.g. One-touch passing triangle drill"
					class="w-full px-3 py-2 rounded-lg border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				/>
			</div>

			<div class="grid grid-cols-2 gap-3">
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cap-cat">
						Category (optional)
					</label>
					<input
						id="cap-cat"
						type="text"
						bind:value={category}
						placeholder="football, recipe, fitness..."
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				</div>
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cap-sub">
						Subcategory (optional)
					</label>
					<input
						id="cap-sub"
						type="text"
						bind:value={subcategory}
						placeholder="passing_drills, pasta..."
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
						placeholder="soccer, drills, quick"
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				</div>
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cap-mode">
						Preservation mode
					</label>
					<select
						id="cap-mode"
						bind:value={preservationMode}
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					>
						<option value="knowledge_capsule">Knowledge capsule (default)</option>
						<option value="visual_snapshot">Visual snapshot (keyframes)</option>
						<option value="link_only">Link only</option>
						<option value="offline_archive">Offline archive (+video)</option>
					</select>
				</div>
			</div>

			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cap-notes">
					Personal notes
				</label>
				<textarea
					id="cap-notes"
					rows={3}
					bind:value={personalNotes}
					placeholder="Why you saved this, or key details..."
					class="w-full px-3 py-2 rounded-lg border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				></textarea>
			</div>

			{#if errorMsg}
				<p class="text-xs font-medium" style="color: var(--danger);">{errorMsg}</p>
			{/if}
			{#if feedback}
				<p class="text-xs font-medium" style="color: var(--accent);">{feedback}</p>
			{/if}

			<div class="flex justify-end gap-2 pt-2">
				<button type="button" class="btn-secondary" onclick={onclose}>Cancel</button>
				<button type="submit" class="btn-primary" disabled={submitting}>
					{submitting ? 'Saving...' : 'Save Item'}
				</button>
			</div>
		</form>
	</div>
</div>
