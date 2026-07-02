import { defineStore } from 'pinia';
import { api } from '../services/api';
export const useAuth = defineStore('auth', { state: () => ({ user: null, token: localStorage.getItem('token') || '' }), actions: { async login(email, password) { const r = await api.post('/auth/login', { email, password }); this.token = r.data.access_token; this.user = r.data.user; localStorage.setItem('token', this.token); }, async me() { if (this.token) {
            const r = await api.get('/auth/me');
            this.user = r.data;
        } }, logout() { localStorage.removeItem('token'); this.token = ''; this.user = null; } } });
