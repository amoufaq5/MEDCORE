export interface Patient {
  id: string;
  first_name?: string;
  last_name?: string;
  date_of_birth?: string;
  sex?: string;
  weight_kg?: number;
  height_cm?: number;
  blood_type?: string;
  conditions: PatientCondition[];
  medications: PatientMedication[];
  allergies: PatientAllergy[];
}

export interface PatientCondition {
  id: string;
  name: string;
  icd10?: string;
  status: string;
}

export interface PatientMedication {
  id: string;
  name: string;
  dosage?: string;
  frequency?: string;
  active: boolean;
}

export interface PatientAllergy {
  id: string;
  allergen: string;
  reaction?: string;
  severity: "mild" | "moderate" | "severe" | "life_threatening";
}

export interface PatientVitals {
  heart_rate?: number;
  systolic_bp?: number;
  diastolic_bp?: number;
  temperature_f?: number;
  respiratory_rate?: number;
  spo2?: number;
  weight_kg?: number;
  notes?: string;
}

export type UserType = "patient" | "doctor" | "student" | "researcher" | "pharma" | "general";
