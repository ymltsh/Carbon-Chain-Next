<script setup lang="ts">
import {ref,computed,watch,nextTick} from 'vue'
import {Orbit,Mail,Feather,Globe2,Sun,Moon,ChevronDown,ArrowLeft,ArrowRight,BookOpen,PenLine,Users,Check,RefreshCw,SlidersHorizontal,Search} from 'lucide-vue-next'
import {failureText,type useMailbox,type Summary} from './useMailbox'
import AppShell from './ui/AppShell.vue'
import type {Page} from './workspaceRoute'
const props=defineProps<{mailbox:ReturnType<typeof useMailbox>;dark:boolean;mobilePane:'list'|'reader';unreadCount:number;isUnread:(l:Summary)=>boolean;studyEnabled:boolean;routeWarning:string;href:(page:Page)=>string}>()
const emit=defineEmits<{navigate:[page:Page];toggleTheme:[];selectWorld:[id:number];selectPerson:[id:number];openLetter:[l:Summary];back:[];flip:[n:number];compose:[];review:[person:number,letter:number,body:string]}>()
const {catalog,world,person,busy,error,ready,worlds,current,people,pal,letters,active,offset,total,pageSize,meta,draft,locked,mailboxWarning,selected,canSend,loadingList,reroute,api,run,refresh,initialize,label}=props.mailbox
const addressOpen=ref(false),filter=ref('')
watch(person,()=>addressOpen.value=false)
watch([person,offset],()=>filter.value='',{flush:'sync'})
// A strictly page-local convenience: no extra API reads or body cache.
const visibleLetters=computed(()=>{const q=filter.value.trim().toLocaleLowerCase();return q?letters.value.filter(l=>[l.preview,label(l)].some(v=>v.toLocaleLowerCase().includes(q))):letters.value})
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
 <AppShell kind="mail">
 <template #skip><a class="skip-link" href="#workbench" @click.prevent="focusWork">跳至通信工作台</a></template>
 <template #brand><div class="brand"><span class="brand-mark"><Orbit :size="24" :stroke-width="1.8"/></span><span class="brand-name">Carbon Chain <em>Next</em></span></div></template>
 <template #tools>
   <a class="surface-switch outline" :href="href('overview')" @click="link($event,'overview')"><SlidersHorizontal :size="18"/><span>控制台</span></a>
   <v-btn variant="text" class="icon-button" type="button" :aria-label="dark?'切换浅色主题':'切换深色主题'" :title="dark?'切换浅色主题':'切换深色主题'" @click="emit('toggleTheme')"><Sun v-if="dark" :size="18"/><Moon v-else :size="18"/></v-btn>
 </template>
 <template #sidebar>
  <aside class="address-book" aria-label="通讯录" :class="{'address-open':addressOpen||!pal}">
   <button class="mobile-address-toggle" type="button" :aria-expanded="addressOpen||!pal" aria-controls="address-content" @click="addressOpen=!addressOpen"><Users :size="18"/> 通讯录 <span>{{pal?.name||'选择笔友'}}</span><ChevronDown :size="18"/></button>
   <div id="address-content" class="address-content">
    <div class="aside-title"><h2>通讯录</h2></div>
    <template v-if="worlds.length">
     <p class="directory-label">世界</p>
     <label class="world-select"><Globe2 :size="18"/><select aria-label="选择世界" :value="world" :disabled="locked" @change="emit('selectWorld',Number(($event.target as HTMLSelectElement).value))"><option value="0" disabled>选择世界</option><option v-for="w in worlds" :key="w.id" :value="w.id">{{w.name}}</option></select></label>
     <div v-if="current" class="section-heading contacts-heading"><span>笔友 <small>{{people.length}}</small></span></div>
     <div v-if="current" class="pal-list">
      <button class="pal" v-for="p in people" :key="p.id" :class="{on:person===p.id}" :aria-current="person===p.id?'true':undefined" :aria-label="p.name" :disabled="locked" @click="emit('selectPerson',p.id)"><v-avatar class="avatar" size="32" color="surface-variant">{{p.name.slice(0,1).toUpperCase()}}</v-avatar><span class="pal-name">{{p.name}}</span><Check v-if="person===p.id" :size="18" aria-hidden="true"/></button>
      <p v-if="!people.length" class="sidebar-empty">此世界暂无笔友。</p>
     </div>
    </template>
    <p v-else class="sidebar-empty">暂无笔友。</p>
   </div>
  </aside>
 </template>
  <main id="workbench" tabindex="-1" class="mail-workbench" aria-label="通信">
   <p v-if="locked" role="alert" class="banner danger">{{mailboxWarning}}</p>
   <p v-else-if="error" role="alert" class="banner danger">{{error}}</p>
   <p v-if="routeWarning" role="status" class="banner info">{{routeWarning}}</p>
   <section v-if="!ready" class="initial-state" :aria-busy="busy"><Mail :size="32" stroke-width="1.5"/><h1>{{busy?'正在打开信箱…':'暂时无法打开信箱'}}</h1><p>{{busy?'请稍候。':'可以稍后重试，草稿仍保存在当前浏览器。'}}</p><button v-if="!busy" class="outline" @click="initialize"><RefreshCw :size="18"/>重试连接</button></section>
   <section v-else-if="!pal" class="mail-empty"><Mail :size="32" stroke-width="1.5"/><h1>{{!catalog.people.length||current&&!people.length?'还没有笔友':'选择一位笔友'}}</h1><p>{{!catalog.people.length?'创建笔友后，就可以开始通信。':current&&!people.length?'这个世界还没有笔友。':'在通讯录中选择你希望联系的人。'}}</p><a v-if="!catalog.people.length||current&&!people.length" class="surface-switch primary" :href="href('people')" @click="link($event,'people')">前往控制台 <ArrowRight :size="16"/></a></section>
   <template v-else>
    <div v-if="!canSend" class="banner info"><span><b>暂时无法寄出信件。</b> 可以先写草稿，配置完成后再寄出。</span><a class="surface-switch quiet" :href="href('models')" @click="link($event,'models')">前往控制台 <ArrowRight :size="16"/></a></div>
    <div class="mail-stage" :class="{'has-mail':!!(letters.length||meta)}">
     <section class="workbench-head">
      <div class="heading-main"><div class="eyebrow path"><Globe2 :size="16"/>{{current?.name}}</div><h1>{{pal.name}}</h1><p>{{current?.language}} · {{current?.render}} <span class="delay-meta">· 单程 {{delayText}}</span></p></div>
      <div class="workbench-actions"><v-btn color="primary" class="write-btn" @click="emit('compose')"><Feather :size="18"/>{{draft?.body?'继续写信':'写信'}}</v-btn></div>
     </section>
     <div v-if="loadingList&&!letters.length&&!meta" class="initial-state" role="status" aria-live="polite">正在整理信件…</div>
     <div class="mailbox-grid" v-else-if="letters.length||meta" :data-mobile-pane="mobilePane">
      <nav class="letter-list" id="letter-list" tabindex="-1" aria-label="往来信件">
       <div class="list-header"><div class="list-title"><div><h2>往来信件</h2><small>共 {{total}} 封 · 本页 {{unreadCount}} 封未读</small></div><v-btn variant="text" class="icon-button small" title="刷新信件" aria-label="刷新信件" @click="run(()=>refresh())" :disabled="busy||locked"><RefreshCw :size="18"/></v-btn></div>
       <label class="inbox-filter"><Search :size="18"/><input v-model="filter" aria-label="筛选本页信件预览" placeholder="筛选本页信件预览" autocomplete="off" maxlength="200"/><v-btn v-if="filter" variant="text" class="icon-button small" aria-label="清除筛选" @click="filter=''">×</v-btn></label>
       <small v-if="filter" role="status">本页 {{visibleLetters.length}} 封符合筛选。</small></div>
       <button class="letter-row" v-for="l in visibleLetters" :key="l.id" :class="{on:l.id===active,unread:isUnread(l)}" :aria-current="l.id===active?'true':undefined" @click="emit('openLetter',l)">
        <span class="letter-glyph" :class="{incoming:l.status==='incoming'}"><Mail v-if="l.status==='incoming'" :size="18"/><PenLine v-else :size="18"/></span>
        <span class="letter-row-text"><span class="letter-row-meta"><b>{{l.status==='incoming'?pal.name:'我'}}</b><time>{{new Date(l.sent*1000).toLocaleDateString('zh-CN')}}</time></span><span class="letter-row-status">{{label(l)}} <span v-if="isUnread(l)" class="unread-label">未读</span></span><strong>{{l.preview}}</strong></span>
        <Check class="row-check" v-if="l.id===active" :size="16" aria-hidden="true"/>
       </button>
       <p v-if="filter&&!visibleLetters.length" class="filter-empty">本页没有符合的信件预览。</p>
       <div v-if="total>pageSize" class="pagination"><button type="button" :disabled="offset===0" @click="emit('flip',-1)">上一页</button><small>{{Math.floor(offset/pageSize)+1}} / {{Math.ceil(total/pageSize)}}</small><button type="button" :disabled="offset+pageSize>=total" @click="emit('flip',1)">下一页</button></div>
      </nav>
      <article class="reader" id="letter-reader" tabindex="-1" :aria-busy="!selected">
       <div class="reader-toolbar"><v-btn variant="text" type="button" class="back-list" @click="emit('back')"><ArrowLeft :size="18"/>返回信件列表</v-btn><span class="reader-path">{{current?.name}} <ArrowRight :size="14"/> {{pal.name}}</span></div>
       <div class="reader-inner">
        <template v-if="selected"><div class="reader-head"><div class="reader-address"><span class="reader-direction">{{selected.status==='incoming'?'来信':'去信'}}</span><div class="reader-identity"><v-avatar size="48" color="surface-variant">{{selected.status==='incoming'?pal.name.slice(0,1):'我'}}</v-avatar><div><h2>{{selected.status==='incoming'?pal.name:'我'}}</h2><time :datetime="new Date(selected.sent*1000).toISOString()">{{new Date(selected.sent*1000).toLocaleString('zh-CN',{hour12:false})}}</time></div></div></div><span v-if="selected.status!=='incoming'" class="letter-state">{{label(selected)}}</span></div>
        <p class="letter-body" :lang="readingLang">{{selected.body}}</p><p v-if="selected.failure" class="banner danger">{{failureText[selected.failure]||'这封信没有成功送达，请稍后重试。'}}</p>
        <div class="letter-actions"><v-btn color="primary" v-if="selected.needs_route" :disabled="busy||locked||!canSend" @click="run(reroute)">重新投递</v-btn><v-btn color="primary" v-else-if="selected.status==='failed'" :disabled="busy||locked" @click="run(async()=>{await api('retry/'+selected?.id,{});await refresh()})">重试生成回信</v-btn>
         <v-btn variant="outlined" v-if="studyEnabled && selected.request && !selected.reply_to" type="button" @click="emit('review',person,selected.id,selected.body)"><BookOpen :size="18"/>复盘这封信</v-btn>
         <v-btn variant="outlined" type="button" v-if="selected.status==='incoming'" @click="emit('compose')"><Feather :size="18"/>给笔友回信</v-btn>
        </div></template>
        <div v-else class="reading-empty" role="status"><Mail :size="32" stroke-width="1.3"/><p>{{meta?'正在读取信件正文……':'选择一封信开始阅读。'}}</p></div>
       </div>
      </article>
     </div>
     <section v-else class="mail-empty"><Mail :size="32" stroke-width="1.5"/><h2>尚无往来信件</h2><p>给 {{pal.name}} 写第一封信。</p><v-btn color="primary" @click="emit('compose')"><Feather :size="18"/>写下第一封信</v-btn></section>
    </div>
   </template>
  </main>
 </AppShell>
</template>
