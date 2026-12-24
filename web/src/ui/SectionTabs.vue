<script setup lang="ts">
import { VBtn } from 'vuetify/components'
import type {Component} from 'vue'
defineProps<{modelValue:string;items:readonly {value:string;label:string;icon?:Component}[];label:string}>()
const emit=defineEmits<{'update:modelValue':[value:string]}>()
</script>
<template>
 <nav class="ui-section-tabs workspace-tabs" :aria-label="label">
  <VBtn v-for="item in items" :key="item.value" variant="text" :class="{'ui-tab--selected':modelValue===item.value}" :aria-current="modelValue===item.value?'page':undefined" type="button" @click="emit('update:modelValue',item.value)">
   <component v-if="item.icon" :is="item.icon" :size="16"/>{{item.label}}
  </VBtn>
 </nav>
</template>
