import { createRouter, createWebHashHistory } from 'vue-router';
import Login from './views/Login.vue';
import Dashboard from './views/Dashboard.vue';
import Projects from './views/Projects.vue';
import Pipelines from './views/Pipelines.vue';
import Security from './views/Security.vue';
import Deployments from './views/Deployments.vue';
import Admin from './views/Admin.vue';
export const router = createRouter({ history: createWebHashHistory(), routes: [{ path: '/', redirect: '/dashboard' }, { path: '/login', component: Login }, { path: '/dashboard', component: Dashboard }, { path: '/projects', component: Projects }, { path: '/pipelines', component: Pipelines }, { path: '/templates', component: Pipelines }, { path: '/security', component: Security }, { path: '/vulnerabilities', component: Security }, { path: '/secrets', component: Security }, { path: '/containers', component: Security }, { path: '/infrastructure', component: Security }, { path: '/code-quality', component: Security }, { path: '/deployments', component: Deployments }, { path: '/releases', component: Deployments }, { path: '/approvals', component: Deployments }, { path: '/environments', component: Deployments }, { path: '/monitoring', component: Dashboard }, { path: '/analytics', component: Admin }, { path: '/reports', component: Admin }, { path: '/users', component: Admin }, { path: '/roles', component: Admin }, { path: '/integrations', component: Admin }, { path: '/policies', component: Admin }, { path: '/audit', component: Admin }, { path: '/settings', component: Admin }, { path: '/admin', component: Admin }] });
router.beforeEach((to) => { if (to.path !== '/login' && !localStorage.getItem('token'))
    return '/login'; if (to.path === '/login' && localStorage.getItem('token'))
    return '/dashboard'; return true; });
