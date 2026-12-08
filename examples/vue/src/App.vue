<script setup lang="ts">
import { nextTick, onUnmounted, ref } from "vue";
import { RouterLink, RouterView, START_LOCATION, useRouter } from "vue-router";

const main = ref<HTMLElement | null>(null);

// A single-page app changes content without a page load, so screen readers hear nothing. After
// each client-side navigation, move focus to <main> (the page's h1 is its first content). Not on
// the first load: that navigation comes from START_LOCATION, and the page starts at the top.
const stop = useRouter().afterEach(async (_to, from, failure) => {
  if (failure !== undefined || from === START_LOCATION) return;
  await nextTick();
  main.value?.focus();
});
onUnmounted(stop);
</script>

<template>
  <a class="skip-link" href="#main">Skip to main content</a>
  <header>
    <nav aria-label="Main">
      <RouterLink to="/">Projects</RouterLink>
      <RouterLink to="/projects/new">New project</RouterLink>
    </nav>
  </header>
  <main id="main" ref="main" tabindex="-1"><RouterView /></main>
</template>
