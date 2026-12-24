<script setup lang="ts">
import {VCard} from 'vuetify/components'
defineProps<{listLabel?:string;detailLabel?:string}>()
</script>
<template>
 <VCard tag="section" class="ui-list-detail" flat>
  <aside class="ui-list-detail__list" :aria-label="listLabel"><slot name="list"/></aside>
  <section class="ui-list-detail__detail" :aria-label="detailLabel"><slot name="detail"/></section>
 </VCard>
</template>
