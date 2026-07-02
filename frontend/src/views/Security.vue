<script setup lang="ts">
import {ref,onMounted} from 'vue'; import {api,errMsg} from '../services/api'
const findings=ref<any[]>([]); const images=ref<any[]>([]); const plans=ref<any[]>([]); const scans=ref<any[]>([]); const err=ref(''); const msg=ref(''); const gate=ref<any>(null)
const f=ref({project_id:'',severity:'',category:''}); const gateQ=ref({project_id:'',environment:'production'})
const ing=ref({project_id:'',scanner:'gitleaks',raw:'[]',commit_sha:''})
async function load(){ try{ const q=new URLSearchParams(); if(f.value.severity)q.set('severity',f.value.severity); if(f.value.category)q.set('category',f.value.category); if(f.value.project_id)q.set('project_id',f.value.project_id);
 findings.value=(await api.get('/security/findings?'+q.toString())).data.items||[]; images.value=(await api.get('/containers/images')).data.items||[]; plans.value=(await api.get('/infrastructure/plans')).data.items||[]; scans.value=(await api.get('/security/scans')).data.items||[] }catch(e){err.value=errMsg(e)} }
async function checkGate(){ err.value=''; try{ gate.value=(await api.get(`/security/gate?project_id=${gateQ.value.project_id}&environment=${gateQ.value.environment}`)).data }catch(e){err.value=errMsg(e)} }
async function ingest(){ err.value=''; try{ const raw=JSON.parse(ing.value.raw); const r=await api.post('/security/scans/ingest',{project_id:ing.value.project_id,scanner:ing.value.scanner,raw,commit_sha:ing.value.commit_sha}); msg.value=`Ingested ${r.data.findings} finding(s) from real ${ing.value.scanner} output.`; await load() }catch(e){err.value=errMsg(e)} }
async function setStatus(id:string,status:string){ try{ await api.patch('/security/findings/'+id,{status}); await load() }catch(e){err.value=errMsg(e)} }
async function approvePlan(id:string){ try{ await api.post(`/infrastructure/plans/${id}/approve`); msg.value='Plan approved (apply must use the same plan hash).'; await load() }catch(e){err.value=errMsg(e)} }
const sevClass=(s:string)=> s==='critical'?'bad':s==='high'?'bad':s==='medium'?'warn':s==='low'?'blue':'grey'
onMounted(load)
</script>
<template><h1>Security Center</h1><p class="sub">Findings are normalized from real scanner output ingested from GitLab CI. Secret values are masked — never shown.</p>
<div class="err" v-if="err">{{err}}</div><p class="note" v-if="msg" style="color:#5ee39a">{{msg}}</p>
<div class="grid g2">
<div class="card"><b>Policy gate check</b><div class="form mt">
<div><label>Project ID</label><input v-model="gateQ.project_id"></div>
<div><label>Environment</label><select v-model="gateQ.environment"><option>staging</option><option>production</option></select></div>
<button class="btn" @click="checkGate">Evaluate gate</button></div>
<div v-if="gate" class="mt"><span class="badge" :class="gate.allowed?'ok':'bad'">{{gate.allowed?'Allowed':'Blocked'}}</span>
<div class="err" v-for="r in gate.reasons||[]" :key="r">{{r}}</div><pre v-if="gate.checks">{{JSON.stringify(gate.checks,null,2)}}</pre></div></div>
<div class="card"><b>Ingest scanner output (from CI)</b><form class="form mt" @submit.prevent="ingest">
<div><label>Project ID</label><input v-model="ing.project_id" required></div>
<div><label>Scanner</label><select v-model="ing.scanner"><option>gitleaks</option><option>semgrep</option><option>bandit</option><option>pip-audit</option><option>trivy</option><option>checkov</option><option>ruff</option></select></div>
<div><label>Commit SHA</label><input v-model="ing.commit_sha"></div>
<div><label>Raw scanner JSON</label><textarea v-model="ing.raw" rows="4"></textarea></div>
<button class="btn" type="submit">Ingest</button></form>
<p class="note mt">Invalid JSON records a scanner <b>error</b>, not a pass. Post <code>/security/scans/execute</code> intentionally refuses — scanners run in GitLab CI.</p></div></div>
<div class="card mt"><b>Findings</b><div class="row mt">
<input v-model="f.project_id" placeholder="Project ID filter"> 
<select v-model="f.category" style="width:auto"><option value="">All categories</option><option>sast</option><option>dependency</option><option>secret</option><option>container</option><option>iac</option><option>quality</option></select>
<select v-model="f.severity" style="width:auto"><option value="">All severities</option><option>critical</option><option>high</option><option>medium</option><option>low</option></select>
<button class="btn ghost sm" @click="load">Filter</button></div>
<table class="mt"><thead><tr><th>Severity</th><th>Finding</th><th>Scanner / ID</th><th>File</th><th>Status</th><th>Action</th></tr></thead><tbody>
<tr v-for="x in findings" :key="x.id"><td><span class="badge" :class="sevClass(x.severity)">{{x.severity}}</span></td>
<td><b>{{x.title}}</b><div class="muted">{{x.description}}</div><div class="note">Fix: {{x.remediation}}</div><div class="note" v-if="x.evidence_masked">Evidence (masked): {{x.evidence_masked}} — revoke/rotate the credential.</div></td>
<td>{{x.scanner}}<div class="muted">{{x.identifier}}</div></td><td class="muted">{{x.file_path}}:{{x.line||''}}</td><td>{{x.status}}</td>
<td><select :value="x.status" @change="setStatus(x.id,($event.target as HTMLSelectElement).value)" style="width:auto"><option>open</option><option>acknowledged</option><option>resolved</option><option>suppressed</option></select></td></tr>
<tr v-if="!findings.length"><td colspan="6" class="muted">No findings. A clean result here means a scanner actually ran and returned none — check Scan executions below.</td></tr></tbody></table></div>
<div class="grid g2 mt">
<div class="card"><b>Container images</b><table class="mt"><thead><tr><th>Repository:tag</th><th>Digest</th><th>Scan</th><th>Crit/High</th></tr></thead><tbody>
<tr v-for="i in images" :key="i.id"><td>{{i.repository}}:{{i.tag}}</td><td class="muted">{{(i.digest||'').slice(0,26)}}…</td><td>{{i.scan_status}}</td><td>{{i.critical_count}}/{{i.high_count}}</td></tr>
<tr v-if="!images.length"><td colspan="4" class="muted">No images registered.</td></tr></tbody></table></div>
<div class="card"><b>Terraform plans</b><table class="mt"><thead><tr><th>Env</th><th>Status</th><th>Plan hash</th><th></th></tr></thead><tbody>
<tr v-for="p in plans" :key="p.id"><td>{{p.environment}}</td><td>{{p.status}}</td><td class="muted">{{(p.plan_hash||'').slice(0,18)}}</td><td><button class="btn ghost sm" v-if="p.status==='validated'" @click="approvePlan(p.id)">Approve</button></td></tr>
<tr v-if="!plans.length"><td colspan="4" class="muted">No plans recorded. Validation runs in CI (fmt/init/validate/plan + Checkov/Trivy).</td></tr></tbody></table></div></div>
<div class="card mt"><b>Scan executions</b><table class="mt"><thead><tr><th>Scanner</th><th>Status</th><th>Findings</th><th>Error</th></tr></thead><tbody>
<tr v-for="s in scans" :key="s.id"><td>{{s.scanner}}</td><td><span class="badge" :class="s.status==='success'?'ok':s.status==='error'?'bad':'warn'">{{s.status}}</span></td><td>{{s.findings_count}}</td><td class="muted">{{s.error}}</td></tr>
<tr v-if="!scans.length"><td colspan="4" class="muted">No scan executions yet.</td></tr></tbody></table></div>
</template>
