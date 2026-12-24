<script setup lang="ts">
import {ref, computed, onMounted, watch} from 'vue'
interface Provider {ref:string;name:string;model:string;base_url:string;revision:string;has_key:boolean;configured:boolean}
const props=defineProps<{api:(path:string,data?:object)=>Promise<any>;people:{id:number;name:string;world:number}[]}>()
const emit=defineEmits<{changed:[];close:[];study:[]}>()
const providers=ref<Provider[]>([]), bindings=ref<Record<string,string>>({}), selected=ref('new')
const form=ref({name:'',model:'',base_url:'',key:'',clear_key:false})
const busy=ref(false), notice=ref(''), scope=ref('default'), binding=ref('')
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
 const data=await props.api('settings');providers.value=data.providers;bindings.value=data.bindings;memory.value=data.memory;routeChoice()
}
async function run(fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;notice.value=''
 try{await fn()}catch(e){notice.value=String(e)}finally{busy.value=false}
}
async function save(){
 await run(async()=>{
  const p=original.value
  const r=await props.api('providers',{...form.value,ref:p?.ref??null,revision:p?.revision??null})
  form.value.key=''
  await refresh();select(r.ref);emit('changed');notice.value='已保存。请在下方按场景选择连接。'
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
<section class="model-settings">
 <div class="row"><h2>模型配置</h2><button type="button" @click="emit('close')">关闭</button></div>
 <p>密钥仅由服务端使用；界面保存的密钥存放在本机数据库中。内置快照不含密钥，请勿分享原始数据库。</p>
 <fieldset :disabled="busy"><legend>模型连接</legend>
 <label>选择配置<select :value="selected" @change="select(($event.target as HTMLSelectElement).value)"><option value="new">新增配置</option>
 <option v-for="p in providers" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}} · {{p.configured?'可用':'未配置'}}</option></select></label>
 <form @submit.prevent="save">
 <label>配置名称<input v-model.trim="form.name" maxlength="80" required :readonly="selected==='env'"/></label>
 <label>接口地址<input v-model.trim="form.base_url" type="url" maxlength="1000" required :readonly="selected==='env'"/></label>
 <label>模型名称<input v-model.trim="form.model" maxlength="80" required :readonly="selected==='env'"/></label>
 <template v-if="selected!=='env'">
 <label>新密钥<input v-model="form.key" type="password" maxlength="2048" autocomplete="new-password" :placeholder="original?.has_key?'已设置（不显示原值）':'未设置'"/></label>
 <p v-if="original && original.base_url!==form.base_url">地址已改变，旧密钥不会转移；请填写新密钥。</p>
 <label v-else-if="original?.has_key"><input type="checkbox" v-model="form.clear_key"/> 清除已有密钥</label>
 <button type="submit">保存连接</button> <button v-if="original" type="button" @click="remove">删除连接</button>
 </template>
 <p v-else>启动环境是只读配置。修改环境变量后重启；也可以新增独立配置。</p>
 </form>
 <button v-if="original?.configured" type="button" @click="check">测试已保存连接</button>
 </fieldset>
 <fieldset :disabled="busy"><legend>按场景选择模型</legend>
 <p>角色绑定优先于全局设置；未设全局时使用启动环境。已有去信不会因切换目标而转发。</p>
 <label>应用范围<select v-model="scope" @change="routeChoice"><option value="default">全局默认</option>
 <option v-for="p in people" :key="p.id" :value="'person:'+p.id">{{p.name}}（世界 #{{p.world}}，笔友 #{{p.id}}）</option></select></label>
 <h3>对话与角色决策</h3>
 <label>使用配置<select v-model="binding"><option v-if="scope!=='default'" value="inherit">跟随全局默认</option><option value="none">暂停新信</option>
 <option v-for="p in providers" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}} · {{p.configured?'可用':'未配置'}}</option></select></label>
 <button type="button" @click="bind">保存投递目标</button>
 <h3>记忆整理</h3>
 <p>当前生效 · {{activeMemory}}</p>
 <label>记忆模型<select v-model="memoryChoice">
 <option v-if="scope!=='default'" value="inherit">跟随全局记忆设置</option>
 <option value="off">默认处理（自主模式由角色整理）</option>
 <option v-for="p in providers.filter(x=>x.configured)" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}}</option>
 </select></label>
 <p>独立模型在普通与自主来信处理成功后接收本次原信、回信或行动和相关旧记忆。每封最多额外调用一次，单独计费。失败不影响已保存的回信。</p>
 <button type="button" :disabled="!memoryTarget&&!['inherit','off'].includes(memoryChoice)" @click="saveMemory">保存记忆模型</button>
 </fieldset>
 <fieldset :disabled="busy"><legend>历史信件复盘</legend>
 <p>指导模型全局独立设置，仅在主动复盘时调用。</p>
 <button type="button" @click="emit('study')">选择指导模型</button>
 </fieldset>
 <p v-if="notice" role="status">{{notice}}</p>
</section>
</template>
<style scoped>
h3{font-size:1rem;margin:1rem 0 .35rem}fieldset{border:1px solid var(--line);padding:1rem;margin:1rem 0}label{display:block;margin:.5rem 0}select,input:not([type=checkbox]){width:100%}button{padding:.35rem .65rem;border:1px solid var(--line);border-radius:.4rem}.model-settings{max-width:100%}
</style>
