import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";
export default defineConfig(function (_a) {
    var mode = _a.mode;
    var env = loadEnv(mode, ".", "");
    return {
        plugins: [react()],
        server: {
            port: 5173,
            proxy: {
                "/api": env.VITE_API_PROXY_TARGET || "http://localhost:8000",
            },
        },
    };
});
