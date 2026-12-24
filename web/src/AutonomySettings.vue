<script setup lang="ts">
import {computed, onUnmounted, ref, watch} from 'vue'

type Mode='off'|'on'|'paused'
interface Target{ref:string;revision:string;name:string;model:string;base_url:string;configured:boolean}
interface Plan{id:number;due:number;note:string}
interface Event{id:number;kind:string;state:string;started:number|null;discarded_optional?:string[]}
interface Note{id:number;kind:'experienced'|'heard'|'inferred'|'summary'|'diary'|'state';text:string;event:number|null;letter:number|null;sources:unknown;created:number}
const jobText:Record<string,string>={running:'整理中',done:'完成',interrupted:'中断',skipped:'配置已变更，已跳过',timeout:'超时',empty:'空回复',invalid:'格式错误',limit:'限流或额度不足',credentials:'认证失败',connection:'连接失败',provider:'供应商错误'}
interface Settings{
 memory_jobs?:{letter:number;status:string}[]
 mode:Mode;version:string;daily_limit:number;heartbeat_hours:number;spent:number;next_heartbeat:number|null;
 eligible:boolean;target:Target|null;needs_rebind:boolean;plans:Plan[];events:Event[];notes:Note[]
}
const props=defineProps<{api:(path:string,data?:object)=>Promise<any>;person:number;name:string}>()
const emit=defineEmits<{close:[]}>()
const state=ref<Settings>(),mode=ref<Mode>('off'),limit=ref(1),hours=ref(24)
const busy=ref(false),notice=ref(''),failed=ref(false)
const debugOpen=ref(false)
let epoch=0
const valid=computed(()=>Number.isInteger(limit.value)&&limit.value>=1&&limit.value<=24&&Number.isInteger(hours.value)&&hours.value>=1&&hours.value<=168)
const available=computed(()=>Boolean(state.value?.target?.configured))
const canSave=computed(()=>!busy.value&&!!state.value&&valid.value&&(mode.value!=='on'||available.value))
const modeText:Record<Mode,string>={off:'关闭自主活动，仅普通回信',on:'允许自主来信与计划',paused:'暂停（保留待投递信件）'}
const noteText:Record<Note['kind'],string>={experienced:'亲历',heard:'听说',inferred:'推测',summary:'长期归纳',diary:'第一人称日记',state:'角色状态'}
const eventText:Record<string,string>={memory:'独立记忆整理',heartbeat:'心跳',letter:'来信',plan:'角色计划'}
function date(v:number|null){return !v?'—':new Date(v*1000).toLocaleString()}
function sources(v:unknown){
 if(v===null||v===undefined)return '—'
 if(Array.isArray(v)&&!v.length)return '—'
 if(typeof v==='string')return v||'—'
 return JSON.stringify(v)
}
function adopt(value:Settings){
 state.value=value;mode.value=value.mode;limit.value=value.daily_limit;hours.value=value.heartbeat_hours
}
async function refresh(){
 const id=props.person,token=++epoch
 busy.value=true;failed.value=false;notice.value=''
 try{
  const value=await props.api('agency/'+id)
  if(epoch===token&&props.person===id)adopt(value)
 }catch{
  if(epoch===token&&props.person===id){state.value=undefined;failed.value=true;notice.value='无法读取这位笔友的自主设置，请重试。'}
 }finally{if(epoch===token&&props.person===id)busy.value=false}
}
async function save(){
 if(!canSave.value||!state.value)return
 const id=props.person,token=++epoch,last=state.value,chosenMode=mode.value
 const chosenLimit=limit.value,chosenHours=hours.value,target=last.target
 if(chosenMode==='on'){
  if(!target?.configured)return
  if(!confirm('允许 '+props.name+' 使用 '+target.name+'（'+target.model+'，'+target.base_url+
   '）自主运行？模型可自动接收该笔友已获准看见的近期历史及角色状态，可能产生费用。'+
   '自主调用每天（UTC）至多 '+chosenLimit+' 次（含自主模式处理的来信）。关闭自主活动时的普通回信另计。你可以随时暂停或关闭。'))return
 }
 busy.value=true;failed.value=false;notice.value=''
 try{
  await props.api('agency/'+id+'/settings',{
    mode:chosenMode,version:last.version,daily_limit:chosenLimit,heartbeat_hours:chosenHours,
    ...(chosenMode==='on'&&target?{ref:target.ref,revision:target.revision}:{})
  })
  const value=await props.api('agency/'+id)
  if(epoch===token&&props.person===id){adopt(value);notice.value='已保存。'}
 }catch(e){
  if(epoch===token&&props.person===id){state.value=undefined;failed.value=true;notice.value='保存未确认，请刷新核对：'+(e instanceof Error?e.message:'请求失败')}
 }finally{if(epoch===token&&props.person===id)busy.value=false}
}
async function cancel(plan:Plan){
 if(busy.value||!state.value||!state.value.plans.some(p=>p.id===plan.id))return
 const id=props.person,token=++epoch
 if(!confirm('取消 '+props.name+' 的此项计划？此动作不会触发模型。'))return
 busy.value=true;failed.value=false;notice.value=''
 try{
  await props.api('agency/'+id+'/plans/'+plan.id+'/cancel',{})
  const value=await props.api('agency/'+id)
  if(epoch===token&&props.person===id){adopt(value);notice.value='计划已取消。'}
 }catch(e){
  if(epoch===token&&props.person===id){state.value=undefined;failed.value=true;notice.value='取消结果未确认，请刷新核对。'}
 }finally{if(epoch===token&&props.person===id)busy.value=false}
}
watch(()=>props.person,()=>{state.value=undefined;debugOpen.value=false;void refresh()},{immediate:true})
onUnmounted(()=>{++epoch})
</script>
<template>
<section class="agency-panel" aria-label="自主笔友设置">
 <div class="row"><h2>{{name}} · 自主笔友</h2><button type="button" @click="emit('close')">关闭</button></div>
 <p>自主来信由角色的时间、来信和计划触发。角色可以选择等待或不回复。所有读取和查看都不会触发模型。</p>
 <template v-if="state">
  <p class="current">当前：{{modeText[state.mode]}}；今日自主调用（UTC）{{state.spent}} / {{state.daily_limit}}。</p>
  <p v-if="state.next_heartbeat && state.next_heartbeat>0">下次心跳：{{date(state.next_heartbeat)}}</p>
  <p v-if="state.mode==='on'&&!state.eligible" role="alert">目前没有可用模型连接。</p>
  <p v-if="state.needs_rebind" role="alert">原授权的模型连接已经变化，新的自主请求未获授权。请核对下方目标，重新确认后才能启用。</p>
  <fieldset :disabled="busy">
   <legend>活动设置</legend>
   <label>活动模式<select v-model="mode"><option value="off">关闭自主活动</option><option value="paused">暂停</option><option value="on">启用自主活动</option></select></label>
   <small>关闭自主活动保留普通回信；暂停则保留新的去信，但暂不生成回信。已写成的来信不受影响。关闭自主活动会取消自主计划，已被自主模式暂缓的去信不会自动重投。</small>
   <label>每日自主调用上限（UTC）<input v-model.number="limit" type="number" min="1" max="24" step="1" required/></label>
   <label>心跳间隔（小时）<input v-model.number="hours" type="number" min="1" max="168" step="1" required/></label>
   <small>达到上限后不会继续自主调用，含自主模式下处理来信的判断；关闭自主活动后，普通回信不受此上限约束。</small>
   <p v-if="state.target?.configured" class="target">当前可用目标：{{state.target.name}} · {{state.target.model}}<br/>{{state.target.base_url}}</p>
   <p v-else class="target">尚无可用目标，请先在模型配置里为此笔友选择连接。</p>
   <button type="button" :disabled="!canSave" @click="save">保存活动设置</button>
  </fieldset>
  <details :open="debugOpen" @toggle="debugOpen=($event.target as HTMLDetailsElement).open">
   <summary>角色调试 · 记忆、日记、计划与事件</summary>
   <p class="hint">此区仅用于了解角色内部状态，不会自动调用模型。角色记录属于其视角，听说和推测不等于事实。</p>
   <section><h3>未来计划</h3>
    <p v-if="!state.plans.length">当前没有计划。</p>
    <div v-for="p in state.plans" :key="p.id" class="entry">
     <small>计划 #{{p.id}} · {{date(p.due)}}</small><p>{{p.note}}</p>
     <button type="button" :disabled="busy" @click="cancel(p)">取消计划 #{{p.id}}</button>
    </div>
   </section>
   <section><h3>记忆、状态与日记</h3>
    <p v-if="!state.notes.length">尚无记录。</p>
    <div v-for="n in state.notes" :key="n.id" class="entry">
     <strong>{{noteText[n.kind]||n.kind}}</strong> <small>#{{n.id}} · {{date(n.created)}}</small>
     <p>{{n.text}}</p>
     <small>事件 {{n.event??'—'}} · 信件 {{n.letter??'—'}} · 来源 {{sources(n.sources)}}</small>
    </div>
   </section>
   <section v-if="state.memory_jobs?.length"><h3>独立记忆整理</h3>
    <p v-for="job in state.memory_jobs" :key="job.letter">信件 #{{job.letter}} · {{jobText[job.status]||job.status}}</p>
   </section>
   <section><h3>事件与执行状态</h3>
    <p v-if="!state.events.length">尚无事件。</p>
    <div v-for="e in state.events" :key="e.id" class="entry">
     <small>事件 #{{e.id}} · {{eventText[e.kind]||e.kind}} · {{date(e.started)}}</small><p>{{e.state}}</p>
     <small v-if="e.discarded_optional?.length">已忽略格式不符的可选记录：{{e.discarded_optional.join("、")}}</small>
    </div>
   </section>
  </details>
 </template>
 <button v-if="!busy" type="button" @click="refresh">刷新状态</button>
 <p :role="failed?'alert':'status'" aria-live="polite">{{busy?'读取或保存中……':notice}}</p>
</section>
</template>
<style scoped>
.agency-panel{max-width:100%;overflow-wrap:anywhere}.agency-panel h2{margin:.3rem 0}.current{margin:.6rem 0}
fieldset{border:1px solid var(--line);border-radius:.7rem;padding:1rem;margin:1rem 0}label{display:block;margin:.6rem 0}
button{border:1px solid var(--line);border-radius:.4rem;padding:.35rem .6rem;margin:.3rem 0}
button:disabled{opacity:.55;cursor:default}select,input{width:100%;display:block}.target{margin:.7rem 0}
details{border:1px solid var(--line);padding:.8rem;border-radius:.7rem;margin:.7rem 0}summary{cursor:pointer;font-weight:600}
details h3{margin-top:1rem}.entry{border-top:1px solid var(--line-soft);padding:.65rem 0}.entry p{white-space:pre-wrap;overflow-wrap:anywhere}
</style>
