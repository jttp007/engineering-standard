// A synchronous script in <head>: it blocks parsing and rendering until it has downloaded and run.
const end = performance.now() + 150;
while (performance.now() < end) {
  // work done before the page can render
}
