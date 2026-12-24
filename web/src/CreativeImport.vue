<script setup lang="ts">
import {ref,watch,onUnmounted,computed,nextTick} from 'vue'
import {VCard,VBtn,VChip,VAlert} from 'vuetify/components'
import {BookOpen, CheckCircle2, FileJson, FileSearch, LibraryBig} from 'lucide-vue-next'
type Kind='card'|'book'|'preset'
type Entry={secondary?:string[],secondary_logic?:number,text:string,keys:string[]|null,order:number,depth:number|null}
type Plan={summary:{book_total:number,book_accepted:number,skipped:Record<string,number>,entries_over_budget:number},applicable:boolean,card:null|{name:string,persona:string},entries:Entry[],notes:string[],budget:number}
const props=defineProps<{api:(path:string,data?:object)=>Promise<any>,world:number,person:number,worldName:string,personName:string}>()
const emit=defineEmits<{close:[],changed:[person:number]}>()
const kind=ref<Kind>('card'),source=ref(''),group=ref(1),budget=ref(6000),plan=ref<Plan>(),pending=ref(false),notice=ref('')
const saved=ref<{kind:'book'|'preset',count:number}[]>([])
const names={card:'角色卡',book:'世界书',preset:'酒馆预设'}
const fingerprint=ref(''),request=ref(''), fileKey=ref(0)
const loaded=ref(false), loadFailed=ref(false), previewSection=ref<{ $el:HTMLElement }>()
let epoch=0, fileEpoch=0
const current=(token:number)=>token===epoch
const payload=computed(()=>({source:source.value,world:props.world,person:kind.value==='card'?null:props.person,kind:kind.value,group:group.value-1,budget:budget.value}))
watch(payload,()=>{plan.value=undefined;notice.value='';request.value='';fingerprint.value=''},{flush:'sync'})
async function refresh(token=epoch){
 const id=props.person
 const assets=id?(await props.api('creative/'+id)).assets:[]
 if(current(token)){saved.value=assets;loaded.value=true;loadFailed.value=false}
}
watch([()=>props.world,()=>props.person],()=>{
 const token=++epoch;++fileEpoch
 // Invalidate old input and async operations before accepting a new scope.
 source.value='';kind.value='card';group.value=1;budget.value=6000;plan.value=undefined;request.value='';fingerprint.value='';saved.value=[];pending.value=false;notice.value='';loaded.value=false;loadFailed.value=false;fileKey.value++
 void refresh(token).catch(()=>{if(current(token)){loadFailed.value=true;notice.value='无法读取已导入资源。'}})
},{immediate:true,flush:'sync'})
onUnmounted(()=>{++epoch;++fileEpoch})
async function file(e:Event){
 const f=(e.target as HTMLInputElement).files?.[0], token=epoch, fileToken=++fileEpoch
 if(!f||pending.value)return
 source.value=''
 if(f.size>1048576){notice.value='文件超过 1 MiB。';return}
 pending.value=true
 try{const data=await f.text();if(current(token)&&fileToken===fileEpoch)source.value=data}
 catch{if(current(token))notice.value='无法读取文件。'}
 finally{if(current(token)&&fileToken===fileEpoch)pending.value=false}
}
async function preview(){
 if(pending.value||!source.value.trim()||!props.world)return
 pending.value=true;notice.value='';plan.value=undefined
 const token=epoch,snapshot=JSON.stringify(payload.value)
 try{const r=await props.api('creative/preview',payload.value)
  if(current(token)&&JSON.stringify(payload.value)===snapshot){plan.value=r;fingerprint.value=snapshot
   const b=crypto.getRandomValues(new Uint8Array(16));b[6]=(b[6]&15)|64;b[8]=(b[8]&63)|128
   request.value=Array.from(b,(n,i)=>([4,6,8,10].includes(i)?'-':'')+n.toString(16).padStart(2,'0')).join('');await nextTick();if(current(token)&&JSON.stringify(payload.value)===snapshot)previewSection.value?.$el.focus()}
 }catch(e){if(current(token))notice.value='无法预览：请检查 JSON 类型、字段、文件大小和排序组。'+String(e)}
 finally{if(current(token))pending.value=false}
}
async function apply(){
 if(!plan.value?.applicable||fingerprint.value!==JSON.stringify(payload.value)||pending.value)return
 pending.value=true;notice.value=''
 const token=epoch
 try{const r=await props.api('creative/apply',{...payload.value,request:request.value})
  if(!current(token))return
  plan.value=undefined;source.value='';fileKey.value++
  // The console remains mounted after apply. Refresh the current resource list
  // even for an import into the same pen pal; no communication scope change.
  emit('changed',r.person);emit('close')
  if(current(token))await refresh(token).catch(()=>{if(current(token)){loadFailed.value=true;notice.value='已导入，但未能刷新资源列表。'}})
 }catch(e){if(current(token))notice.value='导入未确认，请保留预览重试。'+String(e)}
 finally{if(current(token))pending.value=false}
}
async function remove(k:'book'|'preset'){
 if(pending.value||!props.person||!confirm('从 '+props.personName+' 移除这份'+names[k]+'？已寄信件不变。'))return
 pending.value=true;notice.value=''
 const token=epoch,id=props.person
 try{await props.api('creative/'+id+'/remove/'+k,{});if(current(token))await refresh(token)}catch(e){if(current(token))notice.value=String(e)}
 finally{if(current(token))pending.value=false}
}
</script>
<template>
<section class="creative" aria-label="创作资源" :aria-busy="pending">
 <VCard tag="section" class="workspace-card resource-card" border flat aria-label="已启用资源">
  <div class="card-heading"><LibraryBig :size="18"/><h2>已启用资源</h2></div>
  <p v-if="!person" class="muted">选择笔友后可查看其世界书与预设。</p>
  <p v-else-if="loadFailed" class="muted">暂时无法读取已导入资源。</p>
  <p v-else-if="!loaded" class="muted">正在读取已导入资源…</p>
  <p v-else-if="!saved.length" class="muted">当前笔友尚未导入资源。</p>
  <div v-for="row in saved" :key="row.kind" class="asset-row">
   <BookOpen :size="18"/><div class="asset-text"><strong>{{names[row.kind]}}</strong><VChip size="small" variant="tonal">{{row.count}} 条</VChip></div>
   <VBtn type="button" variant="outlined" :disabled="pending" @click="remove(row.kind)">移除{{names[row.kind]}}</VBtn>
  </div>
 </VCard>
 <div v-if="world" class="import-layout">
  <VCard tag="section" class="workspace-card import-card" border flat aria-label="导入资源">
   <div class="card-heading"><FileJson :size="18"/><h2>导入资源</h2></div>
   <p class="muted">只处理本地选择的 JSON，不会导入历史、读取其他信箱或执行脚本。</p>
   <fieldset :disabled="pending">
    <label>资源类型<select v-model="kind"><option value="card">角色卡</option><option :disabled="!person" value="book">世界书</option><option :disabled="!person" value="preset">酒馆预设</option></select></label>
    <p class="target-note" v-if="kind==='card'">目标：在“{{worldName}}”新建独立笔友，不覆盖同名角色。</p>
    <p class="target-note" v-else>目标：“{{worldName}} / {{personName}}”。确认后替换此笔友的同类资源，后续生成（含尚未生成的信）会使用新设定；历史原文不变。</p>
    <label>选择 JSON 文件<input :key="fileKey" type="file" accept=".json,application/json" @change="file"></label>
    <label>或粘贴 JSON<textarea v-model="source" rows="7" maxlength="1048576" spellcheck="false" placeholder="{ … }"/></label>
    <p class="muted input-meta">{{source.length}} 字符 · 文件上限 1 MiB</p>
    <label v-if="kind==='preset'">排序组（从 1 开始）<input type="number" v-model.number="group" min="1" max="200"></label>
    <label>附加片段字符预算（0–6000）<input type="number" v-model.number="budget" min="0" max="6000"></label>
    <div class="form-actions"><VBtn type="button" color="primary" variant="flat" :disabled="pending||!source.trim()||!world" @click="preview"><FileSearch :size="18"/>预览转换</VBtn></div>
   </fieldset>
  </VCard>
  <VCard ref="previewSection" tag="section" border flat tabindex="-1" class="workspace-card preview" aria-label="转换预览">
   <div class="card-heading"><FileSearch :size="18"/><h2>转换预览</h2></div>
   <p class="muted">预览只读。确认前不会更改任何已保存资源。</p>
   <div v-if="plan" class="preview-content">
    <div class="preview-metrics">
     <div><small>片段数量</small><strong>{{plan.entries.length}}</strong></div>
     <div><small>生成字符预算</small><strong>{{plan.budget}}</strong></div>
    </div>
    <p v-if="plan.card">新笔友：{{plan.card.name}}（{{plan.card.persona.length}} 字符）</p>
    <details v-if="plan.card"><summary>查看完整人物设定</summary><pre>{{plan.card.persona}}</pre></details>
    <p>每次生成最多使用 {{plan.budget}} 字符的导入片段；不截断原信。深度 0 在当前信之前。</p>
    <p v-if="plan.summary.book_total">世界书：{{plan.summary.book_accepted}} / {{plan.summary.book_total}} 条可导入；<span v-for="(count,reason) in plan.summary.skipped" :key="reason">{{reason}} {{count}} 条；</span></p>
    <p>规范化片段 {{plan.entries.length}} 条<span v-if="plan.summary.entries_over_budget">（其中 {{plan.summary.entries_over_budget}} 条原文超过全局预算，保存全文；展开宏后若仍超预算，整条不注入）</span></p>
    <ol v-if="plan.entries.length"><li v-for="(item,i) in plan.entries" :key="i"><details><summary>顺序 {{item.order}} · {{item.depth===null?'历史之前':'历史深度 '+item.depth}} · {{item.keys===null?'常驻':item.keys.length+' 个关键词'}} · {{item.text.length}} 字符</summary><p>{{item.keys?.join(' / ')||'常驻'}}</p><p v-if="item.secondary">次级条件 {{['AND ANY','NOT ALL','NOT ANY','AND ALL'][item.secondary_logic??0]}}：{{item.secondary.join(' / ')}}</p><pre>{{item.text}}</pre></details></li></ol>
    <details v-if="plan.notes.length" :open="plan.notes.length<=20"><summary>转换差异及未支持项（{{plan.notes.length}}）</summary><ul><li v-for="n in plan.notes" :key="n">{{n}}</li></ul></details>
    <div class="form-actions"><VBtn type="button" color="primary" variant="flat" :disabled="pending||!plan.applicable" @click="apply"><CheckCircle2 :size="18"/>确认导入</VBtn></div>
   </div>
   <div v-else class="preview-empty"><FileSearch :size="32" :stroke-width="1.5"/><p>{{pending?'正在处理资源…':'选择资源后点击“预览转换”。'}}</p></div>
  </VCard>
 </div>
 <p v-else class="workspace-card muted">请先创建或选择一个世界。</p>
 <VAlert v-if="notice" type="error" variant="tonal" role="alert">{{notice}}</VAlert>
</section>
</template>
<style scoped>
.creative{max-width:100%;min-width:0;display:grid;gap:16px;overflow-wrap:anywhere}
.asset-row svg{flex:none;color:var(--muted)}
.asset-text small{display:block;overflow-wrap:anywhere}
.resource-card,.import-card,.preview{padding:24px;border:1px solid var(--line);background:var(--surface);border-radius:var(--radius-card,12px);min-width:0;margin-bottom:0}
.card-heading{display:flex;align-items:center;gap:8px;margin-bottom:8px}
.card-heading svg{flex:none;color:var(--muted)}
.card-heading h2{font-size:16px}
.asset-row{display:flex;gap:12px;align-items:center;flex-wrap:wrap;border-top:1px solid var(--line-soft);margin-top:12px;padding-top:12px}
.asset-text{flex:1;min-width:90px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.import-layout{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);align-items:start;gap:24px}
.import-card fieldset{border:0;padding:0;margin:16px 0 0;min-width:0;max-width:640px}
.import-card label{display:grid;gap:8px;margin:16px 0 8px;font-weight:500;min-width:0}
.import-card input,.import-card select,.import-card textarea{width:100%;min-width:0}
.import-card textarea{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:12px;overflow-wrap:anywhere}
.target-note{font-size:12px;color:var(--muted);background:var(--panel);padding:12px;border-radius:var(--radius-control,8px)}
.input-meta{text-align:right;font-size:12px}
.form-actions{border-top:1px solid var(--line-soft);padding-top:16px;margin-top:20px;display:flex;justify-content:flex-end}
.preview-content{display:grid;gap:12px;margin-top:16px;min-width:0}
.preview-metrics{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.preview-metrics>div{display:grid;background:var(--panel);border-radius:var(--radius-control,8px);padding:12px}
.preview-metrics strong{font-size:16px}
.preview-empty{display:grid;place-items:center;text-align:center;gap:12px;min-height:120px;color:var(--muted)}
.preview pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:24rem;overflow:auto;padding:12px;background:var(--panel);border-radius:var(--radius-control,8px)}
.preview details{border:1px solid var(--line-soft);border-radius:var(--radius-control,8px);padding:4px 12px;min-width:0}
.preview summary{cursor:pointer;padding-block:8px}
.preview ol,.preview ul{margin:0;padding-left:20px}
.preview li{margin:8px 0;overflow-wrap:anywhere}
.creative :deep(.v-btn){max-width:100%;text-transform:none;letter-spacing:normal}.creative :deep(.v-btn__content){gap:8px;white-space:normal;overflow-wrap:anywhere;min-width:0}.creative .preview :deep(.v-card__underlay){pointer-events:none}
@media(max-width:1100px){.import-layout{grid-template-columns:1fr}.import-card{max-width:688px;width:100%}}
@media(max-width:580px){.resource-card,.import-card,.preview{padding:16px}.preview-empty{min-height:100px}}
</style>
