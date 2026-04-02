export interface QueryRequest {
  query: string;
  session_id: string;
  user_type?: string;
  patient_id?: string;
  image_data?: string;
  image_modality?: "xray" | "ct" | "mri" | "ultrasound";
  include_cot?: boolean;
  stream?: boolean;
}

export interface QueryResponse {
  response_id: string;
  response_text: string;
  domain: "clinical" | "pharmacology" | "radiology" | "pharma_qa" | "general";
  confidence: number;
  confidence_level: "HIGH" | "MODERATE" | "LOW";
  chain_of_thought?: string;
  escalation_triggered: boolean;
  escalation_type?: string;
  escalation_message?: string;
  safety_modified: boolean;
  processing_time_ms: number;
  session_id: string;
  sources: string[];
}
