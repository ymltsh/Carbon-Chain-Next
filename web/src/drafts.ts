// A draft revision keeps its UUID across retries. Editing creates a new revision.
export type Revision = {body:string; id:string}
export type Draft = Revision & {key:string; notice:string; blocked:boolean; stored:boolean}
const idPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
function uuid(){
 const b=crypto.getRandomValues(new Uint8Array(16));b[6]=b[6]&15|64;b[8]=b[8]&63|128
 return Array.from(b,(n,i)=>([4,6,8,10].includes(i)?'-':'')+n.toString(16).padStart(2,'0')).join('')
}
function parse(raw:string):Revision{
 const item=JSON.parse(raw)
 if(!item || typeof item.body!=='string' || typeof item.id!=='string' || !idPattern.test(item.id))throw Error('invalid draft')
 return item
}
const unavailable='草稿未保存在浏览器中。当前页面仍可写信，请在刷新或离开前复制原文。'
const damaged='已存草稿无法读取，原记录未覆盖。请先复制当前正文，可在浏览器站点存储中取回原记录。'
export function loadDraft(mailbox:string, person:number):Draft{
 const key='draft:v2:'+mailbox+':'+person
 const d:Draft={key,body:'',id:uuid(),notice:'',blocked:false,stored:false}
 let raw
 try{raw=localStorage.getItem(key)}catch{d.notice=unavailable;return d}
 if(raw!==null){
  try{const {body,id}=parse(raw);Object.assign(d,{body,id,stored:true})}
  catch{d.blocked=true;d.notice=damaged}
 }
 return d
}
export function changeDraft(d:Draft,body:string){
 Object.assign(d,{body,id:uuid(),stored:false})
 if(d.blocked)return
 try{
  localStorage.setItem(d.key,JSON.stringify({body,id:d.id}))
  d.notice='';d.stored=true
 }catch{d.notice=unavailable}
}
export function acknowledge(d:Draft,sent:Revision){
 if(d.id!==sent.id || d.body!==sent.body)return false
 // Another tab may have edited this slot since this request was sent.
 try{
  const raw=localStorage.getItem(d.key)
  if(raw!==null){
   let other:Revision
   try{other=parse(raw)}catch{d.blocked=true;d.notice=damaged;return false}
   if(other.id!==sent.id || other.body!==sent.body){
    Object.assign(d,other,{notice:'已寄出上一份草稿，保留了浏览器中另一份草稿。',stored:true});return false
   }
   localStorage.removeItem(d.key)
  }
 }catch{d.notice='服务端已确认寄出，但无法清理浏览器草稿。重试原文不会重复寄出。';return false}
 Object.assign(d,{body:'',id:uuid(),notice:'',stored:false});return true
}
