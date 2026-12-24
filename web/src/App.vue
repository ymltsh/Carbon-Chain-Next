<script setup lang="ts">
import {ref, computed, nextTick, watch, onMounted, onUnmounted} from 'vue'
import {Orbit, Plus, Mail, Feather, Globe2, Settings, Sun, Moon, ChevronDown, ArrowLeft, ArrowRight, Inbox, BookOpen, CircleCheck, Dot, PenLine, Users, Check, RefreshCw} from 'lucide-vue-next'
import LetterStudy from './LetterStudy.vue'
import AutonomySettings from './AutonomySettings.vue'
import ModelSettings from './ModelSettings.vue'
import RuntimeSettings from './RuntimeSettings.vue'
import CreativeImport from './CreativeImport.vue'
import Welcome from './Welcome.vue'
import SettingsHub from './SettingsHub.vue'
import {changeDraft} from './drafts'
import {useMailbox, failureText, type World, type Person, type Summary} from './useMailbox'
import {useAppearance, useReadState} from './appearance'
const {catalog,world,person,busy,error,ready,worlds,current,people,pal,letters,active,offset,total,pageSize,meta,reading,
 draft,locked,mailboxWarning,selected,canSend,loadingList,updateCatalog,reroute,api,run,choose,switchWorld,selectLetter,flip,refresh,sendDraft,initialize,label}=useMailbox()
const editor=ref<HTMLDialogElement>(),mode=ref(''),name=ref(''),notes=ref(''),language=ref('大陆通用语'),render=ref('英语')
const identity=ref(''), editingWorld=ref<World>(), editingPal=ref<Person>()
const worldForm=computed(()=>mode.value==='新建世界'||mode.value==='编辑世界')
const existingForm=computed(()=>mode.value==='编辑世界'||mode.value==='编辑笔友')
let editSession=0
const study=ref<InstanceType<typeof LetterStudy>>(),studyEnabled=ref(false)
const configDialog=ref<HTMLDialogElement>(),showConfig=ref(false)
const runtimeDialog=ref<HTMLDialogElement>(),showRuntime=ref(false)
const creativeDialog=ref<HTMLDialogElement>(),showCreative=ref(false)
const autoDialog=ref<HTMLDialogElement>(),showAuto=ref(false)
const settings=ref<InstanceType<typeof SettingsHub>>(),settingsButton=ref<HTMLButtonElement>()
async function imported(id:number){await updateCatalog();choose(id)}
const {dark,toggleTheme}=useAppearance()
const introDismissed=ref(false)
const addressOpen=ref(false), mobilePane=ref<'list'|'reader'>('list')
const compact=ref(false)
let screen:MediaQueryList|undefined
const resized=()=>{compact.value=!!screen?.matches}
onMounted(()=>{screen=window.matchMedia('(max-width: 760px)');resized();screen.addEventListener('change',resized)})
onUnmounted(()=>screen?.removeEventListener('change',resized))
const {isUnread, unreadCount}=useReadState(catalog,person,letters,selected,computed(()=>!compact.value||mobilePane.value==='reader'))
watch(person,()=>{mobilePane.value='list';addressOpen.value=false})
function openLetter(l:Summary){selectLetter(l);mobilePane.value='reader';if(compact.value)void nextTick(()=>document.getElementById('letter-reader')?.focus())}
function backToList(){mobilePane.value='list';void nextTick(()=>document.getElementById('letter-list')?.focus())}
const delayText=computed(()=>catalog.value.delay>=3600?Math.round(catalog.value.delay/3600*10)/10+' 小时':catalog.value.delay>=60?Math.round(catalog.value.delay/60*10)/10+' 分钟':catalog.value.delay+' 秒')
function openSettings(kind:string){
 if(kind==='models'){showConfig.value=true;configDialog.value?.showModal()}
 else if(kind==='runtime'){showRuntime.value=true;runtimeDialog.value?.showModal()}
 else if(kind==='creative'){showCreative.value=true;creativeDialog.value?.showModal()}
 else if(kind==='autonomy'){showAuto.value=true;autoDialog.value?.showModal()}
 else if(kind==='study')study.value?.settings()
}
function closePanel(kind:string){
 if(kind==='models')showConfig.value=false
 if(kind==='runtime')showRuntime.value=false
 if(kind==='creative')showCreative.value=false
 if(kind==='autonomy')showAuto.value=false
 void nextTick(()=>{if(!document.querySelector('dialog[open]'))settingsButton.value?.focus()})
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
   if(await sendDraft()&&mode.value==='写信'){editor.value?.close();mobilePane.value='reader'}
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
</script>
<template>
 <a class="skip-link" href="#workbench">跳至通信工作台</a>
 <header class="app-header">
  <div class="brand"><span class="brand-mark"><Orbit :size="25" :stroke-width="1.8"/></span><div><span class="brand-name">Carbon Chain <em>Next</em></span><small>跨世界私人邮局</small></div></div>
  <div class="header-tools">
   <span v-if="ready" class="network-status"><span class="status-dot" :class="{available:pal?canSend:catalog.configured}"></span>{{locked?'信箱变更':(pal?canSend:catalog.configured)?'邮局就绪':'未配置回信模型'}}</span>
   <button type="button" class="icon-button" :aria-label="dark?'切换浅色主题':'切换深色主题'" :title="dark?'切换浅色主题':'切换深色主题'" @click="toggleTheme"><Sun v-if="dark" :size="21"/><Moon v-else :size="21"/></button>
   <button ref="settingsButton" type="button" aria-label="设置" class="settings-button" v-if="ready" @click="settings?.open()"><Settings :size="19"/><span>设置</span></button>
  </div>
 </header>
 <div class="layout">
  <aside class="address-book" aria-label="通讯录" :class="{'address-open':addressOpen||!pal}">
   <button class="mobile-address-toggle" type="button" :aria-expanded="addressOpen||!pal" aria-controls="address-content" @click="addressOpen=!addressOpen"><Users :size="19"/> 通讯录 <span>{{pal?.name||'选择笔友'}}</span><ChevronDown :size="17"/></button>
   <div id="address-content" class="address-content">
    <div class="aside-title"><span class="eyebrow">ADDRESS BOOK</span><h2>通讯录</h2></div>
    <div class="section-heading"><span>我的世界</span><button class="icon-button small" type="button" title="新建世界" aria-label="新建世界" :disabled="!ready||locked" @click="edit('新建世界')"><Plus :size="20"/></button></div>
    <label v-if="current" class="world-select"><Globe2 :size="18"/><select aria-label="选择世界" :value="world" @change="switchWorld(Number(($event.target as HTMLSelectElement).value))"><option v-for="w in worlds" :key="w.id" :value="w.id">{{w.name}}</option></select></label>
    <button v-else class="outline full" :disabled="!ready||locked" @click="edit('新建世界')"><Plus :size="16"/>添加第一个世界</button>
    <button v-if="current" class="quiet" @click="edit('编辑世界')">编辑世界</button>
    <div v-if="current" class="section-heading contacts-heading"><span>通信笔友 <small>{{people.length}}</small></span><button class="icon-button small" title="添加笔友" aria-label="添加笔友" :disabled="locked" @click="edit('添加笔友')"><Plus :size="20"/></button></div>
    <div v-if="current" class="pal-list">
     <button class="pal" v-for="p in people" :key="p.id" :class="{on:person===p.id}" :aria-current="person===p.id?'true':undefined" :aria-label="p.name" @click="choose(p.id)">
      <span class="avatar">{{p.name.slice(0,1).toUpperCase()}}</span><span class="pal-name">{{p.name}}</span><Check v-if="person===p.id" :size="17" aria-hidden="true"/>
     </button>
     <p v-if="!people.length" class="sidebar-empty">这里还没有笔友。把一位角色写进世界吧。</p>
    </div>
   </div>
   <div class="aside-foot"><Inbox :size="17"/><span>你的信，只属于你的邮局。</span></div>
  </aside>
  <main id="workbench" tabindex="-1">
   <p v-if="locked" role="alert" class="banner danger">{{mailboxWarning}}</p>
   <p v-else-if="error" role="alert" class="banner danger">{{error}}</p>
   <section v-if="!ready" class="initial-state" :aria-busy="busy">
    <Mail :size="42" stroke-width="1.3"/><h1>{{busy?'正在打开邮局…':'邮局暂未连接'}}</h1><p>{{busy?'正在读取本机信箱。':'请检查服务是否已启动，当前浏览器草稿不会因此消失。'}}</p><button v-if="!busy" class="primary" @click="initialize"><RefreshCw :size="18"/>重试连接</button>
   </section>
   <Welcome v-else-if="!pal&&!introDismissed" :world-name="current?.name||''" person-name="" :configured="catalog.configured" @create-world="edit('新建世界')" @create-person="edit('添加笔友')" @configure="openSettings('models')" @write="edit('写信')" @dismiss="introDismissed=true"/>
   <section v-else-if="!pal" class="initial-state"><Mail :size="40"/><h1>{{current?'还没有笔友':'空信箱'}}</h1><p>你可以随时从通讯录建立世界与笔友。</p><button class="primary" @click="edit(current?'添加笔友':'新建世界')">{{current?'添加笔友':'新建世界'}}</button><button class="quiet" @click="introDismissed=false">查看开始指南</button></section>
   <template v-else>
    <section class="workbench-head">
     <div class="heading-main"><div class="eyebrow path"><Globe2 :size="15"/>{{current?.name}} <span> / </span> 通信笔友</div><h1>{{pal.name}}</h1><p>{{current?.language}} · {{current?.render}} <span class="separator">·</span> 单程 {{delayText}}</p></div>
     <div class="workbench-actions"><button type="button" class="outline" @click="edit('编辑笔友')">编辑笔友</button><button type="button" class="primary write-btn" @click="edit('写信')"><Feather :size="18"/>{{draft?.body?'继续写信':'写信'}}</button></div>
    </section>
    <div v-if="!canSend" class="banner info"><span><b>尚未选择投递模型。</b> 可以继续写草稿，配置好连接后再寄出。</span><button class="quiet" type="button" @click="openSettings('models')">配置连接 <ArrowRight :size="16"/></button></div>
    <div v-if="loadingList&&!letters.length&&!meta" class="initial-state" role="status" aria-live="polite">正在整理信件…</div>
    <div class="mailbox-grid" v-else-if="letters.length||meta" :data-mobile-pane="mobilePane">
     <nav class="letter-list" id="letter-list" tabindex="-1" aria-label="往来信件">
      <div class="list-header"><div><h2>往来信件</h2><small>共 {{total}} 封 · 本页 {{unreadCount}} 封未读</small></div><button class="icon-button small" title="刷新信件" aria-label="刷新信件" @click="run(()=>refresh())" :disabled="busy||locked"><RefreshCw :size="18"/></button></div>
      <button class="letter-row" v-for="l in letters" :key="l.id" :class="{on:l.id===active,unread:isUnread(l)}" :aria-current="l.id===active?'true':undefined" @click="openLetter(l)">
       <span class="letter-glyph" :class="{incoming:l.status==='incoming'}"><Mail v-if="l.status==='incoming'" :size="19"/><PenLine v-else :size="18"/></span>
       <span class="letter-row-text"><span class="letter-row-meta"><span>{{label(l)}}</span><time>{{new Date(l.sent*1000).toLocaleDateString('zh-CN')}}</time></span><strong>{{l.preview}}</strong><span class="unread-label" v-if="isUnread(l)">未读</span></span>
       <Check class="row-check" v-if="l.id===active" :size="16" aria-hidden="true"/>
      </button>
      <div v-if="total>pageSize" class="pagination"><button type="button" :disabled="offset===0" @click="run(()=>flip(-1))">上一页</button><small>{{Math.floor(offset/pageSize)+1}} / {{Math.ceil(total/pageSize)}}</small><button type="button" :disabled="offset+pageSize>=total" @click="run(()=>flip(1))">下一页</button></div>
     </nav>
     <article class="reader" id="letter-reader" tabindex="-1" :aria-busy="!selected">
      <button type="button" class="back-list outline" @click="backToList"><ArrowLeft :size="18"/>返回信件列表</button>
      <template v-if="selected"><div class="reader-head"><div class="reader-address"><span class="eyebrow">{{selected.status==='incoming'?'来自另一个世界':'寄往另一个世界'}}</span><h2>{{selected.status==='incoming'?pal.name:'我'}}</h2><small>{{new Date(selected.sent*1000).toLocaleString('zh-CN',{hour12:false})}}</small></div><span class="reader-stamp" aria-hidden="true"><Orbit :size="30" stroke-width="1.2"/><span>CCN · POST</span></span></div>
      <div class="letter-status"><span class="status-pill">{{label(selected)}}</span></div>
      <p class="letter-body">{{selected.body}}</p><p v-if="selected.failure" class="banner danger">{{failureText[selected.failure]||'投递未完成，请检查连接。'}}</p>
      <div class="letter-actions"><button class="primary" v-if="selected.needs_route" :disabled="busy||locked||!canSend" @click="run(reroute)">选择当前模型重新投递</button><button class="primary" v-else-if="selected.status==='failed'" :disabled="busy||locked" @click="run(async()=>{await api('retry/'+selected?.id,{});await refresh()})">重试生成回信</button>
       <button class="outline" v-if="studyEnabled && selected.request && !selected.reply_to" type="button" @click="study?.review(person,selected.id,selected.body)"><BookOpen :size="18"/>复盘这封信</button>
       <button class="outline" type="button" v-if="selected.status==='incoming'" @click="edit('写信')"><Feather :size="17"/>给笔友回信</button>
      </div></template>
      <div v-else class="reading-empty" role="status"><Mail :size="36" stroke-width="1.3"/><p>{{meta?'正在读取信件正文……':'选择一封信开始阅读。'}}</p></div>
     </article>
    </div>
    <Welcome v-else :world-name="current?.name||''" :person-name="pal.name" :configured="canSend" @create-world="edit('新建世界')" @create-person="edit('添加笔友')" @configure="openSettings('models')" @write="edit('写信')"/>
   </template>
  </main>
 </div>
 <dialog class="editor-dialog" ref="editor" aria-labelledby="editor-title"><form @submit.prevent="submit">
  <div class="dialog-head"><div><span class="eyebrow">{{mode==='写信'?'书信 · 草稿':'通讯录'}}</span><h2 id="editor-title">{{mode==='写信'?'致 '+pal?.name:mode}}</h2></div></div>
  <template v-if="mode!=='写信'">
   <label>名称<input required maxlength="80" v-model.trim="name"/></label>
   <div v-if="worldForm" class="field-grid"><label>世界内语言<input required maxlength="80" v-model.trim="language"/></label><label>实际书写语言<input required maxlength="80" v-model.trim="render"/></label></div>
   <label>{{worldForm?'世界背景':'人物设定'}}<textarea required :maxlength="worldForm?12000:24000" v-model.trim="notes" rows="5"/></label>
   <label v-if="worldForm">我在此世界的公开身份（可选）<textarea maxlength="12000" v-model="identity" rows="2"/></label>
   <p v-if="existingForm" class="hint">修改将用于尚未开始生成的回信。已寄原文与已生成回信保持不变。</p>
  </template>
  <textarea v-else-if="draft" class="compose-body" aria-label="正文" placeholder="见字如面……" required maxlength="12000" rows="11" :value="draft.body" @input="changeDraft(draft,($event.target as HTMLTextAreaElement).value)"/>
  <p v-if="locked" role="alert">{{mailboxWarning}}</p>
  <p v-else-if="error" role="alert">{{error}}</p>
  <p v-if="mode==='写信' && draft?.notice" role="alert">{{draft.notice}}</p>
  <p v-else-if="mode==='写信' && draft?.stored" class="hint" role="status">此草稿已保存在当前浏览器。</p>
  <p class="hint" v-if="mode==='写信'&&!canSend">请在「模型配置」为这位笔友选择可用的投递目标。</p>
  <div class="dialog-actions"><small v-if="mode==='写信' && draft">{{draft.body.length}} / 12000</small><button class="outline" type="button" @click="editor?.close()">{{mode==='写信'?'稍后再写':'取消'}}</button>
   <button type="submit" class="primary" :disabled="busy||locked||(mode==='写信'&&!canSend)">{{mode==='写信'?'寄出信件':'保存'}}</button></div>
 </form></dialog>
 <SettingsHub ref="settings" :world-name="current?.name||''" :person-name="pal?.name||''" @open="openSettings"/>
 <dialog class="panel-dialog" ref="configDialog" aria-label="模型配置" @close="closePanel('models')"><ModelSettings v-if="showConfig" :api="api" :people="catalog.people" @close="configDialog?.close()" @changed="run(updateCatalog)" @study="configDialog?.close();study?.settings()"/></dialog>
 <dialog class="panel-dialog" ref="runtimeDialog" aria-label="服务设置与备份" @close="closePanel('runtime')"><RuntimeSettings v-if="showRuntime" :api="api" @close="runtimeDialog?.close()"/></dialog>
 <dialog class="panel-dialog" ref="creativeDialog" aria-label="创作资源" @close="closePanel('creative')"><CreativeImport v-if="showCreative" :api="api" :world="world" :person="person" :world-name="current?.name||''" :person-name="pal?.name||''" @changed="imported" @close="creativeDialog?.close()"/></dialog>
 <LetterStudy v-if="ready" ref="study" :api="api" @available="studyEnabled=$event"/>
 <dialog class="panel-dialog" ref="autoDialog" aria-label="自主笔友" @close="closePanel('autonomy')"><AutonomySettings v-if="showAuto&&pal" :key="person" :api="api" :person="person" :name="pal.name" @close="autoDialog?.close()"/></dialog>
</template>
