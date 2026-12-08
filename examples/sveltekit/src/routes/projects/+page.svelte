<script lang="ts">
  import { enhance } from "$app/forms";
  import { tick } from "svelte";
  import type { FieldErrors } from "#lib/validation.ts";
  let { data, form } = $props();

  const uid = $props.id();
  const nameId = `${uid}-name`;
  const budgetId = `${uid}-budget`;
  let summary: HTMLDivElement | undefined = $state();
  let pending = $state(false);
  let errors: FieldErrors = $derived(form?.errors ?? {});
  // The form sends only these two fields, so only they can be wrong here.
  let errorCount = $derived((errors.name === undefined ? 0 : 1) + (errors.budget === undefined ? 0 : 1));
</script>

<svelte:head><title>Your projects | Projects</title></svelte:head>

<h1>Your projects</h1>
{#if data.projects.length === 0}
  <p>You have no projects yet. Create one below.</p>
{:else}
  <ul aria-label="Projects">
    {#each data.projects as project (project.id)}
      <li><a href="/projects/{project.id}">{project.name}</a> ({project.budget})</li>
    {/each}
  </ul>
{/if}

<h2>New project</h2>
<!-- Works without JavaScript (a plain POST and a full page); use:enhance submits it with fetch,
     keeps the page, and moves focus to the summary after a failed submission. -->
<form
  method="POST"
  novalidate
  aria-label="New project"
  use:enhance={() => {
    pending = true;
    return async ({ update }) => {
      // reset: false keeps what the user typed when the action fails. The inputs use
      // defaultValue, not value: value would overwrite text typed before hydration.
      await update({ reset: false });
      pending = false;
      await tick();
      summary?.focus();
    };
  }}
>
  {#if errorCount > 0}
    <div class="error-summary" bind:this={summary} tabindex="-1" aria-labelledby="{uid}-summary">
      <h2 id="{uid}-summary">There {errorCount === 1 ? "is a problem" : `are ${errorCount} problems`}</h2>
      <ul>
        {#if errors.name !== undefined}<li><a href="#{nameId}">{errors.name}</a></li>{/if}
        {#if errors.budget !== undefined}<li><a href="#{budgetId}">{errors.budget}</a></li>{/if}
      </ul>
    </div>
  {/if}
  <p role="status">{form?.message ?? ""}</p>

  <label for={nameId}>Project name</label>
  {#if errors.name !== undefined}<p class="error" id="{nameId}-error">{errors.name}</p>{/if}
  <input
    id={nameId}
    name="name"
    defaultValue={form?.values.name ?? ""}
    aria-invalid={errors.name !== undefined}
    aria-describedby={errors.name !== undefined ? `${nameId}-error` : undefined}
  />

  <label for={budgetId}>Budget in US dollars</label>
  {#if errors.budget !== undefined}<p class="error" id="{budgetId}-error">{errors.budget}</p>{/if}
  <input
    id={budgetId}
    name="budget"
    inputmode="decimal"
    defaultValue={form?.values.budget ?? ""}
    aria-invalid={errors.budget !== undefined}
    aria-describedby={errors.budget !== undefined ? `${budgetId}-error` : undefined}
  />

  <div>
    <button type="submit" disabled={pending}>{pending ? "Creating…" : "Create project"}</button>
  </div>
</form>
