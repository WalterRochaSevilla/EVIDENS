export type ExamType = 'parcial_1' | 'parcial_2' | 'recuperatorio' | 'final';

export interface HealthResponse {
  status: string;
  app: string;
  environment: string;
  database: string;
}

export interface TeacherUser {
  name: string;
  email: string;
}

export interface VlsmGroup {
  name: string;
  content: string;
  students: string[];
}

export interface ActiveExamSession {
  id: string;
  name: string;
  type: ExamType;
  generalToken: string;
  durationMinutes: number;
  createdAt: string;
  vlsmGroups: VlsmGroup[];
  instructionsFileName: string | null;
  topologyFileName: string | null;
  usesDefaultTopology: boolean;
}

export interface NavItem {
  label: string;
  route: string;
}
