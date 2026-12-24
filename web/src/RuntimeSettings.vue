<script setup lang="ts">
import {ref,onMounted} from 'vue'
const props=defineProps<{api:(path:string,data?:object)=>Promise<any>}>()
const emit=defineEmits<{close:[]}>()
const options=ref<any>(),form=ref({host:'127.0.0.1',port:8765,delay:1800,https:true,allow_http:false,password:'',clear_password:false})
const chain=ref<File>(),key=ref<File>(),notice=ref(''),busy=ref(false)
const copies=ref<{id:string;created:string}[]>([]),chosen=ref('')
function file(e:Event){return (e.target as HTMLInputElement).files?.[0]}
async function load(){
 const data=await props.api('runtime')
 options.value=data
 const s=data.saved.revision==='initial'?{...data.active,https:true}:data.saved
 form.value={host:s.host,port:s.port,delay:s.delay,https:s.https,allow_http:s.allow_http,password:'',clear_password:false}
 copies.value=await props.api('backups')
 chosen.value=copies.value[0]?.id||''
}
async function run(fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;notice.value=''
 try{await fn()}catch(e){notice.value=String(e)}finally{busy.value=false}
}
async function save(){
 await run(async()=>{
  if((chain.value?.size||0)>131072||(key.value?.size||0)>65536)throw Error('证书或私钥文件过大。')
  await props.api('runtime',{...form.value,revision:options.value.saved.revision,
    certificate:chain.value?await chain.value.text():null,private_key:key.value?await key.value.text():null})
  chain.value=undefined;key.value=undefined;await load()
  notice.value='已保存。设置在下次手动重启后生效；当前服务没有中断。'
 })
}
async function backup(){
 if(!confirm('在服务器本地生成私密信箱快照？快照包含信件和设定，不包含模型密钥、服务口令、TLS 私钥或浏览器草稿。'))return
 await run(async()=>{const r=await props.api('backups',{});await load();notice.value='本地快照：NEXT_DATA/'+r.relative_dir})
}
async function restore(){
 if(!chosen.value||!confirm('在服务器本地恢复到一个全新目录？不会覆盖或切换正在使用的信箱。'))return
 await run(async()=>{const r=await props.api('backups/'+chosen.value+'/restore',{});notice.value='已恢复至 NEXT_DATA/'+r.relative_dir+'。当前信箱未改变；验证后停服并手动切换。'})
}
onMounted(()=>run(load))
</script>
<template><section>
 <div class="row"><h2>服务设置与备份</h2><button @click="emit('close')">关闭</button></div>
 <p>首次配置请在服务器本机打开。局域网推荐 HTTPS；更换监听地址、证书、口令或延迟后，请手动重启服务。</p>
 <p v-if="options?.overrides.length">启动环境优先：{{options.overrides.join('、')}}。这些变量仍会覆盖相应的保存值。</p>
 <fieldset :disabled="busy||!options"><legend>下次启动设置</legend><form @submit.prevent="save">
 <label>监听 IPv4<input required v-model.trim="form.host"/></label>
 <label>端口<input type="number" required min="1" max="65535" v-model.number="form.port"/></label>
 <label>单程秒数<input type="number" required min="0" max="2147483647" v-model.number="form.delay"/></label>
 <label><input type="checkbox" v-model="form.https"/> 使用 HTTPS（推荐）</label>
 <template v-if="form.https"><p>选择与你的访问地址匹配、客户端信任的证书。已有证书可留空保留；证书和未加密私钥须成对提供。</p>
 <label>PEM 证书链<input :key="options?.saved.revision" type="file" @change="chain=file($event)"/></label>
 <label>PEM 私钥<input :key="options?.saved.revision" type="file" @change="key=file($event)"/></label></template>
 <label v-if="!form.https && form.host!=='127.0.0.1'"><input type="checkbox" v-model="form.allow_http"/> 我确认仅在可信隔离网络使用明文 HTTP（口令和信件均不加密）</label>
 <label>新服务口令<input type="password" maxlength="1024" autocomplete="new-password" v-model="form.password" placeholder="留空不更改"/></label>
 <label v-if="options?.has_saved_password"><input type="checkbox" v-model="form.clear_password"/> 清除已存口令（仅限本机）</label>
 <button type="submit">保存启动设置</button>
 </form></fieldset>
 <fieldset :disabled="busy"><legend>本地备份与恢复</legend>
 <p>只在服务器上生成文件，不下载、不上传。备份和恢复都会去除服务端模型密钥；恢复后需重新配置，旧信不会自动转寄。</p>
 <button @click="backup">创建本地快照</button>
 <label v-if="copies.length">已有快照<select v-model="chosen"><option v-for="c in copies" :key="c.id" :value="c.id">{{c.created}} · {{c.id.slice(0,8)}}</option></select></label>
 <button v-if="copies.length" @click="restore">恢复到新目录</button></fieldset>
 <p v-if="notice" role="status">{{notice}}</p>
</section></template>
<style scoped>
fieldset{border:1px solid var(--line);margin:1rem 0;padding:1rem}label{display:block;margin:.5rem 0}input[type=checkbox]{width:auto}button{border:1px solid var(--line);border-radius:.4rem;padding:.3rem .65rem}
</style>
