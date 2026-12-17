import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// 개발 서버에서 /api, /static 을 Backend(기본 8000)로 프록시한다.
// 프록시를 쓰지 않고 직접 호출하려면 VITE_API_BASE_URL 을 지정한다.
const target = process.env.VITE_PROXY_TARGET || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      '/api': target,
      '/static': target,
    },
  },
})
