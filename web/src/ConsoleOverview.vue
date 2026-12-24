<script setup lang="ts">
import {computed} from 'vue'
import {ArrowRight,SlidersHorizontal,BookOpen,Files,BrainCircuit,CheckCircle2,AlertCircle} from 'lucide-vue-next'
import type {World,Person} from './useMailbox'
import type {Page} from './workspaceRoute'
const props=defineProps<{catalog:{worlds:World[];people:Person[];configured:boolean;delay:number}}>()
const emit=defineEmits<{navigate:[page:Page,section?:string]}>()
const configuredPeople=computed(()=>props.catalog.people.filter(p=>p.configured).length)
const shortcuts=[{id:'creative',title:'创作资源',description:'导入角色卡、世界书与预设',icon:Files},{id:'autonomy',title:'自主笔友',description:'自主活动、计划和角色记忆',icon:BrainCircuit},{id:'runtime',title:'服务设置',description:'启动、安全与本地备份',icon:SlidersHorizontal},{id:'study',title:'学习设置',description:'管理信件复盘和指导模型',icon:BookOpen}] as const
</script>
<template>
<section class="console-overview" aria-label="控制台概览">
 <header class="workspace-title"><h1>概览</h1><p>管理世界、笔友和模型，查看通信准备情况。</p></header>
 <div class="workspace-card overview-metrics" aria-label="当前信箱统计">
  <section class="overview-stat">
   <div class="stat-head"><h2>世界</h2></div>
   <strong>{{catalog.worlds.length}}</strong>
   <button class="quiet" type="button" @click="emit('navigate','people')">管理世界 <ArrowRight :size="16"/></button>
  </section>
  <section class="overview-stat">
   <div class="stat-head"><h2>笔友</h2></div>
   <strong>{{catalog.people.length}}</strong><small>{{configuredPeople}} 位已配置回信目标</small>
   <button class="quiet" type="button" @click="emit('navigate','people')">管理笔友 <ArrowRight :size="16"/></button>
  </section>
  <section class="overview-stat">
   <div class="stat-head"><h2>全局默认模型</h2></div>
   <div class="model-state" :class="catalog.configured?'configured':'unconfigured'"><CheckCircle2 v-if="catalog.configured" :size="18"/><AlertCircle v-else :size="18"/><strong>{{catalog.configured?'已配置':'未配置'}}</strong></div>
   <small>笔友也可指定独立的回信目标</small>
   <button class="quiet" type="button" @click="emit('navigate','models','connections')">模型配置 <ArrowRight :size="16"/></button>
  </section>
 </div>
 <div class="overview-lower">
  <section class="workspace-card setup-card">
   <h2>通信准备</h2><p class="hint">建立一个世界与笔友，再为其选择回信模型；各项设置可以稍后完成。</p>
   <ol class="setup-list">
    <li>
     <span class="step-marker" :class="{done:catalog.worlds.length}"><CheckCircle2 v-if="catalog.worlds.length" :size="18"/><span v-else>1</span></span>
     <div><h3>建立世界</h3><p class="hint">{{catalog.worlds.length?'已有 '+catalog.worlds.length+' 个世界':'添加世界背景、语言与身份。'}}</p></div>
     <button class="outline" type="button" @click="emit('navigate','people')">{{catalog.worlds.length?'管理':'创建'}}</button>
    </li>
    <li>
     <span class="step-marker" :class="{done:catalog.people.length}"><CheckCircle2 v-if="catalog.people.length" :size="18"/><span v-else>2</span></span>
     <div><h3>添加笔友</h3><p class="hint">{{catalog.people.length?'已有 '+catalog.people.length+' 位笔友':'创建人物设定，或导入角色卡。'}}</p></div>
     <button class="outline" type="button" @click="emit('navigate','people')">{{catalog.people.length?'管理':'添加'}}</button>
    </li>
    <li>
     <span class="step-marker" :class="{done:configuredPeople>0}"><CheckCircle2 v-if="configuredPeople>0" :size="18"/><span v-else>3</span></span>
     <div><h3>选择回信目标</h3><p class="hint">{{configuredPeople?configuredPeople+' 位笔友的回信目标已配置。':catalog.configured?'已配置全局模型，可为笔友选择投递目标。':'配置模型连接与适用范围。'}}</p></div>
     <button class="outline" type="button" @click="emit('navigate','models',catalog.configured?'routing':'connections')">配置</button>
    </li>
   </ol>
  </section>
  <section class="workspace-card shortcuts-card">
   <h2>其他管理</h2><p class="hint">打开相应工作区。</p>
   <div class="overview-shortcuts">
    <button v-for="item in shortcuts" :key="item.id" class="quiet shortcut-row" type="button" @click="emit('navigate',item.id)">
     <component :is="item.icon" :size="18"/><span class="shortcut-text"><strong>{{item.title}}</strong><small>{{item.description}}</small></span><ArrowRight :size="16"/>
    </button>
   </div>
  </section>
 </div>
</section>
</template>
<style scoped>
.console-overview{min-width:0}
.overview-metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0;padding:0;overflow-wrap:anywhere}
.overview-stat{display:flex;flex-direction:column;align-items:flex-start;min-width:0;padding:16px 20px;gap:4px}
.overview-stat+.overview-stat{border-inline-start:1px solid var(--line-soft)}
.stat-head{margin-bottom:4px;color:var(--muted)}
.stat-head h2{font-size:14px;line-height:1.5;font-weight:500;color:var(--muted)}
.overview-stat>strong{font-size:28px;line-height:1.2;font-weight:700;font-variant-numeric:tabular-nums}
.model-state{display:flex;align-items:center;gap:8px;min-height:36px;flex-wrap:wrap}
.model-state strong{font-size:20px}
.model-state.configured{color:var(--text)}.model-state.configured svg{color:var(--primary)}
.model-state.unconfigured{color:var(--accent)}
.overview-stat>.quiet{margin-top:auto;margin-left:-8px;justify-content:flex-start}
.overview-lower{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:16px;align-items:start}
.setup-list{list-style:none;margin:12px 0 0;padding:0;display:grid}
.setup-list li{display:grid;grid-template-columns:32px minmax(0,1fr) auto;gap:12px;align-items:center;padding:12px 0;border-top:1px solid var(--line-soft)}
.setup-list li>div{min-width:0}
.setup-list li p{margin:4px 0 0}
.step-marker{width:32px;height:32px;display:grid;place-items:center;color:var(--muted);background:var(--panel);border-radius:50%;font-weight:700;font-size:13px}
.step-marker.done{background:var(--selected);color:var(--selected-ink)}
.overview-shortcuts{display:grid;gap:2px;margin-top:12px}
.shortcut-row{display:flex;text-align:left;justify-content:flex-start;padding:12px;gap:12px;color:var(--text);min-height:60px;border:0}
.shortcut-row>svg{color:var(--muted)}
.shortcut-text{display:grid;flex:1;min-width:0;gap:2px;overflow-wrap:anywhere}
.shortcut-text small{font-weight:400}
@media(max-width:920px){.overview-lower{grid-template-columns:1fr}}
@media(max-width:620px){.overview-metrics{grid-template-columns:1fr;gap:0}.overview-stat{padding:12px 16px;display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:4px 8px}.overview-stat+.overview-stat{border-inline-start:0;border-top:1px solid var(--line-soft)}.overview-stat .stat-head{grid-column:1;margin-bottom:0}.overview-stat>strong,.overview-stat>.model-state{grid-column:2;grid-row:1/3;align-self:center}.overview-stat>small{grid-column:1;grid-row:2}.overview-stat>.quiet{grid-column:1/-1;justify-self:start;margin-top:0;min-height:44px}.overview-lower{margin-top:16px}}
@media(max-width:350px){.setup-list li{grid-template-columns:32px minmax(0,1fr)}.setup-list li>button{grid-column:2;justify-self:start}.model-state{gap:4px}.model-state strong{font-size:16px}}
</style>
