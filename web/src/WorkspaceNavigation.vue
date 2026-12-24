<script setup lang="ts">
import {Mail,Server,SlidersHorizontal,BookOpen,Files,BrainCircuit,X} from 'lucide-vue-next'
import type {Page} from './workspaceRoute'
defineProps<{page:Page;href:(page:Page)=>string;mobileOpen:boolean}>()
const emit=defineEmits<{navigate:[page:Page];close:[]}>()
const groups=[{title:'通信',items:[{id:'mail',name:'信箱',icon:Mail}]},{title:'管理',items:[{id:'models',name:'模型配置',icon:Server},{id:'runtime',name:'服务设置',icon:SlidersHorizontal},{id:'study',name:'学习设置',icon:BookOpen}]},{title:'世界与笔友',items:[{id:'creative',name:'创作资源',icon:Files},{id:'autonomy',name:'自主笔友',icon:BrainCircuit}]}] as const
</script>
<template>
 <aside class="app-sidebar" :class="{'mobile-open':mobileOpen}" id="app-navigation">
  <div class="mobile-nav-head"><b>导航</b><button class="icon-button" aria-label="关闭导航" @click="emit('close')"><X :size="20"/></button></div>
  <nav aria-label="应用导航">
   <div v-for="group in groups" :key="group.title" class="nav-group"><p>{{group.title}}</p>
    <a v-for="item in group.items" :key="item.id" :href="href(item.id)" :aria-current="page===item.id?'page':undefined" @click.prevent="emit('navigate',item.id)"><component :is="item.icon" :size="18"/><span>{{item.name}}</span></a>
   </div>
  </nav>
 </aside>
</template>
