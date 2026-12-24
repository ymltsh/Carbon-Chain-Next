<script setup lang="ts">
import {ref,onMounted,computed,watch} from 'vue'
import {VAlert,VBtn,VCard,VChip,VList,VListItem,VListItemTitle,VListItemSubtitle} from 'vuetify/components'
import {Settings2, Archive, Network, ShieldCheck, Clock3, RefreshCw, DatabaseBackup} from 'lucide-vue-next'
type Section='startup'|'backups'
const props=defineProps<{api:(path:string,data?:object)=>Promise<any>;section?:Section}>()
const emit=defineEmits<{close:[];section:[section:Section]}>()
const localSection=ref<Section>('startup')
const section=computed(()=>props.section??localSection.value)
function showSection(next:Section){localSection.value=next;emit('section',next)}
const options=ref<any>(),form=ref({host:'127.0.0.1',port:8765,delay:1800,https:true,allow_http:false,password:'',clear_password:false})
const chain=ref<File>(),key=ref<File>(),notice=ref(''),busy=ref(false),failed=ref(false),backupsLoaded=ref(false)
watch(()=>form.value.https, enabled=>{if(!enabled){chain.value=undefined;key.value=undefined}})
const lanHttp=computed(()=>!!options.value&&!options.value.active.https&&options.value.active.host!=='127.0.0.1'&&options.value.active.allow_http)
const copies=ref<{id:string;created:string}[]>([]),chosen=ref('')
function file(e:Event){return (e.target as HTMLInputElement).files?.[0]}
async function loadRuntime(){
 const data=await props.api('runtime')
 options.value=data
 const s=data.saved.revision==='initial'?{...data.active,https:data.active.host==='127.0.0.1'||data.active.https}:data.saved
 form.value={host:s.host,port:s.port,delay:s.delay,https:s.https,allow_http:s.allow_http,password:'',clear_password:false}
}
async function loadBackups(){
 copies.value=await props.api('backups');backupsLoaded.value=true
 if(!copies.value.some(c=>c.id===chosen.value))chosen.value=copies.value[0]?.id||''
}
async function run(fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;notice.value='';failed.value=false
 try{await fn()}catch(e){notice.value=String(e);failed.value=true}finally{busy.value=false}
}
async function save(){
 await run(async()=>{
  if(lanHttp.value&&(chain.value||key.value))throw Error('请在服务器本机或通过 HTTPS 提供证书与私钥。')
  if((chain.value?.size||0)>131072||(key.value?.size||0)>65536)throw Error('证书或私钥文件过大。')
  await props.api('runtime',{...form.value,revision:options.value.saved.revision,
    certificate:chain.value?await chain.value.text():null,private_key:key.value?await key.value.text():null})
  chain.value=undefined;key.value=undefined;await loadRuntime()
  notice.value='已保存。设置在下次手动重启后生效；当前服务没有中断。'
 })
}
async function backup(){
 if(!confirm('在服务器本地生成私密信箱快照？快照包含信件和设定，不包含模型密钥、服务口令、TLS 私钥或浏览器草稿。'))return
 await run(async()=>{const r=await props.api('backups',{});chosen.value='';await loadBackups();notice.value='本地快照：NEXT_DATA/'+r.relative_dir})
}
async function restore(){
 if(!chosen.value||!confirm('在服务器本地恢复到一个全新目录？不会覆盖或切换正在使用的信箱。'))return
 await run(async()=>{const r=await props.api('backups/'+chosen.value+'/restore',{});notice.value='已恢复至 NEXT_DATA/'+r.relative_dir+'。当前信箱未改变；验证后停服并手动切换。'})
}
onMounted(()=>run(async()=>{await loadRuntime();await loadBackups()}))
</script>

<template>
<section class="runtime-settings" aria-label="服务设置与备份">
 <header class="workspace-title"><h1>服务设置与备份</h1><p class="muted">管理本机邮局的网络、投递延迟、安全与本地快照。</p></header>
 <nav class="workspace-tabs" aria-label="服务设置分区">
  <VBtn :variant="section==='startup'?'tonal':'text'" :color="section==='startup'?'primary':undefined" :aria-current="section==='startup'?'page':undefined" @click="showSection('startup')"><Settings2 :size="18"/>启动设置</VBtn>
  <VBtn :variant="section==='backups'?'tonal':'text'" :color="section==='backups'?'primary':undefined" :aria-current="section==='backups'?'page':undefined" @click="showSection('backups')"><Archive :size="18"/>本地备份</VBtn>
 </nav>
 <VAlert v-if="lanHttp" color="warning" variant="tonal" :icon="false" class="transport-warning" role="note"><strong>当前为可信局域网 HTTP。</strong> 服务设置与本地备份可正常使用；口令、信件及配置不加密。建议使用 HTTPS，不要求立即切换。</VAlert>
 <section v-show="section==='startup'" class="startup-layout" aria-label="下次启动设置">
  <VCard v-if="!options" class="settings-card load-state" variant="outlined">
   <p>{{busy?'正在读取服务配置…':'未能读取服务配置。'}}</p><VBtn v-if="!busy" type="button" variant="outlined" @click="run(loadRuntime)"><RefreshCw :size="16"/>重试</VBtn>
  </VCard>
  <template v-else>
   <VCard tag="section" class="settings-card runtime-status" variant="outlined" aria-label="当前运行配置">
    <header><h2>当前运行配置</h2><p class="hint">以下是正在运行的服务设置，修改下方表单不会中断当前服务。</p></header>
    <dl class="runtime-overview">
     <div><dt>监听地址</dt><dd>{{options.active.host}}:{{options.active.port}}</dd></div>
     <div><dt>单程投递</dt><dd>{{options.active.delay}} 秒</dd></div>
     <div><dt>传输协议</dt><dd><VChip :color="options.active.https?'success':'warning'" variant="tonal">{{options.active.https?'HTTPS':'HTTP'}}</VChip></dd></div>
     <div><dt>服务口令</dt><dd>{{options.active.has_password?'已设置':'未设置'}}</dd></div>
    </dl>
    <p v-if="options.overrides.length" class="effective-value">启动环境优先：{{options.overrides.join('、')}}。这些变量仍会覆盖相应的保存值。</p>
   </VCard>
   <VCard class="settings-card" variant="outlined">
    <form @submit.prevent="save" class="startup-form">
     <header><h2>下次启动设置</h2><p class="hint">局域网推荐 HTTPS；已明确允许的可信局域网 HTTP 也可管理设置。更换监听地址、证书、口令或延迟后，请手动重启服务。</p></header>
     <fieldset :disabled="busy||!options">
      <legend class="sr-only">网络与投递</legend>
      <div class="section-head"><Network :size="18"/><div><h3>网络与投递</h3><p class="hint">仅在下次手动重启后应用。</p></div></div>
      <label>监听 IPv4<input required v-model.trim="form.host"/></label><label>端口<input type="number" required min="1" max="65535" v-model.number="form.port"/></label>
      <label>单程秒数<input type="number" required min="0" max="2147483647" v-model.number="form.delay"/></label>
     </fieldset>
     <fieldset :disabled="busy||!options">
      <legend class="sr-only">传输安全</legend>
      <div class="section-head"><ShieldCheck :size="18"/><div><h3>传输安全</h3><p class="hint">配置 HTTPS 及证书文件。</p></div></div>
      <label class="checkbox-label"><input type="checkbox" v-model="form.https"/> 使用 HTTPS（推荐）</label>
      <template v-if="form.https">
       <p v-if="lanHttp" class="hint">请勿通过明文网络上传 TLS 私钥。如需升级 HTTPS，在服务器设置 NEXT_CERT 和 NEXT_KEY 指向本地证书与私钥后重启；也可停服后使用服务器回环地址配置。已有服务器证书可在下次启动复用。</p>
       <template v-else>
        <p class="hint">选择与你的访问地址匹配、客户端信任的证书。已有证书可留空保留；证书和未加密私钥须成对提供。</p>
        <label>PEM 证书链<input :key="options.saved.revision" type="file" @change="chain=file($event)"/></label><label>PEM 私钥<input :key="options.saved.revision" type="file" @change="key=file($event)"/></label>
       </template>
      </template>
      <label v-if="!form.https && form.host!=='127.0.0.1'" class="checkbox-label"><input type="checkbox" v-model="form.allow_http"/> 我确认仅在可信隔离网络使用明文 HTTP（口令和信件均不加密）</label>
     </fieldset>
     <fieldset :disabled="busy||!options">
      <legend class="sr-only">服务口令</legend>
      <div class="section-head"><ShieldCheck :size="18"/><div><h3>服务口令</h3><p class="hint">局域网模式需要至少 12 位的独立口令。</p></div></div>
      <label>新服务口令<input type="password" maxlength="1024" autocomplete="new-password" v-model="form.password" placeholder="留空不更改"/></label>
      <label v-if="options.has_saved_password" class="checkbox-label"><input type="checkbox" v-model="form.clear_password"/> 清除已存口令（仅限本机）</label>
     </fieldset>
     <div class="form-actions"><VBtn color="primary" variant="flat" type="submit" :disabled="busy">保存启动设置</VBtn><span class="hint">保存后请手动重启服务。</span></div>
    </form>
   </VCard>
  </template>
 </section>
 <section v-show="section==='backups'" class="startup-layout" aria-label="本地备份与恢复">
  <VCard tag="section" class="settings-card backup-create" variant="outlined">
   <div class="section-head"><Archive :size="18"/><div><h2>本地快照</h2><p class="hint">仅在服务器上生成文件，不下载、不上传。</p></div></div>
   <p>快照保留信件与设定，不含模型密钥、服务口令、TLS 私钥或浏览器草稿。恢复后需要重新配置，旧信不会自动转寄。</p>
   <VBtn color="primary" variant="flat" type="button" :disabled="busy" @click="backup">创建本地快照</VBtn>
  </VCard>
  <VCard tag="section" class="settings-card snapshots" variant="outlined">
   <header class="section-head snapshots-head"><DatabaseBackup :size="18"/><div><h2>已有快照</h2><p class="hint">恢复到全新目录，不会覆盖或切换正在使用的信箱。</p></div><VBtn variant="text" :disabled="busy" type="button" @click="run(loadBackups)"><RefreshCw :size="16"/>刷新</VBtn></header>
   <div v-if="!backupsLoaded" class="load-state"><p>{{busy?'正在读取快照…':'未能读取快照。'}}</p></div>
   <div v-else-if="!copies.length" class="empty-state"><Archive :size="24" stroke-width="1.6"/><p>还没有本地快照</p><small>创建快照后会在这里列出。</small></div>
   <fieldset v-else :disabled="busy" class="snapshot-controls">
    <label class="snapshot-select">已有快照<select v-model="chosen"><option v-for="c in copies" :key="c.id" :value="c.id">{{c.created}} · {{c.id.slice(0,8)}}</option></select></label>
    <VList class="snapshot-list" density="comfortable" bg-color="transparent" nav color="primary">
     <VListItem v-for="c in copies" :key="c.id" tag="button" role="button" type="button" :active="chosen===c.id" :aria-pressed="chosen===c.id" class="snapshot-row" :disabled="busy" @click="chosen=c.id"><template #prepend><Clock3 :size="18"/></template><VListItemTitle>{{new Date(c.created).toLocaleString('zh-CN',{hour12:false})}}</VListItemTitle><VListItemSubtitle>{{c.id.slice(0,8)}}</VListItemSubtitle><template #append><VChip v-if="chosen===c.id" color="primary">已选择</VChip></template></VListItem>
    </VList>
    <VBtn variant="outlined" type="button" :disabled="!chosen||busy" @click="restore">恢复到新目录</VBtn>
   </fieldset>
  </VCard>
 </section>
 <VAlert v-if="notice||busy&&(options||backupsLoaded)" :color="failed?'error':'info'" variant="tonal" :icon="false" class="settings-notice" role="status">{{notice||'处理中…'}}</VAlert>
</section>
</template>
<style scoped>
.runtime-settings{max-width:100%;min-width:0}
.settings-card{border-color:var(--line);border-radius:var(--radius-card,12px);padding:24px;min-width:0;box-shadow:none;background:var(--surface)}
.transport-warning,.settings-notice{margin:0 0 16px;overflow-wrap:anywhere}
.settings-notice{margin:16px 0 0}
.startup-layout{display:grid;gap:16px}
.runtime-status h2,.startup-form h2,.section-head h2{font-size:18px;font-weight:650;line-height:1.4}
.startup-form h3{font-size:16px;line-height:1.4}
.runtime-status header p,.startup-form header p{margin:4px 0 0}
.runtime-overview{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin:16px 0 0}
.runtime-overview>div{min-width:0}
.runtime-overview dt{font-size:13px;color:var(--muted)}
.runtime-overview dd{margin:4px 0 0;font-weight:500;overflow-wrap:anywhere}
.effective-value{font-size:14px;padding:8px 12px;border-radius:var(--radius-control,8px);background:var(--panel);margin:16px 0 0}
.startup-form{max-width:640px}
.startup-form>header{padding-bottom:16px;border-bottom:1px solid var(--line)}
.startup-form fieldset{display:grid;gap:16px;min-width:0;border:0;border-bottom:1px solid var(--line);padding:16px 0;margin:0}
.section-head{display:flex;align-items:flex-start;gap:12px;min-width:0}
.section-head>svg{margin-top:4px;flex:none;color:var(--primary)}
.section-head>div{min-width:0}
.section-head p{margin:4px 0 0}
.startup-form label{min-width:0}
.startup-form label:not(.checkbox-label) input{margin-top:8px}
.checkbox-label{font-weight:500;min-height:44px}
.form-actions{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-top:16px}
.workspace-tabs :deep(.v-btn__content),.snapshots-head :deep(.v-btn__content),.load-state :deep(.v-btn__content){gap:8px}
.backup-create>p{margin:16px 0;max-width:640px;overflow-wrap:anywhere}
.snapshots-head>div{flex:1;min-width:0}
.snapshots-head{flex-wrap:wrap;margin-bottom:16px}
.snapshot-controls{border:0;padding:0;min-width:0;max-width:640px}
.snapshot-controls label{display:none;margin-bottom:16px}
.snapshot-list{padding:0;margin:0 0 16px}
.snapshot-row{width:100%;min-width:0;text-align:left;border-radius:var(--radius-control,8px);min-height:64px!important}
.snapshot-row:deep(.v-list-item__prepend){margin-right:8px;color:var(--muted)}
.snapshot-row:deep(.v-list-item__spacer){display:none}
.empty-state{display:grid;justify-items:start;gap:4px;color:var(--muted)}
.empty-state svg{margin-bottom:4px}
.load-state{display:grid;justify-items:start;gap:12px}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(max-width:800px){.runtime-overview{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:600px){.settings-card{padding:16px}}
@media(max-width:460px){
 .form-actions>button,.backup-create>button,.snapshot-controls>button{width:100%}
 .snapshot-controls label{display:block}
 .snapshot-list{display:none}
}
</style>
