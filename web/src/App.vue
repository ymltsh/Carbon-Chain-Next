<script setup lang="ts">
import {ref, computed, nextTick, watch, onMounted, onUnmounted} from 'vue'
import {Orbit, Plus, Mail, Feather, Globe2, Sun, Moon, ChevronDown, ArrowLeft, ArrowRight, BookOpen, PenLine, Users, Check, RefreshCw, Menu} from 'lucide-vue-next'
import LetterStudy from './LetterStudy.vue'
import StudySettings from './StudySettings.vue'
import AutonomySettings from './AutonomySettings.vue'
import ModelSettings from './ModelSettings.vue'
import RuntimeSettings from './RuntimeSettings.vue'
import CreativeImport from './CreativeImport.vue'
import Welcome from './Welcome.vue'
import WorkspaceNavigation from './WorkspaceNavigation.vue'
import {decodeRoute,encodeRoute,routeSection,type Page,type Location} from './workspaceRoute'
import {changeDraft} from './drafts'
import {useMailbox, failureText, type World, type Person, type Summary} from './useMailbox'
import {useAppearance, useReadState} from './appearance'
const {catalog,world,person,busy,error,ready,worlds,current,people,pal,letters,active,offset,total,pageSize,meta,reading,
 draft,locked,mailboxWarning,selected,canSend,loadingList,updateCatalog,reroute,api,run,choose:chooseMailbox,switchWorld:switchMailboxWorld,selectLetter,flip,refresh,sendDraft,initialize,label}=useMailbox()
const editor=ref<HTMLDialogElement>(),mode=ref(''),name=ref(''),notes=ref(''),language=ref('大陆通用语'),render=ref('英语')
const identity=ref(''), editingWorld=ref<World>(), editingPal=ref<Person>()
const worldForm=computed(()=>mode.value==='新建世界'||mode.value==='编辑世界')
const existingForm=computed(()=>mode.value==='编辑世界'||mode.value==='编辑笔友')
let editSession=0
const study=ref<InstanceType<typeof LetterStudy>>(),studyEnabled=ref(false)
let studyEpoch=0
function setStudyAvailable(enabled:boolean){studyEpoch++;studyEnabled.value=enabled}
async function loadStudyAvailable(){const token=++studyEpoch;try{const result=await api('study/state');if(token===studyEpoch&&!locked.value)studyEnabled.value=result.enabled}catch{}}
const page=ref<Page>('mail'), section=ref(''), navOpen=ref(false), routeReady=ref(false), routeWarning=ref('')
const navButton=ref<HTMLButtonElement>()
async function writeAwareApi(path:string,data?:object){
 const result=await api(path,data)
 if(path==='study/settings'&&data)setStudyAvailable(!!result.enabled)
 if(data&&(path==='providers'||path==='bindings'||path==='creative/apply'||/^providers\/[^/]+\/delete$/.test(path)))void updateCatalog().catch(()=>{})
 return result
}
async function imported(id:number){
 const from=page.value,scope=world.value,previous=person.value;await updateCatalog()
 if(!locked.value&&page.value===from&&world.value===scope&&person.value===previous){choose(id);navigate('mail')}
}
const {dark,toggleTheme}=useAppearance()
const introDismissed=ref(false)
const addressOpen=ref(false), mobilePane=ref<'list'|'reader'>('list')
const compact=ref(false)
let screen:MediaQueryList|undefined
const resized=()=>{compact.value=!!screen?.matches;if(!compact.value)navOpen.value=false}
onMounted(()=>{screen=window.matchMedia('(max-width: 760px)');resized();screen.addEventListener('change',resized)})
onUnmounted(()=>screen?.removeEventListener('change',resized))
const {isUnread, unreadCount}=useReadState(catalog,person,letters,selected,computed(()=>page.value==='mail'&&(!compact.value||mobilePane.value==='reader')))
watch(person,()=>{addressOpen.value=false})
function snapshot(p=page.value, sub=section.value):Location{return {page:p,section:sub,box:catalog.value.mailbox,world:world.value,person:person.value,letter:active.value,offset:offset.value,reader:mobilePane.value==='reader'}}
function href(p:Page){return encodeRoute(snapshot(p,p===page.value?section.value:routeSection(p)))}
function writeRoute(replace=false){
 if(!routeReady.value||locked.value)return
 const hash=encodeRoute(snapshot())
 if(hash!==location.hash)history[replace?'replaceState':'pushState'](null,'',hash)
}
function toggleNav(){if(navOpen.value){closeNav();return}navOpen.value=true;void nextTick(()=>document.querySelector<HTMLElement>("#app-navigation a")?.focus())}
function closeNav(){navOpen.value=false;void nextTick(()=>navButton.value?.focus())}
function focusWork(){void nextTick(()=>document.getElementById('workbench')?.focus({preventScroll:true}))}
function navigate(p:Page,sub=routeSection(p)){
 if(page.value===p&&section.value===sub){if(navOpen.value)closeNav();return}
 page.value=p;section.value=sub;navOpen.value=false;routeWarning.value=''
 editor.value?.close();++editSession;study.value?.dismiss()
 writeRoute();window.scrollTo(0,0);focusWork()
}
function choose(id:number){if(locked.value)return;routeWarning.value='';mobilePane.value='list';chooseMailbox(id);writeRoute()}
function switchWorld(id:number){if(locked.value)return;routeWarning.value='';mobilePane.value='list';switchMailboxWorld(id);writeRoute()}
function applyRoute(){
 if(!ready.value||locked.value)return
 const r=decodeRoute(location.hash),same=r.box===catalog.value.mailbox
 page.value=r.page;section.value=r.section;navOpen.value=false;routeWarning.value=''
 if(r.box&&!same){
  // A URL from a replaced mailbox must never silently select equal numeric IDs.
  world.value=0;chooseMailbox(0);mobilePane.value='list'
  routeWarning.value='此链接属于另一个信箱。请重新选择当前信箱的世界和笔友。'
 }else if(same){
  const w=worlds.value.find(x=>x.id===r.world),p=catalog.value.people.find(x=>x.id===r.person&&x.world===w?.id)
  const wid=w?.id||0,pid=p?.id||0
  const l=pid?r.letter:0,o=pid?r.offset:0
  if(world.value!==wid||person.value!==pid||active.value!==l||offset.value!==o){
   world.value=wid;chooseMailbox(pid,{offset:o,active:l})
  }
  mobilePane.value=r.reader&&!!pid?'reader':'list'
  if(r.world!==wid||r.person!==pid)routeWarning.value='此链接的世界或笔友不存在，请重新选择。'
 }
 // With no mailbox identity, ignore all numeric IDs. Initialize default selection.
 routeReady.value=true;writeRoute(true)
}
watch(ready,v=>{if(v){applyRoute();void loadStudyAvailable()}},{flush:'post'})
watch([world,person,active,offset,mobilePane],()=>writeRoute(true),{flush:'post'})
function onHistory(){
 if(!routeReady.value)return
 editor.value?.close();++editSession;study.value?.dismiss();applyRoute();focusWork()
}
onMounted(()=>window.addEventListener('hashchange',onHistory))
onUnmounted(()=>window.removeEventListener('hashchange',onHistory))
function openLetter(l:Summary){selectLetter(l);mobilePane.value='reader';writeRoute();if(compact.value)void nextTick(()=>document.getElementById('letter-reader')?.focus())}
function backToList(){mobilePane.value='list';writeRoute();void nextTick(()=>document.getElementById('letter-list')?.focus())}
async function pageFlip(delta:number){await run(async()=>{const pending=flip(delta);writeRoute();await pending})}
const delayText=computed(()=>catalog.value.delay>=3600?Math.round(catalog.value.delay/3600*10)/10+' 小时':catalog.value.delay>=60?Math.round(catalog.value.delay/60*10)/10+' 分钟':catalog.value.delay+' 秒')
function openSettings(kind:Page){navigate(kind)}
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
   if(await sendDraft()&&mode.value==='写信'){editor.value?.close();if(page.value==='mail')mobilePane.value='reader'}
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
   if(before)await updateCatalog().catch(()=>{})
   throw e
  }
  await updateCatalog()
  if(session!==editSession)return
  if(world.value===wid && person.value===id && !before){
   if(isWorld)switchWorld(result.id);else choose(result.id)
  }
  editor.value?.close()
 })
}
</script>
<template>
 <a class="skip-link" :inert="navOpen" href="#workbench" @click.prevent="focusWork">跳至通信工作台</a>
 <header class="app-header" :inert="navOpen">
  <div class="brand"><button ref="navButton" class="icon-button nav-toggle" type="button" aria-label="打开导航" :aria-expanded="navOpen" aria-controls="app-navigation" @click="toggleNav"><Menu :size="21"/></button><span class="brand-mark"><Orbit :size="22" :stroke-width="1.8"/></span><span class="brand-name">Carbon Chain <em>Next</em></span></div>
  <div class="header-tools">
   <span v-if="ready" class="network-status"><span class="status-dot" :class="{available:pal?canSend:catalog.configured}"></span>{{locked?'信箱变更':(pal?canSend:catalog.configured)?'邮局就绪':'未配置回信模型'}}</span>
   <button type="button" class="icon-button" :aria-label="dark?'切换浅色主题':'切换深色主题'" :title="dark?'切换浅色主题':'切换深色主题'" @click="toggleTheme"><Sun v-if="dark" :size="21"/><Moon v-else :size="21"/></button>

  </div>
 </header>
 <div class="app-shell">
  <button v-if="navOpen" class="nav-scrim" tabindex="-1" aria-label="关闭导航遮罩" @click="closeNav"></button>
  <WorkspaceNavigation :inert="!ready" :page="page" :href="href" :mobile-open="navOpen" @navigate="navigate" @close="closeNav" @keydown.esc.stop="closeNav"/>
  <div class="layout" :inert="navOpen" :class="{'mail-layout':page==='mail','workspace-layout':page!=='mail'}">
  <aside v-if="page==='mail'" class="address-book" aria-label="通讯录" :class="{'address-open':addressOpen||!pal}">
   <button class="mobile-address-toggle" type="button" :aria-expanded="addressOpen||!pal" aria-controls="address-content" @click="addressOpen=!addressOpen"><Users :size="19"/> 通讯录 <span>{{pal?.name||'选择笔友'}}</span><ChevronDown :size="17"/></button>
   <div id="address-content" class="address-content">
    <div class="aside-title"><h2>通讯录</h2></div>
    <div class="section-heading"><span>我的世界</span><button class="icon-button small" type="button" title="新建世界" aria-label="新建世界" :disabled="!ready||locked" @click="edit('新建世界')"><Plus :size="20"/></button></div>
    <label v-if="worlds.length" class="world-select"><Globe2 :size="18"/><select aria-label="选择世界" :value="world" @change="switchWorld(Number(($event.target as HTMLSelectElement).value))"><option value="0" disabled>选择世界</option><option v-for="w in worlds" :key="w.id" :value="w.id">{{w.name}}</option></select></label>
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

  </aside>
  <main id="workbench" tabindex="-1" @keydown.esc="navOpen&&closeNav()">
   <p v-if="locked" role="alert" class="banner danger">{{mailboxWarning}}</p>
   <p v-else-if="error" role="alert" class="banner danger">{{error}}</p>
   <p v-if="routeWarning" role="status" class="banner info">{{routeWarning}}</p>
   <section v-if="!ready" class="initial-state" :aria-busy="busy">
    <Mail :size="42" stroke-width="1.3"/><h1>{{busy?'正在打开邮局…':'邮局暂未连接'}}</h1><p>{{busy?'正在读取本机信箱。':'请检查服务是否已启动，当前浏览器草稿不会因此消失。'}}</p><button v-if="!busy" class="primary" @click="initialize"><RefreshCw :size="18"/>重试连接</button>
   </section>
   <template v-else-if="page!=='mail'">
    <div class="workspace-page" :inert="locked">
     <button class="quiet workspace-return" @click="navigate('mail')"><ArrowLeft :size="17"/>返回信箱</button>
     <ModelSettings v-if="page==='models'" :api="writeAwareApi" :people="catalog.people" :section="section==='routing'?'routing':'connections'" @section="navigate('models',$event)" @close="navigate('mail')" @study="navigate('study')"/>
     <RuntimeSettings v-else-if="page==='runtime'" :api="api" :section="section==='backups'?'backups':'startup'" @section="navigate('runtime',$event)" @close="navigate('mail')"/>
     <StudySettings v-else-if="page==='study'" :api="writeAwareApi" @available="setStudyAvailable"/>
     <template v-else>
      <header class="workspace-title"><h1>{{page==='creative'?'创作资源':'自主笔友'}}</h1><p>{{page==='creative'?'管理当前世界的角色卡，以及当前笔友的世界书和预设。':'仅配置当前选中的笔友。查看计划和记录不会触发模型。'}}</p></header>
      <div class="workspace-card scope-bar">
       <label>世界<select aria-label="工作区世界" :value="world" @change="switchWorld(Number(($event.target as HTMLSelectElement).value))"><option value="0" disabled>选择世界</option><option v-for="w in worlds" :key="w.id" :value="w.id">{{w.name}}</option></select></label>
       <label>笔友<select aria-label="工作区笔友" :value="person" @change="choose(Number(($event.target as HTMLSelectElement).value))"><option value="0">请选择</option><option v-for="p in people" :key="p.id" :value="p.id">{{p.name}}</option></select></label>
      </div>
      <CreativeImport v-if="page==='creative'&&current" :key="catalog.mailbox+':'+world+':'+person" :api="writeAwareApi" :world="world" :person="person" :world-name="current.name" :person-name="pal?.name||''" @changed="imported"/>
      <AutonomySettings v-else-if="page==='autonomy'&&pal" :key="catalog.mailbox+':'+person" :api="api" :person="person" :name="pal.name" @close="navigate('mail')"/>
      <div v-else class="workspace-card simple-empty"><Users :size="28"/><p>{{page==='creative'?'请先选择或创建世界。':'请选择要管理的笔友。'}}</p><button class="outline" @click="navigate('mail')">打开通讯录</button></div>
     </template>
    </div>
   </template>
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
      <div v-if="total>pageSize" class="pagination"><button type="button" :disabled="offset===0" @click="pageFlip(-1)">上一页</button><small>{{Math.floor(offset/pageSize)+1}} / {{Math.ceil(total/pageSize)}}</small><button type="button" :disabled="offset+pageSize>=total" @click="pageFlip(1)">下一页</button></div>
     </nav>
     <article class="reader" id="letter-reader" tabindex="-1" :aria-busy="!selected">
      <button type="button" class="back-list outline" @click="backToList"><ArrowLeft :size="18"/>返回信件列表</button>
      <template v-if="selected"><div class="reader-head"><div class="reader-address"><span class="eyebrow">{{selected.status==='incoming'?'来信':'去信'}}</span><h2>{{selected.status==='incoming'?pal.name:'我'}}</h2><small>{{new Date(selected.sent*1000).toLocaleString('zh-CN',{hour12:false})}}</small></div></div>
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
 <LetterStudy v-if="ready" ref="study" :api="api" @available="setStudyAvailable"/>
</template>
