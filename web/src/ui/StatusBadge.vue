<script setup lang="ts">
import {VChip} from 'vuetify/components'
import {AlertCircle,CheckCircle2,Info} from 'lucide-vue-next'
withDefaults(defineProps<{tone?:'success'|'warning'|'error'|'neutral'|'info'}>(),{tone:'neutral'})
</script>
<template>
 <VChip class="ui-status" size="small" variant="tonal" :color="tone==='neutral'?undefined:tone">
  <CheckCircle2 v-if="tone==='success'" :size="14"/>
  <AlertCircle v-else-if="tone==='warning'||tone==='error'" :size="14"/>
  <Info v-else-if="tone==='info'" :size="14"/>
  <slot/>
 </VChip>
</template>
