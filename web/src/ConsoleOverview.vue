<script setup lang="ts">
import {computed} from 'vue'
import {ChevronRight,Globe2,Users,Server,SlidersHorizontal,CheckCircle2,AlertCircle,Plus} from 'lucide-vue-next'
import PageTitle from './ui/PageTitle.vue'
import SectionPanel from './ui/SectionPanel.vue'
import StatusBadge from './ui/StatusBadge.vue'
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
 <PageTitle title="概览" description="管理世界、笔友与通信设置。"/>
 <div class="overview-grid">
  <SectionPanel :title="empty?'通信准备':'世界与笔友'" compact>
   <template v-if="!empty" #actions><v-btn variant="text" class="quiet" @click="emit('navigate','people')">查看全部 <ChevronRight :size="16"/></v-btn></template>
   <div v-if="empty" class="overview-empty">
    <Globe2 :size="28" class="overview-icon"/>
    <div><h3>{{!catalog.worlds.length?'尚未创建世界或笔友':'尚未添加笔友'}}</h3><p>{{!catalog.worlds.length?'创建第一个世界，添加一位笔友，开始通信。':'在已有世界中创建一位笔友，或导入角色卡。'}}</p></div>
    <v-btn color="primary" variant="tonal" @click="emit('navigate','people')"><Plus :size="16"/>{{!catalog.worlds.length?'创建世界':'添加笔友'}}</v-btn>
   </div>
   <div v-else class="overview-catalog">
    <div class="catalog-summary"><strong>{{catalog.worlds.length}} 个世界</strong><span>·</span><strong>{{catalog.people.length}} 位笔友</strong></div>
    <v-list density="comfortable" class="catalog-list">
     <v-list-item v-for="w in catalog.worlds.slice(0,4)" :key="'w'+w.id" :title="w.name" :subtitle="(catalog.people.filter(p=>p.world===w.id).length)+' 位笔友 · '+w.language">
      <template #prepend><Globe2 :size="20" class="catalog-glyph"/></template>
     </v-list-item>
     <v-list-item v-for="p in catalog.people.slice(0,4)" :key="'p'+p.id" :title="p.name" :subtitle="catalog.worlds.find(w=>w.id===p.world)?.name||''">
      <template #prepend><v-avatar color="surface-variant" size="32" class="catalog-avatar">{{p.name.slice(0,1)}}</v-avatar></template>
      <template #append><StatusBadge :tone="p.configured?'success':'warning'">{{p.configured?'已配置':'待配置'}}</StatusBadge></template>
     </v-list-item>
    </v-list>
   </div>
  </SectionPanel>
  <SectionPanel title="服务状态" compact>
   <v-list class="overview-status" density="comfortable">
    <v-list-item title="全局默认模型" :subtitle="configuredPeople+' 位笔友已配置回信目标'">
     <template #prepend><Server class="catalog-glyph" :size="20"/></template>
     <template #append><StatusBadge :tone="catalog.configured?'success':'warning'">{{catalog.configured?'已配置':'未配置'}}</StatusBadge><v-btn variant="text" class="overview-link" aria-label="模型配置" @click="emit('navigate','models',catalog.configured?'routing':'connections')"><ChevronRight :size="18"/></v-btn></template>
    </v-list-item>
    <v-divider/>
    <v-list-item title="本地服务" :subtitle="'单程投递 '+delayText">
     <template #prepend><SlidersHorizontal class="catalog-glyph" :size="20"/></template>
     <template #append><v-btn variant="text" class="overview-link" aria-label="服务设置" @click="emit('navigate','runtime')"><ChevronRight :size="18"/></v-btn></template>
    </v-list-item>
   </v-list>
  </SectionPanel>
 </div>
</section>
</template>
<style scoped>
.console-overview{max-width:1200px;min-width:0;margin:auto}
.overview-grid{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:16px;align-items:start}
.overview-empty{display:grid;grid-template-columns:32px minmax(0,1fr);align-items:start;gap:12px;padding:16px}
.overview-empty>div{min-width:0}.overview-empty p{font-size:13px;color:var(--muted);margin-top:4px}
.overview-empty>.v-btn{grid-column:2;justify-self:start}
.overview-icon{color:var(--primary);flex:none;margin-top:4px}
.overview-catalog .v-list,.overview-status{padding:0}
.overview-status .v-list-item,.overview-catalog .v-list-item{padding:12px 16px;min-height:60px;border-radius:0!important}
.overview-catalog .v-list-item+.v-list-item{border-top:1px solid var(--line-soft)}
.catalog-summary{display:flex;gap:8px;flex-wrap:wrap;color:var(--muted);padding:8px 16px;border-bottom:1px solid var(--line-soft)}
.catalog-summary strong{color:var(--text)}
.catalog-glyph,.catalog-avatar{margin-right:12px;flex:none;color:var(--link)}
.overview-status :deep(.v-list-item-subtitle),.overview-catalog :deep(.v-list-item-subtitle){color:var(--muted);opacity:1;white-space:normal}
.overview-status :deep(.v-list-item-title),.overview-catalog :deep(.v-list-item-title){white-space:normal!important;overflow-wrap:anywhere}
.overview-link{width:40px;min-width:40px;padding:0}
@media(max-width:1080px){.overview-grid{grid-template-columns:1fr}}
@media(max-width:360px){.catalog-glyph,.catalog-avatar{margin-right:4px}.overview-status .v-list-item,.overview-catalog .v-list-item{padding-inline:8px}}
</style>
