<script setup lang="ts">
import {computed, nextTick, onUnmounted, ref, watch} from 'vue'
import {ArrowRight, Globe2, Mail, Pencil, Plus, UserRound, Users} from 'lucide-vue-next'
import type {World, Person} from './useMailbox'

const props=withDefaults(defineProps<{
 api:(path:string,data?:object)=>Promise<any>
 worlds:World[]
 people:Person[]
 world:number
 person:number
 locked?:boolean
}>(),{locked:false})
const emit=defineEmits<{
 selectWorld:[id:number]
 selectPerson:[id:number]
 changed:[scope:{world:number,person:number}]
 openMailbox:[id:number]
 creative:[]
 refresh:[]
}>()

type Mode='新建世界'|'编辑世界'|'添加笔友'|'编辑笔友'
const current=computed(()=>props.worlds.find(w=>w.id===props.world))
const people=computed(()=>props.people.filter(p=>p.world===current.value?.id))
const selected=computed(()=>people.value.find(p=>p.id===props.person))
const mode=ref<Mode>(), busy=ref(false), notice=ref(''), failed=ref(false)
const worldForm=computed(()=>mode.value==='新建世界'||mode.value==='编辑世界')
const editingExisting=computed(()=>mode.value==='编辑世界'||mode.value==='编辑笔友')
const formName=ref<HTMLInputElement>(), detailHeading=ref<HTMLElement>()
const name=ref(''), notes=ref(''), language=ref('大陆通用语'), render=ref('英语'), identity=ref('')
let before:World|Person|undefined
let epoch=0
const canSave=computed(()=>!busy.value&&!props.locked&&!!mode.value&&!!name.value.trim()&&!!notes.value.trim()
   &&(worldForm.value?!!language.value.trim()&&!!render.value.trim():!!current.value))

function clearForm(){
 ++epoch;mode.value=undefined;busy.value=false;before=undefined
 name.value='';notes.value='';identity.value='';language.value='大陆通用语';render.value='英语'
}
function clearNotice(){notice.value='';failed.value=false}
function cancel(){
 if(busy.value)return
 clearForm();clearNotice()
 void nextTick(()=>detailHeading.value?.focus())
}
function begin(kind:Mode){
 if(props.locked||busy.value)return
 if((kind==='编辑世界'||kind==='添加笔友')&&!current.value)return
 if(kind==='编辑笔友'&&!selected.value)return
 clearForm();clearNotice();mode.value=kind
 if(kind==='编辑世界'&&current.value){
  const snapshot={...current.value};before=snapshot
  name.value=snapshot.name;notes.value=snapshot.lore
  language.value=snapshot.language;render.value=snapshot.render;identity.value=snapshot.identity
 }else if(kind==='编辑笔友'&&selected.value){
  const snapshot={...selected.value};before=snapshot
  name.value=snapshot.name;notes.value=snapshot.persona
 }
 void nextTick(()=>formName.value?.focus())
}
function selectWorld(id:number){
 if(busy.value||props.locked||id===props.world||!props.worlds.some(w=>w.id===id))return
 emit('selectWorld',id)
}
function selectPerson(id:number){
 if(busy.value||props.locked||id===props.person||!people.value.some(p=>p.id===id))return
 emit('selectPerson',id)
}
async function submit(){
 if(!canSave.value)return
 const kind=mode.value!,wid=props.world,pid=props.person,token=++epoch
 const old=before, isWorld=worldForm.value, route=isWorld?'worlds':'people'
 // Freeze the optimistic baseline and target when the user submits. A route or
 // scope switch must not move this role, overwrite a newer edit, or navigate back.
 const value=isWorld
  ?{name:name.value.trim(),lore:notes.value.trim(),language:language.value.trim(),render:render.value.trim(),identity:identity.value}
  :{name:name.value.trim(),persona:notes.value.trim(),world:wid}
 busy.value=true;clearNotice()
 const active=()=>epoch===token&&props.world===wid&&props.person===pid&&!props.locked
 try{
  const result=await props.api(old?route+'/'+old.id:route,old?{before:old,value}:value)
  if(!active())return
  const scope=kind==='新建世界'?{world:result.id,person:0}
   :kind==='添加笔友'?{world:wid,person:result.id}:{world:wid,person:pid}
  clearForm();notice.value='已保存。'
  emit('changed',scope)
  void nextTick(()=>detailHeading.value?.focus())
 }catch(e){
  if(!active())return
  // Keep text (including the original baseline) after conflicts; never silently
  // overwrite a concurrent edit. A parent refresh updates the list only.
  failed.value=true;notice.value=String(e)
  emit('refresh')
 }finally{if(epoch===token)busy.value=false}
}
watch([()=>props.world,()=>props.person],()=>{clearForm();clearNotice()},{flush:'sync'})
watch(()=>props.locked,value=>{if(value){clearForm();clearNotice()}},{flush:'sync'})
onUnmounted(()=>{++epoch})
</script>

<template>
<section class="world-people" aria-label="世界与笔友">
 <header class="workspace-title"><h1>世界与笔友</h1><p>管理世界语言、背景和角色设定。已有通信记录不会因修改设定而改变。</p></header>
 <div class="directory-workspace">
  <aside class="workspace-card directory" aria-label="选择世界与笔友">
   <div class="directory-head"><div class="directory-title"><Globe2 :size="18"/><h2>世界</h2></div><button v-if="current" type="button" class="icon-button" aria-label="新建世界" title="新建世界" :disabled="locked||busy" @click="begin('新建世界')"><Plus :size="19"/></button></div>
   <label>当前世界<select aria-label="工作区世界" :value="world" :disabled="locked||busy" @change="selectWorld(Number(($event.target as HTMLSelectElement).value))">
    <option value="0" disabled>请选择世界</option>
    <option v-for="item in worlds" :key="item.id" :value="item.id">{{item.name}}</option>
   </select></label>
   <p v-if="!worlds.length" class="muted">尚无世界，可创建第一个世界。</p>
   <div class="directory-head contacts-head"><div class="directory-title"><Users :size="18"/><h2>笔友</h2><small>{{people.length}}</small></div><button v-if="selected" type="button" class="icon-button" title="添加笔友" aria-label="添加笔友" :disabled="!current||locked||busy" @click="begin('添加笔友')"><Plus :size="19"/></button></div>
   <div v-if="people.length" class="contact-list">
    <button v-for="p in people" :key="p.id" type="button" class="contact-row" :aria-current="p.id===selected?.id?'true':undefined" :disabled="locked||busy" @click="selectPerson(p.id)">
     <UserRound :size="18"/><span>{{p.name}}</span><ArrowRight v-if="p.id===selected?.id" :size="15"/>
    </button>
   </div>
   <p v-else class="muted">{{current?'这个世界还没有笔友。':'请先选择一个世界。'}}</p>
  </aside>
  <div class="directory-main">
   <form v-if="mode" class="workspace-card detail-form" @submit.prevent="submit">
    <header class="detail-header">
     <div><h2>{{mode}}</h2><p class="muted" v-if="!worldForm">关联世界：{{current?.name}}</p><p class="muted" v-else>{{editingExisting?'编辑当前世界。':'创建一个独立世界。'}}</p></div>
    </header>
    <fieldset :disabled="locked||busy" class="form-fields">
     <label>名称<input ref="formName" v-model.trim="name" required maxlength="80" autocomplete="off"/></label>
     <div v-if="worldForm" class="field-grid">
      <label>世界内语言<input v-model.trim="language" required maxlength="80"/></label>
      <label>实际书写语言<input v-model.trim="render" required maxlength="80"/></label>
     </div>
     <label>{{worldForm?'世界背景':'人物设定'}}<textarea v-model.trim="notes" required :maxlength="worldForm?12000:24000" rows="7"/></label>
     <label v-if="worldForm">我在此世界的公开身份（可选）<textarea v-model="identity" maxlength="12000" rows="3"/></label>
    </fieldset>
    <p v-if="editingExisting" class="hint">修改将用于尚未开始生成的回信。已寄原文与已生成回信保持不变。</p>
    <p v-if="failed" class="banner danger" role="alert">{{notice}} 请取消并重新打开设置，或先核对列表再重试。</p>
    <div class="workspace-actions form-actions"><button type="button" class="outline" :disabled="busy" @click="cancel">取消</button><button class="primary" type="submit" :disabled="!canSave">{{busy?'保存中…':'保存'}}</button></div>
   </form>
   <template v-else-if="current">
    <section class="workspace-card world-detail">
     <header class="detail-header">
      <div><small class="detail-label">世界设定</small><h2 ref="detailHeading" tabindex="-1">{{current.name}}</h2></div>
      <button type="button" class="outline" :disabled="locked" @click="begin('编辑世界')"><Pencil :size="16"/>编辑世界</button>
     </header>
     <dl class="metadata">
      <div><dt>世界内语言</dt><dd>{{current.language}}</dd></div>
      <div><dt>实际书写语言</dt><dd>{{current.render}}</dd></div>
     </dl>
     <div class="detail-text"><h3>世界背景</h3><p>{{current.lore}}</p></div>
     <div class="detail-text"><h3>公开身份</h3><p v-if="current.identity">{{current.identity}}</p><p v-else class="muted">未设置公开身份。</p></div>
    </section>
    <section v-if="selected" class="workspace-card person-detail">
     <header class="detail-header"><div><small class="detail-label">笔友设定</small><h2>{{selected.name}}</h2></div><button type="button" class="outline" :disabled="locked" @click="begin('编辑笔友')"><Pencil :size="16"/>编辑笔友</button></header>
     <div class="detail-text"><h3>人物设定</h3><p>{{selected.persona}}</p></div>
     <div class="detail-actions"><span class="muted">{{selected.configured?'投递模型已配置':'尚未配置投递模型'}}</span><button class="primary" type="button" :disabled="locked" @click="emit('openMailbox',selected.id)"><Mail :size="17"/>打开此笔友信箱</button></div>
    </section>
    <section v-else class="workspace-card no-contact">
     <div><h2>{{people.length?'选择笔友':'添加第一位笔友'}}</h2><p class="muted">{{people.length?'从左侧列表选择笔友以查看其设定。':'创建角色设定后，即可进入其信箱开始通信。'}}</p></div>
     <button type="button" class="primary" :disabled="locked" @click="begin('添加笔友')"><Plus :size="16"/>添加笔友</button>
    </section>
    <section class="workspace-card resource-link">
     <div><h2>导入角色设定</h2><p class="muted">通过创作资源导入角色卡，或管理已选笔友的世界书与预设。</p></div><button type="button" class="outline" :disabled="locked" @click="emit('creative')">创作资源 <ArrowRight :size="16"/></button>
    </section>
   </template>
   <section v-else class="workspace-card simple-empty world-empty">
    <Globe2 :size="28" :stroke-width="1.5"/><h2 ref="detailHeading" tabindex="-1">{{worlds.length?'选择一个世界':'创建第一个世界'}}</h2>
    <p class="muted">{{worlds.length?'请在左侧选择现有世界，或创建新世界。':'世界设定为其中的笔友提供语言和故事背景。'}}</p>
    <button class="primary" type="button" :disabled="locked" @click="begin('新建世界')"><Plus :size="16"/>新建世界</button>
   </section>
   <p v-if="notice&&!failed" role="status" class="muted">{{notice}}</p>
  </div>
 </div>
</section>
</template>

<style scoped>
.world-people{min-width:0;max-width:100%;overflow-wrap:anywhere}
.directory-workspace{display:grid;grid-template-columns:minmax(220px,280px) minmax(0,1fr);gap:18px;align-items:start}
.directory,.directory-main{min-width:0}
.directory{padding:12px}
.directory-head,.directory-title,.detail-header,.resource-link,.no-contact,.detail-actions{display:flex;align-items:center;gap:10px;justify-content:space-between;flex-wrap:wrap}
.directory-title{justify-content:flex-start;min-width:0}
.directory-title svg{color:var(--muted);flex:none}
.directory-title h2,.resource-link h2,.no-contact h2{font-size:16px}
.contacts-head{padding-top:12px;margin-top:16px;border-top:1px solid var(--line-soft)}
.contact-list{display:grid;gap:4px;max-height:56dvh;overflow:auto;margin-top:6px;padding:4px}
.contact-row{display:flex;align-items:center;gap:10px;justify-content:flex-start;text-align:left;border-color:transparent;background:transparent;width:100%}
.contact-row span{flex:1;min-width:0;overflow-wrap:anywhere}
.contact-row[aria-current=true]{background:var(--selected);color:var(--selected-ink)}
.contact-row svg{flex:none}
.detail-header{align-items:flex-start;border-bottom:1px solid var(--line-soft);padding-bottom:12px}
.detail-header>div{min-width:0;flex:1 1 160px}
.detail-header p{margin:4px 0 0}
.detail-header button{margin-left:auto}
.detail-label{display:block;margin-bottom:4px}
.metadata{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:0;padding:16px 0;border-bottom:1px solid var(--line-soft)}
.metadata dt{color:var(--muted);font-size:13px}
.metadata dd{margin:3px 0 0;font-weight:600}
.detail-text{padding-top:16px}
.detail-text h3{font-size:14px}
.detail-text p{white-space:pre-wrap;overflow-wrap:anywhere;max-height:28rem;overflow:auto}
.detail-text+.detail-text{border-top:1px solid var(--line-soft);margin-top:12px}
.detail-actions{border-top:1px solid var(--line-soft);padding-top:12px;margin-top:14px}
.resource-link>div,.no-contact>div{min-width:0;flex:1 1 160px}
.form-fields{display:grid;gap:14px;margin-top:16px}
.form-fields p{margin-block:0}
.form-fields textarea{min-height:100px;max-height:none}
.form-actions{border-top:1px solid var(--line-soft);padding-top:14px}
.world-empty{max-width:none}
@media(max-width:840px){.directory-workspace{grid-template-columns:1fr;gap:0}.contact-list{max-height:200px}.directory{margin-bottom:16px}}
@media(max-width:480px){.metadata{grid-template-columns:1fr}.detail-header button{margin-left:0}.detail-actions button{width:100%}}
</style>
