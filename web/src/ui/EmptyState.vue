<script setup lang="ts">
import type {Component} from 'vue'
defineProps<{title:string;description?:string;icon?:Component}>()
</script>
<template>
 <section class="ui-empty-state">
  <component v-if="icon" :is="icon" :size="32" aria-hidden="true"/>
  <h2>{{title}}</h2><p v-if="description">{{description}}</p><slot/>
 </section>
</template>
