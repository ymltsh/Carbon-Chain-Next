<script setup lang="ts">
defineProps<{title:string;description?:string}>()
</script>
<template>
 <header class="ui-page-title workspace-title">
  <div class="ui-page-title__text"><h1>{{title}}</h1><p v-if="description">{{description}}</p><slot/></div>
  <div v-if="$slots.actions" class="ui-page-title__actions"><slot name="actions"/></div>
 </header>
</template>
