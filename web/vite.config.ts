import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// 개발 중에는 /api 를 백엔드(8000)로 프록시 → 쿠키가 같은 출처로 동작
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": process.env.LT_API_URL ?? "http://localhost:8000" } },
});
