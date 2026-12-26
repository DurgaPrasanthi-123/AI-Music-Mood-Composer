import apiClient from './client';

export const projectsApi = {
  list: () => apiClient.get('/projects').then((r) => r.data),
  create: (payload) => apiClient.post('/projects', payload).then((r) => r.data),
  getDetail: (id) => apiClient.get(`/projects/${id}`).then((r) => r.data),
  update: (id, payload) => apiClient.patch(`/projects/${id}`, payload).then((r) => r.data),
  remove: (id) => apiClient.delete(`/projects/${id}`).then((r) => r.data),
  addScene: (projectId, payload) =>
    apiClient.post(`/projects/${projectId}/scenes`, payload).then((r) => r.data),
  updateScene: (projectId, sceneId, payload) =>
    apiClient.patch(`/projects/${projectId}/scenes/${sceneId}`, payload).then((r) => r.data),
  removeScene: (projectId, sceneId) =>
    apiClient.delete(`/projects/${projectId}/scenes/${sceneId}`).then((r) => r.data),
  suggestSceneMusic: (projectId, sceneId, payload = {}) =>
    apiClient.post(`/projects/${projectId}/scenes/${sceneId}/suggest`, payload).then((r) => r.data),
  generateContinuityPlan: (projectId) =>
    apiClient.post(`/projects/${projectId}/continuity-plan`).then((r) => r.data),
  saveSoundtrackSettings: (projectId, payload) =>
    apiClient.patch(`/projects/${projectId}/soundtrack/settings`, payload).then((r) => r.data),
  generateSoundtrack: (projectId, payload = {}) =>
    apiClient.post(`/projects/${projectId}/soundtrack/generate`, payload).then((r) => r.data),
};
