import {ref, computed, watch, onMounted, onUnmounted, type Ref} from 'vue'
import type {Summary, Letter} from './useMailbox'
import {applyThemeTokens} from './uiTheme'

// Appearance is device-local. No mailbox content or credentials are kept here.
export function useAppearance(){
 const preference=ref<'light'|'dark'|null>(null),systemDark=ref(false)
 let media:MediaQueryList|undefined
 const dark=computed(()=>preference.value===null?systemDark.value:preference.value==='dark')
 const apply=()=>applyThemeTokens(dark.value)
 const change=()=>{systemDark.value=!!media?.matches}
 onMounted(()=>{
  media=window.matchMedia('(prefers-color-scheme: dark)');change()
  try{const saved=localStorage.getItem('ccn:appearance');if(saved==='light'||saved==='dark')preference.value=saved}catch{}
  media.addEventListener('change',change);apply()
 })
 watch(dark,apply)
 onUnmounted(()=>media?.removeEventListener('change',change))
 function toggleTheme(){
  preference.value=dark.value?'light':'dark'
  try{localStorage.setItem('ccn:appearance',preference.value)}catch{}
 }
 return {dark,toggleTheme}
}

// Only the currently loaded page is counted. Read marks concern visible,
// arrived incoming mail; there is no server/global unread counter.
export function useReadState(catalog:Ref<{mailbox:string}>,person:Ref<number>,letters:Ref<Summary[]>,selected:Ref<Letter|undefined>,visible:Ref<boolean>){
 const read=ref(new Set<number>())
 const key=computed(()=>catalog.value.mailbox&&person.value?'ccn:read:v1:'+catalog.value.mailbox+':'+person.value:'')
 watch(key,()=>{
  read.value=new Set()
  if(!key.value)return
  try{const ids=JSON.parse(localStorage.getItem(key.value)||'[]');if(Array.isArray(ids))read.value=new Set(ids.filter(Number.isSafeInteger))}catch{}
 },{immediate:true,flush:'sync'})
 watch([selected,visible],([l,shown])=>{
  if(!shown||!l||l.status!=='incoming'||!key.value||read.value.has(l.id))return
  const next=new Set(read.value);next.add(l.id);read.value=next
  // Cap local metadata to avoid growing with every letter forever.
  try{localStorage.setItem(key.value,JSON.stringify([...next].slice(-1000)))}catch{}
 })
 const isUnread=(l:Summary)=>l.status==='incoming'&&!read.value.has(l.id)
 const unreadCount=computed(()=>letters.value.filter(isUnread).length)
 return {isUnread,unreadCount}
}
