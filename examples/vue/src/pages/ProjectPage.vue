<script setup lang="ts">
import { RouterLink } from "vue-router";
import SafeHtml from "../components/SafeHtml.vue";
import { useAsync } from "../composables/useAsync.ts";
import { formatBudget } from "../format.ts";
import { useApi } from "../injection.ts";

const props = defineProps<{ id: string }>();
const api = useApi();
const { state } = useAsync((signal) => api.getProject(props.id, signal));
</script>

<template>
  <p v-if="state.status === 'loading'" role="status">Loading project…</p>
  <div v-else-if="state.status === 'error'" role="alert"><p>{{ state.message }}</p></div>
  <template v-else-if="state.data === null">
    <h1>Project not found</h1>
    <p>The project does not exist, or you do not have access to it.</p>
  </template>
  <template v-else>
    <h1>{{ state.data.name }}</h1>
    <dl>
      <dt>Budget</dt>
      <dd>{{ formatBudget(state.data.budgetMinor) }}</dd>
    </dl>
    <h2>Notes</h2>
    <SafeHtml :html="state.data.notesHtml ?? ''" />
  </template>
  <p><RouterLink to="/">All projects</RouterLink></p>
</template>
