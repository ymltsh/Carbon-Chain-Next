<script setup lang="ts">
import {ref, nextTick} from 'vue'
import {Server, BrainCircuit, BookOpen, Archive, Sparkles, ArrowUpRight, X} from 'lucide-vue-next'
const props=defineProps<{worldName:string;personName:string}>()
const emit=defineEmits<{open:[kind:string]}>()
const dialog=ref<HTMLDialogElement>()
function open(){dialog.value?.showModal()}
async function select(kind:string){dialog.value?.close();await nextTick();emit('open',kind)}
defineExpose({open})
</script>
<template>
<dialog class="settings-hub" ref="dialog" aria-labelledby="settingsTitle">
 <div class="dialog-head"><div><span class="eyebrow">邮局管理</span><h2 id="settingsTitle">设置</h2></div><button type="button" class="icon-button" aria-label="关闭设置" @click="dialog?.close()"><X :size="20"/></button></div>
 <p class="muted">管理连接与信箱。通信中的角色与历史不受查看设置影响。</p>
 <h3 class="settings-label">邮局 · 全局设置</h3>
 <div class="settings-grid">
  <button class="settings-tile" type="button" aria-label="模型配置" @click="select('models')"><span class="tile-icon"><Server :size="21"/></span><span><b>模型配置</b><small>回信、记忆整理和投递目标</small></span><ArrowUpRight :size="16" aria-hidden="true"/></button>
  <button class="settings-tile" type="button" aria-label="服务设置" @click="select('runtime')"><span class="tile-icon"><Archive :size="21"/></span><span><b>服务设置</b><small>网络、延迟、安全与备份</small></span><ArrowUpRight :size="16" aria-hidden="true"/></button>
  <button class="settings-tile" type="button" aria-label="学习设置" @click="select('study')"><span class="tile-icon"><BookOpen :size="21"/></span><span><b>学习设置</b><small>按需复盘与独立指导模型</small></span><ArrowUpRight :size="16" aria-hidden="true"/></button>
 </div>
 <h3 class="settings-label">当前世界与笔友 <small v-if="props.worldName">{{props.worldName}}<template v-if="props.personName"> / {{props.personName}}</template></small></h3>
 <div class="settings-grid">
  <button class="settings-tile" type="button" :disabled="!worldName" aria-label="创作资源" @click="select('creative')"><span class="tile-icon"><Sparkles :size="21"/></span><span><b>创作资源</b><small>角色卡、世界书、预设</small></span><ArrowUpRight :size="16" aria-hidden="true"/></button>
  <button class="settings-tile" type="button" :disabled="!personName" aria-label="自主笔友" @click="select('autonomy')"><span class="tile-icon"><BrainCircuit :size="21"/></span><span><b>自主笔友</b><small>活动、计划、记忆与调试</small></span><ArrowUpRight :size="16" aria-hidden="true"/></button>
 </div>
 <p class="hint" v-if="!worldName||!personName">创建或选择世界与笔友后，可使用相应的管理工具。</p>
</dialog>
</template>
