<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { ZoomIn, ZoomOut, RotateCcw } from 'lucide-svelte';
	import { api, type GraphEdge, type GraphNode } from '$lib/api';

	interface SimNode extends GraphNode {
		x: number;
		y: number;
		vx: number;
		vy: number;
	}

	let nodes = $state<SimNode[]>([]);
	let edges = $state<GraphEdge[]>([]);
	let categories = $state<string[]>([]);
	let filterCategory = $state('');
	let includeTags = $state(true);
	let hoveredId = $state<string | null>(null);
	let zoom = $state(1);
	let panX = $state(0);
	let panY = $state(0);
	let draggingNodeId = $state<string | null>(null);
	let panning = $state(false);
	let lastPointer = { x: 0, y: 0 };
	let dragStart = { x: 0, y: 0 };
	let didDrag = false;

	function layoutGraph(rawNodes: GraphNode[], rawEdges: GraphEdge[]): SimNode[] {
		const cx = 480;
		const cy = 320;
		const positioned: SimNode[] = rawNodes.map((n, idx) => {
			const angle = (idx / Math.max(rawNodes.length, 1)) * Math.PI * 2;
			const radius =
				n.node_type === 'category'
					? 110
					: n.node_type === 'subcategory'
						? 185
						: n.node_type === 'item'
							? 250
							: 315;
			return {
				...n,
				x: cx + Math.cos(angle) * radius,
				y: cy + Math.sin(angle) * radius,
				vx: 0,
				vy: 0
			};
		});

		const nodeMap = new Map(positioned.map((n) => [n.id, n]));
		// Simple deterministic force relaxation (80 iterations)
		for (let iter = 0; iter < 80; iter++) {
			for (let i = 0; i < positioned.length; i++) {
				for (let j = i + 1; j < positioned.length; j++) {
					const a = positioned[i];
					const b = positioned[j];
					const dx = b.x - a.x || 0.1;
					const dy = b.y - a.y || 0.1;
					const distSq = dx * dx + dy * dy;
					const minDist = 75;
					if (distSq < minDist * minDist * 3) {
						const force = 1600 / Math.max(distSq, 60);
						const fx = (dx / Math.sqrt(distSq)) * force;
						const fy = (dy / Math.sqrt(distSq)) * force;
						a.x -= fx;
						a.y -= fy;
						b.x += fx;
						b.y += fy;
					}
				}
			}
			for (const e of rawEdges) {
				const s = nodeMap.get(e.source);
				const t = nodeMap.get(e.target);
				if (!s || !t) continue;
				const dx = t.x - s.x;
				const dy = t.y - s.y;
				const dist = Math.sqrt(dx * dx + dy * dy) || 1;
				const targetLen = e.edge_type === 'tagged' ? 115 : 90;
				const pull = (dist - targetLen) * 0.06;
				const fx = (dx / dist) * pull;
				const fy = (dy / dist) * pull;
				s.x += fx;
				s.y += fy;
				t.x -= fx;
				t.y -= fy;
			}
			// Gentle centering
			for (const n of positioned) {
				n.x += (cx - n.x) * 0.015;
				n.y += (cy - n.y) * 0.015;
			}
		}
		return positioned;
	}

	async function loadGraph() {
		try {
			const [g, cats] = await Promise.all([
				api.getGraph({ include_tags: includeTags, category: filterCategory || undefined }),
				api.listCategories()
			]);
			categories = cats.categories.map((c) => c.name);
			edges = g.edges;
			nodes = layoutGraph(g.nodes, g.edges);
		} catch (err) {
			console.error(err);
		}
	}

	const nodeLookup = $derived(new Map(nodes.map((n) => [n.id, n])));

	function nodeRadius(n: SimNode): number {
		if (n.node_type === 'category') return 16;
		if (n.node_type === 'subcategory') return 12;
		if (n.node_type === 'item') return 9;
		return 7;
	}

	function nodeFill(n: SimNode): string {
		if (n.node_type === 'category') return 'var(--accent)';
		if (n.node_type === 'subcategory') return 'var(--warning)';
		if (n.node_type === 'item') return 'var(--text-ink)';
		return 'var(--text-muted)';
	}

	function onPointerDownSvg(e: PointerEvent) {
		if ((e.target as Element)?.closest('[data-node-id]')) return;
		panning = true;
		lastPointer = { x: e.clientX, y: e.clientY };
	}

	function onPointerMoveSvg(e: PointerEvent) {
		if (draggingNodeId) {
			if (Math.hypot(e.clientX - dragStart.x, e.clientY - dragStart.y) > 5) {
				didDrag = true;
			}
			const dx = (e.clientX - lastPointer.x) / zoom;
			const dy = (e.clientY - lastPointer.y) / zoom;
			lastPointer = { x: e.clientX, y: e.clientY };
			nodes = nodes.map((n) => (n.id === draggingNodeId ? { ...n, x: n.x + dx, y: n.y + dy } : n));
		} else if (panning) {
			panX += e.clientX - lastPointer.x;
			panY += e.clientY - lastPointer.y;
			lastPointer = { x: e.clientX, y: e.clientY };
		}
	}

	function onPointerUpSvg() {
		draggingNodeId = null;
		panning = false;
	}

	onMount(loadGraph);
</script>

<div class="space-y-4">
	<div class="flex flex-wrap items-end justify-between gap-3">
		<div>
			<h1 class="text-2xl font-semibold tracking-tight">Knowledge Graph</h1>
			<p class="text-sm mt-1" style="color: var(--text-muted);">
				Interactive mindmap connecting categories, subcategories, tags, and linked items. Click an item node to open it.
			</p>
		</div>

		<div class="flex flex-wrap items-center gap-2">
			<select
				bind:value={filterCategory}
				onchange={loadGraph}
				class="px-3 py-1.5 rounded-lg border text-sm"
				style="border-color: var(--border); background-color: var(--bg-surface);"
			>
				<option value="">All categories</option>
				{#each categories as cat}
					<option value={cat}>{cat}</option>
				{/each}
			</select>

			<label class="inline-flex items-center gap-1.5 text-sm px-2.5 py-1.5 surface-card cursor-pointer">
				<input type="checkbox" bind:checked={includeTags} onchange={loadGraph} />
				<span>Show tags</span>
			</label>

			<button type="button" class="btn-secondary p-2" onclick={() => (zoom = Math.min(2.4, zoom + 0.2))} aria-label="Zoom in">
				<ZoomIn size={15} />
			</button>
			<button type="button" class="btn-secondary p-2" onclick={() => (zoom = Math.max(0.5, zoom - 0.2))} aria-label="Zoom out">
				<ZoomOut size={15} />
			</button>
			<button
				type="button"
				class="btn-secondary p-2"
				onclick={() => {
					zoom = 1;
					panX = 0;
					panY = 0;
				}}
				aria-label="Reset view"
			>
				<RotateCcw size={15} />
			</button>
		</div>
	</div>

	<div class="flex flex-wrap gap-4 text-xs" style="color: var(--text-muted);">
		<span class="inline-flex items-center gap-1.5">
			<span class="w-3 h-3 rounded-full inline-block" style="background-color: var(--accent);"></span> Category
		</span>
		<span class="inline-flex items-center gap-1.5">
			<span class="w-2.5 h-2.5 rounded-full inline-block" style="background-color: var(--warning);"></span> Subcategory
		</span>
		<span class="inline-flex items-center gap-1.5">
			<span class="w-2.5 h-2.5 rounded-full inline-block" style="background-color: var(--text-ink);"></span> Saved Item
		</span>
		<span class="inline-flex items-center gap-1.5">
			<span class="w-2 h-2 rounded-full inline-block" style="background-color: var(--text-muted);"></span> Tag
		</span>
	</div>

	{#if nodes.length === 0}
		<div class="surface-card p-10 text-center text-sm" style="color: var(--text-muted);">
			Add a few items to your library to visualize the Knowledge Graph.
		</div>
	{:else}
		<div class="surface-card overflow-hidden" style="height: 620px; touch-action: none;">
			<svg
				viewBox="0 0 960 640"
				role="application"
				aria-label="Interactive Knowledge Graph"
				class="w-full h-full cursor-grab active:cursor-grabbing"
				onpointerdown={onPointerDownSvg}
				onpointermove={onPointerMoveSvg}
				onpointerup={onPointerUpSvg}
				onpointerleave={onPointerUpSvg}
			>
				<g transform="translate({panX}, {panY}) scale({zoom})">
					{#each edges as edge}
						{@const s = nodeLookup.get(edge.source)}
						{@const t = nodeLookup.get(edge.target)}
						{#if s && t}
							{@const active = hoveredId === s.id || hoveredId === t.id}
							<line
								x1={s.x}
								y1={s.y}
								x2={t.x}
								y2={t.y}
								stroke={active ? 'var(--accent)' : 'var(--border)'}
								stroke-width={active ? 2 : 1.1}
								stroke-dasharray={edge.edge_type === 'tagged' ? '3 3' : undefined}
							/>
						{/if}
					{/each}

					{#each nodes as node}
						{@const r = nodeRadius(node)}
						{@const isHovered = hoveredId === node.id}
						<g
							data-node-id={node.id}
							transform="translate({node.x}, {node.y})"
							class="cursor-pointer"
							role="button"
							tabindex="0"
							onpointerenter={() => (hoveredId = node.id)}
							onpointerleave={() => (hoveredId = null)}
							onpointerdown={(e) => {
								e.stopPropagation();
								draggingNodeId = node.id;
								didDrag = false;
								dragStart = { x: e.clientX, y: e.clientY };
								lastPointer = { x: e.clientX, y: e.clientY };
							}}
							onclick={() => {
								if (didDrag) {
									didDrag = false;
									return;
								}
								if (node.item_id) goto(`/items/${node.item_id}`);
							}}
							onkeydown={(e) => {
								if (e.key === 'Enter' && node.item_id) goto(`/items/${node.item_id}`);
							}}
						>
							<circle
								r={isHovered ? r + 3 : r}
								fill={nodeFill(node)}
								stroke="var(--bg-surface)"
								stroke-width="2"
							/>
							<text
								y={r + 13}
								text-anchor="middle"
								font-size={node.node_type === 'category' ? '12' : '10'}
								font-weight={node.node_type === 'category' ? '600' : '400'}
								fill="var(--text-ink)"
							>
								{node.label}
							</text>
						</g>
					{/each}
				</g>
			</svg>
		</div>
	{/if}
</div>
