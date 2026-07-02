<script setup lang="ts">
  import {ref,onMounted,onBeforeUnmount,computed} from 'vue'
  import {api,errMsg} from '../services/api'
  import {PlayCircle, ShieldAlert, Truck, BarChart3, FolderGit2, Timer, CheckCircle2, RefreshCw} from '@lucide/vue'
  import * as echarts from 'echarts'
  import { PieChart, BarChart } from 'echarts/charts'
  import { TooltipComponent, LegendComponent, GridComponent } from 'echarts/components'
  echarts.use([PieChart, BarChart, TooltipComponent, LegendComponent, GridComponent])
  const data=ref<any>({}); const err=ref('')
  const loading=ref(false); const auto=ref(true)
  const pieRef=ref<any>(null); const dayRef=ref<any>(null); const sevRef=ref<any>(null); const envRef=ref<any>(null)
  const charts:any[]=[]
  const now=ref(''); const today=ref('')
  let clockTimer:any=null; let refreshTimer:any=null
  function tick(){ const d=new Date(); now.value=d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit',second:'2-digit'}); today.value=d.toLocaleDateString([], {weekday:'short', day:'numeric', month:'short', year:'numeric'}) }
  const stClass=(s:string)=>{ s=(s||'').toLowerCase(); if(['passed','success','deployed','healthy','approved'].includes(s)) return 'ok'; if(['failed','critical','unhealthy','rejected','blocked'].includes(s)) return 'bad'; if(['running','deploying'].includes(s)) return 'blue'; if(['pending','created','ready-for-approval'].includes(s)) return 'warn'; return 'grey' }
  const stColor=(s:string)=>{ const m:any={passed:'#16a34a',success:'#16a34a',failed:'#dc2626',running:'#2563eb',pending:'#d97706',created:'#f97316',canceled:'#94a3b8',skipped:'#a3a3a3'}; return m[(s||'').toLowerCase()]||'#64748b' }
  const sevColor=(s:string)=>{ const m:any={critical:'#dc2626',high:'#f97316',medium:'#f59e0b',low:'#2563eb',info:'#94a3b8'}; return m[(s||'').toLowerCase()]||'#64748b' }
  const pct=(n:number,total:number)=> total>0 ? Math.round(100*n/total) : 0
  const fmtDur=(s:any)=> s==null||s==='' ? '—' : (s<60 ? Math.round(s)+'s' : (s/60).toFixed(1)+' min')
  const byEntries=computed(()=> Object.entries(data.value.pipelines_by_status||{}).map(([name,count]:any)=>({name,count:Number(count)})))
  const catEntries=computed(()=> Object.entries(data.value.findings_by_category||{}).map(([name,count]:any)=>({name,count:Number(count)})).sort((a:any,b:any)=>b.count-a.count))
  const scannerEntries=computed(()=> Object.entries(data.value.scans_by_scanner||{}).map(([name,count]:any)=>({name,count:Number(count)})).sort((a:any,b:any)=>b.count-a.count))
  const maxCat=computed(()=>Math.max(1,...catEntries.value.map((x:any)=>x.count)))
  const maxScanner=computed(()=>Math.max(1,...scannerEntries.value.map((x:any)=>x.count)))
  const openSev=computed(()=> data.value.open_findings_by_severity||{})
  function tooltipStyle(){ return { backgroundColor:'#ffffff', borderColor:'#d9e4f0', textStyle:{color:'#14213d'}, extraCssText:'box-shadow:0 8px 24px rgba(20,33,61,.14);border-radius:10px;' } as any }
  function make(el:any,option:any){ if(!el) return; const inst=echarts.init(el); inst.setOption(option); charts.push(inst); inst.resize() }
  function initCharts(){
    charts.splice(0).forEach((c:any)=>c.dispose())
    const daily:any[] = data.value.monthly||[]
    const hasDaily = daily.some((d:any)=>d.total>0)
    // Donut: pipelines by status
    if(pieRef.value && byEntries.value.length){
      make(pieRef.value,{ tooltip:{trigger:'item',...tooltipStyle(), formatter:'{b}<br/>{c} pipelines ({d}%)'},
        legend:{bottom:0,textStyle:{color:'#64748b',fontSize:12}},
        series:[{name:'Pipelines by status',type:'pie',radius:['42%','72%'],center:['50%','44%'],
          itemStyle:{borderRadius:8,borderColor:'#ffffff',borderWidth:3},
          label:{show:true,formatter:'{b}\n{d}%',color:'#3d5170',fontSize:11},labelLine:{lineStyle:{color:'#b7cadf'}},
          data:byEntries.value.map((x:any)=>({value:x.count,name:x.name,itemStyle:{color:stColor(x.name)}}))}]})
    }
    // Bars: last 14 days passed vs failed
    if(dayRef.value && hasDaily){
      make(dayRef.value,{ tooltip:{trigger:'axis',...tooltipStyle(),axisPointer:{type:'shadow'}},
        legend:{bottom:0,textStyle:{color:'#64748b',fontSize:12}},
        grid:{left:6,right:6,top:16,bottom:32,containLabel:true},
        xAxis:{type:'category',data:daily.map((d:any)=>d.label),axisLabel:{color:'#64748b',fontSize:11},axisLine:{lineStyle:{color:'#d9e4f0'}}},
        yAxis:{type:'value',minInterval:1,splitLine:{lineStyle:{color:'#eef3fa'}},axisLabel:{color:'#64748b'}},
        series:[
          {name:'Passed',type:'bar',stack:'t',data:daily.map((d:any)=>d.passed),itemStyle:{color:'#16a34a',borderRadius:[0,0,4,4]}},
          {name:'Failed',type:'bar',stack:'t',data:daily.map((d:any)=>d.failed),itemStyle:{color:'#f97316',borderRadius:[4,4,0,0]}}]})
    }
    // Horizontal bars: open findings by severity
    const sevKeys=['critical','high','medium','low','info'].filter((k:string)=> (openSev.value[k]||0)>0 || data.value.open_findings>0)
    if(sevRef.value && sevKeys.length){
      make(sevRef.value,{ tooltip:{trigger:'item',...tooltipStyle(),formatter:'{b}: {c} open'},
        grid:{left:6,right:16,top:8,bottom:4,containLabel:true},
        xAxis:{type:'value',minInterval:1,splitLine:{lineStyle:{color:'#eef3fa'}},axisLabel:{color:'#64748b'}},
        yAxis:{type:'category',inverse:true,data:sevKeys,axisLabel:{color:'#3d5170',fontSize:12},axisLine:{lineStyle:{color:'#d9e4f0'}}},
        series:[{name:'Open findings',type:'bar',barWidth:'55%',data:sevKeys.map((k:string)=>({value:openSev.value[k]||0,itemStyle:{color:sevColor(k),borderRadius:[0,6,6,0]}})),label:{show:true,position:'right',color:'#14213d',fontWeight:700}}]})
    }
    // Bars: deployments by environment
    const envs:any = data.value.deployments_by_environment||{}
    const envKeys=Object.keys(envs)
    if(envRef.value && envKeys.length){
      make(envRef.value,{ tooltip:{trigger:'item',...tooltipStyle(),formatter:'{b}: {c} deployments'},
        grid:{left:6,right:16,top:8,bottom:4,containLabel:true},
        xAxis:{type:'value',minInterval:1,splitLine:{lineStyle:{color:'#eef3fa'}},axisLabel:{color:'#64748b'}},
        yAxis:{type:'category',inverse:true,data:envKeys,axisLabel:{color:'#3d5170',fontSize:12},axisLine:{lineStyle:{color:'#d9e4f0'}}},
        series:[{name:'Deployments',type:'bar',barWidth:'55%',data:envKeys.map((k:string)=>({value:envs[k],itemStyle:{color:'#2563eb',borderRadius:[0,6,6,0]}})),label:{show:true,position:'right',color:'#14213d',fontWeight:700}}]})
    }
  }
  async function load(){
    loading.value=true
    try{
      data.value=(await api.get('/dashboard/overview')).data
      err.value=''
    }catch(e){err.value=errMsg(e)}
    await new Promise(r=>setTimeout(r,30)); initCharts(); loading.value=false
  }
  function toggleAuto(){ if(refreshTimer){clearInterval(refreshTimer);refreshTimer=null} if(auto.value) refreshTimer=setInterval(load,30000) }
  function onResize(){ charts.forEach((c:any)=>c.resize()) }
  onMounted(async()=>{ tick(); clockTimer=setInterval(tick,1000); if(auto.value) refreshTimer=setInterval(load,30000); await load(); window.addEventListener('resize',onResize) })
  onBeforeUnmount(()=>{ clearInterval(clockTimer); if(refreshTimer) clearInterval(refreshTimer); window.removeEventListener('resize',onResize); charts.forEach((c:any)=>c.dispose()); charts.length=0 })
</script>
<template>
  <div class="animate-fade-up">
    <div class="card-head">
      <div>
        <h1 style="margin:0">Engineering Dashboard</h1>
        <p class="sub" style="margin:4px 0 0">Live counts from saved pipeline, scan, and deployment records. Zero means: no record yet.</p>
      </div>
      <div class="row">
        <span class="badge blue time-badge" :title="today">{{today}} · {{now}}</span>
        <label style="display:flex;align-items:center;gap:6px;margin:0;font-size:12.5px"><input type="checkbox" v-model="auto" style="width:auto" @change="toggleAuto"/> Auto-refresh 30s</label>
        <button class="btn sm" @click="load" :disabled="loading"><RefreshCw size="14" style="vertical-align:-2px"/> {{loading?'Loading…':'Refresh'}}</button>
      </div>
    </div>
    <div class="err" v-if="err">{{err}}</div>

    <div class="grid g4 mt">
      <div class="stat-card blue animate-fade-up"><div class="icon"><PlayCircle size="20"/></div><div class="label">Total pipelines</div><div class="value">{{data.pipelines_total??0}}</div><div class="sub">{{data.pipelines_passed??0}} passed · {{data.pipelines_failed??0}} failed · {{data.pipelines_running??0}} running</div></div>
      <div class="stat-card green animate-fade-up"><div class="icon"><CheckCircle2 size="20"/></div><div class="label">Success rate</div><div class="value">{{data.success_rate??0}}%</div><div class="progress green" style="margin:8px 0"><span :style="{width:(data.success_rate||0)+'%'}"></span></div><div class="sub">Passed / total pipelines</div></div>
      <div class="stat-card orange animate-fade-up"><div class="icon"><ShieldAlert size="20"/></div><div class="label">Open findings</div><div class="value">{{data.open_findings??0}}</div><div class="sub">of {{data.findings_total??0}} total · <span style="color:var(--bad);font-weight:700">{{data.critical_findings??0}} critical</span></div></div>
      <div class="stat-card red animate-fade-up"><div class="icon"><ShieldAlert size="20"/></div><div class="label">Blocked releases</div><div class="value" style="color:var(--bad)">{{data.blocked_releases??0}}</div><div class="sub">Deployments stopped by the safety gate</div></div>
      <div class="stat-card blue animate-fade-up"><div class="icon"><Truck size="20"/></div><div class="label">Deployments</div><div class="value">{{data.deployments_total??0}}</div><div class="sub">{{data.deployments_healthy??0}} healthy · {{data.rollbacks??0}} rollbacks</div></div>
      <div class="stat-card orange animate-fade-up"><div class="icon"><FolderGit2 size="20"/></div><div class="label">Projects</div><div class="value">{{data.projects_total??0}}</div><div class="sub">{{data.repositories_total??0}} repositories connected</div></div>
      <div class="stat-card green animate-fade-up"><div class="icon"><Timer size="20"/></div><div class="label">Avg pipeline time</div><div class="value">{{fmtDur(data.avg_duration_seconds)}}</div><div class="sub">Coverage: {{data.avg_coverage??'—'}}{{data.avg_coverage!=null?'%':''}}</div></div>
      <div class="stat-card orange animate-fade-up"><div class="icon"><BarChart3 size="20"/></div><div class="label">Scans &amp; releases</div><div class="value">{{data.scans_total??0}}</div><div class="sub">{{data.releases_total??0}} releases · {{data.images_total??0}} images · {{data.unread_notifications??0}} unread alerts</div></div>
    </div>

    <div class="grid g2 mt">
      <div class="card">
        <div class="card-head"><b>Pipelines by status</b><span class="badge grey">{{data.pipelines_total??0}} total</span></div>
        <div v-if="byEntries.length" ref="pieRef" class="chart"></div>
        <div v-else class="empty-chart">No pipelines yet.<br/>Trigger a pipeline or connect GitLab webhooks.</div>
      </div>
      <div class="card">
        <div class="card-head"><b>Pipelines — Jul to Dec 2026</b><span class="badge blue">passed vs failed · demo + live</span></div>
        <div v-if="(data.monthly||[]).some((d:any)=>d.total>0)" ref="dayRef" class="chart"></div>
        <div v-else class="empty-chart">No pipelines in Jul-Dec 2026 yet.</div>
      </div>
    </div>

    <div class="grid g2 mt">
      <div class="card">
        <div class="card-head"><b>Open findings by severity</b><span class="badge bad" v-if="data.critical_findings">{{data.critical_findings}} critical</span></div>
        <div v-if="(data.open_findings||0)>0" ref="sevRef" class="chart-sm"></div>
        <div v-else class="empty-chart">No open findings. Good — or no scans ingested yet.</div>
        <div v-if="catEntries.length" style="margin-top:14px;border-top:1px solid var(--line);padding-top:10px">
          <b style="font-size:13px">Findings by type</b>
          <div v-for="c in catEntries" :key="c.name" class="bar-row"><span class="name">{{c.name}}</span><div class="progress orange"><span :style="{width:pct(c.count,maxCat)+'%'}"></span></div><span class="count">{{c.count}}</span></div>
        </div>
      </div>
      <div class="card">
        <div class="card-head"><b>Deployments by environment</b><span class="badge blue">{{data.deployments_total??0}} total</span></div>
        <div v-if="Object.keys(data.deployments_by_environment||{}).length" ref="envRef" class="chart-sm"></div>
        <div v-else class="empty-chart">No deployments yet.</div>
        <div v-if="scannerEntries.length" style="margin-top:14px;border-top:1px solid var(--line);padding-top:10px">
          <b style="font-size:13px">Scans by scanner</b>
          <div v-for="c in scannerEntries" :key="c.name" class="bar-row"><span class="name">{{c.name}}</span><div class="progress"><span :style="{width:pct(c.count,maxScanner)+'%'}"></span></div><span class="count">{{c.count}}</span></div>
        </div>
        <div v-else style="margin-top:14px;border-top:1px solid var(--line);padding-top:10px" class="note">Scans by scanner will appear after the first scan result is sent from GitLab CI.</div>
      </div>
    </div>

    <div class="grid g3 mt">
      <div class="card">
        <b>Latest pipelines</b>
        <table class="mt"><thead><tr><th>Status</th><th>Branch</th><th>Coverage</th></tr></thead><tbody>
          <tr v-for="p in data.latest_pipelines||[]" :key="p.id"><td><span class="badge" :class="stClass(p.status)">{{p.status}}</span></td><td>{{p.ref||'—'}}</td><td>{{p.coverage_percent??'—'}}</td></tr>
          <tr v-if="!(data.latest_pipelines||[]).length"><td colspan="3" class="muted">No pipelines yet.</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <b>Latest deployments</b>
        <table class="mt"><thead><tr><th>Env</th><th>Status</th><th>Health</th></tr></thead><tbody>
          <tr v-for="d in data.latest_deployments||[]" :key="d.id"><td>{{d.environment}}</td><td><span class="badge" :class="stClass(d.status)">{{d.status}}</span></td><td>{{d.health_status}}</td></tr>
          <tr v-if="!(data.latest_deployments||[]).length"><td colspan="3" class="muted">No deployments yet.</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <b>Latest open findings</b>
        <table class="mt"><thead><tr><th>Severity</th><th>Type</th><th>Scanner</th></tr></thead><tbody>
          <tr v-for="f in data.latest_findings||[]" :key="f.id"><td><span class="badge" :class="stClass(f.severity)">{{f.severity}}</span></td><td>{{f.category}}</td><td>{{f.scanner}}</td></tr>
          <tr v-if="!(data.latest_findings||[]).length"><td colspan="3" class="muted">No open findings.</td></tr>
        </tbody></table>
      </div>
    </div>
    <p class="note mt">DORA view: success rate above, average pipeline time, blocked releases, and rollbacks come from saved records only. Deployment frequency and lead time need GitLab timestamps on every pipeline.</p>
  </div>
</template>
