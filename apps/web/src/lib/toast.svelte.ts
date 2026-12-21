export interface ToastItem {
	id: string;
	message: string;
	tone: 'accent' | 'warning' | 'danger';
	actionLabel?: string;
	actionHref?: string;
}

class ToastStore {
	items = $state<ToastItem[]>([]);

	push(opts: {
		message: string;
		tone?: 'accent' | 'warning' | 'danger';
		actionLabel?: string;
		actionHref?: string;
		durationMs?: number;
	}) {
		const id = Math.random().toString(36).slice(2, 9);
		const entry: ToastItem = {
			id,
			message: opts.message,
			tone: opts.tone ?? 'accent',
			actionLabel: opts.actionLabel,
			actionHref: opts.actionHref
		};
		this.items = [...this.items.slice(-2), entry];
		const ttl = opts.durationMs ?? 4500;
		if (ttl > 0) {
			setTimeout(() => this.dismiss(id), ttl);
		}
	}

	dismiss(id: string) {
		this.items = this.items.filter((t) => t.id !== id);
	}
}

export const toastStore = new ToastStore();

export function pushToast(opts: {
	message: string;
	tone?: 'accent' | 'warning' | 'danger';
	actionLabel?: string;
	actionHref?: string;
	durationMs?: number;
}) {
	toastStore.push(opts);
}
