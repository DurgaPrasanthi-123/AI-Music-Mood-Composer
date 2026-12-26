import apiClient from './client';

export const libraryApi = {
  listTracks: (params = {}) => apiClient.get('/library/tracks', { params }).then((r) => r.data),
  getTrack: (trackId) => apiClient.get(`/library/tracks/${trackId}`).then((r) => r.data),
  updateTrack: (trackId, payload) =>
    apiClient.patch(`/library/tracks/${trackId}`, payload).then((r) => r.data),
  deleteTrack: (trackId) => apiClient.delete(`/library/tracks/${trackId}`).then((r) => r.data),
  listCollections: () => apiClient.get('/library/collections').then((r) => r.data),
  createCollection: (payload) => apiClient.post('/library/collections', payload).then((r) => r.data),
  updateCollection: (id, payload) =>
    apiClient.patch(`/library/collections/${id}`, payload).then((r) => r.data),
  deleteCollection: (id) => apiClient.delete(`/library/collections/${id}`).then((r) => r.data),
};
