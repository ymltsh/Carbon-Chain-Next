<script setup lang="ts">
import {VCard} from 'vuetify/components'
defineProps<{title?:string;description?:string;compact?:boolean}>()
</script>
<template>
 <VCard tag="section" class="ui-panel" :class="{'ui-panel--compact':compact}" flat>
  <header v-if="title||description||$slots.actions||$slots.heading" class="ui-panel__heading">
   <div><h2 v-if="title">{{title}}</h2><p v-if="description">{{description}}</p><slot name="heading"/></div>
   <div v-if="$slots.actions" class="ui-panel__actions"><slot name="actions"/></div>
  </header>
  <div class="ui-panel__body"><slot/></div>
 </VCard>
</template>
