<script lang="ts">
  let { data } = $props();
</script>

<svelte:head><title>Project | Projects</title></svelte:head>

<h1>{data.project.name}</h1>
<dl>
  <dt>Budget</dt>
  <dd>{data.project.budget}</dd>
  <dt>Created</dt>
  <dd><time datetime={data.project.createdAt}>{data.project.createdAt.slice(0, 10)}</time></dd>
</dl>
<p><a href="/projects">All projects</a></p>
