import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueJsx from '@vitejs/plugin-vue-jsx'
import vueDevTools from 'vite-plugin-vue-devtools'
import { VitePWA } from 'vite-plugin-pwa'

// https://vite.dev/config/
export default defineConfig(({ mode }) => ({
  plugins: [
    vue(),
    vueJsx(),
    mode !== 'production' && vueDevTools(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: 'TaskManager',
        short_name: 'TaskManager',
        description: 'チームのタスクをシンプルに管理',
        theme_color: '#5b5fde',
        background_color: '#f4f5fb',
        display: 'standalone',
        start_url: '/',
        icons: [
          { src: '/favicon.svg', sizes: 'any', type: 'image/svg+xml', purpose: 'any maskable' },
        ],
      },
      workbox: {
        // html を除外: index.html を SW がキャッシュすると旧チャンク参照が残り MIME エラーになる
        // SPA ナビゲーションは CloudFront の 404→index.html フォールバックで対応
        globPatterns: ['**/*.{js,css,svg,woff2}'],
        // navigateFallback を null にしないと VitePWA が index.html を SW フォールバックに
        // 設定しようとして non-precached-url エラーになる
        navigateFallback: null,
      },
    }),
  ].filter(Boolean),
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    },
  },
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: [],
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
}))
