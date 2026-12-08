<script setup lang="ts">
import { computed, nextTick, reactive, ref, useId } from "vue";
import { ApiError, type Project } from "../api.ts";
import { parseProject, type FieldErrors, type ProjectInput } from "../validation.ts";

const props = defineProps<{ submit: (input: ProjectInput) => Promise<Project> }>();
const emit = defineEmits<{ created: [project: Project] }>();

const nameId = useId();
const budgetId = useId();
const summaryId = useId();
const values = reactive({ name: "", budget: "" });
const errors = ref<FieldErrors>({});
const message = ref("");
const pending = ref(false);
const summary = ref<HTMLDivElement | null>(null);
const errorCount = computed(() => (errors.value.name === undefined ? 0 : 1) + (errors.value.budget === undefined ? 0 : 1));

async function showErrors(next: FieldErrors) {
  errors.value = next;
  await nextTick();
  summary.value?.focus();
}

async function onSubmit() {
  if (pending.value) return; // a second click or Enter while the first request runs does nothing
  message.value = "";
  // The same rules as the server, for fast feedback; the server checks again.
  const parsed = parseProject({ name: values.name, budget: values.budget });
  if (!parsed.ok) return showErrors(parsed.errors);
  errors.value = {};
  pending.value = true;
  try {
    emit("created", await props.submit(parsed.data));
  } catch (error) {
    if (error instanceof ApiError && Object.keys(error.fieldErrors).length > 0) await showErrors(error.fieldErrors);
    else message.value = error instanceof ApiError ? error.message : "Something went wrong. Try again.";
  } finally {
    pending.value = false;
  }
}
</script>

<template>
  <form novalidate aria-label="New project" @submit.prevent="onSubmit">
    <div v-if="errorCount > 0" ref="summary" class="error-summary" tabindex="-1" :aria-labelledby="summaryId">
      <h2 :id="summaryId">There {{ errorCount === 1 ? "is a problem" : `are ${errorCount} problems` }}</h2>
      <ul>
        <li v-if="errors.name !== undefined"><a :href="`#${nameId}`">{{ errors.name }}</a></li>
        <li v-if="errors.budget !== undefined"><a :href="`#${budgetId}`">{{ errors.budget }}</a></li>
      </ul>
    </div>
    <p role="status">{{ message }}</p>

    <label :for="nameId">Project name</label>
    <p v-if="errors.name !== undefined" :id="`${nameId}-error`" class="error">{{ errors.name }}</p>
    <input
      :id="nameId"
      v-model="values.name"
      name="name"
      :aria-invalid="errors.name !== undefined"
      :aria-describedby="errors.name !== undefined ? `${nameId}-error` : undefined"
    />

    <label :for="budgetId">Budget in US dollars</label>
    <p v-if="errors.budget !== undefined" :id="`${budgetId}-error`" class="error">{{ errors.budget }}</p>
    <input
      :id="budgetId"
      v-model="values.budget"
      name="budget"
      inputmode="decimal"
      :aria-invalid="errors.budget !== undefined"
      :aria-describedby="errors.budget !== undefined ? `${budgetId}-error` : undefined"
    />

    <div>
      <button type="submit" :disabled="pending">{{ pending ? "Creating…" : "Create project" }}</button>
    </div>
  </form>
</template>
