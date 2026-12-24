<script setup lang="ts">
import {computed, nextTick, onUnmounted, ref, watch} from 'vue'
import {ArrowRight, Globe2, Mail, Pencil, Plus, UserRound, Users} from 'lucide-vue-next'
import {VBtn,VList,VListItem,VAlert} from 'vuetify/components'
import PageTitle from './ui/PageTitle.vue'
import ListDetail from './ui/ListDetail.vue'
import ConfigRow from './ui/ConfigRow.vue'
import ActionBar from './ui/ActionBar.vue'
import StatusBadge from './ui/StatusBadge.vue'
import EmptyState from './ui/EmptyState.vue'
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
 <PageTitle title="世界与笔友" description="管理世界语言、背景和角色设定。已有通信记录不会因修改设定而改变。"/>
 <ListDetail class="directory-workspace" list-label="选择世界与笔友" detail-label="角色设定">
  <template #list>
   <div class="directory-heading"><h2>世界</h2><VBtn v-if="current" type="button" variant="text" class="icon-button" aria-label="新建世界" title="新建世界" :disabled="locked||busy" @click="begin('新建世界')"><Plus :size="18"/></VBtn></div>
   <label>当前世界<select aria-label="工作区世界" :value="world" :disabled="locked||busy" @change="selectWorld(Number(($event.target as HTMLSelectElement).value))">
    <option value="0" disabled>请选择世界</option>
    <option v-for="item in worlds" :key="item.id" :value="item.id">{{item.name}}</option>
   </select></label>
   <p v-if="!worlds.length" class="muted">尚无世界，可创建第一个世界。</p>
   <div class="directory-heading contacts-head"><h2>笔友 <small>{{people.length}}</small></h2><VBtn v-if="selected" type="button" variant="text" class="icon-button" title="添加笔友" aria-label="添加笔友" :disabled="!current||locked||busy" @click="begin('添加笔友')"><Plus :size="18"/></VBtn></div>
   <VList v-if="people.length" class="contact-list" density="compact" bg-color="transparent" role="group" aria-label="当前世界笔友">
    <VListItem v-for="p in people" :key="p.id" tag="button" type="button" class="contact-row" :aria-label="p.name" :aria-current="p.id===selected?.id?'true':undefined" :active="p.id===selected?.id" :disabled="locked||busy" @click="selectPerson(p.id)">
     <template #prepend><UserRound :size="18"/></template><span>{{p.name}}</span><template #append><ArrowRight v-if="p.id===selected?.id" :size="16"/></template>
    </VListItem>
   </VList>
   <p v-else class="muted">{{current?'这个世界还没有笔友。':'请先选择一个世界。'}}</p>
  </template>
  <template #detail>
   <form v-if="mode" class="detail-form" @submit.prevent="submit">
    <ActionBar align="between"><div><h2>{{mode}}</h2><p class="muted" v-if="!worldForm">关联世界：{{current?.name}}</p><p class="muted" v-else>{{editingExisting?'编辑当前世界。':'创建一个独立世界。'}}</p></div></ActionBar>
    <fieldset :disabled="locked||busy" class="form-fields">
     <ConfigRow label="名称" control-id="directory-name"><input id="directory-name" ref="formName" v-model.trim="name" required maxlength="80" autocomplete="off"/></ConfigRow>
     <template v-if="worldForm">
      <ConfigRow label="世界内语言" control-id="directory-language"><input id="directory-language" v-model.trim="language" required maxlength="80"/></ConfigRow>
      <ConfigRow label="实际书写语言" control-id="directory-render"><input id="directory-render" v-model.trim="render" required maxlength="80"/></ConfigRow>
     </template>
     <ConfigRow :label="worldForm?'世界背景':'人物设定'" control-id="directory-notes" stack><textarea id="directory-notes" v-model.trim="notes" required :maxlength="worldForm?12000:24000" rows="7"/></ConfigRow>
     <ConfigRow v-if="worldForm" label="我在此世界的公开身份（可选）" control-id="directory-identity" stack><textarea id="directory-identity" v-model="identity" maxlength="12000" rows="3"/></ConfigRow>
    </fieldset>
    <p v-if="editingExisting" class="hint edit-hint">修改将用于尚未开始生成的回信。已寄原文与已生成回信保持不变。</p>
    <VAlert v-if="failed" type="error" variant="tonal" role="alert" class="edit-hint">{{notice}} 请取消并重新打开设置，或先核对列表再重试。</VAlert>
    <ActionBar><VBtn type="button" variant="outlined" :disabled="busy" @click="cancel">取消</VBtn><VBtn color="primary" variant="flat" type="submit" :disabled="!canSave">{{busy?'保存中…':'保存'}}</VBtn></ActionBar>
   </form>
   <template v-else-if="current">
    <section class="world-detail directory-detail">
     <ActionBar align="between"><div><small>世界设定</small><h2 ref="detailHeading" tabindex="-1">{{current.name}}</h2></div><VBtn type="button" variant="outlined" :disabled="locked" @click="begin('编辑世界')"><Pencil :size="16"/>编辑世界</VBtn></ActionBar>
     <ConfigRow label="世界内语言"><span class="directory-value">{{current.language}}</span></ConfigRow>
     <ConfigRow label="实际书写语言"><span class="directory-value">{{current.render}}</span></ConfigRow>
     <ConfigRow label="世界背景" stack><p class="detail-text">{{current.lore}}</p></ConfigRow>
     <ConfigRow label="公开身份" stack><p v-if="current.identity" class="detail-text">{{current.identity}}</p><p v-else class="muted">未设置公开身份。</p></ConfigRow>
    </section>
    <section v-if="selected" class="person-detail directory-detail">
     <ActionBar align="between"><div><small>笔友设定</small><h2>{{selected.name}}</h2></div><VBtn type="button" variant="outlined" :disabled="locked" @click="begin('编辑笔友')"><Pencil :size="16"/>编辑笔友</VBtn></ActionBar>
     <ConfigRow label="人物设定" stack><p class="detail-text">{{selected.persona}}</p></ConfigRow>
     <ActionBar align="between"><StatusBadge :tone="selected.configured?'success':'neutral'">{{selected.configured?'投递模型已配置':'尚未配置投递模型'}}</StatusBadge><VBtn color="primary" variant="flat" type="button" :disabled="locked" @click="emit('openMailbox',selected.id)"><Mail :size="18"/>打开此笔友信箱</VBtn></ActionBar>
    </section>
    <section v-else class="no-contact directory-detail">
     <EmptyState :title="people.length?'选择笔友':'添加第一位笔友'" :description="people.length?'从列表选择笔友以查看其设定。':'创建角色设定后，即可进入其信箱开始通信。'" :icon="Users">
      <VBtn type="button" color="primary" variant="flat" :disabled="locked" @click="begin('添加笔友')"><Plus :size="16"/>添加笔友</VBtn>
     </EmptyState>
    </section>
    <section class="resource-link directory-detail">
     <ConfigRow label="导入角色设定" hint="通过创作资源导入角色卡，或管理已选笔友的世界书与预设。"><VBtn type="button" variant="outlined" :disabled="locked" @click="emit('creative')">创作资源 <ArrowRight :size="16"/></VBtn></ConfigRow>
    </section>
   </template>
   <div v-else ref="detailHeading" tabindex="-1">
    <EmptyState :title="worlds.length?'选择一个世界':'创建第一个世界'" :description="worlds.length?'请选择现有世界，或创建新世界。':'世界设定为其中的笔友提供语言和故事背景。'" :icon="Globe2">
     <VBtn color="primary" variant="flat" type="button" :disabled="locked" @click="begin('新建世界')"><Plus :size="16"/>新建世界</VBtn>
    </EmptyState>
   </div>
   <VAlert v-if="notice&&!failed" type="success" variant="tonal" role="status" class="edit-hint">{{notice}}</VAlert>
  </template>
 </ListDetail>
</section>
</template>

<style scoped>
.directory-heading{display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:40px}
.directory-heading h2{font-size:14px}
.directory-heading small{font-weight:400;margin-left:4px}
.contacts-head{border-top:1px solid var(--line-soft);margin-top:16px;padding-top:8px}
.contact-list{max-height:56dvh;overflow:auto;min-width:0}
.contact-row{width:100%;text-align:left;white-space:normal;overflow-wrap:anywhere;margin-bottom:4px}
.contact-row :deep(.v-list-item__content){min-width:0;text-align:left;white-space:normal;overflow-wrap:anywhere}
.contact-row :deep(.v-list-item__prepend){margin-right:8px}
.directory-detail+.directory-detail{border-top:1px solid var(--line-soft)}
.directory-value{overflow-wrap:anywhere;min-width:0}
.detail-text{white-space:pre-wrap;overflow-wrap:anywhere;max-height:28rem;overflow:auto;width:100%}
.form-fields textarea{min-height:100px;max-height:none}
.edit-hint{margin:12px 16px}
@media(max-width:960px){.contact-list{max-height:200px}}
</style>
