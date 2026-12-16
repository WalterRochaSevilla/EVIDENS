export type ExamType = 'parcial' | 'recuperatorio' | 'final';
export type StationStatus = 'waiting_vlsm' | 'active' | 'finished' | 'annulled';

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
  remaining_seconds?: number;
  started_at: string | null;
  ended_at: string | null;
  vlsm_groups: VlsmGroup[];
  instructions_file_name: string | null;
  topology_file_name: string | null;
  uses_default_topology: boolean;
  blocked_domains?: string[];
  monitored_keywords?: string[];
}

export interface StationAlertItem {
  hora: string;
  motivo: string;
  ventana: string;
  proceso: string;
  clip: string;
  detalle?: string;
}

export interface ObservationItem {
  hora: string;
  texto: string;
  docente: string;
}

export interface StationSummary {
  token_id: number;
  station_token: string;
  student_name: string;
  station_mac: string | null;
  vlsm_group: string;
  validated_at: string | null;
  enabled_at: string | null;
  status?: StationStatus;
  is_online?: boolean;
  alert_count?: number;
  alerts?: StationAlertItem[];
  observations?: ObservationItem[];
  annulment_reason?: string;
  has_evidence?: boolean;
  evidence_id?: number | null;
}

export interface EvidenceItem {
  id: number;
  token_id: number;
  session_id: number;
  session_name: string;
  student_name: string;
  vlsm_group: string;
  station_mac: string | null;
  uploaded_at: string;
  estado_sesion: string;
  sha256: string;
  total_commands: number;
  total_alerts: number;
  devices_count: number;
  has_zip: boolean;
  has_pkt: boolean;
  has_video?: boolean;
  annulment_reason?: string;
  observations?: ObservationItem[];
  keylog: Record<string, unknown>;
  clips: Record<string, unknown>[];
}

export interface SessionEvidenceGroup {
  session_id: number;
  session_name: string;
  exam_type?: string;
  is_active: boolean;
  started_at: string | null;
  ended_at: string | null;
  evidences: EvidenceItem[];
}

export interface NavItem {
  label: string;
  route: string;
}
