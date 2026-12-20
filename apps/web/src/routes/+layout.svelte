<script lang="ts">
	import '../app.css';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { LayoutGrid, FolderKanban, Network, Settings, WifiOff, RefreshCw, Sun, Moon } from 'lucide-svelte';
	import { api } from '$lib/api';
	import { flushOfflineCaptures, getPendingCaptures } from '$lib/offlineQueue';
	import CaptureModal from '$lib/components/CaptureModal.svelte';

	let { children } = $props();

	let showCapture = $state(false);
	let isOffline = $state(false);
	let pendingCount = $state(0);
	let syncing = $state(false);
	let darkMode = $state(false);

	const navItems = [
		{ href: '/', label: 'Feed', icon: LayoutGrid },
		{ href: '/collections', label: 'Collections', icon: FolderKanban },
		{ href: '/graph', label: 'Graph', icon: Network },
		{ href: '/settings', label: 'Settings', icon: Settings }
	];

	function toggleTheme() {
		darkMode = !darkMode;
		const next = darkMode ? 'dark' : 'light';
		document.documentElement.dataset.mode = next;
		localStorage.setItem('kept_theme', next);
	}

	async function checkConnectivityAndFlush() {
		pendingCount = getPendingCaptures().length;
		try {
			await api.health();
			isOffline = false;
			if (pendingCount > 0) {
				syncing = true;
				await flushOfflineCaptures();
				pendingCount = getPendingCaptures().length;
				syncing = false;
			}
		} catch {
			isOffline = true;
		}
	}

	onMount(() => {
		const saved = localStorage.getItem('kept_theme');
		darkMode = saved ? saved === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches;
		checkConnectivityAndFlush();

		const onOnline = () => checkConnectivityAndFlush();
		const onOffline = () => {
			isOffline = true;
		};
		const onOpenCapture = () => {
			showCapture = true;
		};
		window.addEventListener('online', onOnline);
		window.addEventListener('offline', onOffline);
		window.addEventListener('kept:open-capture', onOpenCapture);
		const timer = setInterval(checkConnectivityAndFlush, 20000);
		return () => {
			window.removeEventListener('online', onOnline);
			window.removeEventListener('offline', onOffline);
			window.removeEventListener('kept:open-capture', onOpenCapture);
			clearInterval(timer);
		};
	});
</script>

<div class="min-h-screen flex flex-col md:flex-row">
	<!-- Desktop Left Navigation Rail -->
	<aside
		class="hidden md:flex md:w-48 md:flex-col md:fixed md:inset-y-0 border-r px-3 py-6 justify-between"
		style="background-color: var(--bg-surface); border-color: var(--border);"
	>
		<div class="space-y-6">
			<div class="px-3">
				<a href="/" class="text-xl font-semibold tracking-tight" style="color: var(--text-ink);">
					Kept
				</a>
			</div>

			<nav class="space-y-1" aria-label="Primary">
				{#each navItems as item}
					{@const active = $page.url.pathname === item.href || (item.href !== '/' && $page.url.pathname.startsWith(item.href))}
					{@const Icon = item.icon}
					<a
						href={item.href}
						class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium"
						style="
							background-color: {active ? 'var(--accent-soft)' : 'transparent'};
							color: {active ? 'var(--accent)' : 'var(--text-muted)'};
						"
					>
						<Icon size={18} />
						<span>{item.label}</span>
					</a>
				{/each}
			</nav>
		</div>

		<div class="px-2 flex items-center justify-between">
			<span class="text-xs" style="color: var(--text-muted);">Local-first</span>
			<button
				type="button"
				onclick={toggleTheme}
				class="p-2 rounded-lg border cursor-pointer"
				style="border-color: var(--border); color: var(--text-muted);"
				aria-label="Toggle light or dark mode"
				title="Toggle light/dark mode"
			>
				{#if darkMode}
					<Sun size={15} />
				{:else}
					<Moon size={15} />
				{/if}
			</button>
		</div>
	</aside>

	<!-- Main Content Area -->
	<div class="flex-1 md:pl-48 flex flex-col min-h-screen pb-24 md:pb-8">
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
				{#if !isOffline && pendingCount > 0}
					<button
						type="button"
						class="inline-flex items-center gap-1 underline font-medium cursor-pointer"
						onclick={checkConnectivityAndFlush}
					>
						<RefreshCw size={12} />
						Sync
					</button>
				{/if}
			</div>
		{/if}

		<!-- Mobile Top Bar -->
		<header
			class="md:hidden flex items-center justify-between px-4 py-3 border-b sticky top-0 z-20"
			style="background-color: var(--bg-surface); border-color: var(--border);"
		>
			<a href="/" class="text-lg font-semibold" style="color: var(--text-ink);">Kept</a>
			<button
				type="button"
				onclick={toggleTheme}
				class="p-2 rounded-lg border cursor-pointer"
				style="border-color: var(--border); color: var(--text-muted);"
				aria-label="Toggle light or dark mode"
			>
				{#if darkMode}
					<Sun size={16} />
				{:else}
					<Moon size={16} />
				{/if}
			</button>
		</header>

		<main class="flex-1 px-4 py-5 md:px-7 md:py-6 kept-container w-full">
			{@render children()}
		</main>
	</div>

	<!-- Mobile Bottom Navigation -->
	<nav
		class="md:hidden fixed bottom-0 inset-x-0 border-t flex justify-around py-1.5 z-20"
		style="background-color: var(--bg-surface); border-color: var(--border); padding-bottom: max(0.375rem, env(safe-area-inset-bottom));"
		aria-label="Mobile Navigation"
	>
		{#each navItems as item}
			{@const active = $page.url.pathname === item.href || (item.href !== '/' && $page.url.pathname.startsWith(item.href))}
			{@const Icon = item.icon}
			<a
				href={item.href}
				class="flex flex-col items-center justify-center gap-0.5 px-3 min-h-[44px] text-xs"
				style="color: {active ? 'var(--accent)' : 'var(--text-muted)'};"
			>
				<Icon size={19} />
				<span>{item.label}</span>
			</a>
		{/each}
	</nav>
</div>

{#if showCapture}
	<CaptureModal
		onclose={() => (showCapture = false)}
		oncaptured={() => {
			pendingCount = getPendingCaptures().length;
			window.dispatchEvent(new CustomEvent('kept:refresh'));
		}}
	/>
{/if}
