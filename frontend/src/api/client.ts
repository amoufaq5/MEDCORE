import axios, { AxiosInstance } from "axios";
import type {
  AnalysisResponse,
  AnalysisSummary,
  Patient,
  QueryRequest,
  QueryResponse,
  TokenResponse,
  User,
} from "../types";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const api: AxiosInstance = axios.create({ baseURL: API_URL });

// JWT interceptor
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");
      window.location.href = "/auth";
    }
    return Promise.reject(err);
  }
);

// Auth
export const register = (email: string, password: string, user_type: string) =>
  api.post<TokenResponse>("/v1/auth/register", { email, password, user_type }).then((r) => r.data);

export const login = (email: string, password: string) =>
  api.post<TokenResponse>("/v1/auth/login", { email, password }).then((r) => r.data);

export const refreshToken = (refresh_token: string) =>
  api.post<TokenResponse>("/v1/auth/refresh", { refresh_token }).then((r) => r.data);

export const getMe = () => api.get<User>("/v1/auth/me").then((r) => r.data);

// Patient
export const createPatient = (data: Partial<Patient>) =>
  api.post("/v1/patient", data).then((r) => r.data);

export const getPatient = (id: string) =>
  api.get<Patient>(`/v1/patient/${id}`).then((r) => r.data);

export const updatePatient = (id: string, data: Partial<Patient>) =>
  api.put(`/v1/patient/${id}`, data).then((r) => r.data);

export const addMedication = (patientId: string, data: Record<string, unknown>) =>
  api.post(`/v1/patient/${patientId}/medication`, data).then((r) => r.data);

export const removeMedication = (patientId: string, medId: string) =>
  api.delete(`/v1/patient/${patientId}/medication/${medId}`).then((r) => r.data);

export const addCondition = (patientId: string, data: Record<string, unknown>) =>
  api.post(`/v1/patient/${patientId}/condition`, data).then((r) => r.data);

export const addAllergy = (patientId: string, data: Record<string, unknown>) =>
  api.post(`/v1/patient/${patientId}/allergy`, data).then((r) => r.data);

export const addVitals = (patientId: string, data: Record<string, unknown>) =>
  api.post(`/v1/patient/${patientId}/vitals`, data).then((r) => r.data);

export const getHistory = (patientId: string) =>
  api.get(`/v1/patient/${patientId}/history`).then((r) => r.data);

export const getFhir = (patientId: string) =>
  api.get(`/v1/patient/${patientId}/fhir`).then((r) => r.data);

// Query
export const sendQuery = (data: QueryRequest) =>
  api.post<QueryResponse>("/v1/query", data).then((r) => r.data);

// Pharma
export const analyzeDocument = (formData: FormData) =>
  api.post<AnalysisResponse>("/v1/pharma/analyze", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  }).then((r) => r.data);

export const getAnalyses = () =>
  api.get<AnalysisSummary[]>("/v1/pharma/analyses").then((r) => r.data);

export const getAnalysis = (id: string) =>
  api.get(`/v1/pharma/analyses/${id}`).then((r) => r.data);

export const downloadReport = (id: string) =>
  api.get(`/v1/pharma/analyses/${id}/report`, { responseType: "blob" }).then((r) => r.data);

export default api;
