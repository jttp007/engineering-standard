import { createApp } from "vue";
import App from "./App.vue";
import { createApi } from "./api.ts";
import "./app.css";
import { API } from "./injection.ts";
import { createAppRouter } from "./router.ts";

// Only VITE_-prefixed variables reach this code, and everything here is public: it ships to
// every browser. Never put a secret in a VITE_ variable.
const apiBase = import.meta.env.VITE_API_BASE ?? "/api";

createApp(App).provide(API, createApi(apiBase)).use(createAppRouter()).mount("#app");
