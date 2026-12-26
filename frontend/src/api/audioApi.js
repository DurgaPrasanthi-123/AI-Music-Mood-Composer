import apiClient from './client';

export const audioApi = {
  generate: (payload) => apiClient.post('/audio/generate', payload).then((r) => r.data),
  getJob: (jobId) => apiClient.get(`/audio/jobs/${jobId}`).then((r) => r.data),
};
