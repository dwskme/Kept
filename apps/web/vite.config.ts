import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
import { SvelteKitPWA } from '@vite-pwa/sveltekit';
import { defineConfig } from 'vite';

export default defineConfig({
	plugins: [
		tailwindcss(),
		sveltekit(),
		SvelteKitPWA({
			registerType: 'autoUpdate',
			manifest: {
				name: 'Kept — Personal Knowledge Library',
				short_name: 'Kept',
				description: 'Local-first Personal Knowledge Library for saved reels, links, and notes.',
				theme_color: '#1F6F5B',
				background_color: '#F7F5F0',
				display: 'standalone',
				start_url: '/',
				share_target: {
					action: '/share',
					method: 'GET',
					params: {
						title: 'title',
						text: 'text',
						url: 'url'
					}
				},
				icons: [
					{
						src: '/icon.svg',
						sizes: 'any',
						type: 'image/svg+xml',
						purpose: 'any maskable'
					}
				]
			},
			workbox: {
				globPatterns: ['**/*.{js,css,html,svg,png,ico,woff2}'],
				runtimeCaching: [
					{
						urlPattern: ({ url }) => url.pathname.startsWith('/api/items'),
						handler: 'NetworkFirst',
						options: {
							cacheName: 'kept-items-cache',
							expiration: {
								maxEntries: 100,
								maxAgeSeconds: 60 * 60 * 24 * 14
							}
						}
					},
					{
						urlPattern: ({ url }) => url.pathname.startsWith('/api/assets'),
						handler: 'CacheFirst',
						options: {
							cacheName: 'kept-assets-cache',
							expiration: {
								maxEntries: 150,
								maxAgeSeconds: 60 * 60 * 24 * 30
							}
						}
					}
				]
			}
		})
	],
	server: {
		proxy: {
			'/api': {
				target: 'http://127.0.0.1:8000',
				changeOrigin: true
			}
		}
	}
});
