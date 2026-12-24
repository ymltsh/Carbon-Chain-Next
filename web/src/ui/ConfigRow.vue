<script setup lang="ts">
/** Each native field keeps its explicit accessible label and value semantics.
 * Use wide for multi-line text or long identifiers, stack for large previews.
 */
defineProps<{label:string;hint?:string;controlId?:string;wide?:boolean;stack?:boolean}>()
</script>
<template>
 <div class="ui-config-row" :class="{'ui-config-row--wide':wide,'ui-config-row--stack':stack}">
  <div class="ui-config-row__info">
   <label v-if="controlId" :for="controlId" class="ui-config-row__name">{{label}}</label>
   <span v-else class="ui-config-row__name">{{label}}</span>
   <p v-if="hint||$slots.hint" class="ui-config-row__hint"><span v-if="hint">{{hint}}</span><slot name="hint"/></p>
  </div>
  <div class="ui-config-row__control"><slot/></div>
 </div>
</template>
