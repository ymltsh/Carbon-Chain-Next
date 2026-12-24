import {ref, computed, onMounted, onUnmounted} from 'vue'
import {decodeRoute} from './workspaceRoute'
import {loadDraft, acknowledge, type Draft} from './drafts'
export interface World {id:number; name:string;language:string;render:string;lore:string;identity:string}
export interface Person {id:number;world:number;name:string;persona:string;configured:boolean}
export interface Letter {id:number;request:string|null;reply_to:number|null;sent:number;due:number;body:string;status:string;failure:string|null;needs_route:boolean}
export type Summary=Omit<Letter,'body'>&{preview:string}
export const failureText:Record<string,string>={
 invalid_decision:'自主判断格式无效，未安排后续操作。', autonomy_changed:'自主设置已变更，旧结果未写入。',
 autonomy_cancelled:'你取消了计划或关闭了自主模式。原信保留，可手动重试。', plan_coalesced:'积压计划已合并，这封信的计划未继续执行。可手动重试。',
 timeout:'模型请求超时。', connection:'模型连接失败。', credentials:'模型凭据未通过验证。',
 limit:'模型服务限额或限流。', empty:'模型未返回有效正文。', provider:'模型服务失败。',
 interrupted:'生成期间投递中断，无法确定服务商是否已处理。再次尝试可能产生第二次费用。'
}

export function useMailbox(){
const catalog=ref<{mailbox:string;worlds:World[];people:Person[];configured:boolean;delay:number}>({mailbox:'',worlds:[],people:[],configured:false,delay:0})
const world=ref(0), person=ref(0), busy=ref(false), error=ref(''), ready=ref(false)
const worlds=computed(()=>catalog.value.worlds), current=computed(()=>worlds.value.find(w=>w.id===world.value))
const people=computed(()=>catalog.value.people.filter(p=>p.world===world.value))
const pal=computed(()=>people.value.find(p=>p.id===person.value))
const letters=ref<Summary[]>([]), active=ref(0), offset=ref(0), total=ref(0), pageSize=ref(50)
const meta=ref<Summary>(), body=ref<{person:number;id:number;body:string}>()
let pageTag='',tagKey='',pendingPage='',pendingDetail='',detailSeq=0
const loadingList=ref(false)
const reading=computed(()=>body.value?.person===person.value&&body.value?.id===active.value?body.value.body:undefined)
const drafts=new Map<string,Draft>()
const draft=ref<Draft>(), locked=ref(false)
const mailboxWarning='此地址已切换信箱，已暂停提交。当前草稿仍可复制；准备好后刷新以打开新信箱。'
const selected=computed<Letter|undefined>(()=>meta.value&&reading.value!==undefined?{...meta.value,body:reading.value}:undefined)
const canSend=computed(()=>!!pal.value?.configured)
let catalogSeq=0
async function updateCatalog(){const token=++catalogSeq,next=await api('catalog');if(!locked.value&&token===catalogSeq){catalog.value=next;await refresh()}}
async function reroute(){
 const letter=selected.value, id=person.value
 if(!letter||!letter.needs_route)return
 const cfg=await api('settings'), dest=cfg.bindings['person:'+id]??cfg.bindings.default??'env'
 const p=cfg.providers.find((item:{ref:string})=>item.ref===dest)
 if(!p?.configured)throw Error('请先选择可用的投递目标。')
 if(confirm('将这封原信和这位笔友可见的近期历史交给 '+p.name+'（'+p.model+'，'+p.base_url+'）生成回信？可能产生费用。')){
  await api('reroute/'+letter.id,{ref:p.ref,revision:p.revision});await refresh()
 }
}
const now=ref(Date.now()/1000)
async function api(path:string,data?:object,etag?:string){
 if(locked.value)throw Error(mailboxWarning)
 const headers:Record<string,string>={}
 if(catalog.value.mailbox)headers['X-Mailbox-ID']=catalog.value.mailbox
 if(data)headers['Content-Type']='application/json'
 if(etag)headers['If-None-Match']=etag
 const res=await fetch('/api/'+path,{headers,method:data?'POST':'GET',body:data?JSON.stringify(data):undefined})
 if(res.headers.get('X-Mailbox-Changed')==='1'){
  locked.value=true;seq++;throw Error(mailboxWarning)
 }
 if(res.status===304&&etag!==undefined)return null
 if(!res.ok){
  const problem=await res.json().catch(()=>null)
  throw Error(typeof problem?.detail==='string'?problem.detail:'请求失败（'+res.status+'），请检查输入和服务状态。')
 }
 const value=await res.json()
 if(path==='catalog' && catalog.value.mailbox && value.mailbox!==catalog.value.mailbox){
  locked.value=true;seq++;throw Error(mailboxWarning)
 }
 return etag===undefined?value:{...value,etag:res.headers.get('ETag')||''}
}
async function run(fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;error.value=''
 try{await fn()}catch(e){error.value=String(e)}finally{busy.value=false}
}
// Tab-local navigation metadata only; drafts are still stored independently.
function viewKey(id?:number){return 'inbox-view:'+catalog.value.mailbox+':'+(id??'current')}
function rememberView(){
 if(!person.value||locked.value)return
 try{sessionStorage.setItem(viewKey(person.value),JSON.stringify({offset:offset.value,active:active.value}));sessionStorage.setItem(viewKey(),String(person.value))}catch{}
}
function restoreView(id:number){
 try{
  const saved=JSON.parse(sessionStorage.getItem(viewKey(id))||'null')
  if(saved&&Number.isSafeInteger(saved.offset)&&saved.offset>=0&&saved.offset%50===0&&Number.isSafeInteger(saved.active)&&saved.active>=0){
   offset.value=saved.offset;active.value=saved.active
  }
 }catch{}
}
function choose(id:number,view?:{offset:number;active:number}){
 person.value=id;active.value=0;letters.value=[];meta.value=undefined;body.value=undefined
 offset.value=0;total.value=0;loadingList.value=!!id;++seq;++detailSeq;pageTag=tagKey=pendingPage=pendingDetail=''
 if(id){if(view){offset.value=view.offset;active.value=view.active}else restoreView(id);rememberView()}
 const key=catalog.value.mailbox+':'+id
 if(id){
  let entry=drafts.get(key)
  if(!entry){entry=loadDraft(catalog.value.mailbox,id);drafts.set(key,entry)}
  draft.value=entry
 }else{draft.value=undefined}
 if(id)void refresh().catch(()=>{if(person.value===id&&!locked.value)error.value='无法读取信件'})
}
function switchWorld(id:number){world.value=id;choose(people.value[0]?.id||0)}
let seq=0
async function loadDetail(){
 const id=person.value,letter=active.value,key=id+':'+letter
 if(!id||!letter||locked.value||reading.value!==undefined||pendingDetail===key)return
 const token=++detailSeq;pendingDetail=key
 try{
  const result=await api('letters/'+id+'/'+letter)
  if(!locked.value&&token===detailSeq&&person.value===id&&active.value===letter)body.value={person:id,id:letter,body:result.body}
 }finally{if(token===detailSeq)pendingDetail=''}
}
function selectLetter(item:Summary){
 if(active.value!==item.id){active.value=item.id;body.value=undefined;++detailSeq;pendingDetail=''}
 meta.value=item;rememberView();const id=person.value;void loadDetail().catch(()=>{if(person.value===id&&active.value===item.id&&!locked.value)error.value='暂时无法读取信件正文'})
}
async function flip(delta:number){
 const next=offset.value+delta*pageSize.value
 if(next<0||next>=total.value)return
 offset.value=next;rememberView();await refresh()
}
async function refresh(force=true){
 if(locked.value)return
 const id=person.value;if(!id){await api('catalog');return}
 const start=offset.value,selection=active.value,key=id+':'+start+':'+selection
 if(!force&&pendingPage)return
 const ticket=++seq;pendingPage=key
 if(!letters.value.length&&!meta.value)loadingList.value=true
 try{
  const rows=await api('letters/'+id+'/page?offset='+start+(selection?'&selected='+selection:''),undefined,tagKey===key?pageTag:'')
  if(locked.value||person.value!==id||ticket!==seq||offset.value!==start||active.value!==selection)return
  if(rows){
   pageTag=rows.etag;tagKey=key
   letters.value=rows.rows;total.value=rows.total;pageSize.value=rows.size
   if(start>=rows.total&&start>0){offset.value=Math.max(0,Math.floor((rows.total-1)/pageSize.value)*pageSize.value);rememberView();await refresh();return}
   if(selection&&!rows.selected){active.value=0;meta.value=undefined;body.value=undefined;++detailSeq;pendingDetail=''}
   if(!active.value&&letters.value.length)selectLetter(letters.value[0])
   else if(selection){meta.value=rows.selected??undefined}
  }
  await loadDetail()
 }finally{if(ticket===seq){pendingPage='';loadingList.value=false}}
}

async function sendDraft():Promise<boolean>{
 const id=person.value,d=draft.value
 if(!canSend.value||locked.value||!d)return false
 const sent={id:d.id,body:d.body}
 const result=await api('letters',{person:id,body:sent.body,request:sent.id})
 if(locked.value)return false
 const cleared=acknowledge(d,sent)
 if(draft.value?.key!==d.key||person.value!==id)return false
 active.value=result.id;meta.value=undefined;body.value=undefined;++detailSeq;pendingDetail=''
 offset.value=0;rememberView();await refresh()
 return cleared&&draft.value?.key===d.key&&!d.body
}
function label(l:Pick<Summary,'status'|'due'|'needs_route'>){
 if(l.status==='incoming')return '来信'
 if(l.status==='no_reply')return '笔友未回信'
 if(l.status==='deferred')return '笔友暂缓回信'
 if(l.status==='waiting_budget')return '等待自主预算'
 if(l.status==='waiting_actor')return '自主生成暂停'
 if(l.needs_route||l.status==='paused_provider')return '等待选择投递目标'
 if(l.status==='generating')return '正在生成回信'
 if(l.status==='failed')return '回信生成失败'
 return l.due>now.value?'投递中':'已送达'
}

let timer:number|undefined
const initialize=()=>run(async()=>{
 catalog.value=await api('catalog')
 const route=decodeRoute(location.hash)
 if(route.box){
  const w=route.box===catalog.value.mailbox?worlds.value.find(x=>x.id===route.world):undefined
  const p=catalog.value.people.find(x=>x.id===route.person&&x.world===w?.id)
  world.value=w?.id||0;choose(p?.id||0,{offset:p?route.offset:0,active:p?route.letter:0})
 }else{
  let saved=0;try{saved=Number(sessionStorage.getItem(viewKey()))}catch{}
  const remembered=catalog.value.people.find(p=>p.id===saved)
  if(remembered){world.value=remembered.world;choose(remembered.id)}else switchWorld(worlds.value[0]?.id||0)
 }
 ready.value=true
 if(timer===undefined)timer=window.setInterval(()=>{now.value=Date.now()/1000;void refresh(false).catch(()=>{if(!locked.value)error.value='暂时无法收信'})},2000)
})
onMounted(initialize)
onUnmounted(()=>{if(timer!==undefined)clearInterval(timer)})
return {catalog,world,person,busy,error,ready,worlds,current,people,pal,letters,active,offset,total,pageSize,meta,reading,
 draft,locked,mailboxWarning,selected,canSend,loadingList,updateCatalog,reroute,api,run,choose,switchWorld,selectLetter,flip,refresh,sendDraft,initialize,label}
}
