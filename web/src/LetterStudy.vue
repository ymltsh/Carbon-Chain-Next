<script setup lang="ts">
import {computed, onMounted, ref} from 'vue'
type Api=(path:string,data?:object)=>Promise<any>
interface State{enabled:boolean;version:string;ref:string|null;revision:string|null}
interface Target{ref:string;revision:string;name:string;model:string;base_url:string;configured:boolean}
interface Report{model:string;created:number;notes:string;ref:string;revision:string}
const props=defineProps<{api:Api}>()
const emit=defineEmits<{available:[boolean]}>()
const dialog=ref<HTMLDialogElement>(), mode=ref<'settings'|'review'>('settings')
const cfg=ref<State>(),available=ref<Target[]>([]),choice=ref(''),enabled=ref(false)
const selection=ref<{person:number;letter:number;body:string}>(),report=ref<Report|null>(null)
const busy=ref(false),msg=ref(''), seq=ref(0)
const target=computed(()=>available.value.find(t=>t.ref===choice.value))
const bound=computed(()=>available.value.find(t=>t.configured && t.ref===cfg.value?.ref && t.revision===cfg.value?.revision))
const already=computed(()=>Boolean(report.value && bound.value && report.value.ref===bound.value.ref && report.value.revision===bound.value.revision))
function set(s:State){cfg.value=s;emit('available',s.enabled)}
onMounted(async()=>{try{set(await props.api('study/state'))}catch{/* Optional feature must not block writing. */}})
async function open(kind:'settings'|'review',item?:{person:number;letter:number;body:string}){
 const token=++seq.value
 mode.value=kind;selection.value=item;report.value=null;msg.value='';busy.value=true;available.value=[];cfg.value=undefined
 if(!dialog.value?.open)dialog.value?.showModal()
 try{
  const s:State=await props.api('study/state')
  if(token!==seq.value)return
  set(s);enabled.value=s.enabled;choice.value=s.ref??''
  if(kind==='review' && !s.enabled){msg.value='学习复盘已关闭。';return}
  const list=await props.api('settings')
  if(token!==seq.value)return
  available.value=list.providers.filter((p:Target)=>p.configured)
  if(kind==='review' && item){
   const r=await props.api('study/'+item.person+'/'+item.letter)
   if(token===seq.value)report.value=r.report
  }
 }catch{if(token===seq.value)msg.value='暂时无法读取复盘设置，请关闭后重试。'}
 finally{if(token===seq.value)busy.value=false}
}
async function save(){
 if(busy.value||!cfg.value||enabled.value&&!target.value)return
 busy.value=true;msg.value=''
 try{
  const s=await props.api('study/settings',{enabled:enabled.value,version:cfg.value.version,
               ref:target.value?.ref,revision:target.value?.revision})
  set(s);msg.value=s.enabled?'已开启。只有在原信中明确提交复盘时才会调用指导模型。':'已关闭。原信、投递和已有复盘均保留。'
 }catch{msg.value='未保存。配置可能已改变，请重新打开设置。'}
 finally{busy.value=false}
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
defineExpose({settings:()=>open('settings'),review:(person:number,letter:number,body:string)=>open('review',{person,letter,body})})
</script>
<template>
<dialog ref="dialog" aria-labelledby="study-title" @close="seq++;report=null;selection=undefined">
 <section class="study">
  <div class="row"><h2 id="study-title">{{mode==='settings'?'学习设置':'历史信件复盘'}}</h2><button type="button" @click="dialog?.close()">关闭</button></div>
  <template v-if="mode==='settings'">
   <p>指导模型只分析你主动选中的已寄原信。关闭后不会发送复盘请求，也不影响写信或收信。</p>
   <fieldset :disabled="busy"><legend>历史信件复盘</legend>
   <label><input type="checkbox" v-model="enabled"/> 启用学习复盘</label>
   <label v-if="enabled">指导连接<select v-model="choice"><option value="">请选择</option><option v-for="p in available" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}} · {{p.base_url}}</option></select></label>
   <p v-if="enabled && !available.length">请先在「模型配置」添加有效连接；不会自动使用笔友的模型。</p>
   <button type="button" :disabled="enabled&&!target" @click="save">保存学习设置</button>
   </fieldset>
  </template>
  <template v-else-if="selection">
   <h3>已选原信</h3><p class="original">{{selection.body}}</p>
   <template v-if="report"><h3>语言指导</h3><small>{{report.model}} · {{new Date(report.created*1000).toLocaleString()}}</small><p class="notes">{{report.notes}}</p></template>
   <p v-if="bound && cfg?.enabled">指导连接：{{bound.name}} · {{bound.model}}（{{bound.base_url}}）</p>
   <p v-else-if="!busy">未绑定有效指导连接。请关闭后打开「学习设置」重新选择。</p>
   <button v-if="!already" type="button" :disabled="busy||!bound||!cfg?.enabled" @click="analyze">分析这封原信</button>
  </template>
  <p role="status" aria-live="polite">{{busy?'处理中……':msg}}</p>
 </section>
</dialog>
</template>
<style scoped>
.study{max-width:100%}.study fieldset{padding:1rem;border:1px solid var(--line)}.study label{display:block;margin:.65rem 0}
.study select{max-width:100%;display:block}.study button{border:1px solid var(--line);border-radius:.4rem;padding:.35rem .65rem}
.original,.notes{white-space:pre-wrap;overflow-wrap:anywhere}.original{max-height:12rem;overflow:auto}.notes{margin:.6rem 0 1.3rem}
</style>
