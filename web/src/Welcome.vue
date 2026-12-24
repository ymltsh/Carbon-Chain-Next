<script setup lang="ts">
import {Mail, Globe2, Users, Server, Check, ArrowRight} from 'lucide-vue-next'
defineProps<{worldName:string;personName:string;configured:boolean}>()
const emit=defineEmits<{createWorld:[];createPerson:[];configure:[];write:[];dismiss:[]}>()
</script>
<template>
<section class="onboarding">
 <header class="workspace-title"><h1>{{personName?'尚无往来信件':'开始通信'}}</h1><p>{{personName?'给 '+personName+' 写一封信，开启你们的通信。':'创建世界、添加笔友并配置回信模型。你也可以先写草稿。'}}</p></header>
 <div v-if="!personName||!configured" class="workspace-card onboarding-steps" aria-label="开始通信的步骤">
  <div class="onboarding-row"><span class="step-icon"><Check v-if="worldName" :size="20"/><Globe2 v-else :size="20"/></span><div><b>1. 创建世界</b><small>{{worldName?'已选择 · '+worldName:'设置语言、背景及身份'}}</small></div><button :class="worldName?'outline':'primary'" @click="emit('createWorld')">{{worldName?'新建其他世界':'新建世界'}}</button></div>
  <div class="onboarding-row"><span class="step-icon"><Check v-if="personName" :size="20"/><Users v-else :size="20"/></span><div><b>2. 添加笔友</b><small>{{personName?'已选择 · '+personName:'录入人物设定，或导入角色卡'}}</small></div><button :class="worldName&&!personName?'primary':'outline'" :disabled="!worldName" @click="emit('createPerson')">添加笔友</button></div>
  <div class="onboarding-row"><span class="step-icon"><Check v-if="configured" :size="20"/><Server v-else :size="20"/></span><div><b>3. 配置模型</b><small>{{configured?'已配置':'可以稍后设置，不影响草稿'}}</small></div><button class="outline" @click="emit('configure')">模型配置 <ArrowRight :size="16"/></button></div>
 </div>
 <div v-if="personName" class="workspace-card simple-empty"><Mail :size="28" stroke-width="1.6"/><p>当前笔友没有信件。</p><button class="primary" @click="emit('write')">写下第一封信</button></div>
 <button v-else class="quiet intro-skip" @click="emit('dismiss')">暂不开始</button>
</section>
</template>
