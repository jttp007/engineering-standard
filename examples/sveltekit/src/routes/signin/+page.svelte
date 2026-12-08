<script lang="ts">
  import { enhance } from "$app/forms";
  import { tick } from "svelte";
  let { data, form } = $props();
  let alert: HTMLParagraphElement | undefined = $state();
  let pending = $state(false);
</script>

<svelte:head><title>Sign in | Projects</title></svelte:head>

<h1>Sign in</h1>
<form
  method="POST"
  use:enhance={() => {
    pending = true;
    return async ({ update }) => {
      await update();
      pending = false;
      await tick();
      alert?.focus();
    };
  }}
>
  {#if form?.error}
    <p class="error" role="alert" tabindex="-1" bind:this={alert}>{form.error}</p>
  {/if}
  <input type="hidden" name="next" value={data.next} />
  <label for="username">Username</label>
  <input id="username" name="username" autocomplete="username" required defaultValue={form?.username ?? ""} />
  <label for="password">Password</label>
  <input id="password" name="password" type="password" autocomplete="current-password" required />
  <div>
    <button type="submit" disabled={pending}>{pending ? "Signing in…" : "Sign in"}</button>
  </div>
</form>
