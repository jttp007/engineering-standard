<script setup lang="ts">
import { useRouter } from "vue-router";
import type { Project } from "../api.ts";
import ProjectForm from "../components/ProjectForm.vue";
import { useApi } from "../injection.ts";
import type { ProjectInput } from "../validation.ts";

const api = useApi();
const router = useRouter();
const submit = (input: ProjectInput) => api.createProject(input);
const created = (project: Project) => router.push(`/projects/${project.id}`);
</script>

<template>
  <h1>New project</h1>
  <ProjectForm :submit="submit" @created="created" />
</template>
