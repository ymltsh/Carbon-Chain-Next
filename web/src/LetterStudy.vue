<script setup lang="ts">
import {computed, ref} from 'vue'
import {VAlert,VBtn} from 'vuetify/components'
import DialogTitle from './ui/DialogTitle.vue'
import SectionPanel from './ui/SectionPanel.vue'
import ActionBar from './ui/ActionBar.vue'
import StatusBadge from './ui/StatusBadge.vue'
type Api=(path:string,data?:object)=>Promise<any>
interface State{enabled:boolean;version:string;ref:string|null;revision:string|null}
interface Target{ref:string;revision:string;name:string;model:string;base_url:string;configured:boolean}
interface Report{model:string;created:number;notes:string;ref:string;revision:string}
const props=defineProps<{api:Api}>()
const emit=defineEmits<{available:[boolean]}>()
const dialog=ref<HTMLDialogElement>()
const cfg=ref<State>(),available=ref<Target[]>([])
const selection=ref<{person:number;letter:number;body:string}>(),report=ref<Report|null>(null)
const busy=ref(false),msg=ref(''), seq=ref(0)
const bound=computed(()=>available.value.find(t=>t.configured && t.ref===cfg.value?.ref && t.revision===cfg.value?.revision))
const already=computed(()=>Boolean(report.value && bound.value && report.value.ref===bound.value.ref && report.value.revision===bound.value.revision))
function set(s:State){cfg.value=s;emit('available',s.enabled)}
async function open(item:{person:number;letter:number;body:string}){
 const token=++seq.value
 selection.value=item;report.value=null;msg.value='';busy.value=true;available.value=[];cfg.value=undefined
 if(!dialog.value?.open)dialog.value?.showModal()
 try{
  const s:State=await props.api('study/state')
  if(token!==seq.value)return
  set(s)
  if(!s.enabled){msg.value='学习复盘已关闭。';return}
  const list=await props.api('settings')
  if(token!==seq.value)return
  available.value=list.providers.filter((p:Target)=>p.configured)
  if(item){
   const r=await props.api('study/'+item.person+'/'+item.letter)
   if(token===seq.value)report.value=r.report
  }
 }catch{if(token===seq.value)msg.value='暂时无法读取复盘设置，请关闭后重试。'}
 finally{if(token===seq.value)busy.value=false}
}
async function analyze(){
 const item=selection.value, t=bound.value, s=cfg.value, token=seq.value
 if(busy.value||!item||!t||!s?.enabled||already.value)return
 if(!window.confirm('只将下方这封已寄原信的完整正文交给 '+t.name+'（'+t.model+'，'+t.base_url+'）做语言复盘？可能产生费用，不会改变原信。'))return
 busy.value=true;msg.value=''
 try{
  const r=await props.api('study/'+item.person+'/'+item.letter,{version:s.version,ref:t.ref,revision:t.revision})
  if(token===seq.value){report.value=r.report;msg.value=r.cached?'已读取已有复盘。':'复盘完成。'}
 }catch{if(token===seq.value)msg.value='复盘未完成。请检查指导连接与设置；原信和笔友通信不受影响。重试可能产生费用。'}
 finally{if(token===seq.value)busy.value=false}
}
defineExpose({dismiss:()=>dialog.value?.close(),review:(person:number,letter:number,body:string)=>open({person,letter,body})})
</script>


<template>
<dialog ref="dialog" aria-labelledby="study-title" @close="seq++;report=null;selection=undefined">
 <section class="study">
  <DialogTitle id="study-title" title="历史信件复盘"><VBtn variant="text" type="button" @click="dialog?.close()">关闭</VBtn></DialogTitle>
  <template v-if="selection">
   <SectionPanel title="已选原信" compact><p class="original review-text">{{selection.body}}</p></SectionPanel>
   <SectionPanel v-if="report" title="语言指导" compact>
    <template #heading><div class="report-meta"><StatusBadge>{{report.model}}</StatusBadge><small>{{new Date(report.created*1000).toLocaleString()}}</small></div></template>
    <p class="notes review-text">{{report.notes}}</p>
   </SectionPanel>
   <p v-if="bound && cfg?.enabled" class="hint">指导连接：{{bound.name}} · {{bound.model}}（{{bound.base_url}}）</p>
   <VAlert v-else-if="!busy" color="warning" variant="tonal" :icon="false">未绑定有效指导连接。请关闭后打开“学习设置”重新选择。</VAlert>
   <ActionBar v-if="!already"><VBtn color="primary" variant="tonal" type="button" :disabled="busy||!bound||!cfg?.enabled" @click="analyze">分析这封原信</VBtn></ActionBar>
  </template>
  <p role="status" aria-live="polite" class="hint">{{busy?'处理中……':msg}}</p>
 </section>
</dialog>
</template>
<style scoped>
.study{min-width:0;max-width:100%}
.review-text{white-space:pre-wrap;overflow-wrap:anywhere;padding:12px 16px 16px;margin:0}
.original{max-height:12rem;overflow:auto}
.report-meta{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:8px}
.study>p{margin:8px 0}
</style>
