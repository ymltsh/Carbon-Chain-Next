<script setup lang="ts">
import {ref, computed, onMounted, onUnmounted} from 'vue'
import LetterStudy from './LetterStudy.vue'
import AutonomySettings from './AutonomySettings.vue'
import ModelSettings from './ModelSettings.vue'
import RuntimeSettings from './RuntimeSettings.vue'
import CreativeImport from './CreativeImport.vue'
import {loadDraft, changeDraft, acknowledge, type Draft} from './drafts'
import {Orbit, Plus, Mail, Feather, Globe2} from 'lucide-vue-next'
interface World {id:number; name:string;language:string;render:string;lore:string;identity:string}
interface Person {id:number;world:number;name:string;persona:string;configured:boolean}
interface Letter {id:number;request:string|null;reply_to:number|null;sent:number;due:number;body:string;status:string;failure:string|null;needs_route:boolean}
const catalog=ref<{mailbox:string;worlds:World[];people:Person[];configured:boolean;delay:number}>({mailbox:'',worlds:[],people:[],configured:false,delay:0})
const world=ref(0), person=ref(0), busy=ref(false), error=ref(''), ready=ref(false)
const worlds=computed(()=>catalog.value.worlds), current=computed(()=>worlds.value.find(w=>w.id===world.value))
const people=computed(()=>catalog.value.people.filter(p=>p.world===world.value))
const pal=computed(()=>people.value.find(p=>p.id===person.value))
type Summary=Omit<Letter,'body'>&{preview:string}
const letters=ref<Summary[]>([]), active=ref(0), offset=ref(0), total=ref(0), pageSize=ref(50)
const meta=ref<Summary>(), body=ref<{person:number;id:number;body:string}>()
let pageTag='',tagKey='',pendingPage='',pendingDetail='',detailSeq=0
const reading=computed(()=>body.value?.person===person.value&&body.value?.id===active.value?body.value.body:undefined)
const drafts=new Map<string,Draft>()
const draft=ref<Draft>(), locked=ref(false)
const mailboxWarning='此地址已切换信箱，已暂停提交。当前草稿仍可复制；准备好后刷新以打开新信箱。'
const selected=computed<Letter|undefined>(()=>meta.value&&reading.value!==undefined?{...meta.value,body:reading.value}:undefined)
const editor=ref<HTMLDialogElement>(),mode=ref(''),name=ref(''),notes=ref(''),language=ref('大陆通用语'),render=ref('英语')
const identity=ref(''), editingWorld=ref<World>(), editingPal=ref<Person>()
const worldForm=computed(()=>mode.value==='新建世界'||mode.value==='编辑世界')
const existingForm=computed(()=>mode.value==='编辑世界'||mode.value==='编辑笔友')
let editSession=0
const study=ref<InstanceType<typeof LetterStudy>>(),studyEnabled=ref(false)
const configDialog=ref<HTMLDialogElement>(),showConfig=ref(false)
const runtimeDialog=ref<HTMLDialogElement>(),showRuntime=ref(false)
const creativeDialog=ref<HTMLDialogElement>(),showCreative=ref(false)
async function imported(id:number){await updateCatalog();choose(id)}
const autoDialog=ref<HTMLDialogElement>(),showAuto=ref(false)
const canSend=computed(()=>!!pal.value?.configured)
async function updateCatalog(){catalog.value=await api('catalog');await refresh()}
async function reroute(){
 const letter=selected.value, id=person.value
 if(!letter||!letter.needs_route)return
 const cfg=await api('settings'), dest=cfg.bindings['person:'+id]??cfg.bindings.default??'env'
 const p=cfg.providers.find((item:{ref:string})=>item.ref===dest)
 if(!p?.configured)throw Error('请先选择可用的投递目标。')
 if(confirm('将这封原信和这位笔友可见的近期历史交给 '+p.name+'（'+p.model+'，'+p.base_url+'）生成回信？可能产生费用。')){
  await api('reroute/'+letter.id,{ref:p.ref,revision:p.revision});await refresh()
 }
}
const now=ref(Date.now()/1000)
async function api(path:string,data?:object,etag?:string){
 if(locked.value)throw Error(mailboxWarning)
 const headers:Record<string,string>={}
 if(catalog.value.mailbox)headers['X-Mailbox-ID']=catalog.value.mailbox
 if(data)headers['Content-Type']='application/json'
 if(etag)headers['If-None-Match']=etag
 const res=await fetch('/api/'+path,{headers,method:data?'POST':'GET',body:data?JSON.stringify(data):undefined})
 if(res.headers.get('X-Mailbox-Changed')==='1'){
  locked.value=true;seq++;throw Error(mailboxWarning)
 }
 if(res.status===304&&etag!==undefined)return null
 if(!res.ok){
  const problem=await res.json().catch(()=>null)
  throw Error(typeof problem?.detail==='string'?problem.detail:'请求失败（'+res.status+'），请检查输入和服务状态。')
 }
 const value=await res.json()
 if(path==='catalog' && catalog.value.mailbox && value.mailbox!==catalog.value.mailbox){
  locked.value=true;seq++;throw Error(mailboxWarning)
 }
 return etag===undefined?value:{...value,etag:res.headers.get('ETag')||''}
}
async function run(fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;error.value=''
 try{await fn()}catch(e){error.value=String(e)}finally{busy.value=false}
}
// Tab-local navigation metadata only; drafts are still stored independently.
function viewKey(id?:number){return 'inbox-view:'+catalog.value.mailbox+':'+(id??'current')}
function rememberView(){
 if(!person.value||locked.value)return
 try{sessionStorage.setItem(viewKey(person.value),JSON.stringify({offset:offset.value,active:active.value}));sessionStorage.setItem(viewKey(),String(person.value))}catch{}
}
function restoreView(id:number){
 try{
  const saved=JSON.parse(sessionStorage.getItem(viewKey(id))||'null')
  if(saved&&Number.isSafeInteger(saved.offset)&&saved.offset>=0&&saved.offset%50===0&&Number.isSafeInteger(saved.active)&&saved.active>=0){
   offset.value=saved.offset;active.value=saved.active
  }
 }catch{}
}
function choose(id:number){
 person.value=id;active.value=0;letters.value=[];meta.value=undefined;body.value=undefined
 offset.value=0;total.value=0;++seq;++detailSeq;pageTag=tagKey=pendingPage=pendingDetail=''
 if(id){restoreView(id);rememberView()}
 const key=catalog.value.mailbox+':'+id
 if(id){
  let entry=drafts.get(key)
  if(!entry){entry=loadDraft(catalog.value.mailbox,id);drafts.set(key,entry)}
  draft.value=entry
 }else{draft.value=undefined}
 if(id)void refresh().catch(()=>error.value='无法读取信件')
}
function switchWorld(id:number){world.value=id;choose(people.value[0]?.id||0)}
let seq=0
async function loadDetail(){
 const id=person.value,letter=active.value,key=id+':'+letter
 if(!id||!letter||locked.value||reading.value!==undefined||pendingDetail===key)return
 const token=++detailSeq;pendingDetail=key
 try{
  const result=await api('letters/'+id+'/'+letter)
  if(!locked.value&&token===detailSeq&&person.value===id&&active.value===letter)body.value={person:id,id:letter,body:result.body}
 }finally{if(token===detailSeq)pendingDetail=''}
}
function selectLetter(item:Summary){
 if(active.value!==item.id){active.value=item.id;body.value=undefined;++detailSeq;pendingDetail=''}
 meta.value=item;rememberView();void loadDetail().catch(()=>error.value='暂时无法读取信件正文')
}
async function flip(delta:number){
 const next=offset.value+delta*pageSize.value
 if(next<0||next>=total.value)return
 offset.value=next;rememberView();await refresh()
}
async function refresh(force=true){
 if(locked.value)return
 const id=person.value;if(!id){await api('catalog');return}
 const start=offset.value,selection=active.value,key=id+':'+start+':'+selection
 if(!force&&pendingPage)return
 const ticket=++seq;pendingPage=key
 try{
  const rows=await api('letters/'+id+'/page?offset='+start+(selection?'&selected='+selection:''),undefined,tagKey===key?pageTag:'')
  if(locked.value||person.value!==id||ticket!==seq||offset.value!==start||active.value!==selection)return
  if(rows){
   pageTag=rows.etag;tagKey=key
   letters.value=rows.rows;total.value=rows.total;pageSize.value=rows.size
   if(start>=rows.total&&start>0){offset.value=Math.max(0,Math.floor((rows.total-1)/pageSize.value)*pageSize.value);rememberView();await refresh();return}
   if(selection&&!rows.selected){active.value=0;meta.value=undefined;body.value=undefined;++detailSeq;pendingDetail=''}
   if(!active.value&&letters.value.length)selectLetter(letters.value[0])
   else if(selection){meta.value=rows.selected??undefined}
  }
  await loadDetail()
 }finally{if(ticket===seq)pendingPage=''}
}
function edit(kind:string){
 ++editSession;mode.value=kind;error.value=''
 editingWorld.value=kind==='编辑世界' && current.value?{...current.value}:undefined
 editingPal.value=kind==='编辑笔友' && pal.value?{...pal.value}:undefined
 name.value=editingWorld.value?.name??editingPal.value?.name??''
 notes.value=editingWorld.value?.lore??editingPal.value?.persona??''
 language.value=editingWorld.value?.language??'大陆通用语';render.value=editingWorld.value?.render??'英语'
 identity.value=editingWorld.value?.identity??''
 editor.value?.showModal()
}
async function submit(){
 await run(async()=>{
  const id=person.value,kind=mode.value
  if(kind==='写信'){
   const d=draft.value
   if(!canSend.value||locked.value||!d)return
   const sent={id:d.id,body:d.body}
   const result=await api('letters',{person:id,body:sent.body,request:sent.id})
   if(locked.value)return
   const cleared=acknowledge(d,sent)
   if(draft.value?.key===d.key && person.value===id){
    if(cleared && mode.value==='写信')editor.value?.close()
    active.value=result.id;meta.value=undefined;body.value=undefined;++detailSeq;pendingDetail=''
    offset.value=0;rememberView();await refresh()
   }
   return
  }
  const session=editSession, wid=world.value, isWorld=worldForm.value
  const before=isWorld?editingWorld.value:editingPal.value
  const value=isWorld?{name:name.value,lore:notes.value,language:language.value,render:render.value,identity:identity.value}
                     :{name:name.value,persona:notes.value,world:wid}
  const route=isWorld?'worlds':'people'
  let result
  try{result=await api(before?route+'/'+before.id:route,before?{before,value}:value)}
  catch(e){
   // Preserve the current form; reopening after a conflict uses fresh settings.
   if(before)await api('catalog').then(v=>catalog.value=v).catch(()=>{})
   throw e
  }
  catalog.value=await api('catalog')
  if(session!==editSession)return
  if(world.value===wid && person.value===id && !before){
   if(isWorld)switchWorld(result.id);else choose(result.id)
  }
  editor.value?.close()
 })
}
const failureText:Record<string,string>={
 invalid_decision:'自主判断格式无效，未安排后续操作。', autonomy_changed:'自主设置已变更，旧结果未写入。',
 autonomy_cancelled:'你取消了计划或关闭了自主模式。原信保留，可手动重试。', plan_coalesced:'积压计划已合并，这封信的计划未继续执行。可手动重试。',
 timeout:'模型请求超时。', connection:'模型连接失败。', credentials:'模型凭据未通过验证。',
 limit:'模型服务限额或限流。', empty:'模型未返回有效正文。', provider:'模型服务失败。',
 interrupted:'生成期间投递中断，无法确定服务商是否已处理。再次尝试可能产生第二次费用。'
}
function label(l:Summary){
 if(l.status==='incoming')return '来信'
 if(l.status==='no_reply')return '笔友未回信'
 if(l.status==='deferred')return '笔友暂缓回信'
 if(l.status==='waiting_budget')return '等待自主预算'
 if(l.status==='waiting_actor')return '自主生成暂停'
 if(l.needs_route||l.status==='paused_provider')return '等待选择投递目标'
 if(l.status==='generating')return '正在生成回信'
 if(l.status==='failed')return '回信生成失败'
 return l.due>now.value?'投递中':'已送达'
}
let timer:number
onMounted(()=>run(async()=>{
 catalog.value=await api('catalog');ready.value=true
 let saved=0;try{saved=Number(sessionStorage.getItem(viewKey()))}catch{}
 const remembered=catalog.value.people.find(p=>p.id===saved)
 if(remembered){world.value=remembered.world;choose(remembered.id)}else switchWorld(worlds.value[0]?.id||0)
 timer=window.setInterval(()=>{now.value=Date.now()/1000;void refresh(false).catch(()=>error.value='暂时无法收信')},2000)
}))
onUnmounted(()=>clearInterval(timer))
</script>
<template>
<header><Orbit :size="27"/><b>Carbon Chain <em>Next</em></b><small v-if="ready">{{(pal?canSend:catalog.configured)?'单程 '+catalog.delay+' 秒':'未配置回信模型'}}</small> <button v-if="ready" type="button" @click="showConfig=true;configDialog?.showModal()">模型配置</button> <button v-if="ready" type="button" @click="showRuntime=true;runtimeDialog?.showModal()">服务设置</button> <button v-if="ready&&current" @click="showCreative=true;creativeDialog?.showModal()">创作资源</button> <button v-if="ready" @click="study?.settings()">学习设置</button></header>
<div class="layout">
<aside>
 <div class="row"><span>我的世界</span><button aria-label="新建世界" @click="edit('新建世界')"><Plus/></button></div>
 <select v-if="current" :value="world" @change="switchWorld(Number(($event.target as HTMLSelectElement).value))"><option v-for="w in worlds" :key="w.id" :value="w.id">{{w.name}}</option></select>
 <button v-else @click="edit('新建世界')">添加第一个世界</button>
 <button v-if="current" @click="edit('编辑世界')">编辑世界</button>
 <div v-if="current" class="row"><span>通信笔友</span><button aria-label="添加笔友" @click="edit('添加笔友')"><Plus/></button></div>
 <button class="pal" v-for="p in people" :key="p.id" :class="{on:person===p.id}" @click="choose(p.id)"><Mail :size="17"/>{{p.name}}</button>
</aside>
<main>
 <p v-if="locked" role="alert">{{mailboxWarning}}</p>
 <p v-else-if="error" role="alert">{{error}}</p>
 <section v-if="ready&&!pal" class="welcome"><Globe2 :size="58" stroke-width="1.3"/>
 <h1>{{current?'谁会收到你的第一封信？':'给另一个世界写封信'}}</h1>
 <p>{{current?'给笔友取一个名字，写下对方的生活与性格。':'先为世界取名，再决定那里的人说什么语言。'}}</p>
 <v-btn @click="edit(current?'添加笔友':'新建世界')">{{current?'添加笔友':'新建世界'}}</v-btn></section>
 <template v-if="pal">
 <div class="row"><div><h1>{{pal.name}}</h1><small>{{current?.name}} / {{current?.language}} · {{current?.render}}</small></div>
 <button @click="edit('编辑笔友')">编辑笔友</button> <button aria-label="自主笔友" @click="showAuto=true;autoDialog?.showModal()">自主笔友</button>
 <v-btn @click="edit('写信')"><Feather :size="17"/>{{draft?.body?'继续写信':'写信'}}</v-btn></div>
 <div class="box" v-if="letters.length||meta"><nav><button v-for="l in letters" :key="l.id" :class="{on:l.id===active}" @click="selectLetter(l)">
 <small>{{label(l)}} · {{new Date(l.sent*1000).toLocaleDateString()}}</small><strong>{{l.preview}}</strong></button>
 <div v-if="total>pageSize" class="row"><button type="button" :disabled="offset===0" @click="run(()=>flip(-1))">上一页</button><small>{{Math.floor(offset/pageSize)+1}} / {{Math.ceil(total/pageSize)}}</small><button type="button" :disabled="offset+pageSize>=total" @click="run(()=>flip(1))">下一页</button></div>
 </nav>
 <article v-if="selected"><div class="row"><b>{{selected.status==='incoming'?pal.name:'我'}}</b><small>{{new Date(selected.sent*1000).toLocaleString()}}</small></div>
 <p>{{selected.body}}</p><p v-if="selected.failure" class="hint">{{failureText[selected.failure]}}</p><v-btn v-if="selected.needs_route" :disabled="busy||locked||!canSend" @click="run(reroute)">选择当前模型重新投递</v-btn><v-btn v-else-if="selected.status==='failed'" :disabled="busy||locked" @click="run(async()=>{await api('retry/'+selected?.id,{});await refresh()})">重试生成回信</v-btn>
 <button v-if="studyEnabled && selected.request && !selected.reply_to" type="button" @click="study?.review(person,selected.id,selected.body)">复盘这封信</button>
 </article><article v-else><p>正在读取信件正文……</p></article></div>
 <section v-else class="welcome"><Mail :size="42"/><h2>还没有往来信件</h2><p>写下今天最想和 {{pal.name}} 分享的一件事。</p></section>
 </template>
</main></div>
<dialog ref="editor"><form @submit.prevent="submit">
 <h2>{{mode==='写信'?'致 '+pal?.name:mode}}</h2>
 <template v-if="mode!=='写信'">
 <label>名称<input required maxlength="80" v-model.trim="name"/></label>
 <template v-if="worldForm"><label>世界内语言<input required maxlength="80" v-model.trim="language"/></label><label>实际书写语言<input required maxlength="80" v-model.trim="render"/></label></template>
 <label>{{worldForm?'世界背景':'人物设定'}}<textarea required :maxlength="worldForm?12000:24000" v-model.trim="notes" rows="5"/></label>
 <label v-if="worldForm">我在此世界的公开身份（可选）<textarea maxlength="12000" v-model="identity" rows="2"/></label>
 <p v-if="existingForm" class="hint">修改将用于尚未开始生成的回信。已寄原文与已生成回信保持不变。</p>
 </template>
 <textarea v-else-if="draft" aria-label="正文" placeholder="见字如面……" required maxlength="12000" rows="11" :value="draft.body" @input="changeDraft(draft,($event.target as HTMLTextAreaElement).value)"/>
 <p v-if="locked" role="alert">{{mailboxWarning}}</p>
 <p v-else-if="error" role="alert">{{error}}</p>
 <p v-if="mode==='写信' && draft?.notice" role="alert">{{draft.notice}}</p>
 <p v-else-if="mode==='写信' && draft?.stored" class="hint">此草稿已保存在当前浏览器。</p>
 <p class="hint" v-if="mode==='写信'&&!canSend">请在「模型配置」为这位笔友选择可用的投递目标。</p>
 <div class="row"><button type="button" @click="editor?.close()">{{mode==='写信'?'稍后再写':'取消'}}</button>
 <v-btn type="submit" :disabled="busy||locked||(mode==='写信'&&!canSend)">{{mode==='写信'?'寄出信件':'保存'}}</v-btn></div>
</form></dialog>
<dialog ref="configDialog" @close="showConfig=false"><ModelSettings v-if="showConfig" :api="api" :people="catalog.people" @close="configDialog?.close()" @changed="run(updateCatalog)" @study="configDialog?.close();study?.settings()"/></dialog>
<dialog ref="runtimeDialog" @close="showRuntime=false"><RuntimeSettings v-if="showRuntime" :api="api" @close="runtimeDialog?.close()"/></dialog>
<dialog ref="creativeDialog" @close="showCreative=false"><CreativeImport v-if="showCreative" :api="api" :world="world" :person="person" :world-name="current?.name||''" :person-name="pal?.name||''" @changed="imported" @close="creativeDialog?.close()"/></dialog>
<LetterStudy v-if="ready" ref="study" :api="api" @available="studyEnabled=$event"/>
<dialog ref="autoDialog" @close="showAuto=false"><AutonomySettings v-if="showAuto&&pal" :key="person" :api="api" :person="person" :name="pal.name" @close="autoDialog?.close()"/></dialog>
</template>
