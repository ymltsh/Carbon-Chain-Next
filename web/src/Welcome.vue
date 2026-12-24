<script setup lang="ts">
import {Mail, Globe2, Users, Server, Feather, Check, ArrowRight} from 'lucide-vue-next'
defineProps<{worldName:string;personName:string;configured:boolean}>()
const emit=defineEmits<{createWorld:[];createPerson:[];configure:[];write:[];dismiss:[]}>()
</script>
<template>
<section class="onboarding">
 <div class="welcome-hero">
  <div class="postmark" aria-hidden="true"><span class="postmark-ring"></span><div class="envelope"><Mail :size="56" stroke-width="1.15"/><span class="stamp">✳</span></div><span class="postmark-caption">INTERWORLD • POST</span></div>
  <div class="welcome-copy"><span class="eyebrow">在两个世界之间</span>
  <h1 v-if="!worldName">一封信，<br/>寄向另一个世界。</h1>
  <h1 v-else-if="!personName">谁会收到<br/>你的第一封信？</h1>
  <h1 v-else>见字如面，<br/>{{personName}}。</h1>
  <p v-if="!worldName">在属于你的世界里，认识一位笔友。每封信都会经过一段独有的旅程，不必匆忙。</p>
  <p v-else-if="!personName">给笔友取一个名字，写下对方的生活与性格。你们的故事从第一封信开始。</p>
  <p v-else>还没有往来信件。写下今天最想和对方分享的一件事吧。</p>
  <button class="primary button-large" v-if="!worldName" @click="emit('createWorld')">新建世界 <ArrowRight :size="17"/></button>
  <button class="primary button-large" v-else-if="!personName" @click="emit('createPerson')">添加笔友 <ArrowRight :size="17"/></button>
  <button class="primary button-large" v-else @click="emit('write')"><Feather :size="18"/>写下第一封信</button>
  <button v-if="!personName" class="quiet intro-skip" type="button" @click="emit('dismiss')">暂不开始</button>
  </div>
 </div>
 <div v-if="!personName||!configured" class="onboarding-steps" aria-label="开始通信的步骤">
  <button type="button" class="step" @click="emit('createWorld')"><span class="step-icon"><Check v-if="worldName" :size="20"/><Globe2 v-else :size="20"/></span><span><small>步骤 01</small><b>创建一个世界</b><small>{{worldName?'已选择 · '+worldName:'为故事设定语言与背景'}}</small></span></button>
  <button type="button" class="step" :disabled="!worldName" @click="emit('createPerson')"><span class="step-icon"><Check v-if="personName" :size="20"/><Users v-else :size="20"/></span><span><small>步骤 02</small><b>认识一位笔友</b><small>{{personName?'已选择 · '+personName:'添加设定或导入角色卡'}}</small></span></button>
  <button type="button" class="step" @click="emit('configure')"><span class="step-icon"><Check v-if="configured" :size="20"/><Server v-else :size="20"/></span><span><small>步骤 03 · 可稍后</small><b>配置投递模型</b><small>{{configured?'投递已就绪':'现在也可以先写草稿'}}</small></span></button>
 </div>
</section>
</template>
