<script setup lang="ts">
import {ref,computed,watch,nextTick} from 'vue'
import {Orbit,Mail,Feather,Globe2,Sun,Moon,ChevronDown,ArrowLeft,ArrowRight,BookOpen,PenLine,Users,Check,RefreshCw,SlidersHorizontal} from 'lucide-vue-next'
import {failureText,type useMailbox,type Summary} from './useMailbox'
import type {Page} from './workspaceRoute'
const props=defineProps<{mailbox:ReturnType<typeof useMailbox>;dark:boolean;mobilePane:'list'|'reader';unreadCount:number;isUnread:(l:Summary)=>boolean;studyEnabled:boolean;routeWarning:string;href:(page:Page)=>string}>()
const emit=defineEmits<{navigate:[page:Page];toggleTheme:[];selectWorld:[id:number];selectPerson:[id:number];openLetter:[l:Summary];back:[];flip:[n:number];compose:[];review:[person:number,letter:number,body:string]}>()
const {catalog,world,person,busy,error,ready,worlds,current,people,pal,letters,active,offset,total,pageSize,meta,draft,locked,mailboxWarning,selected,canSend,loadingList,reroute,api,run,refresh,initialize,label}=props.mailbox
const addressOpen=ref(false)
watch(person,()=>addressOpen.value=false)
// Explicit locale hints only from the owner's configured display language.
// Never classify, translate, or rewrite a letter to infer its language.
const readingLang=computed(()=>{
 const render=(current.value?.render||'').trim().toLowerCase()
 const known:Record<string,string>={'简体中文':'zh-Hans','中文':'zh-Hans','zh-hans':'zh-Hans','繁體中文':'zh-Hant','繁体中文':'zh-Hant','zh-hant':'zh-Hant','日语':'ja','日文':'ja','日本語':'ja','japanese':'ja','ja':'ja','韩语':'ko','韓語':'ko','한국어':'ko','korean':'ko','ko':'ko','英语':'en','english':'en','en':'en'}
 return Object.hasOwn(known,render)?known[render]:undefined
})
const delayText=computed(()=>catalog.value.delay>=3600?Math.round(catalog.value.delay/3600*10)/10+' 小时':catalog.value.delay>=60?Math.round(catalog.value.delay/60*10)/10+' 分钟':catalog.value.delay+' 秒')
function focusWork(){void nextTick(()=>document.getElementById('workbench')?.focus({preventScroll:true}))}
function link(e:MouseEvent,page:Page){if(e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();emit('navigate',page)}
</script>
<template>
 <a class="skip-link" href="#workbench" @click.prevent="focusWork">跳至通信工作台</a>
 <header class="app-header mail-header">
  <div class="brand"><span class="brand-mark"><Orbit :size="24" :stroke-width="1.8"/></span><span class="brand-name">Carbon Chain <em>Next</em></span></div>
  <div class="header-tools">
   <a class="surface-switch outline" :href="href('overview')" @click="link($event,'overview')"><SlidersHorizontal :size="18"/><span>控制台</span></a>
   <button class="icon-button" type="button" :aria-label="dark?'切换浅色主题':'切换深色主题'" :title="dark?'切换浅色主题':'切换深色主题'" @click="emit('toggleTheme')"><Sun v-if="dark" :size="18"/><Moon v-else :size="18"/></button>
  </div>
 </header>
 <div class="mail-shell mail-layout">
  <aside class="address-book" aria-label="通讯录" :class="{'address-open':addressOpen||!pal}">
   <button class="mobile-address-toggle" type="button" :aria-expanded="addressOpen||!pal" aria-controls="address-content" @click="addressOpen=!addressOpen"><Users :size="18"/> 通讯录 <span>{{pal?.name||'选择笔友'}}</span><ChevronDown :size="18"/></button>
   <div id="address-content" class="address-content">
    <div class="aside-title"><h2>通讯录</h2></div>
    <template v-if="worlds.length">
     <p class="directory-label">世界</p>
     <label class="world-select"><Globe2 :size="18"/><select aria-label="选择世界" :value="world" :disabled="locked" @change="emit('selectWorld',Number(($event.target as HTMLSelectElement).value))"><option value="0" disabled>选择世界</option><option v-for="w in worlds" :key="w.id" :value="w.id">{{w.name}}</option></select></label>
     <div v-if="current" class="section-heading contacts-heading"><span>笔友 <small>{{people.length}}</small></span></div>
     <div v-if="current" class="pal-list">
      <button class="pal" v-for="p in people" :key="p.id" :class="{on:person===p.id}" :aria-current="person===p.id?'true':undefined" :aria-label="p.name" :disabled="locked" @click="emit('selectPerson',p.id)"><span class="avatar">{{p.name.slice(0,1).toUpperCase()}}</span><span class="pal-name">{{p.name}}</span><Check v-if="person===p.id" :size="18" aria-hidden="true"/></button>
      <p v-if="!people.length" class="sidebar-empty">此世界暂无笔友。</p>
     </div>
    </template>
    <p v-else class="sidebar-empty">暂无笔友。</p>
   </div>
  </aside>
  <main id="workbench" tabindex="-1" class="mail-workbench" aria-label="通信">
   <p v-if="locked" role="alert" class="banner danger">{{mailboxWarning}}</p>
   <p v-else-if="error" role="alert" class="banner danger">{{error}}</p>
   <p v-if="routeWarning" role="status" class="banner info">{{routeWarning}}</p>
   <section v-if="!ready" class="initial-state" :aria-busy="busy"><Mail :size="32" stroke-width="1.5"/><h1>{{busy?'正在打开信箱…':'暂时无法打开信箱'}}</h1><p>{{busy?'请稍候。':'可以稍后重试，草稿仍保存在当前浏览器。'}}</p><button v-if="!busy" class="outline" @click="initialize"><RefreshCw :size="18"/>重试连接</button></section>
   <section v-else-if="!pal" class="mail-empty"><Mail :size="32" stroke-width="1.5"/><h1>{{!catalog.people.length||current&&!people.length?'还没有笔友':'选择一位笔友'}}</h1><p>{{!catalog.people.length?'创建笔友后，就可以开始通信。':current&&!people.length?'这个世界还没有笔友。':'在通讯录中选择你希望联系的人。'}}</p><a v-if="!catalog.people.length||current&&!people.length" class="surface-switch primary" :href="href('people')" @click="link($event,'people')">前往控制台 <ArrowRight :size="16"/></a></section>
   <template v-else>
    <section class="workbench-head">
     <div class="heading-main"><div class="eyebrow path"><Globe2 :size="16"/>{{current?.name}}</div><h1>{{pal.name}}</h1><p>{{current?.language}} · {{current?.render}} <span class="separator">·</span> 单程 {{delayText}}</p></div>
     <div class="workbench-actions"><button class="primary write-btn" @click="emit('compose')"><Feather :size="18"/>{{draft?.body?'继续写信':'写信'}}</button></div>
    </section>
    <div v-if="!canSend" class="banner info"><span><b>暂时无法寄出信件。</b> 可以先写草稿，配置完成后再寄出。</span><a class="surface-switch quiet" :href="href('models')" @click="link($event,'models')">前往控制台 <ArrowRight :size="16"/></a></div>
    <div v-if="loadingList&&!letters.length&&!meta" class="initial-state" role="status" aria-live="polite">正在整理信件…</div>
    <div class="mailbox-grid" v-else-if="letters.length||meta" :data-mobile-pane="mobilePane">
     <nav class="letter-list" id="letter-list" tabindex="-1" aria-label="往来信件">
      <div class="list-header"><div><h2>往来信件</h2><small>共 {{total}} 封 · 本页 {{unreadCount}} 封未读</small></div><button class="icon-button small" title="刷新信件" aria-label="刷新信件" @click="run(()=>refresh())" :disabled="busy||locked"><RefreshCw :size="18"/></button></div>
      <button class="letter-row" v-for="l in letters" :key="l.id" :class="{on:l.id===active,unread:isUnread(l)}" :aria-current="l.id===active?'true':undefined" @click="emit('openLetter',l)">
       <span class="letter-glyph" :class="{incoming:l.status==='incoming'}"><Mail v-if="l.status==='incoming'" :size="18"/><PenLine v-else :size="18"/></span>
       <span class="letter-row-text"><span class="letter-row-meta"><span>{{label(l)}}</span><time>{{new Date(l.sent*1000).toLocaleDateString('zh-CN')}}</time></span><strong>{{l.preview}}</strong><span class="unread-label" v-if="isUnread(l)">未读</span></span>
       <Check class="row-check" v-if="l.id===active" :size="16" aria-hidden="true"/>
      </button>
      <div v-if="total>pageSize" class="pagination"><button type="button" :disabled="offset===0" @click="emit('flip',-1)">上一页</button><small>{{Math.floor(offset/pageSize)+1}} / {{Math.ceil(total/pageSize)}}</small><button type="button" :disabled="offset+pageSize>=total" @click="emit('flip',1)">下一页</button></div>
     </nav>
     <article class="reader" id="letter-reader" tabindex="-1" :aria-busy="!selected">
      <button type="button" class="back-list outline" @click="emit('back')"><ArrowLeft :size="18"/>返回信件列表</button>
      <template v-if="selected"><div class="reader-head"><div class="reader-address"><span class="reader-direction">{{selected.status==='incoming'?'来信':'去信'}}</span><h2>{{selected.status==='incoming'?pal.name:'我'}}</h2><time :datetime="new Date(selected.sent*1000).toISOString()">{{new Date(selected.sent*1000).toLocaleString('zh-CN',{hour12:false})}}</time></div><span v-if="selected.status!=='incoming'" class="letter-state">{{label(selected)}}</span></div>
      <p class="letter-body" :lang="readingLang">{{selected.body}}</p><p v-if="selected.failure" class="banner danger">{{failureText[selected.failure]||'这封信没有成功送达，请稍后重试。'}}</p>
      <div class="letter-actions"><button class="primary" v-if="selected.needs_route" :disabled="busy||locked||!canSend" @click="run(reroute)">重新投递</button><button class="primary" v-else-if="selected.status==='failed'" :disabled="busy||locked" @click="run(async()=>{await api('retry/'+selected?.id,{});await refresh()})">重试生成回信</button>
       <button class="outline" v-if="studyEnabled && selected.request && !selected.reply_to" type="button" @click="emit('review',person,selected.id,selected.body)"><BookOpen :size="18"/>复盘这封信</button>
       <button class="outline" type="button" v-if="selected.status==='incoming'" @click="emit('compose')"><Feather :size="18"/>给笔友回信</button>
      </div></template>
      <div v-else class="reading-empty" role="status"><Mail :size="32" stroke-width="1.3"/><p>{{meta?'正在读取信件正文……':'选择一封信开始阅读。'}}</p></div>
     </article>
    </div>
    <section v-else class="mail-empty"><Mail :size="32" stroke-width="1.5"/><h2>尚无往来信件</h2><p>给 {{pal.name}} 写第一封信。</p><button class="primary" @click="emit('compose')"><Feather :size="18"/>写下第一封信</button></section>
   </template>
  </main>
 </div>
</template>
