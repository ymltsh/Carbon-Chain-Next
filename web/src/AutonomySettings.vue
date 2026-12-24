<script setup lang="ts">
import {computed, onUnmounted, ref, watch} from 'vue'
import {VCard,VBtn,VChip,VAlert} from 'vuetify/components'
import {Activity, CalendarClock, Database, FileText, RefreshCw, ShieldCheck, SlidersHorizontal} from 'lucide-vue-next'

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
const state=ref<Settings>(),mode=ref<Mode>('off'),limit=ref(1),hours=ref(24)
const busy=ref(false),notice=ref(''),failed=ref(false)
const area=ref<'settings'|'debug'>('settings')
const diagnostic=ref<'plans'|'memory'|'diary'|'events'>('plans')
const diagnosticItems=[{id:'plans',name:'计划',icon:CalendarClock},{id:'memory',name:'记忆',icon:Database},{id:'diary',name:'日记与状态',icon:FileText},{id:'events',name:'执行记录',icon:Activity}] as const
const memories=computed(()=>state.value?.notes.filter(n=>n.kind!=='diary'&&n.kind!=='state')??[])
const diary=computed(()=>state.value?.notes.filter(n=>n.kind==='diary'||n.kind==='state')??[])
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
watch(()=>props.person,()=>{state.value=undefined;area.value='settings';diagnostic.value='plans';void refresh()},{immediate:true})
onUnmounted(()=>{++epoch})
</script>
<template>
<section class="agency-panel" aria-label="自主笔友设置">
 <header class="role-header">
  <div><h2>{{name}} 的活动</h2><p class="muted">配置调用预算，查看角色记录。</p></div>
  <VBtn variant="outlined" v-if="!busy" type="button" @click="refresh"><RefreshCw :size="16"/>刷新状态</VBtn>
 </header>
 <template v-if="state">
  <VCard class="agency-summary" tag="section" border flat aria-label="自主活动摘要">
   <div><span class="muted">当前模式</span><strong>当前：{{modeText[state.mode]}}</strong></div>
   <div><span class="muted">今日自主调用（UTC）</span><strong>{{state.spent}} / {{state.daily_limit}}</strong></div>
   <div><span class="muted">下次心跳</span><strong>{{date(state.next_heartbeat)}}</strong></div>
  </VCard>
  <VAlert v-if="state.mode==='on'&&!state.eligible" type="warning" variant="tonal" role="alert">目前没有可用模型连接。</VAlert>
  <VAlert v-if="state.needs_rebind" type="warning" variant="tonal" role="alert">原授权的模型连接已经变化，新的自主请求未获授权。请核对下方目标，重新确认后才能启用。</VAlert>
  <nav class="role-tabs" aria-label="自主笔友工作区">
   <VBtn type="button" :variant="area==='settings'?'tonal':'text'" :color="area==='settings'?'primary':undefined" :aria-pressed="area==='settings'" @click="area='settings'"><SlidersHorizontal :size="18"/>活动设置</VBtn>
   <VBtn type="button" :variant="area==='debug'?'tonal':'text'" :color="area==='debug'?'primary':undefined" :aria-pressed="area==='debug'" @click="area='debug'"><Activity :size="18"/>角色调试</VBtn>
  </nav>
  <div v-if="area==='settings'" class="agency-settings">
   <VCard tag="form" class="workspace-card settings-card" border flat @submit.prevent="save">
    <h2>活动设置</h2><p class="muted">自主来信由角色的时间、来信和计划触发。角色可以选择等待或不回复。</p>
    <fieldset :disabled="busy">
     <label>活动模式<select v-model="mode"><option value="off">关闭自主活动</option><option value="paused">暂停</option><option value="on">启用自主活动</option></select></label>
     <small>关闭自主活动保留普通回信；暂停则保留新的去信，但暂不生成回信。关闭自主活动会取消自主计划，已被自主模式暂缓的去信不会自动重投。已写成的来信不受影响。</small>
     <div class="number-fields">
      <label>每日自主调用上限（UTC）<input v-model.number="limit" type="number" min="1" max="24" step="1" required/></label>
      <label>心跳间隔（小时）<input v-model.number="hours" type="number" min="1" max="168" step="1" required/></label>
     </div>
     <small>达到上限后不会继续自主调用，含自主模式下处理来信的判断；关闭自主活动后，普通回信不受此上限约束。</small>
     <div class="save-row"><VBtn color="primary" variant="flat" type="submit" :disabled="!canSave">保存活动设置</VBtn></div>
    </fieldset>
   </VCard>
   <VCard tag="section" class="workspace-card settings-card target-card" border flat>
    <div class="card-heading"><ShieldCheck :size="18"/><h2>投递与授权</h2></div>
    <template v-if="state.target?.configured"><small>当前可用目标</small><strong>{{state.target.name}} · {{state.target.model}}</strong><p class="muted">{{state.target.base_url}}</p></template>
    <p v-else class="muted">尚无可用目标，请先在模型配置里为此笔友选择连接。</p>
    <p class="hint">启用自主活动时需确认当前模型连接。模型可能接收已授权的近期历史及角色状态；连接变更后将重新确认。</p>
   </VCard>
  </div>
  <VCard v-else tag="section" class="workspace-card diagnostics" border flat aria-label="角色调试">
   <header><h2>角色调试</h2><p class="muted">查看内部状态不会自动调用模型。听说和推测属于角色视角，不等于事实。</p></header>
   <nav class="diagnostic-nav" aria-label="调试分类">
    <VBtn v-for="item in diagnosticItems" :key="item.id" type="button" :variant="diagnostic===item.id?'tonal':'text'" :color="diagnostic===item.id?'primary':undefined" :aria-pressed="diagnostic===item.id" @click="diagnostic=item.id"><component :is="item.icon" :size="18"/>{{item.name}}</VBtn>
   </nav>
   <section v-if="diagnostic==='plans'" aria-label="未来计划" class="diagnostic-content">
    <h3>未来计划</h3>
    <p v-if="!state.plans.length" class="empty-record">当前没有计划。</p>
    <div v-for="p in state.plans" :key="p.id" class="entry">
     <small>计划 #{{p.id}} · {{date(p.due)}}</small><p>{{p.note}}</p>
     <VBtn variant="outlined" type="button" :disabled="busy" @click="cancel(p)">取消计划 #{{p.id}}</VBtn>
    </div>
   </section>
   <section v-else-if="diagnostic==='memory'||diagnostic==='diary'" :aria-label="diagnostic==='memory'?'记忆':'日记与状态'" class="diagnostic-content">
    <h3>{{diagnostic==='memory'?'记忆':'日记与状态'}}</h3>
    <p v-if="!(diagnostic==='memory'?memories:diary).length" class="empty-record">尚无记录。</p>
    <div v-for="n in diagnostic==='memory'?memories:diary" :key="n.id" class="entry">
     <div class="entry-head"><VChip color="primary" variant="tonal" size="small" class="note-kind">{{noteText[n.kind]||n.kind}}</VChip><small>#{{n.id}} · {{date(n.created)}}</small></div>
     <p>{{n.text}}</p>
     <small>事件 {{n.event??'—'}} · 信件 {{n.letter??'—'}} · 来源 {{sources(n.sources)}}</small>
    </div>
   </section>
   <section v-else class="diagnostic-content" aria-label="执行记录">
    <section v-if="state.memory_jobs?.length"><h3>独立记忆整理</h3>
     <p v-for="job in state.memory_jobs" :key="job.letter" class="entry">信件 #{{job.letter}} · {{jobText[job.status]||job.status}}</p>
    </section>
    <section><h3>事件与执行状态</h3>
     <p v-if="!state.events.length" class="empty-record">尚无事件。</p>
     <div v-for="e in state.events" :key="e.id" class="entry">
      <small>事件 #{{e.id}} · {{eventText[e.kind]||e.kind}} · {{date(e.started)}}</small><p>{{e.state}}</p>
      <small v-if="e.discarded_optional?.length">已忽略格式不符的可选记录：{{e.discarded_optional.join("、")}}</small>
     </div>
    </section>
   </section>
  </VCard>
 </template>
 <p :role="failed?'alert':'status'" aria-live="polite" :class="{ 'banner danger':failed, 'status-message':!failed&&(busy||notice) }">{{busy?'读取或保存中……':notice}}</p>
</section>
</template>
<style scoped>
.agency-panel{max-width:100%;min-width:0;overflow-wrap:anywhere;display:grid;gap:16px}
.role-header{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap}
.role-header p{margin-top:4px}
.agency-summary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border:1px solid var(--line);border-radius:var(--radius-card,12px);background:var(--surface)}
.agency-summary>div:not(.v-card__underlay){display:flex;flex-direction:column;padding:16px;gap:4px;min-width:0}
.agency-summary>div:not(.v-card__underlay)+div:not(.v-card__underlay){border-left:1px solid var(--line-soft)}
.agency-summary strong{font-size:14px}
.role-tabs,.diagnostic-nav{display:flex;gap:4px;flex-wrap:wrap;align-items:center}
.role-tabs{border-bottom:1px solid var(--line-soft);padding-bottom:8px}
.role-tabs button,.diagnostic-nav button{border-color:transparent;justify-content:flex-start;text-align:left}
.role-tabs button[aria-pressed=true],.diagnostic-nav button[aria-pressed=true]{color:var(--selected-ink)}
.agency-settings{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:24px;align-items:start}
.settings-card,.diagnostics{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius-card,12px);padding:24px;min-width:0;margin-bottom:0}
.settings-card h2,.diagnostics h2{font-size:16px;margin-bottom:4px}
.settings-card fieldset{padding:0;margin:16px 0 0;border:0;min-width:0;max-width:640px}
.settings-card label{display:grid;gap:8px;margin:16px 0;font-weight:500;min-width:0}
.settings-card select,.settings-card input{width:100%;display:block}
.number-fields{display:grid;grid-template-columns:1fr;gap:0;margin-top:8px}
.save-row{display:flex;justify-content:flex-end;border-top:1px solid var(--line-soft);padding-top:16px;margin-top:20px}
.card-heading,.entry-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.target-card>*+*{margin-top:12px}
.target-card>strong{display:block}
.diagnostics header{margin-bottom:16px}
.diagnostic-nav{padding-bottom:12px;border-bottom:1px solid var(--line-soft)}
.diagnostic-content{padding-top:16px;min-width:0}
.diagnostic-content section+section{margin-top:16px}
.empty-record{padding:20px 0;color:var(--muted)}
.entry{border-bottom:1px solid var(--line-soft);padding:16px 0;min-width:0}
.entry:last-child{border-bottom:0}
.entry p{white-space:pre-wrap;overflow-wrap:anywhere;margin:8px 0}
.note-kind{font-size:12px}
.status-message{color:var(--muted);border:1px solid var(--line);border-radius:var(--radius-control,8px);padding:12px;background:var(--surface)}
.agency-panel :deep(.v-btn){max-width:100%;text-transform:none;letter-spacing:normal}.agency-panel :deep(.v-btn__content){gap:8px;white-space:normal;overflow-wrap:anywhere;min-width:0}
@media(max-width:1000px){.agency-settings{grid-template-columns:1fr}}
@media(max-width:580px){.agency-summary{grid-template-columns:1fr 1fr}.agency-summary>div:not(.v-card__underlay){padding:12px}.agency-summary>div:first-of-type{grid-column:1/-1}.agency-summary>div:not(.v-card__underlay)+div:not(.v-card__underlay){border-left:0;border-top:1px solid var(--line-soft)}.agency-summary>div:last-of-type{border-left:1px solid var(--line-soft)}.number-fields{grid-template-columns:1fr;gap:0}.settings-card,.diagnostics{padding:16px}.role-tabs button{width:100%}}
</style>
