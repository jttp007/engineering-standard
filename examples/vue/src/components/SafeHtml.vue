<script setup lang="ts">
import { computed } from "vue";
import { sanitizeHtml } from "../sanitize.ts";

const props = defineProps<{ html: string }>();
// v-html is only ever given sanitized markup, and only in this component.
const clean = computed(() => sanitizeHtml(props.html));
</script>

<template>
  <div class="rich-text" v-html="clean"></div>
</template>
