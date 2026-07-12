// ============================================================
// SOP Type Definitions
// ============================================================

export type SOPCategory =
  | "Vận hành"
  | "Kinh doanh"
  | "Kỹ thuật"
  | "HR & Nhân sự"
  | "Tài chính"
  | "Marketing"
  | "Khách hàng"
  | "Khác";

export type SOPStatus = "Draft" | "Active" | "Archived";

export interface SOPStep {
  id: number;
  title: string;
  description: string;
  responsible: string;
  timeEstimate: string;
  checklist: string[];
  notes?: string;
}

export interface SOP {
  title: string;
  category: SOPCategory;
  tags: string[];
  department: string;
  purpose: string;
  scope: string;
  owner: string;
  reviewDate: string;
  steps: SOPStep[];
  risks: string[];
  references: string[];
  version: string;
  createdAt: string;
  status: SOPStatus;
}

// Input form data
export interface SOPInput {
  rawDescription: string;
  createdBy: string;
  department: string;
  language: "vi" | "en";
}

// API response shapes
export interface GenerateResponse {
  success: boolean;
  sop?: SOP;
  error?: string;
}

export interface SaveResponse {
  success: boolean;
  notionUrl?: string;
  sheetsRow?: number;
  error?: string;
}

// Editable SOP — all fields are mutable after generation
export type EditableSOP = SOP & {
  createdBy: string;
  rawInput: string;
};
