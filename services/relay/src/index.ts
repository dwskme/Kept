export interface Env {
	KEPT_QUEUE: KVNamespace;
	RELAY_TOKEN: string;
}

interface QueuedCapture {
	id: string;
	url?: string;
	title?: string;
	notes?: string;
	tags?: string[];
	created_at: string;
}

function unauthorized(): Response {
	return new Response(JSON.stringify({ error: 'Unauthorized' }), {
		status: 401,
		headers: { 'Content-Type': 'application/json' }
	});
}

function checkAuth(request: Request, env: Env): boolean {
	const header = request.headers.get('Authorization') || '';
	if (!env.RELAY_TOKEN) return false;
	return header === `Bearer ${env.RELAY_TOKEN}`;
}

export default {
	async fetch(request: Request, env: Env): Promise<Response> {
		const url = new URL(request.url);

		if (url.pathname === '/health') {
			return Response.json({ status: 'ok', service: 'kept-capture-relay' });
		}

		if (!checkAuth(request, env)) {
			return unauthorized();
		}

		if (request.method === 'POST' && url.pathname === '/capture') {
			const body = (await request.json().catch(() => ({}))) as Partial<QueuedCapture>;
			if (!body.url && !body.notes && !body.title) {
				return Response.json({ error: 'Provide url, title, or notes' }, { status: 400 });
			}
			const id = crypto.randomUUID();
			const record: QueuedCapture = {
				id,
				url: body.url,
				title: body.title,
				notes: body.notes,
				tags: Array.isArray(body.tags) ? body.tags : [],
				created_at: new Date().toISOString()
			};
			await env.KEPT_QUEUE.put(`item:${id}`, JSON.stringify(record), { expirationTtl: 60 * 60 * 24 * 14 });
			return Response.json({ status: 'queued', id }, { status: 201 });
		}

		if (request.method === 'GET' && url.pathname === '/pending') {
			const list = await env.KEPT_QUEUE.list({ prefix: 'item:' });
			const items: QueuedCapture[] = [];
			for (const key of list.keys) {
				const raw = await env.KEPT_QUEUE.get(key.name);
				if (raw) {
					items.push(JSON.parse(raw) as QueuedCapture);
				}
			}
			return Response.json({ items });
		}

		if (request.method === 'DELETE' && url.pathname.startsWith('/pending/')) {
			const id = url.pathname.replace('/pending/', '').trim();
			if (!id) return Response.json({ error: 'Missing id' }, { status: 400 });
			await env.KEPT_QUEUE.delete(`item:${id}`);
			return new Response(null, { status: 204 });
		}

		return Response.json({ error: 'Not found' }, { status: 404 });
	}
};
