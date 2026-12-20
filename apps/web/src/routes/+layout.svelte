<script lang="ts">
	import '../app.css';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import {
		LayoutGrid,
		FolderKanban,
		Network,
		Settings,
		Plus,
		Palette,
		WifiOff,
		RefreshCw,
		Loader2
	} from 'lucide-svelte';
	import { api, setAuthToken, type ItemSummary, type UserProfile } from '$lib/api';
	import { flushOfflineCaptures, getPendingCaptures } from '$lib/offlineQueue';
	import CaptureModal from '$lib/components/CaptureModal.svelte';
	import KeptLogo from '$lib/components/KeptLogo.svelte';
	import AuthGate from '$lib/components/AuthGate.svelte';

	let { children } = $props();

	const THEMES = [
		{ id: 'atelier', label: 'Atelier' },
		{ id: 'midnight', label: 'Midnight' },
		{ id: 'matcha', label: 'Matcha' },
		{ id: 'sunset', label: 'Sunset' }
	] as const;

	let themeIndex = $state(0);
	let showCapture = $state(false);
	let isOffline = $state(false);
	let pendingCount = $state(0);
	let syncing = $state(false);

	// Auth state
	let authChecked = $state(false);
	let currentUser = $state<UserProfile | null>(null);
	let needsSetup = $state(false);
	let allowSignup = $state(false);

	// Real-time background processing tracker
	let activeItems = $state<ItemSummary[]>([]);
	let wasActive = false;
	let pollTimer: ReturnType<typeof setInterval> | null = null;

	const currentTheme = $derived(THEMES[themeIndex]);

	function cycleTheme() {
		themeIndex = (themeIndex + 1) % THEMES.length;
		const next = THEMES[themeIndex].id;
		document.documentElement.dataset.theme = next;
		localStorage.setItem('kept_theme', next);
	}

	function stageLabel(stage?: string | null): string {
		switch (stage) {
			case 'queued':
				return 'Queued';
			case 'source_check':
				return 'Fetching link';
			case 'keyframes':
				return 'Sampling visuals';
			case 'transcription':
				return 'Transcribing audio';
			case 'extraction':
				return 'Extracting gist';
			default:
				return 'Processing';
		}
	}

	async function initAuth() {
		try {
			const st = await api.authStatus();
			needsSetup = st.needs_setup;
			allowSignup = st.allow_signup;
			if (!st.needs_setup) {
				try {
					currentUser = await api.authMe();
				} catch {
					currentUser = null;
				}
			}
		} catch {
			// Offline or unreachable
		} finally {
			authChecked = true;
		}
	}

	async function pollProcessing() {
		if (!currentUser) return;
		try {
			const ib = await api.getInbox();
			const active = ib.items.filter(
				(i) => i.processing_status === 'queued' || i.processing_status === 'running'
			);
			activeItems = active;
			if (wasActive && active.length === 0) {
				window.dispatchEvent(new CustomEvent('kept:refresh'));
			}
			wasActive = active.length > 0;
			if (active.length === 0 && pollTimer) {
				clearInterval(pollTimer);
				pollTimer = null;
			}
		} catch {
			// Ignore transient poll errors
		}
	}

	function startFastPolling() {
		pollProcessing();
		if (!pollTimer) {
			pollTimer = setInterval(pollProcessing, 1400);
		}
	}

	async function checkConnectivityAndFlush() {
		pendingCount = getPendingCaptures().length;
		try {
			await api.health();
			isOffline = false;
			if (pendingCount > 0 && currentUser) {
				syncing = true;
				await flushOfflineCaptures();
				pendingCount = getPendingCaptures().length;
				syncing = false;
				startFastPolling();
			}
		} catch {
			isOffline = true;
		}
	}

	onMount(() => {
		const saved = localStorage.getItem('kept_theme');
		const idx = THEMES.findIndex((t) => t.id === saved);
		if (idx >= 0) themeIndex = idx;

		initAuth().then(() => {
			checkConnectivityAndFlush();
			pollProcessing();
		});

		const onOnline = () => checkConnectivityAndFlush();
		const onOffline = () => {
			isOffline = true;
		};
		const onOpenCapture = () => {
			showCapture = true;
		};
		const onProcessingStarted = () => startFastPolling();
		const onLogout = () => {
			setAuthToken(null);
			currentUser = null;
			initAuth();
		};

		window.addEventListener('online', onOnline);
		window.addEventListener('offline', onOffline);
		window.addEventListener('kept:open-capture', onOpenCapture);
		window.addEventListener('kept:processing-started', onProcessingStarted);
		window.addEventListener('kept:logout', onLogout);
		const slowTimer = setInterval(() => {
			checkConnectivityAndFlush();
			pollProcessing();
		}, 15000);

		return () => {
			window.removeEventListener('online', onOnline);
			window.removeEventListener('offline', onOffline);
			window.removeEventListener('kept:open-capture', onOpenCapture);
			window.removeEventListener('kept:processing-started', onProcessingStarted);
			window.removeEventListener('kept:logout', onLogout);
			clearInterval(slowTimer);
			if (pollTimer) clearInterval(pollTimer);
		};
	});

	const leadActive = $derived(activeItems[0] ?? null);
</script>

<div class="min-h-screen flex flex-col">
	<!-- Sidebar-Free Sticky Floating Glass Top Bar -->
	<header class="sticky top-0 z-30 glass-bar border-b" style="border-color: var(--border);">
		<div class="kept-container px-4 sm:px-6 h-14 flex items-center justify-between gap-3">
			<a href="/" style="text-decoration: none;" aria-label="Kept Home">
				<KeptLogo size={28} />
			</a>

			{#if currentUser}
				<nav
					class="hidden md:flex items-center gap-1 p-1 rounded-full"
					style="background-color: var(--bg-subtle);"
					aria-label="Primary"
				>
					{#each [
						{ href: '/', label: 'Feed', icon: LayoutGrid },
						{ href: '/collections', label: 'Boards', icon: FolderKanban },
						{ href: '/graph', label: 'Graph', icon: Network }
					] as item}
						{@const active = $page.url.pathname === item.href || (item.href !== '/' && $page.url.pathname.startsWith(item.href))}
						{@const Icon = item.icon}
						<a
							href={item.href}
							class="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full text-xs font-medium"
							style="
								background-color: {active ? 'var(--bg-surface)' : 'transparent'};
								color: {active ? 'var(--text-ink)' : 'var(--text-muted)'};
								box-shadow: {active ? 'var(--card-shadow)' : 'none'};
								text-decoration: none;
							"
						>
							<Icon size={14} />
							<span>{item.label}</span>
						</a>
					{/each}
				</nav>
			{/if}

			<div class="flex items-center gap-2 shrink-0">
				<button
					type="button"
					onclick={cycleTheme}
					class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium border cursor-pointer"
					style="background-color: var(--bg-surface); border-color: var(--border); color: var(--text-ink);"
					title="Switch theme ({currentTheme.label})"
					aria-label="Switch theme"
				>
					<Palette size={14} style="color: var(--accent);" />
					<span>{currentTheme.label}</span>
				</button>

				{#if currentUser}
					<a
						href="/settings"
						class="p-2 rounded-full border inline-flex items-center justify-center"
						style="
							background-color: {$page.url.pathname.startsWith('/settings') ? 'var(--accent-soft)' : 'var(--bg-surface)'};
							border-color: var(--border);
							color: {$page.url.pathname.startsWith('/settings') ? 'var(--accent)' : 'var(--text-muted)'};
						"
						aria-label="Settings"
						title="Settings & Account"
					>
						<Settings size={16} />
					</a>
				{/if}
			</div>
		</div>
	</header>

	{#if isOffline || pendingCount > 0}
		<div
			class="px-4 py-2 text-xs flex items-center justify-between border-b"
			style="background-color: var(--warning-soft); border-color: var(--border); color: var(--warning);"
		>
			<div class="flex items-center gap-2">
				<WifiOff size={14} />
				<span>
					{#if isOffline}
						Mac offline — reading cached items. Captures queue locally.
					{:else if syncing}
						Syncing {pendingCount} queued capture(s)...
					{:else}
						{pendingCount} capture(s) waiting to sync.
					{/if}
				</span>
			</div>
			{#if !isOffline && pendingCount > 0 && currentUser}
				<button
					type="button"
					class="inline-flex items-center gap-1 underline font-medium cursor-pointer"
					onclick={checkConnectivityAndFlush}
				>
					<RefreshCw size={12} /> Sync
				</button>
			{/if}
		</div>
	{/if}

	<main class="flex-1 px-3.5 py-4 sm:px-6 sm:py-6 pb-28 md:pb-12 kept-container w-full">
		{#if !authChecked}
			<div class="max-w-sm mx-auto py-16 space-y-3">
				<div class="h-48 rounded-2xl shimmer-box"></div>
			</div>
		{:else if !currentUser && !isOffline}
			<AuthGate
				{needsSetup}
				{allowSignup}
				onauthenticated={(user) => {
					currentUser = user;
					needsSetup = false;
					checkConnectivityAndFlush();
					pollProcessing();
				}}
			/>
		{:else}
			{@render children()}
		{/if}
	</main>

	{#if currentUser && leadActive}
		<div
			class="fixed bottom-20 inset-x-3 sm:inset-x-auto sm:bottom-6 sm:right-6 sm:w-80 z-40 glass-bar rounded-2xl p-3.5 border space-y-2"
			style="border-color: var(--border); box-shadow: var(--card-shadow-hover);"
			role="status"
			aria-live="polite"
		>
			<div class="flex items-center justify-between gap-2 text-xs">
				<span class="inline-flex items-center gap-1.5 font-medium truncate" style="color: var(--text-ink);">
					<Loader2 size={13} class="animate-spin shrink-0" style="color: var(--accent);" />
					<span class="truncate">{leadActive.title}</span>
				</span>
				<span class="shrink-0 font-medium" style="color: var(--accent);">
					{leadActive.processing_progress}%
				</span>
			</div>
			<div class="w-full h-1.5 rounded-full overflow-hidden" style="background-color: var(--bg-subtle);">
				<div
					class="h-full rounded-full"
					style="width: {leadActive.processing_progress}%; background-color: var(--accent); transition: width 300ms ease;"
				></div>
			</div>
			<div class="flex items-center justify-between text-xs" style="color: var(--text-muted);">
				<span>{stageLabel(leadActive.processing_stage)}</span>
				{#if activeItems.length > 1}
					<span>+{activeItems.length - 1} in queue</span>
				{/if}
			</div>
		</div>
	{/if}

	{#if currentUser}
		<nav
			class="md:hidden fixed bottom-3 inset-x-3 z-30 glass-bar border rounded-2xl flex items-center justify-around px-2 py-1.5"
			style="border-color: var(--border); box-shadow: var(--card-shadow-hover); padding-bottom: max(0.375rem, env(safe-area-inset-bottom));"
			aria-label="Mobile Navigation"
		>
			<a
				href="/"
				class="flex flex-col items-center justify-center min-w-[48px] min-h-[44px] text-xs"
				style="color: {$page.url.pathname === '/' ? 'var(--accent)' : 'var(--text-muted)'}; text-decoration: none;"
			>
				<LayoutGrid size={19} />
				<span>Feed</span>
			</a>
			<a
				href="/collections"
				class="flex flex-col items-center justify-center min-w-[48px] min-h-[44px] text-xs"
				style="color: {$page.url.pathname.startsWith('/collections') ? 'var(--accent)' : 'var(--text-muted)'}; text-decoration: none;"
			>
				<FolderKanban size={19} />
				<span>Boards</span>
			</a>

			<button
				type="button"
				onclick={() => (showCapture = true)}
				class="w-11 h-11 rounded-full flex items-center justify-center cursor-pointer"
				style="background-color: var(--accent); color: var(--accent-ink); box-shadow: var(--card-shadow);"
				aria-label="Save link or note"
			>
				<Plus size={20} />
			</button>

			<a
				href="/graph"
				class="flex flex-col items-center justify-center min-w-[48px] min-h-[44px] text-xs"
				style="color: {$page.url.pathname.startsWith('/graph') ? 'var(--accent)' : 'var(--text-muted)'}; text-decoration: none;"
			>
				<Network size={19} />
				<span>Graph</span>
			</a>
			<a
				href="/settings"
				class="flex flex-col items-center justify-center min-w-[48px] min-h-[44px] text-xs"
				style="color: {$page.url.pathname.startsWith('/settings') ? 'var(--accent)' : 'var(--text-muted)'}; text-decoration: none;"
			>
				<Settings size={19} />
				<span>Settings</span>
			</a>
		</nav>
	{/if}
</div>

{#if showCapture}
	<CaptureModal
		onclose={() => (showCapture = false)}
		oncaptured={() => {
			pendingCount = getPendingCaptures().length;
			startFastPolling();
			window.dispatchEvent(new CustomEvent('kept:refresh'));
		}}
	/>
{/if}
