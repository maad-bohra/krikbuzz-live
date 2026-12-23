import axios from "axios";

export const WS_URL = import.meta.env.VITE_WS_URL;

const api = axios.create({ baseURL: import.meta.env.VITE_API_URL });
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export const errorMessage = (err) =>
  err.response?.data?.message ?? "Could not reach the server. Is the backend running?";

export default api;
