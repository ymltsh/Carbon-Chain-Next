<script setup lang="ts">
import {ref,computed,nextTick,watch,onMounted,onUnmounted} from 'vue'
import MailSurface from './MailSurface.vue'
import ConsoleSurface from './ConsoleSurface.vue'
import LetterStudy from './LetterStudy.vue'
import DialogTitle from './ui/DialogTitle.vue'
import ActionBar from './ui/ActionBar.vue'
import {decodeRoute,encodeRoute,routeSection,type Page,type Location} from './workspaceRoute'
import {changeDraft} from './drafts'
import {useMailbox,type Summary} from './useMailbox'
import {useAppearance,useReadState} from './appearance'

const mailbox=useMailbox()
const {catalog,world,person,busy,error,ready,worlds,pal,letters,active,offset,draft,locked,mailboxWarning,selected,canSend,updateCatalog,api,run,choose:chooseMailbox,switchWorld:switchMailboxWorld,selectLetter,flip,sendDraft,initialize}=mailbox
const {dark,toggleTheme}=useAppearance()
const editor=ref<HTMLDialogElement>(),study=ref<InstanceType<typeof LetterStudy>>()
const initialRoute=decodeRoute(location.hash)
const studyEnabled=ref(false),page=ref<Page>(initialRoute.page),section=ref(initialRoute.section),routeReady=ref(false),routeWarning=ref(''),adminMessage=ref('')
const mobilePane=ref<'list'|'reader'>('list'),compact=ref(false)
// Management scope is its own pair. Selecting/importing/creating there never
// invokes chooseMailbox; only explicit openMailbox switches reading context.
const adminWorld=ref(0),adminPerson=ref(0),adminTouched=ref(false)
let screen:MediaQueryList|undefined,studyEpoch=0,scopeEpoch=0
const resized=()=>{compact.value=!!screen?.matches}
onMounted(()=>{screen=window.matchMedia('(max-width:760px)');resized();screen.addEventListener('change',resized)})
onUnmounted(()=>screen?.removeEventListener('change',resized))
const {isUnread,unreadCount}=useReadState(catalog,person,letters,selected,computed(()=>page.value==='mail'&&(!compact.value||mobilePane.value==='reader')))
function setStudyAvailable(enabled:boolean){studyEpoch++;studyEnabled.value=enabled}
async function loadStudyAvailable(){const token=++studyEpoch;try{const result=await api('study/state');if(token===studyEpoch&&!locked.value)studyEnabled.value=result.enabled}catch{}}

function snapshot(p=page.value,sub=section.value):Location{
 const w=adminTouched.value?adminWorld.value:world.value,pid=adminTouched.value?adminPerson.value:person.value
 return {page:p,section:sub,box:catalog.value.mailbox,world:world.value,person:person.value,letter:active.value,offset:offset.value,reader:mobilePane.value==='reader',adminWorld:w,adminPerson:pid}
}
function href(p:Page){return encodeRoute(snapshot(p,p===page.value?section.value:routeSection(p)))}
function writeRoute(replace=false){
 if(!routeReady.value||locked.value)return
 const hash=encodeRoute(snapshot())
 if(hash!==location.hash)history[replace?'replaceState':'pushState'](null,'',hash)
}
function focusWork(){void nextTick(()=>document.getElementById('workbench')?.focus({preventScroll:true}))}
function closeTemporary(){editor.value?.close();study.value?.dismiss()}
function validScope(wid:number,pid:number){
 const w=worlds.value.find(x=>x.id===wid),p=catalog.value.people.find(x=>x.id===pid&&x.world===w?.id)
 return {world:w?.id||0,person:p?.id||0}
}
function adoptAdmin(wid:number,pid:number){
 const s=validScope(wid,pid);adminWorld.value=s.world;adminPerson.value=s.person;adminTouched.value=true;scopeEpoch++
 return s
}
function selectAdminWorld(id:number){if(locked.value)return;routeWarning.value='';adminMessage.value='';adoptAdmin(id,0);writeRoute()}
function selectAdminPerson(id:number){if(locked.value)return;routeWarning.value='';adminMessage.value='';adoptAdmin(adminWorld.value,id);writeRoute()}
function navigate(p:Page,sub=routeSection(p)){
 if(page.value===p&&section.value===sub)return
 if(p!=='mail'&&!adminTouched.value)adoptAdmin(world.value,person.value)
 if(p!=='mail'&&page.value==='mail'&&(p==='people'||p==='models')&&(!adminWorld.value||!worlds.value.some(w=>w.id===adminWorld.value)))adoptAdmin(world.value,person.value)
 closeTemporary();scopeEpoch++
 page.value=p;section.value=sub;routeWarning.value='';adminMessage.value='';if(routeReady.value)writeRoute();else history.pushState(null,'',encodeRoute(snapshot()))
 window.scrollTo(0,0);focusWork()
}
function choose(id:number){
 if(locked.value||!catalog.value.people.some(p=>p.id===id&&p.world===world.value))return
 routeWarning.value='';mobilePane.value='list';if(person.value!==id)chooseMailbox(id);writeRoute()
}
function switchWorld(id:number){
 if(locked.value||!worlds.value.some(w=>w.id===id))return
 routeWarning.value='';mobilePane.value='list';if(world.value!==id)switchMailboxWorld(id);writeRoute()
}
function openMailbox(id:number){
 if(locked.value)return
 const p=catalog.value.people.find(x=>x.id===id&&x.world===adminWorld.value)
 if(!p)return
 if(person.value!==p.id||world.value!==p.world){world.value=p.world;mobilePane.value='list';chooseMailbox(p.id)}
 navigate('mail')
}
function applyRoute(){
 if(!ready.value||locked.value)return
 const r=decodeRoute(location.hash),same=r.box===catalog.value.mailbox
 page.value=r.page;section.value=r.section;routeWarning.value='';adminMessage.value='';scopeEpoch++
 if(r.box&&!same){
  world.value=0;chooseMailbox(0);mobilePane.value='list';adoptAdmin(0,0)
  routeWarning.value='此链接属于另一个信箱。请重新选择当前信箱的世界和笔友。'
 }else if(same){
  const s=validScope(r.world,r.person)
  const l=s.person?r.letter:0,o=s.person?r.offset:0
  if(world.value!==s.world||person.value!==s.person||active.value!==l||offset.value!==o){
   world.value=s.world;chooseMailbox(s.person,{offset:o,active:l})
  }
  mobilePane.value=r.reader&&!!s.person?'reader':'list'
  let invalid=s.world!==r.world||s.person!==r.person
  if(r.page!=='mail'){
   const a=adoptAdmin(r.adminWorld,r.adminPerson)
   invalid=invalid||a.world!==r.adminWorld||a.person!==r.adminPerson
  }
  if(invalid)routeWarning.value='此链接的世界或笔友不存在，请重新选择。'
 }else{
  // Unscoped/bare links never apply caller-supplied numeric IDs.
  if(r.page!=='mail')adoptAdmin(world.value,person.value)
 }
 routeReady.value=true;writeRoute(true)
}
watch(ready,v=>{if(v){applyRoute();void loadStudyAvailable()}},{flush:'post'})
watch([world,person,active,offset,mobilePane],()=>writeRoute(true),{flush:'post'})
function onHistory(){if(!routeReady.value)return;closeTemporary();applyRoute();focusWork()}
onMounted(()=>window.addEventListener('hashchange',onHistory))
onUnmounted(()=>window.removeEventListener('hashchange',onHistory))
function openLetter(l:Summary){selectLetter(l);mobilePane.value='reader';writeRoute();if(compact.value)void nextTick(()=>document.getElementById('letter-reader')?.focus())}
function backToList(){mobilePane.value='list';writeRoute();void nextTick(()=>document.getElementById('letter-list')?.focus())}
async function pageFlip(delta:number){await run(async()=>{const pending=flip(delta);writeRoute();await pending})}

// Successful management writes refresh metadata but do not change reading.
// Await the catalogue refresh for new scope IDs; errors remain actionable,
// never rewrite a different pen-pal's pending draft.
async function writeAwareApi(path:string,data?:object){
 const result=await api(path,data)
 if(path==='study/settings'&&data)setStudyAvailable(!!result.enabled)
 if(data&&(path==='providers'||path==='bindings'||path==='creative/apply'||/^providers\/[^/]+\/delete$/.test(path)||/^(worlds|people)(\/\d+)?$/.test(path)))await updateCatalog().catch(()=>{})
 return result
}
async function changed(s:{world:number;person:number}){
 const token=scopeEpoch,from=page.value
 await updateCatalog().catch(()=>{})
 if(!locked.value&&token===scopeEpoch&&page.value===from&&from==='people'){adoptAdmin(s.world,s.person);adminMessage.value='已保存设置。';writeRoute()}
}
async function imported(id:number){
 const token=scopeEpoch,scope=adminWorld.value
 await updateCatalog().catch(()=>{})
 if(!locked.value&&token===scopeEpoch&&page.value==='creative'&&adminWorld.value===scope&&catalog.value.people.some(p=>p.id===id&&p.world===scope)){
  adoptAdmin(scope,id);adminMessage.value='资源已导入当前管理范围。';writeRoute()
  // Keep the import workflow in the console. The user's reading selection is unchanged.
 }
}
function compose(){if(page.value!=='mail'||!pal.value)return;error.value='';editor.value?.showModal()}
async function submit(){
 await run(async()=>{if(await sendDraft()&&page.value==='mail'){editor.value?.close();mobilePane.value='reader'}})
}
function review(id:number,letter:number,body:string){if(page.value==='mail')study.value?.review(id,letter,body)}
</script>
<template>
 <v-app :theme="dark?'ccnDark':'ccnLight'">
 <MailSurface v-if="page==='mail'" :mailbox="mailbox" :dark="dark" :mobile-pane="mobilePane" :is-unread="isUnread" :unread-count="unreadCount" :study-enabled="studyEnabled" :route-warning="routeWarning" :href="href" @navigate="navigate" @toggle-theme="toggleTheme" @select-world="switchWorld" @select-person="choose" @open-letter="openLetter" @back="backToList" @flip="pageFlip" @compose="compose" @review="review"/>
 <ConsoleSurface v-else :page="page" :section="section" :href="href" :catalog="catalog" :world="adminWorld" :person="adminPerson" :api="writeAwareApi" :dark="dark" :locked="locked" :ready="ready" :busy="busy" :error="error" :route-warning="routeWarning" :notice="adminMessage" :mailbox-warning="mailboxWarning" @navigate="navigate" @toggle-theme="toggleTheme" @select-world="selectAdminWorld" @select-person="selectAdminPerson" @changed="changed" @imported="imported" @open-mailbox="openMailbox" @available="setStudyAvailable" @initialize="initialize" @refresh="updateCatalog().catch(()=>{})"/>
 <!-- The communication editor and review are not mounted in the console. -->
 <template v-if="page==='mail'">
  <dialog class="editor-dialog" ref="editor" aria-labelledby="editor-title"><form @submit.prevent="submit">
   <DialogTitle :title="'致 '+(pal?.name||'笔友')" id="editor-title" description="书信 · 草稿"/>
   <textarea v-if="draft" class="compose-body" aria-label="正文" placeholder="见字如面……" required maxlength="12000" rows="11" :value="draft.body" @input="changeDraft(draft,($event.target as HTMLTextAreaElement).value)"/>
   <p v-if="locked" role="alert">{{mailboxWarning}}</p>
   <p v-else-if="error" role="alert">{{error}}</p>
   <p v-if="draft?.notice" role="alert">{{draft.notice}}</p>
   <p v-else-if="draft?.stored" class="hint" role="status">此草稿已保存在当前浏览器。</p>
   <p class="hint" v-if="!canSend">暂时无法寄出。你可以稍后继续写。</p>
   <ActionBar class="dialog-actions"><small v-if="draft">{{draft.body.length}} / 12000</small><v-btn variant="outlined" class="outline" type="button" @click="editor?.close()">稍后再写</v-btn><v-btn type="submit" color="primary" :disabled="busy||locked||!canSend">寄出信件</v-btn></ActionBar>
  </form></dialog>
  <LetterStudy v-if="ready" ref="study" :api="api" @available="setStudyAvailable"/>
 </template>
 </v-app>
</template>
