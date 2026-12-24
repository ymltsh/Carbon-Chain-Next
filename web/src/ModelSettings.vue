<script setup lang="ts">
import {ref, computed, onMounted, watch} from 'vue'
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
 <header class="workspace-title">
  <h1>模型配置</h1>
  <p class="muted">管理模型接口与连接，按用途决定向哪个模型发送请求。</p>
 </header>
 <nav class="workspace-tabs" aria-label="模型配置分区">
  <button type="button" :class="{on:section==='connections'}" :aria-current="section==='connections'?'page':undefined" @click="showSection('connections')"><Server :size="18"/>模型连接</button>
  <button type="button" :class="{on:section==='routing'}" :aria-current="section==='routing'?'page':undefined" @click="showSection('routing')"><Route :size="18"/>分场景路由</button>
 </nav>
 <div v-if="busy&&!loaded" class="workspace-card load-state">正在读取已保存的配置…</div>
 <div v-else-if="!loaded" class="workspace-card load-state"><p>未能读取模型配置。</p><button class="outline" type="button" @click="run(refresh)"><RefreshCw :size="16"/>重试</button></div>
 <template v-else>
 <section v-show="section==='connections'" class="connection-grid" aria-label="连接管理">
  <aside class="connection-sources workspace-card" aria-label="已保存的模型连接">
   <div class="section-head"><h2>连接列表</h2><span class="count">{{providers.length}}</span></div>
   <fieldset class="source-controls" :disabled="busy">
    <button class="outline full add-source" type="button" :aria-pressed="selected==='new'" @click="select('new')"><Plus :size="17"/>新增连接</button>
    <div class="source-list">
     <button v-for="p in providers" :key="p.ref" class="source-row" type="button" :class="{on:selected===p.ref}" :aria-current="selected===p.ref?'true':undefined" @click="select(p.ref)">
      <Server :size="18"/>
      <span class="source-text"><strong>{{p.name}}</strong><small>{{p.model||'未指定模型'}}</small><small class="source-status" :class="{configured:p.configured}"><CheckCircle2 v-if="p.configured" :size="14"/><AlertCircle v-else :size="14"/>{{p.configured?'可用':'未配置'}}</small></span>
     </button>
     <p v-if="!providers.length" class="hint">尚无已保存的连接。</p>
    </div>
    <label class="source-select">选择配置<select :value="selected" @change="select(($event.target as HTMLSelectElement).value)"><option value="new">新增配置</option><option v-for="p in providers" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}} · {{p.configured?'可用':'未配置'}}</option></select></label>
   </fieldset>
  </aside>
  <section class="connection-detail workspace-card" aria-label="连接详情">
   <header class="section-head detail-head">
    <div><h2>{{original?.name||'新增连接'}}</h2><p class="hint">{{original?.base_url||'填写接口地址、模型名称和访问密钥。'}}</p></div>
    <span v-if="original" class="source-status" :class="{configured:original.configured}"><CheckCircle2 v-if="original.configured" :size="16"/><AlertCircle v-else :size="16"/>{{original.configured?'可用':'未配置'}}</span>
   </header>
   <fieldset :disabled="busy" class="plain-fields">
    <form @submit.prevent="save">
     <div class="form-group">
      <h3>基本信息</h3>
      <div class="form-fields">
       <label>配置名称<input v-model.trim="form.name" maxlength="80" required :readonly="selected==='env'"/></label>
       <label>模型名称<input v-model.trim="form.model" maxlength="80" required :readonly="selected==='env'"/></label>
      </div>
      <label>接口地址<input v-model.trim="form.base_url" type="url" maxlength="1000" required :readonly="selected==='env'" placeholder="https://example.com/v1"/></label>
     </div>
     <div class="form-group" v-if="selected!=='env'">
      <h3>访问凭据</h3>
      <label>新密钥<input v-model="form.key" type="password" maxlength="2048" autocomplete="new-password" :placeholder="original?.has_key?'已设置（不显示原值）':'未设置'"/></label>
      <p v-if="original && original.base_url!==form.base_url" class="hint">地址已改变，旧密钥不会转移；请填写新密钥。</p>
      <label v-else-if="original?.has_key" class="checkbox-label"><input type="checkbox" v-model="form.clear_key"/> 清除已有密钥</label>
      <p class="hint">密钥仅由服务端使用，存放在本机数据库中。内置快照不含密钥，请勿分享原始数据库。</p>
     </div>
     <p v-else class="readonly-note hint">启动环境是只读配置。修改环境变量后重启；也可以新增独立配置。</p>
     <div class="form-actions">
      <button v-if="selected!=='env'" class="primary" type="submit">保存连接</button>
      <button v-if="original?.configured" class="outline" type="button" @click="check">测试已保存连接</button>
      <button v-if="original&&selected!=='env'" class="outline delete-connection" type="button" @click="remove"><Trash2 :size="16"/>删除连接</button>
     </div>
    </form>
   </fieldset>
  </section>
 </section>
 <section v-show="section==='routing'" class="routing-layout" aria-label="分场景路由管理">
  <fieldset :disabled="busy" class="workspace-card route-scope">
   <legend class="sr-only">应用范围</legend>
   <div class="section-head"><div><h2>应用范围</h2><p class="hint">角色绑定优先于全局设置。已有去信不会因切换目标而转发。</p></div>
   <label>应用范围<select v-model="scope" @change="routeChoice"><option value="default">全局默认</option><option v-for="p in people" :key="p.id" :value="'person:'+p.id">{{p.name}}（世界 #{{p.world}}，笔友 #{{p.id}}）</option></select></label>
   </div>
  </fieldset>
  <fieldset :disabled="busy" class="workspace-card route-card">
   <legend class="sr-only">对话与角色决策</legend>
   <div class="route-head"><Server :size="20"/><div><h2>对话与角色决策</h2><p class="hint">负责普通回信和自主笔友的判断。未设全局时使用启动环境。</p></div></div>
   <p class="effective-value">当前生效 · {{activeConversation}}</p>
   <div class="form-actions route-actions">
    <label>使用配置<select v-model="binding"><option v-if="scope!=='default'" value="inherit">跟随全局默认</option><option value="none">暂停新信</option><option v-for="p in providers" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}} · {{p.configured?'可用':'未配置'}}</option></select></label>
    <button class="primary" type="button" @click="bind">保存投递目标</button>
   </div>
  </fieldset>
  <fieldset :disabled="busy" class="workspace-card route-card">
   <legend class="sr-only">记忆整理</legend>
   <div class="route-head"><Route :size="20"/><div><h2>记忆整理</h2><p class="hint">可使用独立模型整理角色记忆。</p></div></div>
   <p class="effective-value">当前生效 · {{activeMemory}}</p>
   <p class="hint">独立模型在普通与自主来信处理成功后接收本次原信、回信或行动和相关旧记忆。每封最多额外调用一次，单独计费。失败不影响已保存的回信。</p>
   <div class="form-actions route-actions">
    <label>记忆模型<select v-model="memoryChoice"><option v-if="scope!=='default'" value="inherit">跟随全局记忆设置</option><option value="off">默认处理（自主模式由角色整理）</option><option v-for="p in providers.filter(x=>x.configured)" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}}</option></select></label>
    <button class="primary" type="button" :disabled="!memoryTarget&&!['inherit','off'].includes(memoryChoice)" @click="saveMemory">保存记忆模型</button>
   </div>
  </fieldset>
  <section class="workspace-card route-card">
   <div class="section-head"><div class="route-head"><BookOpen :size="20"/><div><h2>历史信件复盘</h2><p class="hint">指导模型全局独立设置，仅在主动复盘时调用。</p></div></div><button class="outline" type="button" :disabled="busy" @click="emit('study')">选择指导模型 <ArrowRight :size="16"/></button></div>
  </section>
 </section>
 </template>
 <p v-if="notice||busy&&loaded" class="workspace-card notice" :class="{failure:failed}" role="status">{{notice||'处理中…'}}</p>
</section>
</template>
<style scoped>
.model-settings{max-width:100%;min-width:0}
.model-settings .workspace-title p{margin-top:4px}
.connection-grid{display:grid;grid-template-columns:minmax(180px,260px) minmax(0,1fr);gap:16px;align-items:start}
.connection-grid>*{min-width:0}
.section-head,.form-actions{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.section-head h2,.route-head h2{font-size:1.05rem}
.count{font-size:.78rem;color:var(--muted)}
.source-controls,.plain-fields{border:0;padding:0;margin:0;min-width:0}
.add-source{margin:14px 0 10px}
.source-list{display:flex;flex-direction:column;gap:3px}
.source-row{display:flex;align-items:flex-start;justify-content:flex-start;text-align:left;gap:10px;border:1px solid transparent;background:transparent;padding:10px;width:100%;min-width:0;font-weight:500}
.source-row>svg{margin-top:3px;color:var(--muted)}
.source-row.on{background:var(--selected);color:var(--selected-ink);border-color:var(--line)}
.source-text{display:grid;flex:1;gap:2px;min-width:0;overflow-wrap:anywhere}
.source-text small{line-height:1.4}
.source-status{display:inline-flex;align-items:center;gap:5px;color:var(--muted);font-size:.78rem;max-width:100%;flex:none}
.source-status.configured{color:var(--primary)}
.source-select{display:none;margin-top:8px}
.detail-head{align-items:flex-start;border-bottom:1px solid var(--line-soft);padding-bottom:14px}
.detail-head>div{min-width:0;flex:1}
.detail-head p{margin-top:4px}
.form-group{padding-block:12px;border-bottom:1px solid var(--line-soft)}
.form-group h3{font-size:14px;margin-bottom:8px}
.form-group label{min-width:0}
.form-group label:not(:has(input[type=checkbox])){display:grid;grid-template-columns:minmax(100px,1fr) minmax(160px,480px);align-items:center;gap:16px;padding:8px 0;min-height:60px}
.form-group label:not(:has(input[type=checkbox])) input{margin:0}
.form-group .checkbox-label{justify-content:flex-end}
.form-group .hint{text-align:left}
@media(max-width:760px){.form-group label:not(:has(input[type=checkbox])){grid-template-columns:1fr;gap:6px;padding:6px 0;min-height:0}.form-group .checkbox-label{justify-content:flex-start}}
.checkbox-label{font-weight:500}
.form-group .hint,.readonly-note{margin-top:10px}
.form-actions{justify-content:flex-start;margin-top:15px}
.delete-connection{margin-left:auto;color:var(--danger)}
.routing-layout{display:grid;gap:0;padding:0 20px;background:var(--surface);border:1px solid var(--line-soft);border-radius:var(--radius)}
.routing-layout .workspace-card{min-width:0;margin:0;background:transparent;box-shadow:none;border:none;border-radius:0;border-bottom:1px solid var(--line-soft);padding:18px 0}
.routing-layout .workspace-card:last-child{border-bottom:0}
.route-card:has(.route-actions){display:grid;grid-template-columns:minmax(0,1fr) minmax(230px,340px);gap:4px 24px;align-items:start}
.route-card:has(.route-actions)>:not(.route-actions){grid-column:1}
.route-card .route-actions{grid-column:2;grid-row:1/4;align-self:center;display:grid;justify-content:stretch;gap:8px;margin:0}
.route-card .route-actions label{max-width:none}
.route-card .route-actions button{justify-self:end}
.route-card .effective-value{justify-self:start;margin:4px 0;background:var(--panel);padding:6px 10px}
.route-card>p.hint{margin:4px 0}
@media(max-width:760px){.routing-layout{padding:0 12px}.route-card:has(.route-actions){grid-template-columns:1fr;gap:8px}.route-card .route-actions{grid-column:1;grid-row:auto}.route-card .route-actions button{justify-self:stretch}}
.route-scope .section-head{align-items:center}
.route-scope label{min-width:min(230px,100%);max-width:100%;flex:0 1 270px}
.route-scope .section-head>div{flex:1 1 200px;min-width:0}
.route-head{display:flex;align-items:flex-start;gap:10px;min-width:0}
.route-head>svg{flex:none;color:var(--primary);margin-top:3px}
.route-head p{margin-top:4px}
.effective-value{font-size:13px;padding:8px 12px;border-radius:var(--radius-sm);background:var(--panel);margin:14px 0 10px}
.route-actions{align-items:flex-end;justify-content:flex-end}
.route-actions label{flex:1 1 260px;min-width:0;max-width:480px}
.notice{margin-top:14px;color:var(--text);font-size:.9rem}
.notice.failure{color:var(--danger)}
.load-state{display:grid;justify-items:start;gap:12px}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(max-width:900px){
 .connection-grid{grid-template-columns:minmax(0,1fr)}
 .source-list,.add-source{display:none}
 .source-select{display:block}
}
@media(max-width:460px){
 .form-actions>button{width:100%}
 .delete-connection{margin-left:0}
 .route-card .section-head>button{width:100%}
}
</style>
