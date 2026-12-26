import axios from 'axios';
import { API_BASE_URL } from '../utils/constants';

export const TOKEN_KEY = 'aimc_access_token';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 45000,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const serverMsg =
      error?.response?.data?.error?.message ||
      error?.response?.data?.detail ||
      error?.message ||
      'Something went wrong while contacting the API.';
    const normalized = new Error(typeof serverMsg === 'string' ? serverMsg : JSON.stringify(serverMsg));
    normalized.status = error?.response?.status;
    normalized.code = error?.response?.data?.error?.code;
    return Promise.reject(normalized);
  }
);

export default apiClient;
