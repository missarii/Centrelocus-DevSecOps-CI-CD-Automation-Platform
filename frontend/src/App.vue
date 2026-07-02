<script setup lang="ts">
  import {useRoute,useRouter} from 'vue-router'; import {useAuth} from './stores/auth'; import {onMounted, ref} from 'vue'
  import {LayoutDashboard, GitBranch, PlayCircle, ShieldAlert, Truck, Settings} from '@lucide/vue'
  import logoUrl from './assets/logo.png'
  const route=useRoute(); const router=useRouter(); const auth=useAuth()
  const dark=ref(localStorage.getItem('theme')==='dark')
  const now=ref(''); const today=ref(''); let timer:any=null
  function tick(){ const d=new Date(); now.value=d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit',second:'2-digit'}); today.value=d.toLocaleDateString([], {weekday:'short', day:'numeric', month:'short', year:'numeric'}) }
  function toggleTheme(){ dark.value=!dark.value; localStorage.setItem('theme',dark.value?'dark':'light'); applyTheme() }
  function applyTheme(){ document.documentElement.classList.toggle('dark',dark.value); document.body.classList.toggle('dark',dark.value); document.documentElement.classList.toggle('light',!dark.value); document.body.classList.toggle('light',!dark.value) }
  onMounted(()=>{
    applyTheme(); tick(); timer=setInterval(tick,1000)
    if(auth.token) auth.me().catch(()=>{})
  })
  const nav=[{name:'Overview',path:'/dashboard',icon:LayoutDashboard},{name:'Projects',path:'/projects',icon:GitBranch},{name:'Pipelines',path:'/pipelines',icon:PlayCircle},{name:'Security Center',path:'/security',icon:ShieldAlert},{name:'Deployments &amp; Releases',path:'/deployments',icon:Truck},{name:'Administration &amp; Reports',path:'/admin',icon:Settings}]
  function logout(){ auth.logout(); router.push('/login') }
</script>
<template>
  <div v-if="route.path==='/login'"><router-view/></div>
  <div v-else class="app">
    <aside class="sidebar">
      <div class="brand" @click="router.push('/dashboard')">
        <img :src="logoUrl" alt="Centrelocus SecureDevOps" class="brand-logo" />
        <div>
          CENTRELOCUS<div>SECUREDEVOPS</div>
        </div>
        <span>Enterprise DevSecOps Platform</span>
      </div>
      <nav class="nav">
        <div class="sec">Platform</div>
        <router-link v-for="n in nav" :key="n.path" :to="n.path">
          <component :is="n.icon" size="17" width="17" height="17"/>
          {{n.name}}
        </router-link>
      </nav>
      <div style="margin-top:auto;padding:12px 10px;color:var(--muted);font-size:12px;border-top:1px solid var(--line)">
        <div v-if="auth.user">{{auth.user.name}}<div style="color:#6f86aa">{{auth.user.role}}</div></div>
        <button class="btn ghost sm" style="width:100%;margin-top:8px" @click="toggleTheme">{{dark?'Light mode':'Dark mode'}}</button>
      </div>
    </aside>
    <div class="main">
      <div class="topbar">
        <div class="topbar-left">
          <div style="color:var(--muted);font-size:12px">Centrelocus SecureDevOps — control plane (GitLab executes CI/CD jobs)</div>
        </div>
        <div class="topbar-right">
          <span class="badge blue time-badge" :title="today">{{today}} · {{now}}</span>
          <span class="badge blue" v-if="auth.user">{{auth.user.role}}</span>
          <button class="btn ghost sm" @click="toggleTheme">{{dark?'Light mode':'Dark mode'}}</button>
          <button class="btn danger sm" @click="logout">Log out</button>
        </div>
      </div>
      <div class="page"><router-view/></div>
    </div>
  </div>
</template>
<style scoped>
.flex-item { display:flex; align-items:center; gap:10px; }
</style>
