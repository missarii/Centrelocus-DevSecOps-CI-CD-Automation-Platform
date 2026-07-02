<script setup lang="ts">
import {ref,onMounted} from 'vue'; import {api,errMsg} from '../services/api'
const items=ref<any[]>([]); const projects=ref<any[]>([]); const templates=ref<any[]>([]); const err=ref(''); const msg=ref(''); const sel=ref<any>(null); const events=ref<any[]>([])
const trig=ref({project_id:'',ref:'main'})
async function load(){ try{ items.value=(await api.get('/pipelines')).data.items||[]; projects.value=(await api.get('/projects')).data.items||[]; templates.value=(await api.get('/pipeline-templates')).data.items||[]; events.value=(await api.get('/webhooks/events')).data.items||[] }catch(e){err.value=errMsg(e)} }
async function trigger(){ err.value=''; try{ await api.post('/pipelines/trigger',trig.value); msg.value='Pipeline triggered in GitLab.'; await load() }catch(e){err.value=errMsg(e)} }
async function act(id:string,a:string){ err.value=''; try{ sel.value=(await api.post(`/pipelines/${id}/${a}`)).data; msg.value=`Pipeline ${a} sent.`; await load() }catch(e){err.value=errMsg(e)} }
async function open(id:string){ try{ sel.value=(await api.get('/pipelines/'+id)).data }catch(e){err.value=errMsg(e)} }
const stClass=(s:string)=>{ s=(s||'').toLowerCase(); if(['passed','success'].includes(s)) return 'ok'; if(s==='failed') return 'bad'; if(s==='running') return 'blue'; return 'grey'}
onMounted(load)
</script>
<template><h1>CI/CD Pipelines</h1><p class="sub">GitLab Runners execute jobs. This platform tracks status, jobs, artifacts and scans from GitLab events and API calls.</p>
<div class="err" v-if="err">{{err}}</div><p class="note" v-if="msg" style="color:#5ee39a">{{msg}}</p>
<div class="grid g2">
<div class="card"><b>Trigger pipeline</b><form class="form mt" @submit.prevent="trigger">
<div><label>Project</label><select v-model="trig.project_id" required><option value="">Select…</option><option v-for="p in projects" :key="p.id" :value="p.id">{{p.name}}</option></select></div>
<div><label>Branch / ref</label><input v-model="trig.ref"></div>
<button class="btn" type="submit">Trigger in GitLab</button></form>
<p class="note mt">Requires a connected repository with a GitLab project ID and a configured <code>GITLAB_TOKEN</code>. Without it, the API returns a clear error — it never fakes a result.</p></div>
<div class="card"><b>Pipeline templates</b>
<div v-for="t in templates" :key="t.id" class="mt"><b>{{t.name}}</b> <span class="badge blue" v-if="t.is_default">default</span><div class="muted">{{t.description}}</div>
<div class="row" style="margin-top:6px"><span v-for="s in (t.stages||[])" :key="s" class="badge grey">{{s}}</span></div></div>
<p class="note mt" v-if="!templates.length">No templates. Reusable YAML lives under <code>templates/</code> in the repo.</p></div></div>
<div class="card mt"><b>Pipelines</b><table class="mt"><thead><tr><th>Status</th><th>Ref / SHA</th><th>Source</th><th>Duration</th><th>Coverage</th><th>Actions</th></tr></thead>
<tbody><tr v-for="p in items" :key="p.id"><td><span class="badge" :class="stClass(p.status)">{{p.status}}</span></td><td>{{p.ref}}<div class="muted">{{(p.commit_sha||'').slice(0,10)}}</div></td><td>{{p.source}}</td><td>{{p.duration_seconds?Math.round(p.duration_seconds)+'s':'—'}}</td><td>{{p.coverage_percent??'—'}}</td>
<td><button class="btn ghost sm" @click="open(p.id)">Jobs</button> <button class="btn ghost sm" @click="act(p.id,'retry')">Retry</button> <button class="btn danger sm" @click="act(p.id,'cancel')">Cancel</button></td></tr>
<tr v-if="!items.length"><td colspan="6" class="muted">No pipeline records yet.</td></tr></tbody></table>
<div v-if="sel" class="mt"><b>Jobs</b><table class="mt"><thead><tr><th>Job</th><th>Stage</th><th>Status</th></tr></thead><tbody>
<tr v-for="j in sel.jobs||[]" :key="j.id"><td>{{j.name}}</td><td>{{j.stage}}</td><td><span class="badge" :class="stClass(j.status)">{{j.status}}</span></td></tr>
<tr v-if="!(sel.jobs||[]).length"><td colspan="3" class="muted">No jobs recorded (arrive via GitLab job webhooks).</td></tr></tbody></table></div></div>
<div class="card mt"><b>Webhook events</b><p class="note">Idempotent processing — duplicate deliveries are de-duplicated by fingerprint.</p>
<table class="mt"><thead><tr><th>Type</th><th>Processed</th><th>Received</th></tr></thead><tbody>
<tr v-for="e in events" :key="e.id"><td>{{e.event_type}}</td><td>{{e.processed?'yes':'no'}}</td><td class="muted">{{e.received_at}}</td></tr>
<tr v-if="!events.length"><td colspan="3" class="muted">No webhook events yet.</td></tr></tbody></table></div>
</template>
