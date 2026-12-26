import apiClient from './client';

export const authApi = {
  health: () => apiClient.get('/health').then((r) => r.data),
  register: (payload) => apiClient.post('/auth/register', payload).then((r) => r.data),
  login: (payload) => apiClient.post('/auth/login', payload).then((r) => r.data),
  demo: () => apiClient.post('/auth/demo').then((r) => r.data),
  me: () => apiClient.get('/auth/me').then((r) => r.data),
};
