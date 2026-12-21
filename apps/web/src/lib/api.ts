export interface ProvenanceEntry {
	text: string;
	provenance: 'source_claim' | 'extracted_fact' | 'model_interpretation' | 'personal_note' | 'suggested_action';
	evidence_ref?: string | null;
}

export interface Asset {
	id: string;
	asset_type: string;
	origin: string;
	relative_path: string;
	mime_type: string;
	file_size_bytes: number;
	timestamp_sec?: number | null;
	caption?: string | null;
	url: string;
	created_at: string;
}

export interface TranscriptSegment {
	start: number;
	end: number;
	text: string;
}

export interface Transcript {
	id: string;
	full_text: string;
	segments: TranscriptSegment[];
	language: string;
	speech_detected: boolean;
	source: string;
	model_used?: string | null;
	updated_at: string;
}

export interface KnowledgeCapsule {
	id: string;
	category: string;
	subcategory?: string | null;
	extraction_depth: 'full_capsule' | 'visual_tag_only' | 'link_only';
	title: string;
	summary: string;
	key_points: ProvenanceEntry[];
	steps: ProvenanceEntry[];
	caveats: ProvenanceEntry[];
	missing_info: ProvenanceEntry[];
	suggested_actions: ProvenanceEntry[];
	category_fields: Record<string, unknown>;
	fact_check?: FactCheckReport | null;
	confidence?: number | null;
	model_used?: string | null;
	version: number;
	user_edited: boolean;
	updated_at: string;
}

export interface FactCheckSource {
	title: string;
	url: string;
	domain: string;
	source_type: 'web' | 'wikipedia' | 'pubmed' | 'crossref';
	snippet: string;
}

export interface FactCheckClaim {
	id: string;
	claim: string;
	verdict: 'supported' | 'disputed' | 'contradicted' | 'insufficient_evidence';
	confidence: number;
	explanation: string;
	sources: FactCheckSource[];
	checked_at: string;
}

export interface FactCheckReport {
	status: 'idle' | 'running' | 'completed' | 'no_claims' | 'ai_offline' | 'error';
	stage?: string;
	completed_claims?: number;
	total_claims?: number;
	started_at?: string | null;
	summary_counts: Record<string, number>;
	claims: FactCheckClaim[];
	checked_at?: string | null;
	model_used?: string | null;
	note: string;
}

export interface ActiveFactCheck {
	item_id: string;
	title: string;
	status: string;
	stage: string;
	completed_claims: number;
	total_claims: number;
	started_at?: string | null;
}

export interface ItemLink {
	id: string;
	source_item_id: string;
	target_item_id: string;
	relation_type: string;
	note?: string | null;
	target_title?: string | null;
	created_at: string;
}

export interface ProcessingJob {
	id: string;
	item_id: string;
	job_type: string;
	status: string;
	attempts: number;
	max_attempts: number;
	error_code?: string | null;
	error_message?: string | null;
	created_at: string;
	finished_at?: string | null;
}

export interface ProcessingEvent {
	id: string;
	stage: string;
	status: string;
	message: string;
	created_at: string;
}

export interface ItemSummary {
	id: string;
	platform: string;
	original_url?: string | null;
	creator_handle?: string | null;
	title: string;
	summary: string;
	category: string;
	subcategory?: string | null;
	extraction_depth: string;
	source_availability: string;
	preservation_mode: string;
	processing_status: string;
	processing_stage?: string | null;
	processing_progress: number;
	review_status: string;
	user_status: string;
	rating?: number | null;
	is_pinned_offline: boolean;
	thumbnail_url?: string | null;
	tags: string[];
	collection_ids: string[];
	created_at: string;
	updated_at: string;
}

export interface ItemDetail extends ItemSummary {
	normalized_url?: string | null;
	platform_item_id?: string | null;
	original_title?: string | null;
	original_caption?: string | null;
	source_availability_reason?: string | null;
	source_last_checked_at?: string | null;
	import_method: string;
	personal_notes: string;
	assets: Asset[];
	transcript?: Transcript | null;
	knowledge?: KnowledgeCapsule | null;
	links: ItemLink[];
	jobs: ProcessingJob[];
	events: ProcessingEvent[];
}

export interface CategoryBucket {
	name: string;
	count: number;
	subcategories: { name: string; count: number }[];
}

export interface Collection {
	id: string;
	name: string;
	description: string;
	color?: string | null;
	item_count: number;
	preview_thumbnails: string[];
	created_at: string;
}

export interface GraphNode {
	id: string;
	label: string;
	node_type: 'item' | 'category' | 'subcategory' | 'tag';
	category?: string | null;
	item_id?: string | null;
	count: number;
}

export interface GraphEdge {
	source: string;
	target: string;
	edge_type: string;
}

export interface GraphData {
	nodes: GraphNode[];
	edges: GraphEdge[];
}

export interface CapturePayload {
	url?: string;
	title?: string;
	caption?: string;
	personal_notes?: string;
	category?: string;
	subcategory?: string;
	tags?: string[];
	collection_ids?: string[];
	preservation_mode?: 'link_only' | 'visual_snapshot' | 'knowledge_capsule' | 'offline_archive';
	enqueue_processing?: boolean;
}

export interface SuggestResponse {
	suggested_category: string;
	suggested_subcategory?: string | null;
	suggested_tags: string[];
	existing_categories: string[];
	existing_tags: string[];
}

export interface UserProfile {
	id: string;
	username: string;
	display_name: string;
	role: 'admin' | 'member';
	is_active: boolean;
	created_at: string;
	last_active_at?: string | null;
}

export interface AdminUserUsage {
	id: string;
	username: string;
	display_name: string;
	role: string;
	is_active: boolean;
	last_active_at?: string | null;
	total_items: number;
	queued_jobs: number;
	running_jobs: number;
	completed_jobs: number;
	failed_jobs: number;
	storage_bytes: number;
}

export interface AdminUsageResponse {
	users: AdminUserUsage[];
	totals: {
		total_items: number;
		queued_jobs: number;
		running_jobs: number;
		completed_jobs: number;
		failed_jobs: number;
		storage_bytes: number;
	};
}

export function getAuthToken(): string | null {
	if (typeof localStorage === 'undefined') return null;
	return localStorage.getItem('kept_auth_token') || localStorage.getItem('kept_api_token');
}

export function setAuthToken(token: string | null): void {
	if (typeof localStorage === 'undefined') return;
	if (token) {
		localStorage.setItem('kept_auth_token', token);
	} else {
		localStorage.removeItem('kept_auth_token');
	}
}

export function withAuthToken(url?: string | null): string | undefined {
	if (!url) return undefined;
	const token = getAuthToken();
	if (!token) return url;
	const sep = url.includes('?') ? '&' : '?';
	return `${url}${sep}token=${encodeURIComponent(token)}`;
}

function authHeaders(): Record<string, string> {
	const token = getAuthToken();
	return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
	const res = await fetch(path, {
		...init,
		headers: {
			...authHeaders(),
			...(init.headers || {})
		}
	});
	if (!res.ok) {
		const msg = await res.text();
		throw new Error(msg || `HTTP ${res.status}`);
	}
	if (res.status === 204) return undefined as T;
	return res.json() as Promise<T>;
}

export interface ModelsResponse {
	active_ai_provider: string;
	active_ai_model: string;
	active_stt_provider: string;
	active_stt_model: string;
	ollama_models: { name: string; size_bytes: number }[];
	ai_providers: string[];
	stt_providers: string[];
}

export const api = {
	health: () => request<{ status: string; ai_provider: string; ai_model: string }>('/api/health'),
	authStatus: () =>
		request<{ needs_setup: boolean; allow_signup: boolean; user_count: number }>('/api/auth/status'),
	authSetup: (username: string, password: string, display_name = '') =>
		request<{ access_token: string; user: UserProfile }>('/api/auth/setup', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ username, password, display_name })
		}),
	authLogin: (username: string, password: string) =>
		request<{ access_token: string; user: UserProfile }>('/api/auth/login', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ username, password })
		}),
	authRegister: (username: string, password: string, display_name = '') =>
		request<{ access_token: string; user: UserProfile }>('/api/auth/register', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ username, password, display_name })
		}),
	authMe: () => request<UserProfile>('/api/auth/me'),
	changePassword: (current_password: string, new_password: string) =>
		request<{ status: string }>('/api/auth/change-password', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ current_password, new_password })
		}),
	adminCreateUser: (username: string, password: string, display_name = '') =>
		request<UserProfile>('/api/admin/users', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ username, password, display_name })
		}),
	adminPatchUser: (userId: string, payload: { is_active?: boolean; password?: string }) =>
		request<UserProfile>(`/api/admin/users/${userId}`, {
			method: 'PATCH',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(payload)
		}),
	adminUsage: () => request<AdminUsageResponse>('/api/admin/usage'),
	settings: () => request<Record<string, unknown>>('/api/settings'),
	updateSettings: (payload: Record<string, string | null>) =>
		request<Record<string, unknown>>('/api/settings', {
			method: 'PATCH',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(payload)
		}),
	models: () => request<ModelsResponse>('/api/models'),
	listItems: (params: Record<string, string | undefined> = {}) => {
		const sp = new URLSearchParams();
		for (const [k, v] of Object.entries(params)) {
			if (v) sp.set(k, v);
		}
		const qs = sp.toString();
		return request<ItemSummary[]>(`/api/items${qs ? `?${qs}` : ''}`);
	},
	getItem: (id: string) => request<ItemDetail>(`/api/items/${id}`),
	captureItem: (payload: CapturePayload) =>
		request<{
			item: ItemDetail;
			duplicate_of_id?: string | null;
			already_exists?: boolean;
			enqueued_job_id?: string | null;
		}>('/api/items', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(payload)
		}),
	suggest: (payload: { url?: string; title?: string; caption?: string; notes?: string }) =>
		request<SuggestResponse>('/api/suggest', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(payload)
		}),
	syncTelegram: () => request<{ ingested: number }>('/api/telegram/sync', { method: 'POST' }),
	syncRelay: () => request<{ ingested: number }>('/api/relay/sync', { method: 'POST' }),
	updateItem: (id: string, payload: Record<string, unknown>) =>
		request<ItemDetail>(`/api/items/${id}`, {
			method: 'PATCH',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(payload)
		}),
	deleteItem: (id: string) => request<void>(`/api/items/${id}`, { method: 'DELETE' }),
	upsertTranscript: (id: string, full_text: string) =>
		request<ItemDetail>(`/api/items/${id}/transcript`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ full_text, language: 'en', speech_detected: true })
		}),
	uploadAsset: (id: string, file: File, assetType = 'image', caption = '') => {
		const fd = new FormData();
		fd.append('file', file);
		fd.append('asset_type', assetType);
		if (caption) fd.append('caption', caption);
		return request<Asset>(`/api/items/${id}/assets`, { method: 'POST', body: fd });
	},
	processItem: (id: string) => request<ProcessingJob>(`/api/items/${id}/process`, { method: 'POST' }),
	factCheckItem: (id: string) =>
		request<ItemDetail>(`/api/items/${id}/fact-check`, { method: 'POST' }),
	activeFactChecks: () => request<ActiveFactCheck[]>('/api/fact-checks/active'),
	recheckFactClaim: (id: string, claimId: string) =>
		request<ItemDetail>(`/api/items/${id}/fact-check/${claimId}/recheck`, { method: 'POST' }),
	listCategories: () => request<{ categories: CategoryBucket[] }>('/api/categories'),
	listCollections: () => request<Collection[]>('/api/collections'),
	createCollection: (name: string, description = '') =>
		request<Collection>('/api/collections', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ name, description })
		}),
	updateCollection: (id: string, payload: { name?: string; description?: string }) =>
		request<Collection>(`/api/collections/${id}`, {
			method: 'PATCH',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(payload)
		}),
	autoCollections: () =>
		request<{ created: number; updated: number; collections: Collection[] }>('/api/collections/auto', {
			method: 'POST'
		}),
	addItemToCollection: (collectionId: string, itemId: string) =>
		request<void>(`/api/collections/${collectionId}/items/${itemId}`, { method: 'POST' }),
	removeItemFromCollection: (collectionId: string, itemId: string) =>
		request<void>(`/api/collections/${collectionId}/items/${itemId}`, { method: 'DELETE' }),
	deleteCollection: (id: string) => request<void>(`/api/collections/${id}`, { method: 'DELETE' }),
	getRelatedItems: (id: string, limit = 8) => request<ItemSummary[]>(`/api/items/${id}/related?limit=${limit}`),
	getInbox: () =>
		request<{
			items: ItemSummary[];
			counts: { total: number; queued_or_running: number; failed: number; needs_review: number; unavailable: number };
		}>('/api/inbox'),
	listJobs: () => request<ProcessingJob[]>('/api/jobs'),
	retryJob: (jobId: string) => request<ProcessingJob>(`/api/jobs/${jobId}/retry`, { method: 'POST' }),
	runNextJob: () => request<{ processed: boolean }>('/api/jobs/run-next', { method: 'POST' }),
	getGraph: (params: { include_tags?: boolean; category?: string } = {}) => {
		const sp = new URLSearchParams();
		if (params.include_tags !== undefined) sp.set('include_tags', String(params.include_tags));
		if (params.category) sp.set('category', params.category);
		return request<GraphData>(`/api/graph?${sp.toString()}`);
	},
	createLink: (source_item_id: string, target_item_id: string, relation_type = 'related', note = '') =>
		request<ItemLink>('/api/links', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ source_item_id, target_item_id, relation_type, note: note || null })
		}),
	deleteLink: (linkId: string) => request<void>(`/api/links/${linkId}`, { method: 'DELETE' }),
	getItemMarkdown: async (id: string) => {
		const res = await fetch(`/api/items/${id}/markdown`, { headers: authHeaders() });
		if (!res.ok) throw new Error('Failed to load markdown');
		return res.text();
	}
};
