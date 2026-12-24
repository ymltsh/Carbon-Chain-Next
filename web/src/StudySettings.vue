<script setup lang="ts">
import {computed,onMounted,onUnmounted,ref} from 'vue'
import {VAlert,VBtn,VCard} from 'vuetify/components'
import {BookOpen} from 'lucide-vue-next'
interface State{enabled:boolean;version:string;ref:string|null;revision:string|null}
interface Target{ref:string;revision:string;name:string;model:string;base_url:string;configured:boolean}
const props=defineProps<{api:(path:string,data?:object)=>Promise<any>}>()
const emit=defineEmits<{available:[boolean]}>()
const cfg=ref<State>(),available=ref<Target[]>([]),choice=ref(''),enabled=ref(false),busy=ref(false),msg=ref(''),failed=ref(false)
const target=computed(()=>available.value.find(t=>t.ref===choice.value))
let epoch=0
async function load(){
 const token=++epoch;busy.value=true;failed.value=false;msg.value=''
 try{
  const s=await props.api('study/state'),list=await props.api('settings')
  if(token!==epoch)return
  cfg.value=s;enabled.value=s.enabled;choice.value=s.ref??'';available.value=list.providers.filter((p:Target)=>p.configured);emit('available',s.enabled)
 }catch{if(token===epoch){failed.value=true;msg.value='暂时无法读取设置。'}}
 finally{if(token===epoch)busy.value=false}
}
async function save(){
 if(busy.value||!cfg.value||enabled.value&&!target.value)return
 const token=epoch;busy.value=true;msg.value='';failed.value=false
 try{
  const s=await props.api('study/settings',{enabled:enabled.value,version:cfg.value.version,ref:target.value?.ref,revision:target.value?.revision})
  // The actual committed setting is global even if its workspace was left.
  emit('available',s.enabled)
  if(token===epoch){cfg.value=s;msg.value=s.enabled?'已开启。只有明确提交时才会调用指导模型。':'已关闭。原信、投递和已有复盘均保留。'}
 }catch{if(token===epoch){failed.value=true;msg.value='未保存。配置可能已改变，请刷新重试。'}}
 finally{if(token===epoch)busy.value=false}
}
onMounted(load);onUnmounted(()=>{epoch++})
</script>

<template>
<section aria-label="学习设置">
 <header class="workspace-title"><h1>学习设置</h1><p>按需分析已寄原信，与角色回信完全独立。不自动调用指导模型。</p></header>
 <VCard variant="outlined" class="study-card">
  <div class="card-heading"><BookOpen :size="20"/><div><h2>历史信件复盘</h2><p class="hint">关闭不会删除历史报告，也不会影响通信。</p></div></div>
  <fieldset :disabled="busy||!cfg" class="study-form">
   <label class="enable-label"><input type="checkbox" v-model="enabled"/> 启用学习复盘</label>
   <template v-if="enabled"><label>指导连接<select v-model="choice"><option value="">请选择</option><option v-for="p in available" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}} · {{p.base_url}}</option></select></label><p class="hint">使用独立模型，不会自动使用笔友的回信连接。</p></template>
   <p v-if="enabled&&!available.length" class="hint">请先在“模型配置”添加有效连接。</p>
   <div class="study-actions"><VBtn color="primary" variant="flat" type="button" :disabled="busy||!cfg||enabled&&!target" @click="save">保存学习设置</VBtn></div>
  </fieldset>
  <VAlert v-if="busy||msg" :color="failed?'error':'info'" variant="tonal" :icon="false" :role="failed?'alert':'status'" aria-live="polite" class="study-notice">{{busy?'读取或保存中……':msg}}</VAlert>
  <VBtn v-if="failed" variant="outlined" type="button" :disabled="busy" @click="load" class="mt-4">刷新设置</VBtn>
 </VCard>
</section>
</template>
<style scoped>
.study-card{padding:24px;min-width:0;background:var(--surface);border-color:var(--line);border-radius:var(--radius-card,12px);box-shadow:none}
.card-heading{display:flex;gap:12px;align-items:flex-start;border-bottom:1px solid var(--line);padding-bottom:16px;max-width:640px}
.card-heading>svg{color:var(--primary);flex:none;margin-top:3px}
.card-heading h2{font-size:18px;font-weight:650}
.card-heading p{margin:4px 0 0}
.study-form{max-width:640px;padding:16px 0 0;display:grid;gap:16px;border:0;margin:0;min-width:0}
.study-form label{min-width:0}
.study-form select{margin-top:8px}
.enable-label{min-height:44px}
.study-actions{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.study-notice{margin-top:16px;overflow-wrap:anywhere}
@media(max-width:600px){.study-card{padding:16px}}
</style>
