import apiClient from './client';

export const historyApi = {
  list: (params = {}) => apiClient.get('/history', { params }).then((r) => r.data),
  getById: (id) => apiClient.get(`/history/${id}`).then((r) => r.data),
  remove: (id) => apiClient.delete(`/history/${id}`).then((r) => r.data),
  clearAll: () => apiClient.delete('/history').then((r) => r.data),
};
