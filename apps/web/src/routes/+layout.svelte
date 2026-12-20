<script lang="ts">
	import '../app.css';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { BookOpen, Inbox, Network, FolderKanban, Settings, Plus, WifiOff, RefreshCw } from 'lucide-svelte';
	import { api } from '$lib/api';
	import { flushOfflineCaptures, getPendingCaptures } from '$lib/offlineQueue';
	import CaptureModal from '$lib/components/CaptureModal.svelte';

	let { children } = $props();

	let showCapture = $state(false);
	let isOffline = $state(false);
	let pendingCount = $state(0);
	let syncing = $state(false);

	const navItems = [
		{ href: '/', label: 'Library', icon: BookOpen },
		{ href: '/inbox', label: 'Inbox', icon: Inbox },
		{ href: '/graph', label: 'Graph', icon: Network },
		{ href: '/collections', label: 'Collections', icon: FolderKanban },
		{ href: '/settings', label: 'Settings', icon: Settings }
	];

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
		checkConnectivityAndFlush();
		const onOnline = () => checkConnectivityAndFlush();
		const onOffline = () => {
			isOffline = true;
		};
		window.addEventListener('online', onOnline);
		window.addEventListener('offline', onOffline);
		const timer = setInterval(checkConnectivityAndFlush, 20000);
		return () => {
			window.removeEventListener('online', onOnline);
			window.removeEventListener('offline', onOffline);
			clearInterval(timer);
		};
	});
</script>

<div class="min-h-screen flex flex-col md:flex-row">
	<!-- Desktop Left Navigation Rail -->
	<aside
		class="hidden md:flex md:w-56 md:flex-col md:fixed md:inset-y-0 border-r px-4 py-6 justify-between"
		style="background-color: var(--bg-surface); border-color: var(--border);"
	>
		<div class="space-y-6">
			<div class="flex items-center justify-between px-2">
				<a href="/" class="text-xl font-semibold tracking-tight" style="color: var(--text-ink);">
					Kept
				</a>
			</div>

			<button
				type="button"
				class="btn-primary w-full flex items-center justify-center gap-2"
				onclick={() => (showCapture = true)}
			>
				<Plus size={16} />
				<span>Quick Capture</span>
			</button>

			<nav class="space-y-1" aria-label="Primary">
				{#each navItems as item}
					{@const active = $page.url.pathname === item.href || (item.href !== '/' && $page.url.pathname.startsWith(item.href))}
					{@const Icon = item.icon}
					<a
						href={item.href}
						class="flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium"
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

		<div class="px-2 text-xs" style="color: var(--text-muted);">
			Local-first archive
		</div>
	</aside>

	<!-- Main Content Area -->
	<div class="flex-1 md:pl-56 flex flex-col min-h-screen pb-20 md:pb-8">
		{#if isOffline || pendingCount > 0}
			<div
				class="px-4 py-2 text-xs flex items-center justify-between border-b"
				style="background-color: var(--warning-soft); border-color: var(--border); color: var(--warning);"
			>
				<div class="flex items-center gap-2">
					<WifiOff size={14} />
					<span>
						{#if isOffline}
							Mac backend unreachable — reading cached items. New captures queue locally.
						{:else if syncing}
							Syncing {pendingCount} queued capture(s)...
						{:else}
							{pendingCount} pending capture(s) waiting to sync.
						{/if}
					</span>
				</div>
				{#if !isOffline && pendingCount > 0}
					<button
						type="button"
						class="inline-flex items-center gap-1 underline font-medium"
						onclick={checkConnectivityAndFlush}
					>
						<RefreshCw size={12} />
						Sync now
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
				class="btn-primary flex items-center gap-1.5"
				onclick={() => (showCapture = true)}
			>
				<Plus size={16} />
				<span>Add</span>
			</button>
		</header>

		<main class="flex-1 px-4 py-6 md:px-8 md:py-8 kept-container w-full">
			{@render children()}
		</main>
	</div>

	<!-- Mobile Bottom Navigation -->
	<nav
		class="md:hidden fixed bottom-0 inset-x-0 border-t flex justify-around py-2 z-20"
		style="background-color: var(--bg-surface); border-color: var(--border);"
		aria-label="Mobile Navigation"
	>
		{#each navItems as item}
			{@const active = $page.url.pathname === item.href || (item.href !== '/' && $page.url.pathname.startsWith(item.href))}
			{@const Icon = item.icon}
			<a
				href={item.href}
				class="flex flex-col items-center gap-0.5 px-2 py-1 text-xs"
				style="color: {active ? 'var(--accent)' : 'var(--text-muted)'};"
			>
				<Icon size={18} />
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
