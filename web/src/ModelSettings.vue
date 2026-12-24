<script setup lang="ts">
import {ref, computed, onMounted, watch} from 'vue'
import {VAlert,VBtn,VCard,VChip,VList,VListItem,VListItemTitle,VListItemSubtitle} from 'vuetify/components'
import {Server, Plus, Route, BookOpen, CheckCircle2, AlertCircle, ArrowRight, RefreshCw, Trash2} from 'lucide-vue-next'
type Section = 'connections' | 'routing'
interface Provider {ref:string;name:string;model:string;base_url:string;revision:string;has_key:boolean;configured:boolean}
const props=defineProps<{api:(path:string,data?:object)=>Promise<any>;people:{id:number;name:string;world:number}[];section?:Section}>()
const emit=defineEmits<{changed:[];close:[];study:[];section:[section:Section]}>()
const localSection=ref<Section>('connections')
const section=computed(()=>props.section??localSection.value)
function showSection(next:Section){localSection.value=next;emit('section',next)}
const providers=ref<Provider[]>([]), bindings=ref<Record<string,string>>({}), selected=ref('new')
const form=ref({name:'',model:'',base_url:'',key:'',clear_key:false})
const busy=ref(false), loaded=ref(false), failed=ref(false), notice=ref(''), scope=ref('default'), binding=ref('')
const original=computed(()=>providers.value.find(p=>p.ref===selected.value))
watch(()=>form.value.base_url,(next,previous)=>{if(next!==previous)form.value.key=''})
function select(ref:string){
 selected.value=ref;const p=original.value
 form.value={name:p?.name||'',model:p?.model||'',base_url:p?.base_url||'',key:'',clear_key:false}
}
interface MemoryRoute {ref:string;version:string;revision:string|null}
const memory=ref<Record<string,MemoryRoute>>({})
const memoryChoice=ref('off')
const memoryTarget=computed(()=>providers.value.find(p=>p.ref===memoryChoice.value&&p.configured))
const activeConversation=computed(()=>{
 const choice=bindings.value[scope.value]??bindings.value.default??'env'
 if(choice==='none')return '暂停新信'
 const p=providers.value.find(p=>p.ref===choice)
 return p&&p.configured?p.name+' · '+p.model:'无可用模型连接'
})
const activeMemory=computed(()=>{
 const own=memory.value[scope.value]
 const route=!own||own.ref==='inherit'?memory.value.default:own
 if(!route||route.ref==='off')return '默认处理（无额外请求）'
 const p=providers.value.find(p=>p.ref===route.ref&&p.configured&&p.revision===route.revision)
 return p?p.name+' · '+p.model:'连接已失效，独立整理暂停，请重新选择并保存'
})
function routeChoice(){
 binding.value=bindings.value[scope.value]??(scope.value==='default'?'env':'inherit')
 memoryChoice.value=memory.value[scope.value]?.ref??(scope.value==='default'?'off':'inherit')
}
async function saveMemory(){
 const p=memoryTarget.value, id=scope.value, choice=memoryChoice.value
 if(!p&&!['inherit','off'].includes(choice))return
 if(choice==='inherit'&&!confirm('今后的新信将跟随全局记忆模型。启用时，该模型会收到本次原信、回信或行动和相关旧记忆，可能额外计费。'))return
 if(p&&!confirm('将'+(id==='default'?'所有跟随全局的笔友':'这位笔友')+'的新信原文、角色回信或行动和相关旧记忆发给 '+p.name+'（'+p.model+'，'+p.base_url+'）整理？每封成功处理的原信可能额外计费一次。'))return
 await run(async()=>{
  await props.api('memory-model',{person:id==='default'?null:Number(id.split(':')[1]),
    version:memory.value[id]?.version??'initial',ref:choice,revision:p?.revision??null})
  const pending=binding.value;await refresh();binding.value=pending;notice.value='已保存记忆模型。已排队的信件不会转交新模型。'
 })
}
async function refresh(){
 const data=await props.api('settings');providers.value=data.providers;bindings.value=data.bindings;memory.value=data.memory;routeChoice();loaded.value=true
}
async function run(fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;notice.value='';failed.value=false
 try{await fn()}catch(e){notice.value=String(e);failed.value=true}finally{busy.value=false}
}
async function save(){
 await run(async()=>{
  const p=original.value
  const r=await props.api('providers',{...form.value,ref:p?.ref??null,revision:p?.revision??null})
  form.value.key=''
  await refresh();select(r.ref);emit('changed');notice.value='已保存。可在分场景路由中选择此连接。'
 })
}
async function remove(){
 const p=original.value
 if(!p||!confirm('删除 '+p.name+'？已排队信件不会自动转投其他模型。'))return
 await run(async()=>{await props.api('providers/'+p.ref+'/delete',{revision:p.revision});await refresh();select('new');emit('changed');notice.value='已删除。'})
}
const failure:Record<string,string>={timeout:'请求超时',limit:'限流或额度不足',credentials:'认证失败',empty:'未返回正文',connection:'连接失败',provider:'服务商错误'}
async function check(){
 const p=original.value
 if(!p||!confirm('向 '+p.base_url+' 的 '+p.model+' 发送固定测试短句？可能产生费用，不含任何信件。'))return
 await run(async()=>{const r=await props.api('providers/'+p.ref+'/test',{revision:p.revision})
 notice.value=r.ok?'连接通过，耗时 '+r.milliseconds+' 毫秒。':'测试失败：'+(failure[r.category]||'服务商错误')+'。'})
}
async function bind(){
 await run(async()=>{await props.api('bindings',{person:scope.value==='default'?null:Number(scope.value.split(':')[1]),ref:binding.value==='inherit'?null:binding.value})
 const pending=memoryChoice.value;await refresh();memoryChoice.value=pending;emit('changed');notice.value='已更新投递目标，仅影响之后的新信。'})
}
onMounted(()=>run(refresh))
</script>

<template>
<section class="model-settings" aria-label="模型配置">
 <header class="workspace-title"><h1>模型配置</h1><p class="muted">管理模型接口与连接，按用途决定向哪个模型发送请求。</p></header>
 <nav class="workspace-tabs" aria-label="模型配置分区">
  <VBtn :variant="section==='connections'?'tonal':'text'" :color="section==='connections'?'primary':undefined" :aria-current="section==='connections'?'page':undefined" @click="showSection('connections')"><Server :size="18"/>模型连接</VBtn>
  <VBtn :variant="section==='routing'?'tonal':'text'" :color="section==='routing'?'primary':undefined" :aria-current="section==='routing'?'page':undefined" @click="showSection('routing')"><Route :size="18"/>分场景路由</VBtn>
 </nav>
 <VCard v-if="busy&&!loaded" class="settings-card load-state" variant="outlined">正在读取已保存的配置…</VCard>
 <VCard v-else-if="!loaded" class="settings-card load-state" variant="outlined"><p>未能读取模型配置。</p><VBtn variant="outlined" type="button" @click="run(refresh)"><RefreshCw :size="16"/>重试</VBtn></VCard>
 <template v-else>
 <section v-show="section==='connections'" class="connection-grid" aria-label="连接管理">
  <VCard tag="aside" class="connection-sources settings-card" variant="outlined" aria-label="已保存的模型连接">
   <div class="section-head"><h2>连接列表 <small class="count">{{providers.length}}</small></h2><VBtn class="add-source" color="primary" variant="text" :aria-pressed="selected==='new'" :disabled="busy" @click="select('new')"><Plus :size="18"/>新增连接</VBtn></div>
   <fieldset class="source-controls" :disabled="busy">
    <VList class="source-list" nav lines="two" color="primary" density="comfortable" bg-color="transparent">
     <VListItem v-for="p in providers" :key="p.ref" class="source-row" tag="button" type="button" role="button" :active="selected===p.ref" :aria-current="selected===p.ref?'true':undefined" :disabled="busy" @click="select(p.ref)">
      <template #prepend><Server :size="18"/></template>
      <VListItemTitle class="source-title">{{p.name}}</VListItemTitle><VListItemSubtitle class="source-subtitle">{{p.model||'未指定模型'}}</VListItemSubtitle>
      <template #append><VChip :color="p.configured?'success':'warning'" variant="tonal" size="small">{{p.configured?'可用':'未配置'}}</VChip></template>
     </VListItem>
     <p v-if="!providers.length" class="hint">尚无已保存的连接。</p>
    </VList>
    <label class="source-select">选择配置<select :value="selected" @change="select(($event.target as HTMLSelectElement).value)"><option value="new">新增配置</option><option v-for="p in providers" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}} · {{p.configured?'可用':'未配置'}}</option></select></label>
   </fieldset>
  </VCard>
  <VCard tag="section" class="connection-detail settings-card" variant="outlined" aria-label="连接详情">
   <header class="section-head detail-head"><div><h2>{{original?.name||'新增连接'}}</h2><p class="hint">{{original?.base_url||'填写接口地址、模型名称和访问密钥。'}}</p></div>
    <VChip v-if="original" :color="original.configured?'success':'warning'" variant="tonal"><CheckCircle2 v-if="original.configured" :size="16"/><AlertCircle v-else :size="16"/>{{original.configured?'可用':'未配置'}}</VChip>
   </header>
   <fieldset :disabled="busy" class="plain-fields">
    <form @submit.prevent="save" class="model-form">
     <div class="form-group">
      <h3>基本信息</h3>
      <label>配置名称<input v-model.trim="form.name" maxlength="80" required :readonly="selected==='env'"/></label>
      <label>模型名称<input v-model.trim="form.model" maxlength="80" required :readonly="selected==='env'"/></label>
      <label>接口地址<input v-model.trim="form.base_url" type="url" maxlength="1000" required :readonly="selected==='env'" placeholder="https://example.com/v1"/></label>
     </div>
     <div class="form-group" v-if="selected!=='env'">
      <h3>访问凭据</h3>
      <label>新密钥<input v-model="form.key" type="password" maxlength="2048" autocomplete="new-password" :placeholder="original?.has_key?'留空不变（已设置）':'未设置'"/></label>
      <p v-if="original && original.base_url!==form.base_url" class="hint">地址已改变，旧密钥不会转移；请填写新密钥。</p>
      <label v-else-if="original?.has_key" class="checkbox-label"><input type="checkbox" v-model="form.clear_key"/> 清除已有密钥</label>
      <p class="hint">密钥仅由服务端使用，存放在本机数据库中。内置快照不含密钥，请勿分享原始数据库。</p>
     </div>
     <p v-else class="readonly-note hint">启动环境是只读配置。修改环境变量后重启；也可以新增独立配置。</p>
     <div class="form-actions">
      <VBtn v-if="selected!=='env'" color="primary" variant="flat" type="submit" :disabled="busy">保存连接</VBtn>
      <VBtn v-if="original?.configured" variant="outlined" type="button" :disabled="busy" @click="check">测试已保存连接</VBtn>
      <VBtn v-if="original&&selected!=='env'" color="error" variant="text" type="button" :disabled="busy" @click="remove"><Trash2 :size="16"/>删除连接</VBtn>
     </div>
    </form>
   </fieldset>
  </VCard>
 </section>
 <VCard v-show="section==='routing'" tag="section" class="settings-card routing-layout" variant="outlined" aria-label="分场景路由管理">
  <fieldset :disabled="busy" class="route-scope route-group">
   <legend class="sr-only">应用范围</legend>
   <h2>应用范围</h2><p class="hint">角色绑定优先于全局设置。已有去信不会因切换目标而转发。</p>
   <label>应用范围<select v-model="scope" @change="routeChoice"><option value="default">全局默认</option><option v-for="p in people" :key="p.id" :value="'person:'+p.id">{{p.name}}（世界 #{{p.world}}，笔友 #{{p.id}}）</option></select></label>
  </fieldset>
  <fieldset :disabled="busy" class="route-card route-group">
   <legend class="sr-only">对话与角色决策</legend>
   <div class="route-head"><Server :size="18"/><div><h2>对话与角色决策</h2><p class="hint">负责普通回信和自主笔友的判断。未设全局时使用启动环境。</p></div></div>
   <p class="effective-value">当前生效 · {{activeConversation}}</p>
   <label>使用配置<select v-model="binding"><option v-if="scope!=='default'" value="inherit">跟随全局默认</option><option value="none">暂停新信</option><option v-for="p in providers" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}} · {{p.configured?'可用':'未配置'}}</option></select></label>
   <div class="form-actions"><VBtn color="primary" variant="flat" type="button" :disabled="busy" @click="bind">保存投递目标</VBtn></div>
  </fieldset>
  <fieldset :disabled="busy" class="route-card route-group">
   <legend class="sr-only">记忆整理</legend>
   <div class="route-head"><Route :size="18"/><div><h2>记忆整理</h2><p class="hint">可使用独立模型整理角色记忆。</p></div></div>
   <p class="effective-value">当前生效 · {{activeMemory}}</p>
   <p class="hint">独立模型在普通与自主来信处理成功后接收本次原信、回信或行动和相关旧记忆。每封最多额外调用一次，单独计费。失败不影响已保存的回信。</p>
   <label>记忆模型<select v-model="memoryChoice"><option v-if="scope!=='default'" value="inherit">跟随全局记忆设置</option><option value="off">默认处理（自主模式由角色整理）</option><option v-for="p in providers.filter(x=>x.configured)" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}}</option></select></label>
   <div class="form-actions"><VBtn color="primary" variant="flat" type="button" :disabled="busy||!memoryTarget&&!['inherit','off'].includes(memoryChoice)" @click="saveMemory">保存记忆模型</VBtn></div>
  </fieldset>
  <section class="route-card route-group">
   <div class="route-head"><BookOpen :size="18"/><div><h2>历史信件复盘</h2><p class="hint">指导模型全局独立设置，仅在主动复盘时调用。</p></div></div>
   <div class="form-actions"><VBtn variant="outlined" type="button" :disabled="busy" @click="emit('study')">选择指导模型 <ArrowRight :size="16"/></VBtn></div>
  </section>
 </VCard>
 </template>
 <VAlert v-if="notice||busy&&loaded" class="settings-notice" :color="failed?'error':'info'" variant="tonal" :icon="false" role="status">{{notice||'处理中…'}}</VAlert>
</section>
</template>
<style scoped>
.model-settings{min-width:0}
.settings-card{border-color:var(--line);border-radius:var(--radius-card,12px);padding:24px;min-width:0;box-shadow:none;background:var(--surface)}
.connection-grid{display:grid;grid-template-columns:minmax(0,300px) minmax(0,1fr);gap:24px;align-items:start}
.connection-sources{padding:16px 8px}
.connection-sources .section-head{padding:0 8px 8px;gap:4px}
.connection-sources .section-head h2{font-size:16px}
.section-head,.form-actions{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.section-head h2,.route-head h2,.route-scope h2{font-size:20px;line-height:1.4;font-weight:700}
.count{font-size:12px;color:var(--muted);margin-left:4px}
.source-controls,.plain-fields{border:0;padding:0;margin:0;min-width:0}
.source-list{padding:0}
.source-list .hint{padding:12px}
.source-row{width:100%;min-width:0;text-align:left;border-radius:var(--radius-control,8px);min-height:64px!important;max-width:100%;margin:2px 0}
.source-row:deep(.v-list-item__prepend){color:var(--muted);padding-right:12px}.source-row:deep(.v-list-item__prepend svg){width:16px;height:16px;flex:none}
.source-row:deep(.v-list-item__spacer){display:none}
.source-row:deep(.v-list-item__append){margin-left:4px}
.source-row:deep(.v-list-item__content){min-width:0}
.source-title,.source-subtitle{overflow-wrap:anywhere;white-space:normal;word-break:break-word}.source-row:deep(.source-title){font-size:14px!important;line-height:1.45;font-weight:500}.source-row:deep(.source-subtitle){font-size:12px!important;line-height:1.5;opacity:1}
.source-select{display:none}
.detail-head{align-items:flex-start;border-bottom:1px solid var(--line-soft);padding-bottom:8px}
.detail-head>div{min-width:0;flex:1}
.detail-head p{margin-top:4px}
.model-form,.route-group{max-width:640px;min-width:0}
.form-group{padding:8px 0;border-bottom:1px solid var(--line-soft);display:grid;gap:8px}
.form-group h3{font-size:16px;line-height:1.4}
.form-group label:not(.checkbox-label),.route-group label{display:block;min-width:0}
.form-group label input,.route-group label select{margin-top:4px;min-width:0}
.form-group .hint,.readonly-note{margin:0}
.readonly-note{padding:16px 0}
.form-actions{justify-content:flex-end;margin-top:12px}.model-settings .workspace-title{margin-bottom:16px}.model-settings .workspace-tabs{margin-bottom:16px}
.form-actions :deep(.v-btn__content),.workspace-tabs :deep(.v-btn__content){gap:8px}
.route-group{display:grid;gap:12px;border:0;border-bottom:1px solid var(--line);padding:20px 0;margin:0}
.route-group:first-child{padding-top:0}
.route-group:last-child{border-bottom:0;padding-bottom:0}
.route-group .form-actions{margin-top:0}
.route-head{display:flex;align-items:flex-start;gap:12px;min-width:0}
.route-head>svg{flex:none;color:var(--primary);margin-top:4px}
.route-head p{margin-top:4px}
.effective-value{font-size:14px;padding:8px 12px;border-radius:var(--radius-control,8px);background:var(--panel);margin:0}
.settings-notice{margin-top:16px;overflow-wrap:anywhere}
.load-state{display:grid;justify-items:start;gap:12px}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(max-width:1000px){
 .connection-grid{grid-template-columns:minmax(0,1fr)}
 .connection-sources{padding:16px}
 .source-list,.add-source{display:none}
 .source-select{display:block}
}
@media(max-width:600px){
 .settings-card{padding:16px}
 .form-actions>*{max-width:100%;flex:1 1 auto}
}
</style>
