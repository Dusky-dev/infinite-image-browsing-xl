<script setup lang="ts">
// vue-diff (with its highlight.js build) is only needed by the prompt compare
// pane, so it lives in its own chunk instead of the startup bundle.
import { Diff } from 'vue-diff'
import 'vue-diff/dist/index.css'
</script>

<template>
  <Diff v-bind="$attrs" />
</template>
