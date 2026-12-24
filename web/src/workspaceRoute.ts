// Hash routes need no server-side fallback. Only validated numeric identifiers,
// a mailbox UUID and fixed page/section enum enter the URL; never mail content.
export type Page='mail'|'models'|'runtime'|'study'|'creative'|'autonomy'
export interface Location {page:Page;section:string;box:string;world:number;person:number;letter:number;offset:number;reader:boolean}
const sections:Record<Page,string[]>={mail:[''],models:['connections','routing'],runtime:['startup','backups'],study:[''],creative:[''],autonomy:['']}
function number(s:string|null){const n=Number(s);return Number.isSafeInteger(n)&&n>=0?n:0}
export function decodeRoute(hash:string):Location{
 const [path,query='']=hash.replace(/^#\/?/,'').split('?')
 const [name,sub]=path.split('/')
 const page=Object.hasOwn(sections,name)?name as Page:'mail'
 const q=new URLSearchParams(query)
 return {page,section:sections[page].includes(sub)?sub:sections[page][0],box:q.get('box')||'',world:number(q.get('world')),person:number(q.get('person')),letter:number(q.get('letter')),offset:Math.floor(number(q.get('offset'))/50)*50,reader:q.get('view')==='reader'}
}
export function encodeRoute(s:Location){
 const q=new URLSearchParams()
 if(s.box){q.set('box',s.box);if(s.world)q.set('world',String(s.world));if(s.person){q.set('person',String(s.person));if(s.letter)q.set('letter',String(s.letter));if(s.offset)q.set('offset',String(s.offset));if(s.reader)q.set('view','reader')}}
 return '#/'+s.page+(s.section?'/'+s.section:'')+(q.size?'?'+q:'')
}
export function routeSection(page:Page){return sections[page][0]}
