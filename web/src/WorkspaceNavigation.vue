<script setup lang="ts">
import {LayoutDashboard,Users,Server,SlidersHorizontal,BookOpen,Files,BrainCircuit,X} from 'lucide-vue-next'
import type {Page} from './workspaceRoute'
defineProps<{page:Page;href:(page:Page)=>string;mobileOpen:boolean}>()
const emit=defineEmits<{navigate:[page:Page];close:[]}>()
function handleLink(e:MouseEvent,page:Page){if(e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();emit('navigate',page)}
const groups=[{title:'',items:[{id:'overview',name:'概览',icon:LayoutDashboard}]},{title:'内容与角色',items:[{id:'people',name:'世界与笔友',icon:Users},{id:'creative',name:'创作资源',icon:Files},{id:'autonomy',name:'自主笔友',icon:BrainCircuit}]},{title:'系统配置',items:[{id:'models',name:'模型配置',icon:Server},{id:'runtime',name:'服务设置',icon:SlidersHorizontal},{id:'study',name:'学习设置',icon:BookOpen}]}] as const
</script>
<template>
 <aside class="app-sidebar console-sidebar" :class="{'mobile-open':mobileOpen}" id="app-navigation">
  <div class="mobile-nav-head"><b>控制台导航</b><button class="icon-button" aria-label="关闭导航" @click="emit('close')"><X :size="18"/></button></div>
  <nav aria-label="应用导航">
   <div v-for="group in groups" :key="group.title" class="nav-group"><p v-if="group.title">{{group.title}}</p>
    <a v-for="item in group.items" :key="item.id" :href="href(item.id)" :aria-current="page===item.id?'page':undefined" @click="handleLink($event,item.id)"><component :is="item.icon" :size="18"/><span>{{item.name}}</span></a>
   </div>
  </nav>
 </aside>
</template>
<style scoped>
.console-sidebar .nav-group:first-child{padding-top:0}
.console-sidebar a{min-width:0}
.console-sidebar a span{overflow-wrap:anywhere}
</style>
