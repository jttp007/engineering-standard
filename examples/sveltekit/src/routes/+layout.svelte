<script lang="ts">
  import "../app.css";
  let { data, children } = $props();
</script>

<a class="skip-link" href="#main">Skip to main content</a>
<header>
  <nav aria-label="Main">
    <a href="/">Home</a>
    <a href="/projects">Projects</a>
    {#if data.user}
      <form method="POST" action="/signout">
        <span>Signed in as {data.user.displayName} </span>
        <button class="link-button" type="submit">Sign out</button>
      </form>
    {:else}
      <a href="/signin">Sign in</a>
    {/if}
  </nav>
</header>
<main id="main" tabindex="-1">{@render children()}</main>
