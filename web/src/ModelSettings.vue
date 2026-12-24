<script setup lang="ts">
import {ref, computed, onMounted, watch} from 'vue'
import {VAlert,VBtn,VList,VListItem,VListItemTitle,VListItemSubtitle} from 'vuetify/components'
import {Server, Plus, Route, ArrowRight, RefreshCw, Trash2, Save} from 'lucide-vue-next'
import PageTitle from './ui/PageTitle.vue'
import SectionPanel from './ui/SectionPanel.vue'
import ConfigRow from './ui/ConfigRow.vue'
import ListDetail from './ui/ListDetail.vue'
import ActionBar from './ui/ActionBar.vue'
import SectionTabs from './ui/SectionTabs.vue'
import StatusBadge from './ui/StatusBadge.vue'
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
 <PageTitle title="模型配置" description="管理模型接口与连接，按用途决定向哪个模型发送请求。"/>
 <SectionTabs :model-value="section" :items="[{value:'connections',label:'模型连接',icon:Server},{value:'routing',label:'分场景路由',icon:Route}]" label="模型配置分区" @update:model-value="showSection($event as Section)"/>
 <SectionPanel v-if="busy&&!loaded" title="正在读取已保存的配置…"/>
 <SectionPanel v-else-if="!loaded" title="未能读取模型配置。"><template #actions><VBtn variant="text" @click="run(refresh)"><RefreshCw :size="16"/>重试</VBtn></template></SectionPanel>
 <template v-else>
 <section v-show="section==='connections'" aria-label="连接管理">
  <ListDetail list-label="已保存的模型连接" detail-label="连接详情">
   <template #list>
    <div class="source-head"><h2>连接列表 <small>{{providers.length}}</small></h2><VBtn color="primary" variant="text" :aria-pressed="selected==='new'" :disabled="busy" @click="select('new')"><Plus :size="16"/>新增连接</VBtn></div>
    <fieldset class="source-controls" :disabled="busy">
     <VList class="source-list" nav lines="two" density="comfortable" bg-color="transparent">
      <VListItem v-for="p in providers" :key="p.ref" class="source-row" tag="button" type="button" role="button" :active="selected===p.ref" :aria-current="selected===p.ref?'true':undefined" :disabled="busy" @click="select(p.ref)">
       <template #prepend><div class="source-icon"><Server :size="20"/></div></template>
       <VListItemTitle>{{p.name}}</VListItemTitle><VListItemSubtitle>{{p.model||'未指定模型'}} · {{p.configured?'可用':'未配置'}}</VListItemSubtitle>
      </VListItem>
      <p v-if="!providers.length" class="hint">尚无已保存的连接。</p>
     </VList>
     <label class="source-select">选择配置<select :value="selected" @change="select(($event.target as HTMLSelectElement).value)"><option value="new">新增配置</option><option v-for="p in providers" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}} · {{p.configured?'可用':'未配置'}}</option></select></label>
    </fieldset>
   </template>
   <template #detail>
    <header class="detail-head"><div><h2>{{original?.name||'新增连接'}}</h2><p class="hint">{{original?.base_url||'填写接口地址、模型名称和访问密钥。'}}</p></div><StatusBadge v-if="original" :tone="original.configured?'success':'neutral'">{{original.configured?'可用':'未配置'}}</StatusBadge>
     <VBtn v-if="selected!=='env'" color="primary" variant="tonal" type="submit" form="model-connection-form" :disabled="busy"><Save :size="16"/>保存连接</VBtn>
    </header>
    <form id="model-connection-form" @submit.prevent="save">
     <fieldset :disabled="busy" class="plain-fields">
      <h3 class="group-title">基本信息</h3>
      <ConfigRow label="配置名称" control-id="connection-name" hint="区分不同模型连接的名称。"><input id="connection-name" v-model.trim="form.name" maxlength="80" required :readonly="selected==='env'"/></ConfigRow>
      <ConfigRow label="模型名称" control-id="connection-model" hint="供应商识别的模型 ID。"><input id="connection-model" v-model.trim="form.model" maxlength="80" required :readonly="selected==='env'"/></ConfigRow>
      <ConfigRow label="接口地址" control-id="connection-url" hint="兼容 OpenAI 的 API 端点。" wide><input id="connection-url" v-model.trim="form.base_url" type="url" maxlength="1000" required :readonly="selected==='env'" placeholder="https://example.com/v1"/></ConfigRow>
      <template v-if="selected!=='env'">
       <h3 class="group-title divided">访问凭据</h3>
       <ConfigRow label="新密钥" control-id="connection-key" :hint="original && original.base_url!==form.base_url?'地址已改变，旧密钥不会转移；请填写新密钥。':'密钥仅由服务端使用。内置快照不含密钥，请勿分享原始数据库。'"><input id="connection-key" v-model="form.key" type="password" maxlength="2048" autocomplete="new-password" :placeholder="original?.has_key?'留空不变（已设置）':'未设置'"/></ConfigRow>
       <ConfigRow v-if="original?.has_key && original.base_url===form.base_url" label="清除已有密钥" control-id="connection-clear-key"><input id="connection-clear-key" type="checkbox" v-model="form.clear_key"/></ConfigRow>
      </template>
      <p v-else class="group-note hint">启动环境是只读配置。修改环境变量后重启；也可以新增独立配置。</p>
     </fieldset>
     <ActionBar v-if="original?.configured||original&&selected!=='env'">
      <VBtn v-if="original?.configured" variant="outlined" type="button" :disabled="busy" @click="check"><RefreshCw :size="16"/>测试已保存连接</VBtn>
      <VBtn v-if="original&&selected!=='env'" color="error" variant="text" type="button" :disabled="busy" @click="remove"><Trash2 :size="16"/>删除连接</VBtn>
     </ActionBar>
    </form>
   </template>
  </ListDetail>
 </section>
 <section v-show="section==='routing'" class="routing-layout" aria-label="分场景路由管理">
  <SectionPanel compact title="应用范围" description="角色绑定优先于全局设置。已有去信不会因切换目标而转发。">
   <fieldset :disabled="busy"><ConfigRow label="应用范围" control-id="route-scope"><select id="route-scope" v-model="scope" @change="routeChoice"><option value="default">全局默认</option><option v-for="p in people" :key="p.id" :value="'person:'+p.id">{{p.name}}（世界 #{{p.world}}，笔友 #{{p.id}}）</option></select></ConfigRow></fieldset>
  </SectionPanel>
  <SectionPanel compact title="对话与角色决策" description="负责普通回信和自主笔友的判断。未设全局时使用启动环境。">
   <fieldset :disabled="busy"><ConfigRow label="使用配置" control-id="route-conversation" :hint="'当前生效 · '+activeConversation"><select id="route-conversation" v-model="binding"><option v-if="scope!=='default'" value="inherit">跟随全局默认</option><option value="none">暂停新信</option><option v-for="p in providers" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}} · {{p.configured?'可用':'未配置'}}</option></select></ConfigRow></fieldset>
   <template #actions><VBtn color="primary" variant="tonal" type="button" :disabled="busy" @click="bind">保存投递目标</VBtn></template>
  </SectionPanel>
  <SectionPanel compact title="记忆整理" description="独立模型接收本次原信、回信或行动和相关旧记忆。每封最多额外调用一次，单独计费。失败不影响已保存的回信。">
   <fieldset :disabled="busy"><ConfigRow label="记忆模型" control-id="route-memory" :hint="'当前生效 · '+activeMemory"><select id="route-memory" v-model="memoryChoice"><option v-if="scope!=='default'" value="inherit">跟随全局记忆设置</option><option value="off">默认处理（自主模式由角色整理）</option><option v-for="p in providers.filter(x=>x.configured)" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}}</option></select></ConfigRow></fieldset>
   <template #actions><VBtn color="primary" variant="tonal" type="button" :disabled="busy||!memoryTarget&&!['inherit','off'].includes(memoryChoice)" @click="saveMemory">保存记忆模型</VBtn></template>
  </SectionPanel>
  <SectionPanel compact title="历史信件复盘" description="指导模型全局独立设置，仅在主动复盘时调用。"><template #actions><VBtn variant="text" type="button" :disabled="busy" @click="emit('study')">选择指导模型 <ArrowRight :size="16"/></VBtn></template></SectionPanel>
 </section>
 </template>
 <VAlert v-if="notice||busy&&loaded" class="settings-notice" :color="failed?'error':'info'" variant="tonal" :icon="false" role="status">{{notice||'处理中…'}}</VAlert>
</section>
</template>
<style scoped>
.model-settings{max-width:1200px;min-width:0}
.source-head,.detail-head{display:flex;align-items:center;gap:12px;justify-content:space-between;padding:16px;flex-wrap:wrap}
.source-head{padding:0 4px 8px}.source-head h2,.detail-head h2{font-weight:700;font-size:16px}
.source-head small{font-size:12px;color:var(--muted)}
.source-controls,.plain-fields,fieldset{border:0;margin:0;padding:0;min-width:0}
.source-list{padding:0}
.source-row{width:100%;text-align:left;min-width:0;margin:4px 0}
.source-row :deep(.v-list-item-title){font-size:14px;font-weight:650;white-space:normal;overflow-wrap:anywhere}
.source-row :deep(.v-list-item-subtitle){font-size:12px;white-space:normal;overflow-wrap:anywhere}
.source-row :deep(.v-list-item__spacer){width:8px}
.source-icon{width:32px;height:32px;display:grid;place-items:center;border-radius:8px;color:var(--muted);background:var(--panel)}
.source-select{display:none;padding:0 4px 4px}
.detail-head{border-bottom:1px solid var(--line)}
.detail-head>div{min-width:140px;flex:1}
.detail-head p,.group-note{font-size:12px;overflow-wrap:anywhere}
.group-title{font-size:14px;font-weight:700;padding:16px 16px 4px}
.group-title.divided{border-top:1px solid var(--line);margin-top:8px}
.group-note{padding:12px 16px}
.settings-notice{margin-top:16px;overflow-wrap:anywhere}
.routing-layout{max-width:1000px}
@media(max-width:960px){.source-select{display:block}.source-list{display:none}}
</style>
