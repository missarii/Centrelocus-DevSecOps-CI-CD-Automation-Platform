import { ref, onMounted, onBeforeUnmount, computed } from 'vue';
import { api, errMsg } from '../services/api';
import { PlayCircle, ShieldAlert, Truck, BarChart3, FolderGit2, Timer, CheckCircle2, RefreshCw } from '@lucide/vue';
import * as echarts from 'echarts';
import { PieChart, BarChart } from 'echarts/charts';
import { TooltipComponent, LegendComponent, GridComponent } from 'echarts/components';
echarts.use([PieChart, BarChart, TooltipComponent, LegendComponent, GridComponent]);
const data = ref({});
const err = ref('');
const loading = ref(false);
const auto = ref(true);
const pieRef = ref(null);
const dayRef = ref(null);
const sevRef = ref(null);
const envRef = ref(null);
const charts = [];
const now = ref('');
const today = ref('');
let clockTimer = null;
let refreshTimer = null;
function tick() { const d = new Date(); now.value = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }); today.value = d.toLocaleDateString([], { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' }); }
const stClass = (s) => { s = (s || '').toLowerCase(); if (['passed', 'success', 'deployed', 'healthy', 'approved'].includes(s))
    return 'ok'; if (['failed', 'critical', 'unhealthy', 'rejected', 'blocked'].includes(s))
    return 'bad'; if (['running', 'deploying'].includes(s))
    return 'blue'; if (['pending', 'created', 'ready-for-approval'].includes(s))
    return 'warn'; return 'grey'; };
const stColor = (s) => { const m = { passed: '#16a34a', success: '#16a34a', failed: '#dc2626', running: '#2563eb', pending: '#d97706', created: '#f97316', canceled: '#94a3b8', skipped: '#a3a3a3' }; return m[(s || '').toLowerCase()] || '#64748b'; };
const sevColor = (s) => { const m = { critical: '#dc2626', high: '#f97316', medium: '#f59e0b', low: '#2563eb', info: '#94a3b8' }; return m[(s || '').toLowerCase()] || '#64748b'; };
const pct = (n, total) => total > 0 ? Math.round(100 * n / total) : 0;
const fmtDur = (s) => s == null || s === '' ? '—' : (s < 60 ? Math.round(s) + 's' : (s / 60).toFixed(1) + ' min');
const byEntries = computed(() => Object.entries(data.value.pipelines_by_status || {}).map(([name, count]) => ({ name, count: Number(count) })));
const catEntries = computed(() => Object.entries(data.value.findings_by_category || {}).map(([name, count]) => ({ name, count: Number(count) })).sort((a, b) => b.count - a.count));
const scannerEntries = computed(() => Object.entries(data.value.scans_by_scanner || {}).map(([name, count]) => ({ name, count: Number(count) })).sort((a, b) => b.count - a.count));
const maxCat = computed(() => Math.max(1, ...catEntries.value.map((x) => x.count)));
const maxScanner = computed(() => Math.max(1, ...scannerEntries.value.map((x) => x.count)));
const openSev = computed(() => data.value.open_findings_by_severity || {});
function tooltipStyle() { return { backgroundColor: '#ffffff', borderColor: '#d9e4f0', textStyle: { color: '#14213d' }, extraCssText: 'box-shadow:0 8px 24px rgba(20,33,61,.14);border-radius:10px;' }; }
function make(el, option) { if (!el)
    return; const inst = echarts.init(el); inst.setOption(option); charts.push(inst); inst.resize(); }
function initCharts() {
    charts.splice(0).forEach((c) => c.dispose());
    const daily = data.value.monthly || [];
    const hasDaily = daily.some((d) => d.total > 0);
    // Donut: pipelines by status
    if (pieRef.value && byEntries.value.length) {
        make(pieRef.value, { tooltip: { trigger: 'item', ...tooltipStyle(), formatter: '{b}<br/>{c} pipelines ({d}%)' },
            legend: { bottom: 0, textStyle: { color: '#64748b', fontSize: 12 } },
            series: [{ name: 'Pipelines by status', type: 'pie', radius: ['42%', '72%'], center: ['50%', '44%'],
                    itemStyle: { borderRadius: 8, borderColor: '#ffffff', borderWidth: 3 },
                    label: { show: true, formatter: '{b}\n{d}%', color: '#3d5170', fontSize: 11 }, labelLine: { lineStyle: { color: '#b7cadf' } },
                    data: byEntries.value.map((x) => ({ value: x.count, name: x.name, itemStyle: { color: stColor(x.name) } })) }] });
    }
    // Bars: last 14 days passed vs failed
    if (dayRef.value && hasDaily) {
        make(dayRef.value, { tooltip: { trigger: 'axis', ...tooltipStyle(), axisPointer: { type: 'shadow' } },
            legend: { bottom: 0, textStyle: { color: '#64748b', fontSize: 12 } },
            grid: { left: 6, right: 6, top: 16, bottom: 32, containLabel: true },
            xAxis: { type: 'category', data: daily.map((d) => d.label), axisLabel: { color: '#64748b', fontSize: 11 }, axisLine: { lineStyle: { color: '#d9e4f0' } } },
            yAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#eef3fa' } }, axisLabel: { color: '#64748b' } },
            series: [
                { name: 'Passed', type: 'bar', stack: 't', data: daily.map((d) => d.passed), itemStyle: { color: '#16a34a', borderRadius: [0, 0, 4, 4] } },
                { name: 'Failed', type: 'bar', stack: 't', data: daily.map((d) => d.failed), itemStyle: { color: '#f97316', borderRadius: [4, 4, 0, 0] } }
            ] });
    }
    // Horizontal bars: open findings by severity
    const sevKeys = ['critical', 'high', 'medium', 'low', 'info'].filter((k) => (openSev.value[k] || 0) > 0 || data.value.open_findings > 0);
    if (sevRef.value && sevKeys.length) {
        make(sevRef.value, { tooltip: { trigger: 'item', ...tooltipStyle(), formatter: '{b}: {c} open' },
            grid: { left: 6, right: 16, top: 8, bottom: 4, containLabel: true },
            xAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#eef3fa' } }, axisLabel: { color: '#64748b' } },
            yAxis: { type: 'category', inverse: true, data: sevKeys, axisLabel: { color: '#3d5170', fontSize: 12 }, axisLine: { lineStyle: { color: '#d9e4f0' } } },
            series: [{ name: 'Open findings', type: 'bar', barWidth: '55%', data: sevKeys.map((k) => ({ value: openSev.value[k] || 0, itemStyle: { color: sevColor(k), borderRadius: [0, 6, 6, 0] } })), label: { show: true, position: 'right', color: '#14213d', fontWeight: 700 } }] });
    }
    // Bars: deployments by environment
    const envs = data.value.deployments_by_environment || {};
    const envKeys = Object.keys(envs);
    if (envRef.value && envKeys.length) {
        make(envRef.value, { tooltip: { trigger: 'item', ...tooltipStyle(), formatter: '{b}: {c} deployments' },
            grid: { left: 6, right: 16, top: 8, bottom: 4, containLabel: true },
            xAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#eef3fa' } }, axisLabel: { color: '#64748b' } },
            yAxis: { type: 'category', inverse: true, data: envKeys, axisLabel: { color: '#3d5170', fontSize: 12 }, axisLine: { lineStyle: { color: '#d9e4f0' } } },
            series: [{ name: 'Deployments', type: 'bar', barWidth: '55%', data: envKeys.map((k) => ({ value: envs[k], itemStyle: { color: '#2563eb', borderRadius: [0, 6, 6, 0] } })), label: { show: true, position: 'right', color: '#14213d', fontWeight: 700 } }] });
    }
}
async function load() {
    loading.value = true;
    try {
        data.value = (await api.get('/dashboard/overview')).data;
        err.value = '';
    }
    catch (e) {
        err.value = errMsg(e);
    }
    await new Promise(r => setTimeout(r, 30));
    initCharts();
    loading.value = false;
}
function toggleAuto() { if (refreshTimer) {
    clearInterval(refreshTimer);
    refreshTimer = null;
} if (auto.value)
    refreshTimer = setInterval(load, 30000); }
function onResize() { charts.forEach((c) => c.resize()); }
onMounted(async () => { tick(); clockTimer = setInterval(tick, 1000); if (auto.value)
    refreshTimer = setInterval(load, 30000); await load(); window.addEventListener('resize', onResize); });
onBeforeUnmount(() => { clearInterval(clockTimer); if (refreshTimer)
    clearInterval(refreshTimer); window.removeEventListener('resize', onResize); charts.forEach((c) => c.dispose()); charts.length = 0; });
debugger; /* PartiallyEnd: #3632/scriptSetup.vue */
const __VLS_ctx = {};
let __VLS_components;
let __VLS_directives;
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "animate-fade-up" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "card-head" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.h1, __VLS_intrinsicElements.h1)({
    ...{ style: {} },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.p, __VLS_intrinsicElements.p)({
    ...{ class: "sub" },
    ...{ style: {} },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "row" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
    ...{ class: "badge blue time-badge" },
    title: (__VLS_ctx.today),
});
(__VLS_ctx.today);
(__VLS_ctx.now);
__VLS_asFunctionalElement(__VLS_intrinsicElements.label, __VLS_intrinsicElements.label)({
    ...{ style: {} },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.input)({
    ...{ onChange: (__VLS_ctx.toggleAuto) },
    type: "checkbox",
    ...{ style: {} },
});
(__VLS_ctx.auto);
__VLS_asFunctionalElement(__VLS_intrinsicElements.button, __VLS_intrinsicElements.button)({
    ...{ onClick: (__VLS_ctx.load) },
    ...{ class: "btn sm" },
    disabled: (__VLS_ctx.loading),
});
const __VLS_0 = {}.RefreshCw;
/** @type {[typeof __VLS_components.RefreshCw, ]} */ ;
// @ts-ignore
const __VLS_1 = __VLS_asFunctionalComponent(__VLS_0, new __VLS_0({
    size: "14",
    ...{ style: {} },
}));
const __VLS_2 = __VLS_1({
    size: "14",
    ...{ style: {} },
}, ...__VLS_functionalComponentArgsRest(__VLS_1));
(__VLS_ctx.loading ? 'Loading…' : 'Refresh');
if (__VLS_ctx.err) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
        ...{ class: "err" },
    });
    (__VLS_ctx.err);
}
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "grid g4 mt" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "stat-card blue animate-fade-up" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "icon" },
});
const __VLS_4 = {}.PlayCircle;
/** @type {[typeof __VLS_components.PlayCircle, ]} */ ;
// @ts-ignore
const __VLS_5 = __VLS_asFunctionalComponent(__VLS_4, new __VLS_4({
    size: "20",
}));
const __VLS_6 = __VLS_5({
    size: "20",
}, ...__VLS_functionalComponentArgsRest(__VLS_5));
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "label" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "value" },
});
(__VLS_ctx.data.pipelines_total ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "sub" },
});
(__VLS_ctx.data.pipelines_passed ?? 0);
(__VLS_ctx.data.pipelines_failed ?? 0);
(__VLS_ctx.data.pipelines_running ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "stat-card green animate-fade-up" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "icon" },
});
const __VLS_8 = {}.CheckCircle2;
/** @type {[typeof __VLS_components.CheckCircle2, ]} */ ;
// @ts-ignore
const __VLS_9 = __VLS_asFunctionalComponent(__VLS_8, new __VLS_8({
    size: "20",
}));
const __VLS_10 = __VLS_9({
    size: "20",
}, ...__VLS_functionalComponentArgsRest(__VLS_9));
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "label" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "value" },
});
(__VLS_ctx.data.success_rate ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "progress green" },
    ...{ style: {} },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
    ...{ style: ({ width: (__VLS_ctx.data.success_rate || 0) + '%' }) },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "sub" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "stat-card orange animate-fade-up" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "icon" },
});
const __VLS_12 = {}.ShieldAlert;
/** @type {[typeof __VLS_components.ShieldAlert, ]} */ ;
// @ts-ignore
const __VLS_13 = __VLS_asFunctionalComponent(__VLS_12, new __VLS_12({
    size: "20",
}));
const __VLS_14 = __VLS_13({
    size: "20",
}, ...__VLS_functionalComponentArgsRest(__VLS_13));
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "label" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "value" },
});
(__VLS_ctx.data.open_findings ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "sub" },
});
(__VLS_ctx.data.findings_total ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
    ...{ style: {} },
});
(__VLS_ctx.data.critical_findings ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "stat-card red animate-fade-up" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "icon" },
});
const __VLS_16 = {}.ShieldAlert;
/** @type {[typeof __VLS_components.ShieldAlert, ]} */ ;
// @ts-ignore
const __VLS_17 = __VLS_asFunctionalComponent(__VLS_16, new __VLS_16({
    size: "20",
}));
const __VLS_18 = __VLS_17({
    size: "20",
}, ...__VLS_functionalComponentArgsRest(__VLS_17));
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "label" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "value" },
    ...{ style: {} },
});
(__VLS_ctx.data.blocked_releases ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "sub" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "stat-card blue animate-fade-up" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "icon" },
});
const __VLS_20 = {}.Truck;
/** @type {[typeof __VLS_components.Truck, ]} */ ;
// @ts-ignore
const __VLS_21 = __VLS_asFunctionalComponent(__VLS_20, new __VLS_20({
    size: "20",
}));
const __VLS_22 = __VLS_21({
    size: "20",
}, ...__VLS_functionalComponentArgsRest(__VLS_21));
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "label" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "value" },
});
(__VLS_ctx.data.deployments_total ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "sub" },
});
(__VLS_ctx.data.deployments_healthy ?? 0);
(__VLS_ctx.data.rollbacks ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "stat-card orange animate-fade-up" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "icon" },
});
const __VLS_24 = {}.FolderGit2;
/** @type {[typeof __VLS_components.FolderGit2, ]} */ ;
// @ts-ignore
const __VLS_25 = __VLS_asFunctionalComponent(__VLS_24, new __VLS_24({
    size: "20",
}));
const __VLS_26 = __VLS_25({
    size: "20",
}, ...__VLS_functionalComponentArgsRest(__VLS_25));
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "label" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "value" },
});
(__VLS_ctx.data.projects_total ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "sub" },
});
(__VLS_ctx.data.repositories_total ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "stat-card green animate-fade-up" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "icon" },
});
const __VLS_28 = {}.Timer;
/** @type {[typeof __VLS_components.Timer, ]} */ ;
// @ts-ignore
const __VLS_29 = __VLS_asFunctionalComponent(__VLS_28, new __VLS_28({
    size: "20",
}));
const __VLS_30 = __VLS_29({
    size: "20",
}, ...__VLS_functionalComponentArgsRest(__VLS_29));
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "label" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "value" },
});
(__VLS_ctx.fmtDur(__VLS_ctx.data.avg_duration_seconds));
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "sub" },
});
(__VLS_ctx.data.avg_coverage ?? '—');
(__VLS_ctx.data.avg_coverage != null ? '%' : '');
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "stat-card orange animate-fade-up" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "icon" },
});
const __VLS_32 = {}.BarChart3;
/** @type {[typeof __VLS_components.BarChart3, ]} */ ;
// @ts-ignore
const __VLS_33 = __VLS_asFunctionalComponent(__VLS_32, new __VLS_32({
    size: "20",
}));
const __VLS_34 = __VLS_33({
    size: "20",
}, ...__VLS_functionalComponentArgsRest(__VLS_33));
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "label" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "value" },
});
(__VLS_ctx.data.scans_total ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "sub" },
});
(__VLS_ctx.data.releases_total ?? 0);
(__VLS_ctx.data.images_total ?? 0);
(__VLS_ctx.data.unread_notifications ?? 0);
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "grid g2 mt" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "card" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "card-head" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.b, __VLS_intrinsicElements.b)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
    ...{ class: "badge grey" },
});
(__VLS_ctx.data.pipelines_total ?? 0);
if (__VLS_ctx.byEntries.length) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
        ref: "pieRef",
        ...{ class: "chart" },
    });
    /** @type {typeof __VLS_ctx.pieRef} */ ;
}
else {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
        ...{ class: "empty-chart" },
    });
    __VLS_asFunctionalElement(__VLS_intrinsicElements.br)({});
}
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "card" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "card-head" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.b, __VLS_intrinsicElements.b)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
    ...{ class: "badge blue" },
});
if ((__VLS_ctx.data.monthly || []).some((d) => d.total > 0)) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
        ref: "dayRef",
        ...{ class: "chart" },
    });
    /** @type {typeof __VLS_ctx.dayRef} */ ;
}
else {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
        ...{ class: "empty-chart" },
    });
}
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "grid g2 mt" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "card" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "card-head" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.b, __VLS_intrinsicElements.b)({});
if (__VLS_ctx.data.critical_findings) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
        ...{ class: "badge bad" },
    });
    (__VLS_ctx.data.critical_findings);
}
if ((__VLS_ctx.data.open_findings || 0) > 0) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
        ref: "sevRef",
        ...{ class: "chart-sm" },
    });
    /** @type {typeof __VLS_ctx.sevRef} */ ;
}
else {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
        ...{ class: "empty-chart" },
    });
}
if (__VLS_ctx.catEntries.length) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
        ...{ style: {} },
    });
    __VLS_asFunctionalElement(__VLS_intrinsicElements.b, __VLS_intrinsicElements.b)({
        ...{ style: {} },
    });
    for (const [c] of __VLS_getVForSourceType((__VLS_ctx.catEntries))) {
        __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
            key: (c.name),
            ...{ class: "bar-row" },
        });
        __VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
            ...{ class: "name" },
        });
        (c.name);
        __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
            ...{ class: "progress orange" },
        });
        __VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
            ...{ style: ({ width: __VLS_ctx.pct(c.count, __VLS_ctx.maxCat) + '%' }) },
        });
        __VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
            ...{ class: "count" },
        });
        (c.count);
    }
}
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "card" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "card-head" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.b, __VLS_intrinsicElements.b)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
    ...{ class: "badge blue" },
});
(__VLS_ctx.data.deployments_total ?? 0);
if (Object.keys(__VLS_ctx.data.deployments_by_environment || {}).length) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
        ref: "envRef",
        ...{ class: "chart-sm" },
    });
    /** @type {typeof __VLS_ctx.envRef} */ ;
}
else {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
        ...{ class: "empty-chart" },
    });
}
if (__VLS_ctx.scannerEntries.length) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
        ...{ style: {} },
    });
    __VLS_asFunctionalElement(__VLS_intrinsicElements.b, __VLS_intrinsicElements.b)({
        ...{ style: {} },
    });
    for (const [c] of __VLS_getVForSourceType((__VLS_ctx.scannerEntries))) {
        __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
            key: (c.name),
            ...{ class: "bar-row" },
        });
        __VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
            ...{ class: "name" },
        });
        (c.name);
        __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
            ...{ class: "progress" },
        });
        __VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
            ...{ style: ({ width: __VLS_ctx.pct(c.count, __VLS_ctx.maxScanner) + '%' }) },
        });
        __VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
            ...{ class: "count" },
        });
        (c.count);
    }
}
else {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
        ...{ style: {} },
        ...{ class: "note" },
    });
}
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "grid g3 mt" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "card" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.b, __VLS_intrinsicElements.b)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.table, __VLS_intrinsicElements.table)({
    ...{ class: "mt" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.thead, __VLS_intrinsicElements.thead)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.tr, __VLS_intrinsicElements.tr)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.th, __VLS_intrinsicElements.th)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.th, __VLS_intrinsicElements.th)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.th, __VLS_intrinsicElements.th)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.tbody, __VLS_intrinsicElements.tbody)({});
for (const [p] of __VLS_getVForSourceType((__VLS_ctx.data.latest_pipelines || []))) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.tr, __VLS_intrinsicElements.tr)({
        key: (p.id),
    });
    __VLS_asFunctionalElement(__VLS_intrinsicElements.td, __VLS_intrinsicElements.td)({});
    __VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
        ...{ class: "badge" },
        ...{ class: (__VLS_ctx.stClass(p.status)) },
    });
    (p.status);
    __VLS_asFunctionalElement(__VLS_intrinsicElements.td, __VLS_intrinsicElements.td)({});
    (p.ref || '—');
    __VLS_asFunctionalElement(__VLS_intrinsicElements.td, __VLS_intrinsicElements.td)({});
    (p.coverage_percent ?? '—');
}
if (!(__VLS_ctx.data.latest_pipelines || []).length) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.tr, __VLS_intrinsicElements.tr)({});
    __VLS_asFunctionalElement(__VLS_intrinsicElements.td, __VLS_intrinsicElements.td)({
        colspan: "3",
        ...{ class: "muted" },
    });
}
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "card" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.b, __VLS_intrinsicElements.b)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.table, __VLS_intrinsicElements.table)({
    ...{ class: "mt" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.thead, __VLS_intrinsicElements.thead)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.tr, __VLS_intrinsicElements.tr)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.th, __VLS_intrinsicElements.th)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.th, __VLS_intrinsicElements.th)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.th, __VLS_intrinsicElements.th)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.tbody, __VLS_intrinsicElements.tbody)({});
for (const [d] of __VLS_getVForSourceType((__VLS_ctx.data.latest_deployments || []))) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.tr, __VLS_intrinsicElements.tr)({
        key: (d.id),
    });
    __VLS_asFunctionalElement(__VLS_intrinsicElements.td, __VLS_intrinsicElements.td)({});
    (d.environment);
    __VLS_asFunctionalElement(__VLS_intrinsicElements.td, __VLS_intrinsicElements.td)({});
    __VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
        ...{ class: "badge" },
        ...{ class: (__VLS_ctx.stClass(d.status)) },
    });
    (d.status);
    __VLS_asFunctionalElement(__VLS_intrinsicElements.td, __VLS_intrinsicElements.td)({});
    (d.health_status);
}
if (!(__VLS_ctx.data.latest_deployments || []).length) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.tr, __VLS_intrinsicElements.tr)({});
    __VLS_asFunctionalElement(__VLS_intrinsicElements.td, __VLS_intrinsicElements.td)({
        colspan: "3",
        ...{ class: "muted" },
    });
}
__VLS_asFunctionalElement(__VLS_intrinsicElements.div, __VLS_intrinsicElements.div)({
    ...{ class: "card" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.b, __VLS_intrinsicElements.b)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.table, __VLS_intrinsicElements.table)({
    ...{ class: "mt" },
});
__VLS_asFunctionalElement(__VLS_intrinsicElements.thead, __VLS_intrinsicElements.thead)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.tr, __VLS_intrinsicElements.tr)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.th, __VLS_intrinsicElements.th)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.th, __VLS_intrinsicElements.th)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.th, __VLS_intrinsicElements.th)({});
__VLS_asFunctionalElement(__VLS_intrinsicElements.tbody, __VLS_intrinsicElements.tbody)({});
for (const [f] of __VLS_getVForSourceType((__VLS_ctx.data.latest_findings || []))) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.tr, __VLS_intrinsicElements.tr)({
        key: (f.id),
    });
    __VLS_asFunctionalElement(__VLS_intrinsicElements.td, __VLS_intrinsicElements.td)({});
    __VLS_asFunctionalElement(__VLS_intrinsicElements.span, __VLS_intrinsicElements.span)({
        ...{ class: "badge" },
        ...{ class: (__VLS_ctx.stClass(f.severity)) },
    });
    (f.severity);
    __VLS_asFunctionalElement(__VLS_intrinsicElements.td, __VLS_intrinsicElements.td)({});
    (f.category);
    __VLS_asFunctionalElement(__VLS_intrinsicElements.td, __VLS_intrinsicElements.td)({});
    (f.scanner);
}
if (!(__VLS_ctx.data.latest_findings || []).length) {
    __VLS_asFunctionalElement(__VLS_intrinsicElements.tr, __VLS_intrinsicElements.tr)({});
    __VLS_asFunctionalElement(__VLS_intrinsicElements.td, __VLS_intrinsicElements.td)({
        colspan: "3",
        ...{ class: "muted" },
    });
}
__VLS_asFunctionalElement(__VLS_intrinsicElements.p, __VLS_intrinsicElements.p)({
    ...{ class: "note mt" },
});
/** @type {__VLS_StyleScopedClasses['animate-fade-up']} */ ;
/** @type {__VLS_StyleScopedClasses['card-head']} */ ;
/** @type {__VLS_StyleScopedClasses['sub']} */ ;
/** @type {__VLS_StyleScopedClasses['row']} */ ;
/** @type {__VLS_StyleScopedClasses['badge']} */ ;
/** @type {__VLS_StyleScopedClasses['blue']} */ ;
/** @type {__VLS_StyleScopedClasses['time-badge']} */ ;
/** @type {__VLS_StyleScopedClasses['btn']} */ ;
/** @type {__VLS_StyleScopedClasses['sm']} */ ;
/** @type {__VLS_StyleScopedClasses['err']} */ ;
/** @type {__VLS_StyleScopedClasses['grid']} */ ;
/** @type {__VLS_StyleScopedClasses['g4']} */ ;
/** @type {__VLS_StyleScopedClasses['mt']} */ ;
/** @type {__VLS_StyleScopedClasses['stat-card']} */ ;
/** @type {__VLS_StyleScopedClasses['blue']} */ ;
/** @type {__VLS_StyleScopedClasses['animate-fade-up']} */ ;
/** @type {__VLS_StyleScopedClasses['icon']} */ ;
/** @type {__VLS_StyleScopedClasses['label']} */ ;
/** @type {__VLS_StyleScopedClasses['value']} */ ;
/** @type {__VLS_StyleScopedClasses['sub']} */ ;
/** @type {__VLS_StyleScopedClasses['stat-card']} */ ;
/** @type {__VLS_StyleScopedClasses['green']} */ ;
/** @type {__VLS_StyleScopedClasses['animate-fade-up']} */ ;
/** @type {__VLS_StyleScopedClasses['icon']} */ ;
/** @type {__VLS_StyleScopedClasses['label']} */ ;
/** @type {__VLS_StyleScopedClasses['value']} */ ;
/** @type {__VLS_StyleScopedClasses['progress']} */ ;
/** @type {__VLS_StyleScopedClasses['green']} */ ;
/** @type {__VLS_StyleScopedClasses['sub']} */ ;
/** @type {__VLS_StyleScopedClasses['stat-card']} */ ;
/** @type {__VLS_StyleScopedClasses['orange']} */ ;
/** @type {__VLS_StyleScopedClasses['animate-fade-up']} */ ;
/** @type {__VLS_StyleScopedClasses['icon']} */ ;
/** @type {__VLS_StyleScopedClasses['label']} */ ;
/** @type {__VLS_StyleScopedClasses['value']} */ ;
/** @type {__VLS_StyleScopedClasses['sub']} */ ;
/** @type {__VLS_StyleScopedClasses['stat-card']} */ ;
/** @type {__VLS_StyleScopedClasses['red']} */ ;
/** @type {__VLS_StyleScopedClasses['animate-fade-up']} */ ;
/** @type {__VLS_StyleScopedClasses['icon']} */ ;
/** @type {__VLS_StyleScopedClasses['label']} */ ;
/** @type {__VLS_StyleScopedClasses['value']} */ ;
/** @type {__VLS_StyleScopedClasses['sub']} */ ;
/** @type {__VLS_StyleScopedClasses['stat-card']} */ ;
/** @type {__VLS_StyleScopedClasses['blue']} */ ;
/** @type {__VLS_StyleScopedClasses['animate-fade-up']} */ ;
/** @type {__VLS_StyleScopedClasses['icon']} */ ;
/** @type {__VLS_StyleScopedClasses['label']} */ ;
/** @type {__VLS_StyleScopedClasses['value']} */ ;
/** @type {__VLS_StyleScopedClasses['sub']} */ ;
/** @type {__VLS_StyleScopedClasses['stat-card']} */ ;
/** @type {__VLS_StyleScopedClasses['orange']} */ ;
/** @type {__VLS_StyleScopedClasses['animate-fade-up']} */ ;
/** @type {__VLS_StyleScopedClasses['icon']} */ ;
/** @type {__VLS_StyleScopedClasses['label']} */ ;
/** @type {__VLS_StyleScopedClasses['value']} */ ;
/** @type {__VLS_StyleScopedClasses['sub']} */ ;
/** @type {__VLS_StyleScopedClasses['stat-card']} */ ;
/** @type {__VLS_StyleScopedClasses['green']} */ ;
/** @type {__VLS_StyleScopedClasses['animate-fade-up']} */ ;
/** @type {__VLS_StyleScopedClasses['icon']} */ ;
/** @type {__VLS_StyleScopedClasses['label']} */ ;
/** @type {__VLS_StyleScopedClasses['value']} */ ;
/** @type {__VLS_StyleScopedClasses['sub']} */ ;
/** @type {__VLS_StyleScopedClasses['stat-card']} */ ;
/** @type {__VLS_StyleScopedClasses['orange']} */ ;
/** @type {__VLS_StyleScopedClasses['animate-fade-up']} */ ;
/** @type {__VLS_StyleScopedClasses['icon']} */ ;
/** @type {__VLS_StyleScopedClasses['label']} */ ;
/** @type {__VLS_StyleScopedClasses['value']} */ ;
/** @type {__VLS_StyleScopedClasses['sub']} */ ;
/** @type {__VLS_StyleScopedClasses['grid']} */ ;
/** @type {__VLS_StyleScopedClasses['g2']} */ ;
/** @type {__VLS_StyleScopedClasses['mt']} */ ;
/** @type {__VLS_StyleScopedClasses['card']} */ ;
/** @type {__VLS_StyleScopedClasses['card-head']} */ ;
/** @type {__VLS_StyleScopedClasses['badge']} */ ;
/** @type {__VLS_StyleScopedClasses['grey']} */ ;
/** @type {__VLS_StyleScopedClasses['chart']} */ ;
/** @type {__VLS_StyleScopedClasses['empty-chart']} */ ;
/** @type {__VLS_StyleScopedClasses['card']} */ ;
/** @type {__VLS_StyleScopedClasses['card-head']} */ ;
/** @type {__VLS_StyleScopedClasses['badge']} */ ;
/** @type {__VLS_StyleScopedClasses['blue']} */ ;
/** @type {__VLS_StyleScopedClasses['chart']} */ ;
/** @type {__VLS_StyleScopedClasses['empty-chart']} */ ;
/** @type {__VLS_StyleScopedClasses['grid']} */ ;
/** @type {__VLS_StyleScopedClasses['g2']} */ ;
/** @type {__VLS_StyleScopedClasses['mt']} */ ;
/** @type {__VLS_StyleScopedClasses['card']} */ ;
/** @type {__VLS_StyleScopedClasses['card-head']} */ ;
/** @type {__VLS_StyleScopedClasses['badge']} */ ;
/** @type {__VLS_StyleScopedClasses['bad']} */ ;
/** @type {__VLS_StyleScopedClasses['chart-sm']} */ ;
/** @type {__VLS_StyleScopedClasses['empty-chart']} */ ;
/** @type {__VLS_StyleScopedClasses['bar-row']} */ ;
/** @type {__VLS_StyleScopedClasses['name']} */ ;
/** @type {__VLS_StyleScopedClasses['progress']} */ ;
/** @type {__VLS_StyleScopedClasses['orange']} */ ;
/** @type {__VLS_StyleScopedClasses['count']} */ ;
/** @type {__VLS_StyleScopedClasses['card']} */ ;
/** @type {__VLS_StyleScopedClasses['card-head']} */ ;
/** @type {__VLS_StyleScopedClasses['badge']} */ ;
/** @type {__VLS_StyleScopedClasses['blue']} */ ;
/** @type {__VLS_StyleScopedClasses['chart-sm']} */ ;
/** @type {__VLS_StyleScopedClasses['empty-chart']} */ ;
/** @type {__VLS_StyleScopedClasses['bar-row']} */ ;
/** @type {__VLS_StyleScopedClasses['name']} */ ;
/** @type {__VLS_StyleScopedClasses['progress']} */ ;
/** @type {__VLS_StyleScopedClasses['count']} */ ;
/** @type {__VLS_StyleScopedClasses['note']} */ ;
/** @type {__VLS_StyleScopedClasses['grid']} */ ;
/** @type {__VLS_StyleScopedClasses['g3']} */ ;
/** @type {__VLS_StyleScopedClasses['mt']} */ ;
/** @type {__VLS_StyleScopedClasses['card']} */ ;
/** @type {__VLS_StyleScopedClasses['mt']} */ ;
/** @type {__VLS_StyleScopedClasses['badge']} */ ;
/** @type {__VLS_StyleScopedClasses['muted']} */ ;
/** @type {__VLS_StyleScopedClasses['card']} */ ;
/** @type {__VLS_StyleScopedClasses['mt']} */ ;
/** @type {__VLS_StyleScopedClasses['badge']} */ ;
/** @type {__VLS_StyleScopedClasses['muted']} */ ;
/** @type {__VLS_StyleScopedClasses['card']} */ ;
/** @type {__VLS_StyleScopedClasses['mt']} */ ;
/** @type {__VLS_StyleScopedClasses['badge']} */ ;
/** @type {__VLS_StyleScopedClasses['muted']} */ ;
/** @type {__VLS_StyleScopedClasses['note']} */ ;
/** @type {__VLS_StyleScopedClasses['mt']} */ ;
var __VLS_dollars;
const __VLS_self = (await import('vue')).defineComponent({
    setup() {
        return {
            PlayCircle: PlayCircle,
            ShieldAlert: ShieldAlert,
            Truck: Truck,
            BarChart3: BarChart3,
            FolderGit2: FolderGit2,
            Timer: Timer,
            CheckCircle2: CheckCircle2,
            RefreshCw: RefreshCw,
            data: data,
            err: err,
            loading: loading,
            auto: auto,
            pieRef: pieRef,
            dayRef: dayRef,
            sevRef: sevRef,
            envRef: envRef,
            now: now,
            today: today,
            stClass: stClass,
            pct: pct,
            fmtDur: fmtDur,
            byEntries: byEntries,
            catEntries: catEntries,
            scannerEntries: scannerEntries,
            maxCat: maxCat,
            maxScanner: maxScanner,
            load: load,
            toggleAuto: toggleAuto,
        };
    },
});
export default (await import('vue')).defineComponent({
    setup() {
        return {};
    },
});
; /* PartiallyEnd: #4569/main.vue */
