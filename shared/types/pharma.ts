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

export type DocumentType =
  | "cleaning_validation"
  | "batch_record"
  | "hvac_qualification"
  | "water_system_validation"
  | "process_validation"
  | "stability_testing";
