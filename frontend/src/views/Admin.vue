<script setup lang="ts">
import {ref,onMounted} from 'vue'; import {api,errMsg} from '../services/api'; import {useAuth} from '../stores/auth'
const auth=useAuth(); const err=ref(''); const msg=ref('')
const users=ref<any[]>([]); const audit=ref<any[]>([]); const notifs=ref<any[]>([]); const report=ref<any>(null); const policy=ref<any>(null); const settings=ref<any>({})
const nu=ref({email:'',name:'',password:'',role:'developer'}); const repType=ref('pipeline-execution'); const polCfg=ref<any>({block_critical:true,block_high:true,block_secrets:true,block_unscanned_images:true,block_on_scanner_error:true,block_failed_tests:true,min_coverage:80})
async function load(){ err.value=''; try{ users.value=(await api.get('/users')).data.items||[] }catch(e){err.value=errMsg(e)}
 try{ audit.value=(await api.get('/audit-logs')).data.items||[] }catch(e){}
 try{ notifs.value=(await api.get('/notifications')).data.items||[] }catch(e){}
 try{ const p=(await api.get('/security/policies')).data; policy.value=p.policy; polCfg.value={...polCfg.value,...p.config} }catch(e){}
 try{ settings.value=(await api.get('/settings')).data }catch(e){} }
async function createUser(){ err.value=''; try{ await api.post('/users',nu.value); msg.value='User created.'; await load() }catch(e){err.value=errMsg(e)} }
async function genReport(){ err.value=''; try{ report.value=(await api.post('/reports/generate',{type:repType.value})).data }catch(e){err.value=errMsg(e)} }
async function savePolicy(){ err.value=''; try{ await api.put('/security/policies',{config:polCfg.value,enabled:true}); msg.value='Security policy saved.'; await load() }catch(e){err.value=errMsg(e)} }
async function readNotif(id:string){ await api.patch('/notifications/'+id); await load() }
onMounted(load)
</script>
<template><h1>Administration, analytics & reports</h1><p class="sub">Users and roles (RBAC), security policy, audit trail, notifications, and reports computed from real records.</p>
<div class="err" v-if="err">{{err}}</div><p class="note" v-if="msg" style="color:#5ee39a">{{msg}}</p>
<div class="grid g2">
<div class="card"><b>Create user (Super Admin)</b><form class="form mt" @submit.prevent="createUser">
<div><label>Email</label><input v-model="nu.email" required></div>
<div><label>Name</label><input v-model="nu.name" required></div>
<div><label>Password</label><input v-model="nu.password" type="password" required></div>
<div><label>Role</label><select v-model="nu.role"><option>super_admin</option><option>devops_admin</option><option>security_admin</option><option>tech_lead</option><option>developer</option><option>qa_engineer</option><option>release_manager</option><option>auditor</option><option>management</option></select></div>
<button class="btn" type="submit">Create user</button></form>
<table class="mt"><thead><tr><th>Name</th><th>Role</th><th>Active</th></tr></thead><tbody>
<tr v-for="u in users" :key="u.id"><td>{{u.name}}<div class="muted">{{u.email}}</div></td><td>{{u.role}}</td><td>{{u.is_active?'yes':'no'}}</td></tr>
<tr v-if="!users.length"><td colspan="3" class="muted">User list requires Super Admin / DevOps Admin.</td></tr></tbody></table></div>
<div class="card"><b>Security policy</b><form class="form mt" @submit.prevent="savePolicy">
<label class="row"><input type="checkbox" v-model="polCfg.block_critical" style="width:auto"> Block critical findings</label>
<label class="row"><input type="checkbox" v-model="polCfg.block_high" style="width:auto"> Block high findings</label>
<label class="row"><input type="checkbox" v-model="polCfg.block_secrets" style="width:auto"> Block exposed secrets</label>
<label class="row"><input type="checkbox" v-model="polCfg.block_unscanned_images" style="width:auto"> Block unscanned images (production)</label>
<label class="row"><input type="checkbox" v-model="polCfg.block_on_scanner_error" style="width:auto"> Scanner error = blocked (not a pass)</label>
<label class="row"><input type="checkbox" v-model="polCfg.block_failed_tests" style="width:auto"> Block failed pipeline/tests</label>
<div><label>Minimum coverage %</label><input v-model.number="polCfg.min_coverage" type="number"></div>
<button class="btn" type="submit">Save policy</button></form>
<div class="mt"><b>System</b><pre>{{JSON.stringify(settings,null,2)}}</pre></div></div></div>
<div class="grid g2 mt">
<div class="card"><b>Generate report</b><div class="form mt">
<select v-model="repType"><option>pipeline-execution</option><option>deployment-history</option><option>production-rollback</option><option>secret-detection</option><option>dependency-vulnerability</option><option>container-security</option><option>project-security-posture</option></select>
<button class="btn" @click="genReport">Generate from real data</button></div>
<pre v-if="report">{{JSON.stringify(report,null,2)}}</pre></div>
<div class="card"><b>Notifications</b><div v-for="n in notifs" :key="n.id" class="mt row" style="justify-content:space-between">
<span><b>{{n.title}}</b> <span class="badge" :class="n.severity==='critical'?'bad':'grey'">{{n.severity}}</span><div class="muted">{{n.message}}</div></span>
<button class="btn ghost sm" v-if="!n.is_read" @click="readNotif(n.id)">Mark read</button></div>
<p class="muted" v-if="!notifs.length">No notifications.</p></div></div>
<div class="card mt"><b>Audit log</b><table class="mt"><thead><tr><th>Action</th><th>Resource</th><th>User</th><th>Time</th></tr></thead><tbody>
<tr v-for="a in audit" :key="a.id"><td>{{a.action}}</td><td>{{a.resource_type}}</td><td class="muted">{{a.user_email}}</td><td class="muted">{{a.created_at}}</td></tr>
<tr v-if="!audit.length"><td colspan="4" class="muted">No audit entries visible for your role.</td></tr></tbody></table></div>
</template>
