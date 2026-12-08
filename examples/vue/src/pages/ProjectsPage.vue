<script setup lang="ts">
import { RouterLink } from "vue-router";
import { useAsync } from "../composables/useAsync.ts";
import { formatBudget } from "../format.ts";
import { useApi } from "../injection.ts";

const api = useApi();
const { state, reload } = useAsync((signal) => api.listProjects(signal));
</script>

<template>
  <h1>Your projects</h1>
  <p><RouterLink to="/projects/new">New project</RouterLink></p>
  <p v-if="state.status === 'loading'" role="status">Loading projects…</p>
  <div v-else-if="state.status === 'error'" role="alert">
    <p>{{ state.message }}</p>
    <button type="button" @click="reload">Try again</button>
  </div>
  <p v-else-if="state.data.length === 0">You have no projects yet.</p>
  <ul v-else aria-label="Projects">
    <li v-for="project in state.data" :key="project.id">
      <RouterLink :to="`/projects/${project.id}`">{{ project.name }}</RouterLink> ({{ formatBudget(project.budgetMinor) }})
    </li>
  </ul>
</template>
