import { createRoot } from "react-dom/client";
import { lazy, Suspense } from "react";
import { config } from "./config.js";

const Settings = lazy(() => import("./Settings.jsx"));

function App() {
  return (
    <main>
      <h1>Vite example</h1>
      <p>API base: {config.apiBase}</p>
      <Suspense fallback={<p role="status">Loading settings…</p>}>
        <Settings />
      </Suspense>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
