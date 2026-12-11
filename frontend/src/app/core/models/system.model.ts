export type ExamType = 'parcial' | 'recuperatorio' | 'final';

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
  id: number;
  name: string;
  type: ExamType;
  general_token: string;
  duration_minutes: number;
  started_at: string | null;
  ended_at: string | null;
  vlsm_groups: VlsmGroup[];
  instructions_file_name: string | null;
  topology_file_name: string | null;
  uses_default_topology: boolean;
  blocked_domains?: string[];
  monitored_keywords?: string[];
}

export interface StationSummary {
  token_id: number;
  station_token: string;
  student_name: string;
  station_mac: string | null;
  vlsm_group: string;
  validated_at: string | null;
  enabled_at: string | null;
}

export interface NavItem {
  label: string;
  route: string;
}
