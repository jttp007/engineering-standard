<script lang="ts">
  import { page } from "$app/state";
</script>

<svelte:head><title>{page.status === 404 ? "Page not found" : "Error"} | Projects</title></svelte:head>

{#if page.status === 404}
  <h1>Page not found</h1>
  <p>The page does not exist, or you do not have access to it. <a href="/projects">Back to your projects</a></p>
{:else}
  <h1>Something went wrong</h1>
  <p>We could not load this page. Try again, and contact support if it keeps happening.</p>
  {#if page.error?.reference}<p>Reference: {page.error.reference}</p>{/if}
{/if}
