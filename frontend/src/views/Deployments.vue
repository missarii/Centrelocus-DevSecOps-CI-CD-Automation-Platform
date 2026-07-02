<script setup lang="ts">
import {ref,onMounted} from 'vue'; import {api,errMsg} from '../services/api'
const deps=ref<any[]>([]); const releases=ref<any[]>([]); const err=ref(''); const msg=ref(''); const gate=ref<any>(null)
const rel=ref({project_id:'',version:'',commit_sha:'',image_digest:'',environment:'production'})
const dep=ref({project_id:'',environment:'staging',image_digest:'',commit_sha:'',release_id:'',simulate:false})
async function load(){ try{ deps.value=(await api.get('/deployments')).data.items||[]; releases.value=(await api.get('/releases')).data.items||[] }catch(e){err.value=errMsg(e)} }
async function createRelease(){ err.value=''; try{ const r=await api.post('/releases',rel.value); releases.value.unshift(r.data); msg.value='Release draft created.' }catch(e){err.value=errMsg(e)} }
async function reqAppr(id:string){ err.value=''; try{ const r=await api.post(`/releases/${id}/request-approval`); gate.value=r.data; msg.value=r.data.gate_allowed?'Gate passed — ready for approval.':'Gate blocked: '+(r.data.reasons||[]).join('; '); await load() }catch(e){err.value=errMsg(e)} }
async function decide(id:string,a:string){ err.value=''; try{ await api.post(`/releases/${id}/${a}`); msg.value=`Release ${a==='approve'?'approved':'rejected'}.`; await load() }catch(e){err.value=errMsg(e)} }
async function deploy(){ err.value=''; try{ const r=await api.post('/deployments',dep.value); msg.value='Deployment created: '+r.data.deployment.status+(r.data.note?' — '+r.data.note:''); await load() }catch(e){ err.value=errMsg(e); await load() } }
async function rollback(id:string){ err.value=''; try{ await api.post(`/deployments/${id}/rollback`); msg.value='Rollback to previous stable digest recorded.'; await load() }catch(e){err.value=errMsg(e)} }
const stClass=(s:string)=>{ s=(s||'').toLowerCase(); if(['deployed','healthy','approved','ready-for-approval'].includes(s)) return 'ok'; if(['failed','rejected','blocked','unhealthy'].includes(s)) return 'bad'; if(['deploying'].includes(s)) return 'blue'; return 'warn'}
onMounted(load)
</script>
<template><h1>Deployments & release governance</h1><p class="sub">Production requires an approved release (approver ≠ requester), a passing gate, and a scanned immutable image digest. Enforcement is server-side.</p>
<div class="err" v-if="err">{{err}}</div><p class="note" v-if="msg" style="color:#5ee39a">{{msg}}</p>
<div class="grid g2">
<div class="card"><b>Create release</b><form class="form mt" @submit.prevent="createRelease">
<div><label>Project ID</label><input v-model="rel.project_id" required></div>
<div><label>Version</label><input v-model="rel.version" placeholder="v1.2.0"></div>
<div><label>Commit SHA</label><input v-model="rel.commit_sha"></div>
<div><label>Image digest (sha256:…)</label><input v-model="rel.image_digest"></div>
<button class="btn" type="submit">Create draft release</button></form></div>
<div class="card"><b>Create deployment</b><form class="form mt" @submit.prevent="deploy">
<div><label>Project ID</label><input v-model="dep.project_id" required></div>
<div><label>Environment</label><select v-model="dep.environment"><option>development</option><option>testing</option><option>staging</option><option>production</option></select></div>
<div><label>Image digest</label><input v-model="dep.image_digest"></div>
<div><label>Commit SHA</label><input v-model="dep.commit_sha"></div>
<div><label>Release ID (required for production)</label><input v-model="dep.release_id"></div>
<label class="row"><input type="checkbox" v-model="dep.simulate" style="width:auto"> Simulate (only if server ALLOW_SIMULATED_DEPLOY=true)</label>
<button class="btn" type="submit">Deploy</button></form>
<p class="note mt">Real AWS execution runs in GitLab CI deploy jobs via OIDC (templates/aws). This control plane records intent, gates, and history.</p></div></div>
<div class="card mt"><b>Releases</b><table class="mt"><thead><tr><th>Version</th><th>Status</th><th>Env</th><th>Digest</th><th>Actions</th></tr></thead><tbody>
<tr v-for="r in releases" :key="r.id"><td>{{r.version||'—'}}</td><td><span class="badge" :class="stClass(r.status)">{{r.status}}</span></td><td>{{r.environment}}</td><td class="muted">{{(r.image_digest||'').slice(0,26)}}</td>
<td><button class="btn ghost sm" @click="reqAppr(r.id)">Request approval</button> <button class="btn sm" @click="decide(r.id,'approve')">Approve</button> <button class="btn danger sm" @click="decide(r.id,'reject')">Reject</button></td></tr>
<tr v-if="!releases.length"><td colspan="5" class="muted">No releases yet.</td></tr></tbody></table></div>
<div class="card mt"><b>Deployment history & rollback</b><table class="mt"><thead><tr><th>Env</th><th>Status</th><th>Health</th><th>Digest</th><th>Simulated</th><th>Error / Action</th></tr></thead><tbody>
<tr v-for="d in deps" :key="d.id"><td>{{d.environment}}</td><td><span class="badge" :class="stClass(d.status)">{{d.status}}</span></td><td>{{d.health_status}}</td><td class="muted">{{(d.image_digest||'').slice(0,26)}}</td><td>{{d.simulated?'yes':''}}</td>
<td><span class="err" v-if="d.error">{{d.error}}</span><button class="btn danger sm" @click="rollback(d.id)">Rollback</button></td></tr>
<tr v-if="!deps.length"><td colspan="6" class="muted">No deployments yet.</td></tr></tbody></table>
<p class="note mt">Rollback restores the previous healthy immutable digest. Database migrations are not auto-reversed — use expand-and-contract migrations.</p></div>
</template>
