import axios, { AxiosInstance } from "axios";
import * as SecureStore from "expo-secure-store";

const API_URL = process.env.EXPO_PUBLIC_API_URL || "http://localhost:8000";

const api: AxiosInstance = axios.create({ baseURL: API_URL });

api.interceptors.request.use(async (config) => {
  const token = await SecureStore.getItemAsync("access_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  async (err) => {
    if (err.response?.status === 401) {
      await SecureStore.deleteItemAsync("access_token");
      await SecureStore.deleteItemAsync("refresh_token");
    }
    return Promise.reject(err);
  }
);

export const loginApi = (email: string, password: string) =>
  api.post("/v1/auth/login", { email, password }).then((r) => r.data);

export const registerApi = (email: string, password: string, user_type: string) =>
  api.post("/v1/auth/register", { email, password, user_type }).then((r) => r.data);

export const sendQuery = (data: {
  query: string;
  session_id: string;
  user_type?: string;
  patient_id?: string;
  include_cot?: boolean;
}) => api.post("/v1/query", data).then((r) => r.data);

export const getPatient = (id: string) => api.get(`/v1/patient/${id}`).then((r) => r.data);

export const createPatient = (data: Record<string, unknown>) =>
  api.post("/v1/patient", data).then((r) => r.data);

export default api;
