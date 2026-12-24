// Two task surfaces, one local mailbox. URLs carry only validated enum/ID
// navigation metadata; console scope is deliberately distinct from reading.
export type Page='mail'|'overview'|'people'|'models'|'runtime'|'study'|'creative'|'autonomy'
export interface Location {page:Page;section:string;box:string;world:number;person:number;letter:number;offset:number;reader:boolean;adminWorld:number;adminPerson:number}
const sections:Record<Page,string[]>={mail:[''],overview:[''],people:[''],models:['connections','routing'],runtime:['startup','backups'],study:[''],creative:[''],autonomy:['']}
function number(s:string|null){const n=Number(s);return Number.isSafeInteger(n)&&n>=0?n:0}
function valid(name:string|undefined):name is Page{return !!name&&Object.hasOwn(sections,name)}
export function decodeRoute(hash:string):Location{
 const [path,query='']=hash.replace(/^#\/?/,'').split('?')
 const [name,sub,detail]=path.split('/')
 const namespace=name==='console'
 // Migrate previously published hashes such as #/models/routing, #/runtime
 // and #/creative. Their old world/person were both admin and reading scope.
 const page:Page=namespace?(valid(sub)&&sub!=='mail'?sub:'overview'):valid(name)?name:'mail'
 const section=namespace?detail:sub
 const q=new URLSearchParams(query),world=number(q.get('world')),person=number(q.get('person'))
 const adminWorld=q.has('scopeWorld')?number(q.get('scopeWorld')):world
 const adminPerson=q.has('scopePerson')?number(q.get('scopePerson')):person
 return {page,section:sections[page].includes(section)?section:sections[page][0],box:q.get('box')||'',world,person,letter:number(q.get('letter')),offset:Math.floor(number(q.get('offset'))/50)*50,reader:q.get('view')==='reader',adminWorld,adminPerson}
}
export function encodeRoute(s:Location){
 const q=new URLSearchParams()
 if(s.box){
  q.set('box',s.box)
  if(s.world)q.set('world',String(s.world))
  if(s.person){q.set('person',String(s.person));if(s.letter)q.set('letter',String(s.letter));if(s.offset)q.set('offset',String(s.offset));if(s.reader)q.set('view','reader')}
  if(s.page!=='mail'){q.set('scopeWorld',String(s.adminWorld));q.set('scopePerson',String(s.adminPerson))}
 }
 return (s.page==='mail'?'#/mail':'#/console/'+s.page)+(s.section?'/'+s.section:'')+(q.size?'?'+q:'')
}
export function routeSection(page:Page){return sections[page][0]}
