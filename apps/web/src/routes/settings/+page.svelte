<script lang="ts">
	import { onMount } from 'svelte';
	import {
		Download,
		Play,
		RotateCcw,
		Plus,
		RefreshCw,
		AlertTriangle,
		CheckCircle2,
		Cpu,
		Save,
		Users,
		ShieldCheck,
		LogOut,
		UserPlus
	} from 'lucide-svelte';
	import {
		api,
		withAuthToken,
		type AdminUsageResponse,
		type ItemSummary,
		type ModelsResponse,
		type ProcessingJob,
		type UserProfile
	} from '$lib/api';

	let currentUser = $state<UserProfile | null>(null);
	let runtime = $state<Record<string, unknown> | null>(null);
	let models = $state<ModelsResponse | null>(null);
	let adminUsage = $state<AdminUsageResponse | null>(null);
	let inboxItems = $state<ItemSummary[]>([]);
	let counts = $state({ total: 0, queued_or_running: 0, failed: 0, needs_review: 0, unavailable: 0 });
	let jobs = $state<ProcessingJob[]>([]);

	let selectedAiProvider = $state('ollama');
	let selectedAiModel = $state('gemma3:4b');
	let selectedSttProvider = $state('mlx_whisper');
	let customPromptNotes = $state('');
	let maxVideoMinutes = $state(4);
	let allowSignup = $state(false);

	// Change own password
	let currentPw = $state('');
	let newPw = $state('');
	let pwMsg = $state<string | null>(null);
	let pwErr = $state<string | null>(null);

	// Admin friend creation
	let newUsername = $state('');
	let newDisplayName = $state('');
	let newPassword = $state('');
	let friendMsg = $state<string | null>(null);

	let aiSavedMsg = $state<string | null>(null);
	let syncMsg = $state<string | null>(null);
	let running = $state(false);

	async function loadAll() {
		try {
			const [me, rt, md, ib, j] = await Promise.all([
				api.authMe(),
				api.settings(),
				api.models(),
				api.getInbox(),
				api.listJobs()
			]);
			currentUser = me;
			runtime = rt;
			models = md;
			selectedAiProvider = md.active_ai_provider;
			selectedAiModel = md.active_ai_model;
			selectedSttProvider = md.active_stt_provider;
			customPromptNotes = String(rt.master_prompt_notes || '');
			maxVideoMinutes = Math.max(1, Math.round(Number(rt.max_video_seconds || 240) / 60));
			allowSignup = Boolean(rt.allow_signup);
			inboxItems = ib.items;
			counts = ib.counts;
			jobs = j;

			if (me.role === 'admin') {
				adminUsage = await api.adminUsage();
			}
		} catch (err) {
			console.error(err);
		}
	}

	onMount(loadAll);

	async function saveAiConfig(e: SubmitEvent) {
		e.preventDefault();
		aiSavedMsg = null;
		await api.updateSettings({
			ai_provider: selectedAiProvider,
			ai_model: selectedAiModel,
			stt_provider: selectedSttProvider,
			master_prompt_notes: customPromptNotes,
			max_video_seconds: String(Math.max(60, Math.round(Number(maxVideoMinutes) * 60))),
			allow_signup: allowSignup ? 'true' : 'false'
		});
		aiSavedMsg = 'Settings saved (stored in SQLite, .env untouched).';
		await loadAll();
	}

	async function toggleSignup() {
		allowSignup = !allowSignup;
		await api.updateSettings({ allow_signup: allowSignup ? 'true' : 'false' });
	}

	async function createFriend(e: SubmitEvent) {
		e.preventDefault();
		friendMsg = null;
		try {
			await api.adminCreateUser(newUsername.trim(), newPassword, newDisplayName.trim());
			newUsername = '';
			newDisplayName = '';
			newPassword = '';
			friendMsg = 'Account created!';
			adminUsage = await api.adminUsage();
		} catch (err) {
			friendMsg = err instanceof Error ? err.message : 'Failed to create user';
		}
	}

	async function toggleUserActive(userId: string, currentActive: boolean) {
		await api.adminPatchUser(userId, { is_active: !currentActive });
		adminUsage = await api.adminUsage();
	}

	async function adminResetPw(userId: string, username: string) {
		const pw = prompt(`Enter new password (6+ chars) for @${username}:`);
		if (!pw || pw.length < 6) return;
		await api.adminPatchUser(userId, { password: pw });
		friendMsg = `Password reset for @${username}.`;
	}

	async function handleChangeMyPassword(e: SubmitEvent) {
		e.preventDefault();
		pwMsg = null;
		pwErr = null;
		try {
			await api.changePassword(currentPw, newPw);
			currentPw = '';
			newPw = '';
			pwMsg = 'Password updated.';
		} catch (err) {
			pwErr = err instanceof Error ? err.message : 'Failed to update password';
		}
	}

	async function runNext() {
		running = true;
		try {
			await api.runNextJob();
			await loadAll();
		} finally {
			running = false;
		}
	}

	async function syncTelegram() {
		syncMsg = null;
		const res = await api.syncTelegram();
		syncMsg = `Telegram synced: ${res.ingested} message(s) ingested.`;
		await loadAll();
	}

	async function syncRelay() {
		syncMsg = null;
		const res = await api.syncRelay();
		syncMsg = `Relay synced: ${res.ingested} item(s) ingested.`;
		await loadAll();
	}

	async function retry(jobId: string) {
		await api.retryJob(jobId);
		await loadAll();
	}

	function formatBytes(bytes: unknown): string {
		const n = Number(bytes || 0);
		if (n < 1024) return `${n} B`;
		if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
		if (n < 1024 * 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
		return `${(n / (1024 * 1024 * 1024)).toFixed(1)} GB`;
	}
</script>

<div class="space-y-6 max-w-3xl mx-auto">
	<div class="flex flex-wrap items-center justify-between gap-3">
		<div>
			<h1 class="text-2xl font-semibold tracking-tight">Settings</h1>
			<p class="text-sm mt-0.5" style="color: var(--text-muted);">
				Account, local AI models, processing queue, and library export.
			</p>
		</div>
		<div class="flex items-center gap-2">
			<button
				type="button"
				class="btn-primary inline-flex items-center gap-1.5 text-xs"
				onclick={() => window.dispatchEvent(new CustomEvent('kept:open-capture'))}
			>
				<Plus size={14} /> Add Item
			</button>
			<button
				type="button"
				class="btn-secondary inline-flex items-center gap-1.5 text-xs"
				onclick={() => window.dispatchEvent(new CustomEvent('kept:logout'))}
			>
				<LogOut size={14} /> Sign Out
			</button>
		</div>
	</div>

	{#if currentUser}
		<section class="tactile-card p-5 flex items-center justify-between gap-3">
			<div>
				<div class="text-sm font-semibold" style="color: var(--text-ink);">
					{currentUser.display_name} (@{currentUser.username})
				</div>
				<div class="text-xs" style="color: var(--text-muted);">
					Role: {currentUser.role === 'admin' ? 'Instance Owner (Admin)' : 'Member (Private Library)'}
				</div>
			</div>
			<a
				href={withAuthToken('/api/export/obsidian')}
				class="btn-secondary inline-flex items-center gap-1.5 text-xs"
				style="text-decoration: none;"
			>
				<Download size={14} /> Export My Obsidian Vault
			</a>
		</section>
	{/if}

	<!-- Admin-Only: Friends & Family Accounts + Zero-Content Usage Telemetry -->
	{#if currentUser?.role === 'admin'}
		<section class="tactile-card p-5 space-y-5">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<div class="flex items-center gap-2">
					<Users size={16} style="color: var(--accent);" />
					<h2 class="text-sm font-semibold" style="color: var(--text-ink);">Friends & Family Hosting</h2>
				</div>
				<label class="inline-flex items-center gap-2 text-xs cursor-pointer">
					<input type="checkbox" checked={allowSignup} onchange={toggleSignup} />
					<span>Allow self-signup</span>
				</label>
			</div>

			<div
				class="px-3.5 py-2 rounded-xl text-xs flex items-center gap-2"
				style="background-color: var(--accent-soft); color: var(--accent);"
			>
				<ShieldCheck size={14} class="shrink-0" />
				<span>Zero-content privacy: you only see item counts, queue state, and storage — never anyone's saved links or notes.</span>
			</div>

			<!-- Create Friend Account -->
			<form class="grid grid-cols-1 sm:grid-cols-4 gap-2" onsubmit={createFriend}>
				<input
					type="text"
					required
					bind:value={newUsername}
					placeholder="Username"
					class="px-3 py-2 rounded-lg border text-xs"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				/>
				<input
					type="text"
					bind:value={newDisplayName}
					placeholder="Name (optional)"
					class="px-3 py-2 rounded-lg border text-xs"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				/>
				<input
					type="password"
					required
					minlength={6}
					bind:value={newPassword}
					placeholder="Password (6+ chars)"
					class="px-3 py-2 rounded-lg border text-xs"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				/>
				<button type="submit" class="btn-secondary inline-flex items-center justify-center gap-1.5 text-xs">
					<UserPlus size={13} /> Add User
				</button>
			</form>
			{#if friendMsg}
				<p class="text-xs font-medium" style="color: var(--accent);">{friendMsg}</p>
			{/if}

			{#if adminUsage}
				<div class="overflow-x-auto">
					<table class="w-full text-xs text-left">
						<thead>
							<tr class="border-b" style="border-color: var(--border); color: var(--text-muted);">
								<th class="py-2 pr-3 font-medium">User</th>
								<th class="py-2 px-2 font-medium">Items</th>
								<th class="py-2 px-2 font-medium">Queue</th>
								<th class="py-2 px-2 font-medium">Done</th>
								<th class="py-2 px-2 font-medium">Failed</th>
								<th class="py-2 px-2 font-medium">Storage</th>
								<th class="py-2 pl-2 font-medium">Status</th>
							</tr>
						</thead>
						<tbody class="divide-y" style="border-color: var(--border);">
							{#each adminUsage.users as u}
								<tr>
									<td class="py-2.5 pr-3 font-medium" style="color: var(--text-ink);">
										{u.display_name} <span style="color: var(--text-muted);">(@{u.username})</span>
									</td>
									<td class="py-2.5 px-2">{u.total_items}</td>
									<td class="py-2.5 px-2">{u.queued_jobs + u.running_jobs}</td>
									<td class="py-2.5 px-2">{u.completed_jobs}</td>
									<td class="py-2.5 px-2" style="color: {u.failed_jobs > 0 ? 'var(--danger)' : 'inherit'};">{u.failed_jobs}</td>
									<td class="py-2.5 px-2">{formatBytes(u.storage_bytes)}</td>
									<td class="py-2.5 pl-2 space-x-2">
										{#if u.id !== currentUser?.id}
											<button
												type="button"
												class="underline cursor-pointer"
												style="color: {u.is_active ? 'var(--accent)' : 'var(--danger)'};"
												onclick={() => toggleUserActive(u.id, u.is_active)}
											>
												{u.is_active ? 'Active' : 'Disabled'}
											</button>
											<button
												type="button"
												class="underline cursor-pointer"
												style="color: var(--text-muted);"
												onclick={() => adminResetPw(u.id, u.username)}
											>
												Reset PW
											</button>
										{:else}
											<span style="color: var(--text-muted);">Owner</span>
										{/if}
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{/if}
		</section>

		<!-- In-App AI Model Switcher & Master Prompt (Admin only) -->
		<form class="tactile-card p-5 space-y-4" onsubmit={saveAiConfig}>
			<div class="flex items-center gap-2">
				<Cpu size={16} style="color: var(--accent);" />
				<h2 class="text-sm font-semibold" style="color: var(--text-ink);">Local AI & Extraction Prompt</h2>
			</div>

			<div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cfg-provider">
						AI Provider
					</label>
					<select
						id="cfg-provider"
						bind:value={selectedAiProvider}
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					>
						{#each models?.ai_providers || ['ollama', 'mock'] as p}
							<option value={p}>{p}</option>
						{/each}
					</select>
				</div>

				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cfg-model">
						Model
					</label>
					{#if selectedAiProvider === 'ollama' && models && models.ollama_models.length > 0}
						<select
							id="cfg-model"
							bind:value={selectedAiModel}
							class="w-full px-3 py-2 rounded-lg border text-sm"
							style="border-color: var(--border); background-color: var(--bg-canvas);"
						>
							{#each models.ollama_models as m}
								<option value={m.name}>{m.name} ({formatBytes(m.size_bytes)})</option>
							{/each}
						</select>
					{:else}
						<input
							id="cfg-model"
							type="text"
							bind:value={selectedAiModel}
							class="w-full px-3 py-2 rounded-lg border text-sm"
							style="border-color: var(--border); background-color: var(--bg-canvas);"
						/>
					{/if}
				</div>

				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cfg-stt">
						Speech-to-Text
					</label>
					<select
						id="cfg-stt"
						bind:value={selectedSttProvider}
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					>
						{#each models?.stt_providers || ['mlx_whisper', 'mock'] as s}
							<option value={s}>{s}</option>
						{/each}
					</select>
				</div>
			</div>

			<div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cfg-maxmin">
						Max video duration (minutes, default 4)
					</label>
					<input
						id="cfg-maxmin"
						type="number"
						min={1}
						max={60}
						bind:value={maxVideoMinutes}
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				</div>
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="cfg-prompt">
						Custom Master Prompt Preferences
					</label>
					<input
						id="cfg-prompt"
						type="text"
						bind:value={customPromptNotes}
						placeholder="e.g. Keep summaries to 1 sentence."
						class="w-full px-3 py-2 rounded-lg border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				</div>
			</div>

			<div class="flex items-center justify-between gap-2">
				{#if aiSavedMsg}
					<span class="text-xs font-medium" style="color: var(--accent);">{aiSavedMsg}</span>
				{:else}
					<span></span>
				{/if}
				<button type="submit" class="btn-primary inline-flex items-center gap-1.5 text-xs">
					<Save size={13} /> Apply Model Settings
				</button>
			</div>
		</form>
	{/if}

	<!-- Personal Processing Queue -->
	<section class="tactile-card p-5 space-y-4">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<h2 class="text-sm font-semibold" style="color: var(--text-ink);">My Processing Queue</h2>
			<div class="flex flex-wrap gap-2">
				{#if currentUser?.role === 'admin'}
					<button type="button" class="btn-secondary inline-flex items-center gap-1.5 text-xs" onclick={syncTelegram}>
						<RefreshCw size={12} /> Sync Telegram
					</button>
					<button type="button" class="btn-secondary inline-flex items-center gap-1.5 text-xs" onclick={syncRelay}>
						<RefreshCw size={12} /> Sync Relay
					</button>
				{/if}
				<button type="button" class="btn-primary inline-flex items-center gap-1.5 text-xs" onclick={runNext} disabled={running}>
					<Play size={12} /> {running ? 'Running...' : 'Run Next Job'}
				</button>
			</div>
		</div>

		{#if syncMsg}
			<p class="text-xs font-medium" style="color: var(--accent);">{syncMsg}</p>
		{/if}

		<div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
			<div class="p-3 rounded-xl border" style="border-color: var(--border);">
				<div class="text-xs" style="color: var(--text-muted);">Queued</div>
				<div class="text-xl font-semibold mt-0.5">{counts.queued_or_running}</div>
			</div>
			<div class="p-3 rounded-xl border" style="border-color: var(--border);">
				<div class="text-xs" style="color: var(--text-muted);">Needs Review</div>
				<div class="text-xl font-semibold mt-0.5">{counts.needs_review}</div>
			</div>
			<div class="p-3 rounded-xl border" style="border-color: var(--border);">
				<div class="text-xs" style="color: var(--text-muted);">Unavailable</div>
				<div class="text-xl font-semibold mt-0.5" style="color: var(--warning);">{counts.unavailable}</div>
			</div>
			<div class="p-3 rounded-xl border" style="border-color: var(--border);">
				<div class="text-xs" style="color: var(--text-muted);">Failed</div>
				<div class="text-xl font-semibold mt-0.5" style="color: var(--danger);">{counts.failed}</div>
			</div>
		</div>

		{#if inboxItems.length === 0}
			<p class="text-sm flex items-center gap-2 pt-1" style="color: var(--accent);">
				<CheckCircle2 size={15} /> All items processed.
			</p>
		{:else}
			<div class="divide-y" style="border-color: var(--border);">
				{#each inboxItems.slice(0, 10) as item}
					<div class="py-2.5 flex items-center justify-between gap-3">
						<div class="min-w-0">
							<a href="/items/{item.id}" class="text-sm font-medium underline block truncate" style="color: var(--text-ink);">
								{item.title}
							</a>
							<div class="text-xs flex flex-wrap gap-2" style="color: var(--text-muted);">
								<span>{item.platform}</span>
								<span>{item.processing_status}</span>
								<span>{item.source_availability}</span>
							</div>
						</div>
						<a href="/items/{item.id}" class="btn-secondary text-xs shrink-0" style="text-decoration: none;">Open</a>
					</div>
				{/each}
			</div>
		{/if}

		{#if jobs.some((j) => j.status === 'failed' || j.status === 'completed_with_warnings')}
			<div class="pt-2 space-y-2">
				{#each jobs.filter((j) => j.status === 'failed' || j.status === 'completed_with_warnings').slice(0, 6) as job}
					<div class="flex items-center justify-between gap-2 text-xs py-1">
						<span class="truncate inline-flex items-center gap-1.5" style="color: var(--warning);">
							<AlertTriangle size={12} /> {job.error_message || job.status}
						</span>
						<button type="button" class="btn-secondary inline-flex items-center gap-1 text-xs shrink-0" onclick={() => retry(job.id)}>
							<RotateCcw size={12} /> Retry
						</button>
					</div>
				{/each}
			</div>
		{/if}
	</section>

	<!-- Change My Password -->
	<form class="tactile-card p-5 space-y-3" onsubmit={handleChangeMyPassword}>
		<h2 class="text-sm font-semibold" style="color: var(--text-ink);">Change My Password</h2>
		<div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
			<input
				type="password"
				required
				bind:value={currentPw}
				placeholder="Current password"
				class="px-3 py-2 rounded-lg border text-xs"
				style="border-color: var(--border); background-color: var(--bg-canvas);"
			/>
			<input
				type="password"
				required
				minlength={6}
				bind:value={newPw}
				placeholder="New password (6+ chars)"
				class="px-3 py-2 rounded-lg border text-xs"
				style="border-color: var(--border); background-color: var(--bg-canvas);"
			/>
			<button type="submit" class="btn-secondary text-xs">Update Password</button>
		</div>
		{#if pwMsg}
			<p class="text-xs font-medium" style="color: var(--accent);">{pwMsg}</p>
		{/if}
		{#if pwErr}
			<p class="text-xs font-medium" style="color: var(--danger);">{pwErr}</p>
		{/if}
	</form>

	{#if runtime}
		<section class="tactile-card p-5 space-y-2">
			<h2 class="text-sm font-semibold" style="color: var(--text-muted);">Integrations</h2>
			<dl class="grid grid-cols-2 gap-y-1.5 text-xs">
				<dt style="color: var(--text-muted);">Telegram Bot</dt>
				<dd>{runtime.telegram_configured ? 'Configured' : 'Not configured'}</dd>
				<dt style="color: var(--text-muted);">Cloudflare Relay</dt>
				<dd>{runtime.capture_relay_configured ? 'Configured' : 'Not configured'}</dd>
			</dl>
		</section>
	{/if}
</div>
