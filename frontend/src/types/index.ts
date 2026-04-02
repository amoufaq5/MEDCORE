export type UserType = "patient" | "doctor" | "student" | "researcher" | "pharma" | "general";
export type MedicalDomain = "clinical" | "pharmacology" | "radiology" | "pharma_qa" | "general";
export type ConfidenceLevel = "HIGH" | "MODERATE" | "LOW";
export type ImageModality = "xray" | "ct" | "mri" | "ultrasound";

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user_id: string;
  user_type: UserType;
}

export interface User {
  id: string;
  email: string;
  user_type: UserType;
  is_active: boolean;
}

export interface Patient {
  id: string;
  first_name?: string;
  last_name?: string;
  date_of_birth?: string;
  sex?: string;
  weight_kg?: number;
  height_cm?: number;
  blood_type?: string;
  conditions: { id: string; name: string; icd10?: string; status: string }[];
  medications: { id: string; name: string; dosage?: string; frequency?: string; active: boolean }[];
  allergies: { id: string; allergen: string; reaction?: string; severity: string }[];
}

export interface QueryRequest {
  query: string;
  session_id: string;
  user_type?: string;
  patient_id?: string;
  image_data?: string;
  image_modality?: ImageModality;
  include_cot?: boolean;
  stream?: boolean;
}

export interface QueryResponse {
  response_id: string;
  response_text: string;
  domain: MedicalDomain;
  confidence: number;
  confidence_level: ConfidenceLevel;
  chain_of_thought?: string;
  escalation_triggered: boolean;
  escalation_type?: string;
  escalation_message?: string;
  safety_modified: boolean;
  processing_time_ms: number;
  session_id: string;
  sources: string[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  response?: QueryResponse;
  timestamp: Date;
}

export interface AnalysisResponse {
  analysis_id: string;
  status: string;
  compliance_score?: number;
  findings: Finding[];
  critical_count: number;
  major_count: number;
  minor_count: number;
}

export interface Finding {
  title: string;
  severity: "critical" | "major" | "minor" | "info";
  description: string;
  regulation: string;
  corrective_action: string;
}

export interface AnalysisSummary {
  analysis_id: string;
  filename: string;
  document_type: string;
  status: string;
  compliance_score?: number;
  created_at: string;
}
