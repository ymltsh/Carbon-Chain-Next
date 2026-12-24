<script setup lang="ts">
import {ref,watch,onMounted,computed} from 'vue'
type Kind='card'|'book'|'preset'
type Entry={secondary?:string[],secondary_logic?:number,text:string,keys:string[]|null,order:number,depth:number|null}
type Plan={summary:{book_total:number,book_accepted:number,skipped:Record<string,number>,entries_over_budget:number},applicable:boolean,card:null|{name:string,persona:string},entries:Entry[],notes:string[],budget:number}
const props=defineProps<{api:(path:string,data?:object)=>Promise<any>,world:number,person:number,worldName:string,personName:string}>()
const emit=defineEmits<{close:[],changed:[person:number]}>()
const kind=ref<Kind>('card'),source=ref(''),group=ref(1),budget=ref(6000),plan=ref<Plan>(),pending=ref(false),notice=ref('')
const saved=ref<{kind:'book'|'preset',count:number}[]>([])
const names={card:'角色卡',book:'世界书',preset:'酒馆预设'}
const fingerprint=ref(''),request=ref('')
const payload=computed(()=>({source:source.value,world:props.world,person:kind.value==='card'?null:props.person,kind:kind.value,group:group.value-1,budget:budget.value}))
watch(payload,()=>{plan.value=undefined;notice.value='';request.value=''})
async function refresh(){saved.value=props.person?(await props.api('creative/'+props.person)).assets:[]}
onMounted(()=>refresh().catch(()=>notice.value='无法读取已导入资源。'))
async function file(e:Event){
 const f=(e.target as HTMLInputElement).files?.[0];if(!f)return
 if(f.size>1048576){notice.value='文件超过 1 MiB。';return}
 try{source.value=await f.text()}catch{notice.value='无法读取文件。'}
}
async function preview(){
 pending.value=true;notice.value='';plan.value=undefined
 const snapshot=JSON.stringify(payload.value)
 try{const r=await props.api('creative/preview',payload.value)
  if(JSON.stringify(payload.value)===snapshot){plan.value=r;fingerprint.value=snapshot
   const b=crypto.getRandomValues(new Uint8Array(16));b[6]=(b[6]&15)|64;b[8]=(b[8]&63)|128
   request.value=Array.from(b,(n,i)=>([4,6,8,10].includes(i)?'-':'')+n.toString(16).padStart(2,'0')).join('')}
 }catch(e){notice.value='无法预览：请检查 JSON 类型、字段、文件大小和排序组。'+String(e)}
 finally{pending.value=false}
}
async function apply(){
 if(!plan.value?.applicable||fingerprint.value!==JSON.stringify(payload.value)||pending.value)return
 pending.value=true;notice.value=''
 try{const r=await props.api('creative/apply',{...payload.value,request:request.value})
  plan.value=undefined;source.value='';await refresh();emit('changed',r.person);emit('close')
 }catch(e){notice.value='导入未确认，请保留预览重试。'+String(e)}
 finally{pending.value=false}
}
async function remove(k:'book'|'preset'){
 if(!confirm('从 '+props.personName+' 移除这份'+names[k]+'？已寄信件不变。'))return
 pending.value=true
 try{await props.api('creative/'+props.person+'/remove/'+k,{});await refresh()}catch(e){notice.value=String(e)}
 finally{pending.value=false}
}
</script>
<template>
<section class="creative"><h2>创作资源</h2>
<p>仅处理本地选择的 JSON；不会读取其他信箱、导入历史或执行脚本。预览不写入。</p>
<div v-if="saved.length"><p>当前笔友「{{personName}}」已启用：</p>
 <p v-for="row in saved" :key="row.kind">{{names[row.kind]}} · {{row.count}} 条 <button :disabled="pending" @click="remove(row.kind)">移除{{names[row.kind]}}</button></p></div>
<label>资源类型<select v-model="kind"><option value="card">角色卡</option><option :disabled="!person" value="book">世界书</option><option :disabled="!person" value="preset">酒馆预设</option></select></label>
<p v-if="kind==='card'">目标：在「{{worldName}}」新建独立笔友，不覆盖同名角色。</p>
<p v-else>目标：「{{worldName}} / {{personName}}」。确认后替换此笔友的同类资源，后续生成（含尚未生成的信）会使用新设定；历史原文不变。</p>
<label>选择 JSON 文件<input type="file" accept=".json,application/json" @change="file"></label>
<label>或粘贴 JSON<textarea v-model="source" rows="6" maxlength="1048576"/></label>
<label v-if="kind==='preset'">排序组（从 1 开始）<input type="number" v-model.number="group" min="1" max="200"></label>
<label>附加片段字符预算（0–6000）<input type="number" v-model.number="budget" min="0" max="6000"></label>
<button :disabled="pending||!source.trim()||!world" @click="preview">预览转换</button>
<div v-if="plan" class="preview"><h3>转换预览</h3>
 <p v-if="plan.card">新笔友：{{plan.card.name}}（{{plan.card.persona.length}} 字符）</p><details v-if="plan.card"><summary>查看完整人物设定</summary><pre>{{plan.card.persona}}</pre></details>
 <p>每次生成最多使用 {{plan.budget}} 字符的导入片段；不截断原信。深度 0 在当前信之前。</p>
 <p v-if="plan.summary.book_total">世界书：{{plan.summary.book_accepted}} / {{plan.summary.book_total}} 条可导入；<span v-for="(count,reason) in plan.summary.skipped" :key="reason">{{reason}} {{count}} 条；</span></p>
 <p>规范化片段 {{plan.entries.length}} 条<span v-if="plan.summary.entries_over_budget">（其中 {{plan.summary.entries_over_budget}} 条原文超过全局预算，保存全文；展开宏后若仍超预算，整条不注入）</span></p>
 <ol><li v-for="(item,i) in plan.entries" :key="i"><details><summary>顺序 {{item.order}} · {{item.depth===null?'历史之前':'历史深度 '+item.depth}} · {{item.keys===null?'常驻':item.keys.length+' 个关键词'}} · {{item.text.length}} 字符</summary><p>{{item.keys?.join(' / ')||'常驻'}}</p><p v-if="item.secondary">次级条件 {{['AND ANY','NOT ALL','NOT ANY','AND ALL'][item.secondary_logic??0]}}：{{item.secondary.join(' / ')}}</p><pre>{{item.text}}</pre></details></li></ol>
 <details v-if="plan.notes.length" :open="plan.notes.length<=20"><summary>转换差异及未支持项（{{plan.notes.length}}）</summary><ul><li v-for="n in plan.notes" :key="n">{{n}}</li></ul></details>
 <button :disabled="pending||!plan.applicable" @click="apply">确认导入</button></div>
<p v-if="notice" role="alert">{{notice}}</p><button :disabled="pending" @click="$emit('close')">关闭创作资源</button>
</section></template>
<style scoped>.creative{max-width:40rem;max-height:78vh;overflow:auto;padding:.4rem}.creative label{display:grid;gap:.35rem;margin:.7rem 0}.creative pre{white-space:pre-wrap;overflow-wrap:anywhere}.creative button{margin:.25rem;padding:.4rem .7rem;border:1px solid;border-radius:.4rem}.creative details{margin:.6rem 0}.creative li{overflow-wrap:anywhere}</style>
