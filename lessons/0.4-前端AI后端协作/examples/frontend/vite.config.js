import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// 注意：这里故意不配 server.proxy。
// 让浏览器直接跨域请求 http://127.0.0.1:8000/v1/chat，
// 由后端返回 CORS 头放行 —— 这样才真正学得到 CORS。
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
  },
})
