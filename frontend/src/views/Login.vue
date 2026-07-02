<script setup lang="ts">
import {ref} from 'vue'; import {useRouter} from 'vue-router'; import {useAuth} from '../stores/auth'; import {errMsg} from '../services/api'
import logoUrl from '../assets/logo.png'
const email=ref('admin@centrelocus.local'), password=ref('Admin123!'), err=ref('')
const auth=useAuth(); const router=useRouter()
async function submit(){ err.value=''; try{ await auth.login(email.value,password.value); router.push('/dashboard')}catch(e){ err.value=errMsg(e)} }
</script>
<template><div class="login-wrap"><div class="login-card">
<img :src="logoUrl" alt="Centrelocus SecureDevOps" class="brand-logo-lg" />
<h1 style="margin-top:14px">Sign in</h1><p class="sub">Engineering platform for authorized Centrelocus teams.</p>
<form class="form" @submit.prevent="submit">
<div><label>Email</label><input v-model="email" type="email" required></div>
<div><label>Password</label><input v-model="password" type="password" required></div>
<button class="btn" type="submit" style="width:100%">Sign in</button>
</form>
<div class="err" v-if="err">{{err}}</div>
<p class="note" style="margin-top:14px">Demo seed logins (change in production): admin / devops / security / dev / release @centrelocus.local — passwords in README.</p>
</div></div></template>
