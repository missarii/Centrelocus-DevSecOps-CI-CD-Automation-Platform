import axios from 'axios';
export const api = axios.create({ baseURL: '/api/v1' });
api.interceptors.request.use(c => { const t = localStorage.getItem('token'); if (t)
    c.headers.Authorization = `Bearer ${t}`; return c; });
api.interceptors.response.use(r => r, e => { if (e.response?.status === 401) {
    localStorage.removeItem('token');
    location.hash = '#/login';
} return Promise.reject(e.response?.data?.error || e.message); });
export const errMsg = (e) => typeof e === 'string' ? e : (e?.error || e?.message || 'Request failed');
