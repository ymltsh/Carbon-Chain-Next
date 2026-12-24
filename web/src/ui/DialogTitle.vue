<script setup lang="ts">
defineProps<{title:string;id?:string;description?:string}>()
</script>
<template><header class="ui-dialog-title"><div><h2 :id="id">{{title}}</h2><p v-if="description">{{description}}</p></div><slot/></header></template>
