<script setup lang="ts">
import {ref, computed, onMounted, onUnmounted} from 'vue'
import {Orbit, Plus, Mail, Feather, Globe2} from 'lucide-vue-next'
interface World {id:number; name:string;language:string;render:string;lore:string}
interface Person {id:number;world:number;name:string;persona:string}
interface Letter {id:number;reply_to:number|null;sent:number;due:number;body:string;status:string}
const catalog=ref<{worlds:World[];people:Person[];configured:boolean;delay:number}>({worlds:[],people:[],configured:false,delay:0})
const world=ref(0), person=ref(0), busy=ref(false), error=ref(''), ready=ref(false)
const worlds=computed(()=>catalog.value.worlds), current=computed(()=>worlds.value.find(w=>w.id===world.value))
const people=computed(()=>catalog.value.people.filter(p=>p.world===world.value))
const pal=computed(()=>people.value.find(p=>p.id===person.value))
const letters=ref<Letter[]>([]), active=ref(0), draft=ref(''), requestId=ref('')
const selected=computed(()=>letters.value.find(l=>l.id===active.value))
const editor=ref<HTMLDialogElement>(),mode=ref(''),name=ref(''),notes=ref(''),language=ref('大陆通用语'),render=ref('英语')
const now=ref(Date.now()/1000)
function uuid(){
 const b=crypto.getRandomValues(new Uint8Array(16));b[6]=b[6]&15|64;b[8]=b[8]&63|128
 return Array.from(b,(n,i)=>([4,6,8,10].includes(i)?'-':'')+n.toString(16).padStart(2,'0')).join('')
}
async function api(path:string,data?:object){
 const res=await fetch('/api/'+path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})
 if(!res.ok)throw Error('请求失败（'+res.status+'），请检查输入和服务状态。')
 return res.json()
}
async function run(fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;error.value=''
 try{await fn()}catch(e){error.value=String(e)}finally{busy.value=false}
}
function choose(id:number){
 person.value=id;active.value=0;letters.value=[]
 const saved=JSON.parse(localStorage.getItem('draft:'+id)||'{}')
 draft.value=saved.body||'';requestId.value=saved.id||uuid()
 if(id)void refresh().catch(()=>error.value='无法读取信件')
}
function switchWorld(id:number){world.value=id;choose(people.value[0]?.id||0)}
let seq=0
async function refresh(){
 const id=person.value;if(!id)return
 const ticket=++seq, rows:Letter[]=await api('letters/'+id)
 if(person.value!==id||ticket!==seq)return
 letters.value=rows.reverse()
 if(!active.value)active.value=rows[0]?.id||0
}
function edit(kind:string){mode.value=kind;name.value='';notes.value='';error.value='';editor.value?.showModal()}
async function submit(){
 await run(async()=>{
  const id=person.value,kind=mode.value
  if(kind==='写信'){
   if(!catalog.value.configured)return
   const result=await api('letters',{person:id,body:draft.value,request:requestId.value})
   localStorage.removeItem('draft:'+id);draft.value='';requestId.value=uuid()
   active.value=result.id;editor.value?.close();await refresh();return
  }
  const w=kind==='新建世界'
  const result=await api(w?'worlds':'people',w?{name:name.value,lore:notes.value,language:language.value,render:render.value}:{name:name.value,persona:notes.value,world:world.value})
  catalog.value=await api('catalog')
  if(w)switchWorld(result.id);else choose(result.id)
  editor.value?.close()
 })
}
function storeDraft(){
 requestId.value=uuid()
 localStorage.setItem('draft:'+person.value,JSON.stringify({body:draft.value,id:requestId.value}))
}
function label(l:Letter){
 if(l.reply_to)return '来信'
 if(l.status==='failed')return '回信生成失败'
 return l.due>now.value?'投递中':'已送达'
}
let timer:number
onMounted(()=>run(async()=>{
 catalog.value=await api('catalog');ready.value=true;switchWorld(worlds.value[0]?.id||0)
 timer=window.setInterval(()=>{now.value=Date.now()/1000;void refresh().catch(()=>error.value='暂时无法收信')},2000)
}))
onUnmounted(()=>clearInterval(timer))
</script>
<template>
<header><Orbit :size="27"/><b>Carbon Chain <em>Next</em></b><small v-if="ready">{{catalog.configured?'单程 '+catalog.delay+' 秒':'未配置回信模型'}}</small></header>
<div class="layout">
<aside>
 <div class="row"><span>我的世界</span><button aria-label="新建世界" @click="edit('新建世界')"><Plus/></button></div>
 <select v-if="current" :value="world" @change="switchWorld(Number(($event.target as HTMLSelectElement).value))"><option v-for="w in worlds" :key="w.id" :value="w.id">{{w.name}}</option></select>
 <button v-else @click="edit('新建世界')">添加第一个世界</button>
 <div v-if="current" class="row"><span>通信笔友</span><button aria-label="添加笔友" @click="edit('添加笔友')"><Plus/></button></div>
 <button class="pal" v-for="p in people" :key="p.id" :class="{on:person===p.id}" @click="choose(p.id)"><Mail :size="17"/>{{p.name}}</button>
</aside>
<main>
 <p v-if="error" role="alert">{{error}}</p>
 <section v-if="ready&&!pal" class="welcome"><Globe2 :size="58" stroke-width="1.3"/>
 <h1>{{current?'谁会收到你的第一封信？':'给另一个世界写封信'}}</h1>
 <p>{{current?'给笔友取一个名字，写下对方的生活与性格。':'先为世界取名，再决定那里的人说什么语言。'}}</p>
 <v-btn @click="edit(current?'添加笔友':'新建世界')">{{current?'添加笔友':'新建世界'}}</v-btn></section>
 <template v-if="pal">
 <div class="row"><div><h1>{{pal.name}}</h1><small>{{current?.name}} / {{current?.language}} · {{current?.render}}</small></div>
 <v-btn @click="edit('写信')"><Feather :size="17"/>{{draft?'继续写信':'写信'}}</v-btn></div>
 <div class="box" v-if="selected"><nav><button v-for="l in letters" :key="l.id" :class="{on:l.id===active}" @click="active=l.id">
 <small>{{label(l)}} · {{new Date(l.sent*1000).toLocaleDateString()}}</small><strong>{{l.body.slice(0,60)}}</strong></button></nav>
 <article><div class="row"><b>{{selected.reply_to?pal.name:'我'}}</b><small>{{new Date(selected.sent*1000).toLocaleString()}}</small></div>
 <p>{{selected.body}}</p><v-btn v-if="selected.status==='failed'" :disabled="busy||!catalog.configured" @click="run(async()=>{await api('retry/'+selected?.id,{});await refresh()})">重试生成回信</v-btn>
 </article></div>
 <section v-else class="welcome"><Mail :size="42"/><h2>还没有往来信件</h2><p>写下今天最想和 {{pal.name}} 分享的一件事。</p></section>
 </template>
</main></div>
<dialog ref="editor" @cancel="busy&&$event.preventDefault()"><form @submit.prevent="submit">
 <h2>{{mode==='写信'?'致 '+pal?.name:mode}}</h2>
 <template v-if="mode!=='写信'">
 <label>名称<input required maxlength="80" v-model.trim="name"/></label>
 <template v-if="mode==='新建世界'"><label>世界内语言<input required maxlength="80" v-model.trim="language"/></label><label>实际书写语言<input required maxlength="80" v-model.trim="render"/></label></template>
 <label>{{mode==='新建世界'?'世界背景':'人物设定'}}<textarea required maxlength="12000" v-model.trim="notes" rows="5"/></label>
 </template>
 <textarea v-else aria-label="正文" placeholder="见字如面……" required maxlength="12000" rows="11" :readonly="busy" v-model="draft" @input="storeDraft"/>
 <p v-if="error" role="alert">{{error}}</p>
 <p class="hint" v-if="mode==='写信'&&!catalog.configured">草稿保存在此浏览器。请在服务端设置 NEXT_MODEL 和 NEXT_API_KEY，重启后刷新页面即可寄信。</p>
 <div class="row"><button type="button" :disabled="busy" @click="editor?.close()">{{mode==='写信'?'稍后再写':'取消'}}</button>
 <v-btn type="submit" :disabled="busy||(mode==='写信'&&!catalog.configured)">{{mode==='写信'?'寄出信件':'保存'}}</v-btn></div>
</form></dialog>
</template>
