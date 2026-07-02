<script setup lang="ts">
import {ref,onMounted} from 'vue'; import {api,errMsg} from '../services/api'
const items=ref<any[]>([]); const err=ref(''); const msg=ref('')
const form=ref({name:'',description:'',language:'python',framework:'flask',default_branch:'main',coverage_threshold:80,terraform_enabled:false})
const repo=ref({project_id:'',gitlab_project_id:'',name:'',url:''}); const detail=ref<any>(null)
async function load(){ try{ items.value=(await api.get('/projects')).data.items||[] }catch(e){err.value=errMsg(e)} }
async function create(){ err.value=''; try{ await api.post('/projects',form.value); msg.value='Project created (with development/testing/staging/production environments).'; form.value.name=''; await load() }catch(e){err.value=errMsg(e)} }
async function connect(){ err.value=''; try{ await api.post('/repositories/connect',repo.value); msg.value='Repository connected. Now configure the webhook in GitLab (see Templates page note).'; await load(); if(detail.value) await open(detail.value.id) }catch(e){err.value=errMsg(e)} }
async function open(id:string){ try{ detail.value=(await api.get('/projects/'+id)).data; repo.value.project_id=id }catch(e){err.value=errMsg(e)} }
onMounted(load)
</script>
<template><h1>Projects & repositories</h1><p class="sub">Create a project, then connect a GitLab repository. Branches, commits and merge requests are fetched live from GitLab when a token is configured.</p>
<div class="err" v-if="err">{{err}}</div><p class="note" v-if="msg" style="color:#5ee39a">{{msg}}</p>
<div class="grid g2">
<div class="card"><b>Create project</b><form class="form cols2 mt" @submit.prevent="create">
<div><label>Name *</label><input v-model="form.name" required></div>
<div><label>Framework</label><select v-model="form.framework"><option>flask</option><option>django</option><option>fastapi</option><option>worker</option></select></div>
<div style="grid-column:1/-1"><label>Description</label><input v-model="form.description"></div>
<div><label>Default branch</label><input v-model="form.default_branch"></div>
<div><label>Coverage threshold %</label><input v-model.number="form.coverage_threshold" type="number" min="0" max="100"></div>
<label class="row"><input type="checkbox" v-model="form.terraform_enabled" style="width:auto"> Terraform enabled</label>
<button class="btn" type="submit">Create project</button></form></div>
<div class="card"><b>Connect GitLab repository</b><form class="form mt" @submit.prevent="connect">
<div><label>Project</label><select v-model="repo.project_id" required><option value="">Select project…</option><option v-for="p in items" :key="p.id" :value="p.id">{{p.name}}</option></select></div>
<div><label>GitLab project ID</label><input v-model="repo.gitlab_project_id" placeholder="e.g. 12345 (leave empty to register manually)"></div>
<div><label>Repository name</label><input v-model="repo.name" placeholder="group/orders-api"></div>
<div><label>Repository URL</label><input v-model="repo.url"></div>
<button class="btn" type="submit">Connect repository</button></form>
<p class="note mt">Webhook URL: <code>POST /api/v1/webhooks/gitlab</code> with secret token = <code>GITLAB_WEBHOOK_SECRET</code>. Events are processed idempotently; duplicates return <code>duplicate:true</code>.</p></div>
</div>
<div class="card mt"><b>Projects</b><table class="mt"><thead><tr><th>Name</th><th>Language / Framework</th><th>Last pipeline</th><th>Actions</th></tr></thead>
<tbody><tr v-for="p in items" :key="p.id"><td><b>{{p.name}}</b><div class="muted">{{p.description}}</div></td><td>{{p.language}} / {{p.framework}}</td><td><span class="badge grey">{{p.last_pipeline_status||'never'}}</span></td><td><button class="btn ghost sm" @click="open(p.id)">Details</button></td></tr>
<tr v-if="!items.length"><td colspan="4" class="muted">No projects yet.</td></tr></tbody></table>
<div v-if="detail" class="mt"><b>{{detail.name}}</b> — environments:
<span v-for="e in detail.environments" :key="e.id" class="badge blue" style="margin-left:6px">{{e.name}}{{e.requires_approval?' · approval':''}}</span>
<div class="muted mt">Repositories: <span v-for="r in detail.repositories" :key="r.id" style="display:block">{{r.name}} · {{r.url}} · GitLab ID: {{r.gitlab_project_id||'—'}}</span></div></div></div>
</template>
