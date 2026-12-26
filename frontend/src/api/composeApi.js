import apiClient from './client';

export const composeApi = {
  analyze: (payload) => apiClient.post('/compose/analyze', payload).then((r) => r.data),
  getById: (id) => apiClient.get(`/compose/${id}`).then((r) => r.data),
  regenerateConcepts: (id, payload) =>
    apiClient.post(`/compose/${id}/concepts/regenerate`, payload).then((r) => r.data),
  refinePrompt: (id, payload) =>
    apiClient.post(`/compose/${id}/refine-prompt`, payload).then((r) => r.data),
  exportMetadataCsv: (id) =>
    apiClient.get(`/compose/${id}/metadata/export?format=csv`, { responseType: 'text' }).then((r) => r.data),
  analyzeImage: (file, userNote = '', language = 'en') => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('language', language || 'en');
    if (userNote && userNote.trim()) {
      formData.append('user_note', userNote.trim());
    }
    return apiClient
      .post('/compose/analyze-image', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data);
  },
};
