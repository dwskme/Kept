<script lang="ts">
	import { api, setAuthToken, type UserProfile } from '$lib/api';
	import KeptLogo from './KeptLogo.svelte';

	let {
		needsSetup,
		allowSignup,
		onauthenticated
	}: {
		needsSetup: boolean;
		allowSignup: boolean;
		onauthenticated: (user: UserProfile) => void;
	} = $props();

	let mode = $state<'login' | 'register'>('login');
	let username = $state('');
	let displayName = $state('');
	let password = $state('');
	let loading = $state(false);
	let errorMsg = $state<string | null>(null);

	async function handleSubmit(e: SubmitEvent) {
		e.preventDefault();
		errorMsg = null;
		loading = true;
		try {
			const res = needsSetup
				? await api.authSetup(username.trim(), password, displayName.trim())
				: mode === 'register'
					? await api.authRegister(username.trim(), password, displayName.trim())
					: await api.authLogin(username.trim(), password);
			setAuthToken(res.access_token);
			onauthenticated(res.user);
		} catch (err) {
			errorMsg = err instanceof Error ? err.message : 'Authentication failed';
		} finally {
			loading = false;
		}
	}
</script>

<div class="min-h-[80vh] flex items-center justify-center px-4">
	<div class="tactile-card w-full max-w-sm p-6 sm:p-7 space-y-5">
		<div class="flex flex-col items-center text-center space-y-2">
			<KeptLogo size={40} />
			<p class="text-xs" style="color: var(--text-muted);">
				{#if needsSetup}
					Create the owner account for this Kept instance.
				{:else if mode === 'register'}
					Create your private library account.
				{:else}
					Sign in to your private knowledge library.
				{/if}
			</p>
		</div>

		{#if !needsSetup && allowSignup}
			<div class="grid grid-cols-2 gap-1 p-1 rounded-full" style="background-color: var(--bg-subtle);">
				<button
					type="button"
					class="py-1.5 rounded-full text-xs font-medium cursor-pointer"
					style="
						background-color: {mode === 'login' ? 'var(--bg-surface)' : 'transparent'};
						color: {mode === 'login' ? 'var(--text-ink)' : 'var(--text-muted)'};
					"
					onclick={() => (mode = 'login')}
				>
					Sign in
				</button>
				<button
					type="button"
					class="py-1.5 rounded-full text-xs font-medium cursor-pointer"
					style="
						background-color: {mode === 'register' ? 'var(--bg-surface)' : 'transparent'};
						color: {mode === 'register' ? 'var(--text-ink)' : 'var(--text-muted)'};
					"
					onclick={() => (mode = 'register')}
				>
					Sign up
				</button>
			</div>
		{/if}

		<form class="space-y-3" onsubmit={handleSubmit}>
			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="auth-user">
					Username
				</label>
				<input
					id="auth-user"
					type="text"
					required
					bind:value={username}
					placeholder="e.g. alex"
					class="w-full px-3.5 py-2.5 rounded-xl border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				/>
			</div>

			{#if needsSetup || mode === 'register'}
				<div>
					<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="auth-name">
						Display name (optional)
					</label>
					<input
						id="auth-name"
						type="text"
						bind:value={displayName}
						placeholder="Alex"
						class="w-full px-3.5 py-2.5 rounded-xl border text-sm"
						style="border-color: var(--border); background-color: var(--bg-canvas);"
					/>
				</div>
			{/if}

			<div>
				<label class="block text-xs font-medium mb-1" style="color: var(--text-muted);" for="auth-pass">
					Password
				</label>
				<input
					id="auth-pass"
					type="password"
					required
					minlength={6}
					bind:value={password}
					placeholder="At least 6 characters"
					class="w-full px-3.5 py-2.5 rounded-xl border text-sm"
					style="border-color: var(--border); background-color: var(--bg-canvas);"
				/>
			</div>

			{#if errorMsg}
				<p class="text-xs font-medium" style="color: var(--danger);">{errorMsg}</p>
			{/if}

			<button type="submit" class="btn-primary w-full py-2.5" disabled={loading}>
				{#if loading}
					Please wait...
				{:else if needsSetup}
					Create Owner Account
				{:else if mode === 'register'}
					Create Account
				{:else}
					Sign In
				{/if}
			</button>
		</form>

		{#if !needsSetup}
			<details class="text-xs pt-1" style="color: var(--text-muted);">
				<summary class="cursor-pointer select-none">Forgot password?</summary>
				<p class="pt-2 leading-relaxed">
					Friends &amp; family: ask your Kept instance owner to reset your password in Settings. Owner: run
					<code class="px-1 py-0.5 rounded" style="background-color: var(--bg-subtle);">scripts/reset_password.py &lt;username&gt;</code>
					on your Mac.
				</p>
			</details>
		{/if}
	</div>
</div>
