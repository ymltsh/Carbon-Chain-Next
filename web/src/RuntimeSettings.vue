<script setup lang="ts">
import {ref,onMounted,computed,watch} from 'vue'
import {VAlert,VBtn,VList,VListItem,VListItemTitle,VListItemSubtitle} from 'vuetify/components'
import {Settings2, Archive, Clock3, RefreshCw} from 'lucide-vue-next'
import PageTitle from './ui/PageTitle.vue'
import SectionPanel from './ui/SectionPanel.vue'
import ConfigRow from './ui/ConfigRow.vue'
import ActionBar from './ui/ActionBar.vue'
import SectionTabs from './ui/SectionTabs.vue'
import StatusBadge from './ui/StatusBadge.vue'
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
 <PageTitle title="服务设置与备份" description="管理本机邮局的网络、投递延迟、安全与本地快照。"/>
 <SectionTabs :model-value="section" :items="[{value:'startup',label:'启动设置',icon:Settings2},{value:'backups',label:'本地备份',icon:Archive}]" label="服务设置分区" @update:model-value="showSection($event as Section)"/>
 <VAlert v-if="lanHttp" color="warning" variant="tonal" :icon="false" class="transport-warning" role="note"><strong>当前为可信局域网 HTTP。</strong> 服务设置与本地备份可正常使用；口令、信件及配置不加密。建议使用 HTTPS，不要求立即切换。</VAlert>
 <section v-show="section==='startup'" class="startup-layout" aria-label="下次启动设置">
  <SectionPanel v-if="!options" :title="busy?'正在读取服务配置…':'未能读取服务配置。'"><template #actions><VBtn v-if="!busy" variant="text" @click="run(loadRuntime)"><RefreshCw :size="16"/>重试</VBtn></template></SectionPanel>
  <template v-else>
   <SectionPanel compact title="当前运行配置" description="修改下方表单不会中断当前服务。">
    <ConfigRow label="监听地址"><span>{{options.active.host}}:{{options.active.port}}</span></ConfigRow>
    <ConfigRow label="单程投递"><span>{{options.active.delay}} 秒</span></ConfigRow>
    <ConfigRow label="传输协议"><StatusBadge :tone="options.active.https?'success':'warning'">{{options.active.https?'HTTPS':'HTTP'}}</StatusBadge></ConfigRow>
    <ConfigRow label="服务口令"><span>{{options.active.has_password?'已设置':'未设置'}}</span></ConfigRow>
    <p v-if="options.overrides.length" class="runtime-note hint">启动环境优先：{{options.overrides.join('、')}}。这些变量仍会覆盖相应的保存值。</p>
   </SectionPanel>
   <form @submit.prevent="save" class="startup-form">
    <SectionPanel compact title="网络与投递" description="仅在下次手动重启后应用。">
     <fieldset :disabled="busy||!options">
      <ConfigRow label="监听 IPv4" control-id="runtime-host"><input id="runtime-host" required v-model.trim="form.host"/></ConfigRow>
      <ConfigRow label="端口" control-id="runtime-port"><input id="runtime-port" type="number" required min="1" max="65535" v-model.number="form.port"/></ConfigRow>
      <ConfigRow label="单程秒数" control-id="runtime-delay"><input id="runtime-delay" type="number" required min="0" max="2147483647" v-model.number="form.delay"/></ConfigRow>
     </fieldset>
    </SectionPanel>
    <SectionPanel compact title="传输安全" description="局域网推荐 HTTPS；已明确允许的可信局域网 HTTP 也可管理设置。">
     <fieldset :disabled="busy||!options">
      <ConfigRow label="使用 HTTPS（推荐）" control-id="runtime-https"><input id="runtime-https" type="checkbox" v-model="form.https"/></ConfigRow>
      <template v-if="form.https">
       <p v-if="lanHttp" class="runtime-note hint">请勿通过明文网络上传 TLS 私钥。如需升级 HTTPS，在服务器设置 NEXT_CERT 和 NEXT_KEY 指向本地证书与私钥后重启；也可停服后使用服务器回环地址配置。已有服务器证书可在下次启动复用。</p>
       <template v-else>
        <p class="runtime-note hint">选择与你的访问地址匹配、客户端信任的证书。已有证书可留空保留；证书和未加密私钥须成对提供。</p>
        <ConfigRow label="PEM 证书链" control-id="runtime-cert" wide><input id="runtime-cert" :key="options.saved.revision" type="file" @change="chain=file($event)"/></ConfigRow>
        <ConfigRow label="PEM 私钥" control-id="runtime-private-key" wide><input id="runtime-private-key" :key="options.saved.revision" type="file" @change="key=file($event)"/></ConfigRow>
       </template>
      </template>
      <ConfigRow v-if="!form.https && form.host!=='127.0.0.1'" label="我确认仅在可信隔离网络使用明文 HTTP（口令和信件均不加密）" control-id="runtime-allow-http"><input id="runtime-allow-http" type="checkbox" v-model="form.allow_http"/></ConfigRow>
     </fieldset>
    </SectionPanel>
    <SectionPanel compact title="服务口令" description="局域网模式需要至少 12 位的独立口令。">
     <fieldset :disabled="busy||!options">
      <ConfigRow label="新服务口令" control-id="runtime-password"><input id="runtime-password" type="password" maxlength="1024" autocomplete="new-password" v-model="form.password" placeholder="留空不更改"/></ConfigRow>
      <ConfigRow v-if="options.has_saved_password" label="清除已存口令（仅限本机）" control-id="runtime-clear-password"><input id="runtime-clear-password" type="checkbox" v-model="form.clear_password"/></ConfigRow>
     </fieldset>
    </SectionPanel>
    <ActionBar><span class="hint">保存后请手动重启服务。</span><VBtn color="primary" variant="tonal" type="submit" :disabled="busy">保存启动设置</VBtn></ActionBar>
   </form>
  </template>
 </section>
 <section v-show="section==='backups'" class="startup-layout" aria-label="本地备份与恢复">
  <SectionPanel compact title="本地快照" description="仅在服务器上生成文件，不下载、不上传。">
   <ConfigRow label="创建快照" hint="快照保留信件与设定，不含模型密钥、服务口令、TLS 私钥或浏览器草稿。恢复后需要重新配置，旧信不会自动转寄。"><VBtn color="primary" variant="tonal" type="button" :disabled="busy" @click="backup">创建本地快照</VBtn></ConfigRow>
  </SectionPanel>
  <SectionPanel compact title="已有快照" description="恢复到全新目录，不会覆盖或切换正在使用的信箱。">
   <template #actions><VBtn variant="text" :disabled="busy" type="button" @click="run(loadBackups)"><RefreshCw :size="16"/>刷新</VBtn></template>
   <p v-if="!backupsLoaded" class="runtime-note hint">{{busy?'正在读取快照…':'未能读取快照。'}}</p>
   <div v-else-if="!copies.length" class="runtime-note hint"><p>还没有本地快照</p><small>创建快照后会在这里列出。</small></div>
   <fieldset v-else :disabled="busy">
    <ConfigRow label="已有快照" control-id="runtime-snapshot" class="snapshot-select"><select id="runtime-snapshot" v-model="chosen"><option v-for="c in copies" :key="c.id" :value="c.id">{{c.created}} · {{c.id.slice(0,8)}}</option></select></ConfigRow>
    <VList class="snapshot-list" density="comfortable" bg-color="transparent" nav>
     <VListItem v-for="c in copies" :key="c.id" tag="button" role="button" type="button" :active="chosen===c.id" :aria-pressed="chosen===c.id" class="snapshot-row" :disabled="busy" @click="chosen=c.id"><template #prepend><Clock3 :size="18"/></template><VListItemTitle>{{new Date(c.created).toLocaleString('zh-CN',{hour12:false})}}</VListItemTitle><VListItemSubtitle>{{c.id.slice(0,8)}}</VListItemSubtitle><template #append><StatusBadge v-if="chosen===c.id" tone="info">已选择</StatusBadge></template></VListItem>
    </VList>
    <ActionBar><VBtn variant="outlined" type="button" :disabled="!chosen||busy" @click="restore">恢复到新目录</VBtn></ActionBar>
   </fieldset>
  </SectionPanel>
 </section>
 <VAlert v-if="notice||busy&&(options||backupsLoaded)" :color="failed?'error':'info'" variant="tonal" :icon="false" class="settings-notice" role="status">{{notice||'处理中…'}}</VAlert>
</section>
</template>
<style scoped>
.runtime-settings{max-width:900px;min-width:0;margin-inline:auto}
.transport-warning,.settings-notice{margin:0 0 16px;overflow-wrap:anywhere}
.settings-notice{margin:16px 0 0}
.startup-layout,.startup-form{display:block}
.runtime-note{padding:12px 16px;overflow-wrap:anywhere}
fieldset{border:0;padding:0;margin:0;min-width:0}
.snapshot-list{padding:8px}
.snapshot-row{width:100%;min-width:0;text-align:left}
.snapshot-select{display:none}
@media(max-width:460px){.snapshot-select{display:grid}.snapshot-list{display:none}}
</style>
