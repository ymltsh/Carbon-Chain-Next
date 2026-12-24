<script setup lang="ts">
import {computed, ref} from 'vue'
import {VAlert,VBtn,VCard,VChip} from 'vuetify/components'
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
  <header class="review-heading"><h2 id="study-title">历史信件复盘</h2><VBtn variant="text" type="button" @click="dialog?.close()">关闭</VBtn></header>
  <template v-if="selection">
   <div class="review-section"><h3>已选原信</h3><VCard variant="outlined" class="review-original"><p class="original">{{selection.body}}</p></VCard></div>
   <div v-if="report" class="review-section"><div class="report-heading"><h3>语言指导</h3><VChip variant="tonal">{{report.model}}</VChip><small>{{new Date(report.created*1000).toLocaleString()}}</small></div><p class="notes">{{report.notes}}</p></div>
   <p v-if="bound && cfg?.enabled" class="hint">指导连接：{{bound.name}} · {{bound.model}}（{{bound.base_url}}）</p>
   <VAlert v-else-if="!busy" color="warning" variant="tonal" :icon="false">未绑定有效指导连接。请关闭后打开“学习设置”重新选择。</VAlert>
   <div v-if="!already" class="review-actions"><VBtn color="primary" variant="flat" type="button" :disabled="busy||!bound||!cfg?.enabled" @click="analyze">分析这封原信</VBtn></div>
  </template>
  <p role="status" aria-live="polite" class="hint">{{busy?'处理中……':msg}}</p>
 </section>
</dialog>
</template>
<style scoped>
.study{max-width:100%;min-width:0;display:grid;gap:16px}
.review-heading,.report-heading{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.review-heading{justify-content:space-between;border-bottom:1px solid var(--line);padding-bottom:8px}
.review-heading h2{font-size:20px;font-weight:650}
.review-section{display:grid;gap:8px;min-width:0}
.review-section h3{font-size:16px;font-weight:650}
.review-original{background:var(--panel);border-color:var(--line);padding:16px;border-radius:var(--radius-control,8px)}
.original,.notes{white-space:pre-wrap;overflow-wrap:anywhere}
.original{max-height:12rem;overflow:auto;margin:0}
.notes{margin:0;padding-bottom:8px}
.report-heading small{color:var(--muted)}
.review-actions{display:flex;justify-content:flex-end}
.study>p{margin:0}
</style>
