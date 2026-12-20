import { api, type CapturePayload } from './api';

const STORAGE_KEY = 'kept_pending_captures_v1';

export interface QueuedCapture {
	id: string;
	payload: CapturePayload;
	queuedAt: string;
}

export function getPendingCaptures(): QueuedCapture[] {
	if (typeof localStorage === 'undefined') return [];
	try {
		const raw = localStorage.getItem(STORAGE_KEY);
		return raw ? (JSON.parse(raw) as QueuedCapture[]) : [];
	} catch {
		return [];
	}
}

export function enqueueOfflineCapture(payload: CapturePayload): QueuedCapture {
	const current = getPendingCaptures();
	const entry: QueuedCapture = {
		id: crypto.randomUUID ? crypto.randomUUID() : String(Date.now()),
		payload,
		queuedAt: new Date().toISOString()
	};
	current.push(entry);
	localStorage.setItem(STORAGE_KEY, JSON.stringify(current));
	return entry;
}

export async function flushOfflineCaptures(): Promise<number> {
	const pending = getPendingCaptures();
	if (pending.length === 0) return 0;

	const remaining: QueuedCapture[] = [];
	let synced = 0;

	for (const entry of pending) {
		try {
			await api.captureItem(entry.payload);
			synced += 1;
		} catch {
			remaining.push(entry);
		}
	}

	localStorage.setItem(STORAGE_KEY, JSON.stringify(remaining));
	return synced;
}
