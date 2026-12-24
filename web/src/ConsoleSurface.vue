<script setup lang="ts">
import {computed,nextTick,onMounted,onUnmounted,ref,watch} from 'vue'
import {ArrowLeft,Menu,Moon,Orbit,RefreshCw,ShieldAlert,Sun,Users} from 'lucide-vue-next'
import type {World,Person} from './useMailbox'
import type {Page} from './workspaceRoute'
import WorkspaceNavigation from './WorkspaceNavigation.vue'
import ConsoleOverview from './ConsoleOverview.vue'
import WorldPeople from './WorldPeople.vue'
import CreativeImport from './CreativeImport.vue'
import AutonomySettings from './AutonomySettings.vue'
import ModelSettings from './ModelSettings.vue'
import RuntimeSettings from './RuntimeSettings.vue'
import StudySettings from './StudySettings.vue'

const props=defineProps<{page:Page;section:string;href:(page:Page)=>string;catalog:{mailbox:string;people:Person[];worlds:World[];configured:boolean;delay:number};world:number;person:number;api:(path:string,data?:object)=>Promise<any>;dark:boolean;locked:boolean;ready:boolean;busy:boolean;error:string;routeWarning:string;notice?:string;mailboxWarning:string}>()
const emit=defineEmits<{navigate:[page:Page,section?:string];toggleTheme:[];selectWorld:[id:number];selectPerson:[id:number];changed:[scope:{world:number;person:number}];imported:[id:number];openMailbox:[id:number];available:[enabled:boolean];initialize:[];refresh:[]}>()
const current=computed(()=>props.catalog.worlds.find(w=>w.id===props.world))
const people=computed(()=>props.catalog.people.filter(p=>p.world===props.world))
const pal=computed(()=>people.value.find(p=>p.id===props.person))
const navOpen=ref(false),navButton=ref<HTMLButtonElement>(),workbench=ref<HTMLElement>()
let screen:MediaQueryList|undefined
function focusWork(){void nextTick(()=>workbench.value?.focus({preventScroll:true}))}
function closeNav(restore=true){if(!navOpen.value)return;navOpen.value=false;if(restore)void nextTick(()=>navButton.value?.focus())}
function toggleNav(){if(navOpen.value){closeNav();return}navOpen.value=true;void nextTick(()=>(document.querySelector<HTMLElement>('#app-navigation a[aria-current=page]')??document.querySelector<HTMLElement>('#app-navigation a'))?.focus())}
function navigate(page:Page,section?:string){closeNav(false);emit('navigate',page,section);if(page===props.page&&(!section||section===props.section))focusWork()}
function handleNavKeys(e:KeyboardEvent){
 if(!navOpen.value)return
 if(e.key==='Escape'){e.preventDefault();closeNav();return}
 if(e.key!=='Tab')return
 const nodes=Array.from(document.querySelectorAll<HTMLElement>('#app-navigation button,#app-navigation a')).filter(el=>el.getClientRects().length)
 const first=nodes[0],last=nodes[nodes.length-1]
 if(e.shiftKey&&document.activeElement===first&&last){e.preventDefault();last.focus()}
 else if(!e.shiftKey&&document.activeElement===last&&first){e.preventDefault();first.focus()}
}
function resize(){if(screen&&!screen.matches)closeNav(false)}
onMounted(()=>{screen=window.matchMedia('(max-width:760px)');screen.addEventListener('change',resize)})
onUnmounted(()=>screen?.removeEventListener('change',resize))
watch(()=>[props.page,props.section],()=>{closeNav(false);window.scrollTo({top:0,left:0});focusWork()},{flush:'post'})
</script>
<template>
<div class="console-surface" @keydown="handleNavKeys">
 <a class="skip-link" :inert="navOpen" href="#workbench" @click.prevent="focusWork">跳至控制台内容</a>
 <header class="app-header console-header" :inert="navOpen">
  <div class="brand">
   <button ref="navButton" class="icon-button nav-toggle" type="button" aria-label="打开导航" :aria-expanded="navOpen" aria-controls="app-navigation" @click="toggleNav"><Menu :size="18"/></button>
   <span class="brand-mark"><Orbit :size="24" :stroke-width="1.8"/></span><span class="brand-name">Carbon Chain <em>Next</em></span><span class="console-badge">控制台</span>
  </div>
  <div class="header-tools">
   <span v-if="ready" class="network-status console-status"><span class="status-dot" :class="{available:!locked&&!error}"></span>{{locked?'信箱已变更':error?'读取异常':'信箱已载入'}}</span>
   <v-btn variant="text" class="return-mail" type="button" @click="navigate('mail')"><ArrowLeft :size="18"/>返回信箱</v-btn>
   <v-btn variant="text" type="button" class="icon-button" :aria-label="dark?'切换浅色主题':'切换深色主题'" :title="dark?'切换浅色主题':'切换深色主题'" @click="emit('toggleTheme')"><Sun v-if="dark" :size="18"/><Moon v-else :size="18"/></v-btn>
  </div>
 </header>
 <div class="app-shell console-shell">
  <button v-if="navOpen" class="nav-scrim" tabindex="-1" aria-label="关闭导航遮罩" @click="closeNav()"></button>
  <WorkspaceNavigation :page="page" :href="href" :mobile-open="navOpen" @navigate="navigate" @close="closeNav()"/>
  <main id="workbench" ref="workbench" tabindex="-1" :inert="navOpen">
   <p v-if="locked" role="alert" class="banner danger">{{mailboxWarning}}</p>
   <p v-else-if="error" role="alert" class="banner danger">{{error}}</p>
   <p v-if="routeWarning" role="status" class="banner info">{{routeWarning}}</p>
   <p v-if="notice" role="status" class="banner console-notice">{{notice}}</p>
   <section v-if="!ready" class="initial-state" :aria-busy="busy">
    <ShieldAlert :size="32" stroke-width="1.6"/><h1>{{busy?'正在连接本地服务…':'本地服务暂未连接'}}</h1><p>{{busy?'正在读取当前信箱配置。':'请检查服务是否已启动，再重试连接。'}}</p><v-btn v-if="!busy" color="primary" type="button" @click="emit('initialize')"><RefreshCw :size="18"/>重试连接</v-btn>
   </section>
   <div v-else class="workspace-page" :inert="locked">
    <ConsoleOverview v-if="page==='overview'" :catalog="catalog" @navigate="navigate"/>
    <WorldPeople v-else-if="page==='people'" :api="api" :worlds="catalog.worlds" :people="catalog.people" :world="world" :person="person" :locked="locked" @select-world="emit('selectWorld',$event)" @select-person="emit('selectPerson',$event)" @changed="emit('changed',$event)" @open-mailbox="emit('openMailbox',$event)" @creative="navigate('creative')" @refresh="emit('refresh')"/>
    <ModelSettings v-else-if="page==='models'" :api="api" :people="catalog.people" :section="section==='routing'?'routing':'connections'" @section="navigate('models',$event)" @study="navigate('study')"/>
    <RuntimeSettings v-else-if="page==='runtime'" :api="api" :section="section==='backups'?'backups':'startup'" @section="navigate('runtime',$event)"/>
    <StudySettings v-else-if="page==='study'" :api="api" @available="emit('available',$event)"/>
    <template v-else-if="page==='creative'||page==='autonomy'">
     <header class="workspace-title"><h1>{{page==='creative'?'创作资源':'自主笔友'}}</h1><p>{{page==='creative'?'管理当前世界的角色卡，以及当前笔友的世界书和预设。':'仅配置当前选中的笔友。查看计划与记录不会触发模型。'}}</p></header>
     <v-card class="workspace-card scope-bar">
      <label>世界<select aria-label="工作区世界" :value="world" @change="emit('selectWorld',Number(($event.target as HTMLSelectElement).value))"><option value="0" disabled>选择世界</option><option v-for="w in catalog.worlds" :key="w.id" :value="w.id">{{w.name}}</option></select></label>
      <label>笔友<select aria-label="工作区笔友" :value="person" @change="emit('selectPerson',Number(($event.target as HTMLSelectElement).value))"><option value="0">请选择</option><option v-for="p in people" :key="p.id" :value="p.id">{{p.name}}</option></select></label>
      <v-btn v-if="pal" variant="outlined" class="scope-open" type="button" @click="emit('openMailbox',pal.id)">打开此笔友信箱</v-btn>
     </v-card>
     <CreativeImport v-if="page==='creative'&&current" :key="catalog.mailbox+':'+world+':'+person" :api="api" :world="world" :person="person" :world-name="current.name" :person-name="pal?.name||''" @changed="emit('imported',$event)"/>
     <AutonomySettings v-else-if="page==='autonomy'&&pal" :key="catalog.mailbox+':'+person" :api="api" :person="person" :name="pal.name"/>
     <section v-else class="workspace-card simple-empty"><Users :size="32"/><p>{{page==='creative'?'请先选择或创建世界。':'请选择要管理的笔友。'}}</p><button type="button" class="outline" @click="navigate('people')">管理世界与笔友</button></section>
    </template>
   </div>
  </main>
 </div>
</div>
</template>
<style scoped>
.console-surface{min-width:0;min-height:100dvh}
.console-header .console-badge{background:transparent;color:var(--muted);padding:0 0 0 12px;border-left:1px solid var(--line-soft);font-size:14px;font-weight:400;white-space:nowrap;margin-left:4px}
.console-header .return-mail{white-space:nowrap;background:transparent}
.console-header .return-mail:hover{background:var(--panel)}
.console-header .brand{flex:1}
.console-header .header-tools{flex:none}
.console-status{font-size:12px}.console-notice{background:var(--surface);color:var(--text)}.scope-open{grid-column:1/-1;justify-self:end}
.console-shell main{min-width:0}
@media(min-width:1000px){.scope-open{grid-column:3}}
@media(max-width:760px){.console-header .brand-name{white-space:nowrap}.console-header .console-badge{margin-left:0}.console-header .return-mail{padding-inline:12px}.console-header .brand-mark{display:none}.console-header .header-tools{gap:2px}}
@media(max-width:540px){.console-header .brand-name{display:none}.console-header .brand{gap:4px}.console-header .console-badge{padding-inline:8px}.console-header .return-mail{padding-inline:8px}}
</style>
