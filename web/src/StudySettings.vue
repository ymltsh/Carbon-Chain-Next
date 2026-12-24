<script setup lang="ts">
import {computed,onMounted,onUnmounted,ref} from 'vue'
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
 <div class="workspace-card">
  <div class="card-head"><BookOpen :size="20"/><h2>历史信件复盘</h2></div>
  <fieldset :disabled="busy||!cfg">
   <div class="config-row"><div><strong>启用复盘</strong><small>关闭不会删除历史报告，也不会影响通信。</small></div><label><input type="checkbox" v-model="enabled"/> 启用学习复盘</label></div>
   <div v-if="enabled" class="config-row"><div><strong>指导连接</strong><small>使用独立模型，不会自动使用笔友的回信连接。</small></div><label>指导连接<select v-model="choice"><option value="">请选择</option><option v-for="p in available" :key="p.ref" :value="p.ref">{{p.name}} · {{p.model}} · {{p.base_url}}</option></select></label></div>
   <p v-if="enabled&&!available.length" class="hint">请先在「模型配置」添加有效连接。</p>
   <div class="workspace-actions"><button v-if="failed" class="outline" type="button" @click="load">刷新设置</button><button class="primary" type="button" :disabled="enabled&&!target" @click="save">保存学习设置</button></div>
  </fieldset>
  <p :role="failed?'alert':'status'" aria-live="polite">{{busy?'读取或保存中……':msg}}</p>
 </div>
</section>
</template>
