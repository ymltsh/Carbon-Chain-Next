<script setup lang="ts">
defineProps<{align?:'start'|'end'|'between'}>()
</script>
<template><div class="ui-action-bar" :class="'ui-action-bar--'+(align||'end')"><slot/></div></template>
