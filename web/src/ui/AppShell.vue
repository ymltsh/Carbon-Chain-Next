<script setup lang="ts">
defineProps<{kind:'mail'|'console';headerInert?:boolean}>()
</script>
<template>
 <div class="ui-app-shell" :class="kind+'-surface'">
  <slot name="skip"/>
  <header class="ui-toolbar app-header" :class="kind+'-header'" :inert="headerInert">
   <div class="ui-toolbar__brand"><slot name="brand"/></div>
   <div class="ui-toolbar__tools header-tools"><slot name="tools"/></div>
  </header>
  <div class="ui-shell-body" :class="kind==='console'?'app-shell console-shell':'mail-shell mail-layout'">
   <slot name="sidebar"/>
   <div class="ui-content-frame"><slot/></div>
  </div>
 </div>
</template>
