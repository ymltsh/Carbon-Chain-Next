<script setup lang="ts">
import {computed} from 'vue'
import {ChevronRight,Globe2,Users,Server,SlidersHorizontal,CheckCircle2,AlertCircle,Plus} from 'lucide-vue-next'
import type {World,Person} from './useMailbox'
import type {Page} from './workspaceRoute'
const props=defineProps<{catalog:{worlds:World[];people:Person[];configured:boolean;delay:number}}>()
const emit=defineEmits<{navigate:[page:Page,section?:string]}>()
const configuredPeople=computed(()=>props.catalog.people.filter(p=>p.configured).length)
const delayText=computed(()=>props.catalog.delay>=3600?Math.round(props.catalog.delay/3600*10)/10+' 小时':props.catalog.delay>=60?Math.round(props.catalog.delay/60*10)/10+' 分钟':props.catalog.delay+' 秒')
const empty=computed(()=>!props.catalog.worlds.length||!props.catalog.people.length)
</script>
<template>
<section class="console-overview" aria-label="控制台概览">
 <header class="workspace-title overview-title">
  <div><h1>概览</h1><p>管理世界、笔友与通信设置。</p></div>
  <v-btn v-if="!empty" color="primary" @click="emit('navigate','people')"><Plus :size="18"/>管理世界与笔友</v-btn>
 </header>
 <section aria-labelledby="catalog-heading">
  <div class="overview-heading"><h2 id="catalog-heading">{{empty?'通信准备':'世界与笔友'}}</h2><v-btn v-if="!empty" variant="text" class="quiet" @click="emit('navigate','people')">查看全部 <ChevronRight :size="16"/></v-btn></div>
  <v-card v-if="empty" class="workspace-card overview-empty">
   <span class="overview-icon"><Globe2 :size="24"/></span>
   <div><h3>{{!catalog.worlds.length?'尚未创建世界或笔友':'尚未添加笔友'}}</h3><p>{{!catalog.worlds.length?'创建第一个世界，添加一位笔友，开始通信。':'在已有世界中创建一位笔友，或导入角色卡。'}}</p></div>
   <v-btn color="primary" @click="emit('navigate','people')"><Plus :size="18"/>{{!catalog.worlds.length?'创建世界':'添加笔友'}}</v-btn>
  </v-card>
  <v-card v-else class="workspace-card overview-catalog">
   <div class="catalog-summary"><strong>{{catalog.worlds.length}} 个世界</strong><span>·</span><strong>{{catalog.people.length}} 位笔友</strong><span>·</span><span>{{configuredPeople}} 位已配置回信目标</span></div>
   <v-list density="comfortable" class="catalog-list">
    <template v-for="w in catalog.worlds.slice(0,4)" :key="'w'+w.id">
     <v-list-item :title="w.name" :subtitle="(catalog.people.filter(p=>p.world===w.id).length)+' 位笔友 · '+w.language">
      <template #prepend><Globe2 :size="20" class="catalog-glyph"/></template>
      <template #append><v-btn variant="text" class="quiet" @click="emit('navigate','people')">管理 <ChevronRight :size="16"/></v-btn></template>
     </v-list-item>
    </template>
    <v-list-item v-for="p in catalog.people.slice(0,4)" :key="'p'+p.id" :title="p.name" :subtitle="catalog.worlds.find(w=>w.id===p.world)?.name||''">
      <template #prepend><v-avatar color="surface-variant" size="32" class="catalog-avatar">{{p.name.slice(0,1)}}</v-avatar></template>
      <template #append><v-chip :color="p.configured?'success':'warning'"><CheckCircle2 v-if="p.configured" :size="14"/><AlertCircle v-else :size="14"/>{{p.configured?'已配置':'待配置'}}</v-chip></template>
    </v-list-item>
   </v-list>
  </v-card>
 </section>
 <section aria-labelledby="service-heading" class="overview-service">
  <div class="overview-heading"><h2 id="service-heading">服务状态</h2></div>
  <v-card class="workspace-card overview-status">
   <v-list density="comfortable">
    <v-list-item title="全局默认模型" :subtitle="configuredPeople+' 位笔友已配置回信目标'">
     <template #prepend><Server class="catalog-glyph" :size="22"/></template>
     <template #append>
      <v-chip :color="catalog.configured?'success':'warning'"><CheckCircle2 v-if="catalog.configured" :size="14"/><AlertCircle v-else :size="14"/>{{catalog.configured?'已配置':'未配置'}}</v-chip>
      <v-btn variant="text" class="overview-link" aria-label="模型配置" @click="emit('navigate','models',catalog.configured?'routing':'connections')"><ChevronRight :size="18"/></v-btn>
     </template>
    </v-list-item>
    <v-divider/>
    <v-list-item title="本地服务" :subtitle="'单程投递 '+delayText">
     <template #prepend><SlidersHorizontal class="catalog-glyph" :size="22"/></template>
     <template #append><v-btn variant="text" class="overview-link" aria-label="服务设置" @click="emit('navigate','runtime')"><ChevronRight :size="18"/></v-btn></template>
    </v-list-item>
   </v-list>
  </v-card>
 </section>
</section>
</template>
<style scoped>
.console-overview{min-width:0}
.overview-title{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;flex-wrap:wrap;margin-bottom:32px}
.overview-title p{margin-top:8px}
.overview-heading{display:flex;align-items:center;justify-content:space-between;min-height:32px;gap:8px;margin-bottom:16px}
.overview-heading h2{font-size:20px}
.overview-empty{display:flex;align-items:center;gap:24px}
.overview-empty>div{flex:1;min-width:0}.overview-empty p{color:var(--muted);margin:8px 0 0}
.overview-icon{width:48px;height:48px;display:grid;place-items:center;border-radius:12px;background:var(--selected);color:var(--primary);flex:none}
.overview-service{margin-top:32px}
.overview-status,.overview-catalog{padding:0;overflow:hidden}
.overview-status .v-list,.overview-catalog .v-list{padding:0}
.overview-status .v-list-item,.overview-catalog .v-list-item{padding:16px 24px;min-height:72px;border-radius:0!important}
.overview-catalog .v-list-item+.v-list-item{border-top:1px solid var(--line-soft)}
.catalog-summary{display:flex;gap:8px;flex-wrap:wrap;color:var(--muted);padding:16px 24px;border-bottom:1px solid var(--line-soft)}
.catalog-summary strong{color:var(--text)}
.catalog-glyph{color:var(--primary);margin-right:16px;flex:none}.catalog-avatar{margin-right:16px}
.overview-status .v-list-item-subtitle,.overview-catalog .v-list-item-subtitle{color:var(--muted);opacity:1;white-space:normal}
.overview-status .v-list-item-title,.overview-catalog .v-list-item-title{white-space:normal!important;overflow-wrap:anywhere}
.overview-link{width:44px;min-width:44px;padding:0}
.overview-status .v-chip,.overview-catalog .v-chip{white-space:nowrap}
@media(max-width:760px){.overview-empty{align-items:flex-start;gap:16px;flex-wrap:wrap}.overview-empty>div{flex-basis:calc(100% - 64px)}.overview-empty>.v-btn{margin-left:64px}.overview-status .v-list-item,.overview-catalog .v-list-item{padding:12px 16px}.catalog-summary{padding:16px}.catalog-glyph,.catalog-avatar{margin-right:8px}}
@media(max-width:360px){.overview-empty>.v-btn{margin-left:0}.overview-status .v-list-item,.overview-catalog .v-list-item{padding-inline:8px}.overview-link{width:44px!important}.catalog-glyph,.catalog-avatar{margin-right:4px}.overview-status .v-chip,.overview-catalog .v-chip{padding-inline:4px}}
</style>
