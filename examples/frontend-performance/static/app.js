// The interaction used by the INP pages. "blocking" does all its work before the next paint;
// "yielding" shows feedback first and does the rest after yielding to the browser.
const SLOW_MS = 300;

function busy(ms) {
  const end = performance.now() + ms;
  while (performance.now() < end) {
    // simulate expensive work such as filtering a large list
  }
}

const yieldToMain = () =>
  globalThis.scheduler?.yield ? globalThis.scheduler.yield() : new Promise((resolve) => setTimeout(resolve, 0));

const button = document.querySelector("#filter");
const status = document.querySelector("#status");
const mode = document.body.dataset.mode;
button?.addEventListener("click", async () => {
  status.textContent = "Filtering…";
  if (mode === "yielding") {
    await yieldToMain();
    // Split the work so no single task blocks for long.
    for (let i = 0; i < 6; i += 1) {
      busy(SLOW_MS / 6);
      await yieldToMain();
    }
  } else {
    busy(SLOW_MS);
  }
  status.textContent = "Filtered.";
});
