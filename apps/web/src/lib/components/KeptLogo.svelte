<script lang="ts">
	let { compact = false, size = 28 }: { compact?: boolean; size?: number } = $props();
</script>

<span class="inline-flex items-center gap-2.5 select-none">
	<svg
		width={size}
		height={size}
		viewBox="0 0 36 36"
		fill="none"
		xmlns="http://www.w3.org/2000/svg"
		aria-hidden="true"
	>
		<!-- Outer rounded vault shield -->
		<rect x="2" y="2" width="32" height="32" rx="10" fill="var(--accent)" />
		<!-- Negative-space precision bookmark arch with capsule fold -->
		<path
			d="M11.5 9.5H20.5L24.5 13.5V26.5L18 22L11.5 26.5V9.5Z"
			fill="var(--accent-ink)"
		/>
		<!-- Folded corner accent -->
		<path d="M20.5 9.5V13.5H24.5L20.5 9.5Z" fill="var(--accent)" opacity="0.45" />
		<!-- Capsule core dot -->
		<circle cx="16.5" cy="16" r="2" fill="var(--accent)" />
	</svg>
	{#if !compact}
		<span class="text-lg font-semibold tracking-tight" style="color: var(--text-ink); letter-spacing: -0.02em;">
			Kept
		</span>
	{/if}
</span>
