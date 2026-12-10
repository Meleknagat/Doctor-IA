export type Locale = 'en' | 'fr' | 'ar';
export type Role = 'patient' | 'clinician' | 'pharmacy' | 'admin';
export type TriageLevel = 'routine' | 'soon' | 'urgent' | 'emergency';

export interface User {
  id: string; email: string; display_name: string; role: Role; locale: Locale; region: 'TN' | 'FR' | 'DEFAULT';
  low_bandwidth: boolean; reduced_motion: boolean; created_at: string; deletion_requested_at: string | null;
}
export interface Profile {
  id: string; display_name: string; relationship: string; birth_year: number | null; age: number | null; sex: string;
  allergies: string[]; conditions: string[]; is_minor: boolean; guardian_attested: boolean;
}
export interface Me {
  user: User; profiles: Profile[]; consents: Record<string, { granted: boolean; version: string; at: string }>;
  consent_required: boolean; consent_version: string; unread_notifications: number;
}

export interface EmergencyNumber { number: string; label: string; kind?: string; primary?: boolean; source_url?: string; verified_on?: string }
export interface Safety {
  level: TriageLevel; halt: boolean; headline: string; instructions: string[]; resources: EmergencyNumber[]; crisis: boolean;
  triggered: { rule_id: string; level: string; title: string; findings: string[]; note?: string | null; crisis: boolean }[];
  protocol_version: string; clinically_reviewed: boolean; disclaimer: string;
}

export interface Message { id: string; seq: number; role: 'patient' | 'assistant' | 'safety' | 'system'; text: string; input_mode: string; meta: { kind?: string; slot?: string; chips?: string[] | null; level?: string; regions?: string[] }; at: string }

export interface Finding { id: string; label: string; provenance: string; provenance_label: string; method?: string; note?: string }
export interface Assessment {
  language: string;
  chief_complaint: { concept: string | null; label: string | null; patient_words: string | null };
  triage: { level: TriageLevel; headline: string; drivers: { rule_id: string; title: string; findings: string[]; note?: string }[]; resources: EmergencyNumber[]; protocol_version: string; clinically_reviewed: boolean; explanation: string };
  reported_findings: Finding[]; pertinent_negatives: Finding[]; unknown: Finding[];
  details: { id: string; label: string; value: string; provenance: string; provenance_label: string }[];
  hypotheses: { label: string; why: string; what_would_help?: string }[]; hypotheses_note: string;
  hypotheses_status?: 'not_validated' | 'ready';
  next_steps: string[]; education: { title: string; url: string; publisher: string; license: string; retrieved_on: string; excerpt: string }[];
  disclaimer: string;
}

export interface Persona { id: string; name: string; avatar: string; voice: { pitch: number; rate: number; gender: string }; tone: Record<string, string> }
export interface Progress { covered: number; total: number; protocol: string | null }
export interface Consultation {
  id: string; profile_id: string; persona_id: string; persona: Persona; language: string; mode: string; status: 'active' | 'completed' | 'escalated' | 'abandoned';
  triage_level: TriageLevel | null; chief_complaint: string | null; created_at: string; completed_at: string | null;
  progress: Progress | null; pending_slot: string | null; frame: Record<string, unknown> & { assessment?: Assessment } | null; messages?: Message[];
}
export interface TurnOut { messages: Message[]; safety: Safety; done: boolean; status: Consultation['status']; progress: Progress; pending_slot: string | null; assessment: Assessment | null }

export interface Report {
  id: string; profile_id: string; consultation_id: string; status: string; status_label: Record<string, string>; language: string; integrity_hash: string;
  created_at: string; updated_at: string; title: string; triage_level: TriageLevel | null;
  shares: { id: string; grantee: string; grantee_id: string; created_at: string; revoked_at: string | null }[];
  reviews: { id: string; decision: string; comments: string | null; corrections: unknown; reviewer: string; at: string }[];
  content?: {
    assessment: Assessment;
    professional_summary?: {
      cc?: string | null;
      hpi?: Record<string, unknown>;
      positives?: string[];
      negatives?: string[];
      unknown?: string[];
      pmh?: string | null;
      meds?: string | null;
      allergies?: string | null;
      triage_level?: TriageLevel;
      rules?: string[];
      protocol_version?: string;
      protocol_clinically_reviewed?: boolean;
    };
    patient?: Record<string, unknown>;
    transcript_excerpt?: { role: string; text: string }[];
    generated_at?: string;
    [k: string]: unknown;
  };
  patient?: { display_name: string; age: number | null; sex: string } | null; shared_at?: string; share_message?: string | null;
}

export interface Lab { id: string; code: string; label: string; value: number; unit: string; ref_low: number | null; ref_high: number | null; flag: string | null; page: number; line: number; raw: string; collected_on: string | null; document_id: string }
export interface Doc { id: string; filename: string; mime: string; size: number; sha256: string; status: string; doc_type: string | null; page_count: number | null; collected_on: string | null; created_at: string; labs?: Lab[]; text_preview?: string }
export interface LabSeries { code: string; label: string; unit: string; points: Lab[]; latest: Lab; change?: { from: number; to: number; delta: number; pct: number | null; unit_mismatch: boolean } }
export interface TimelineEvent { id: string; kind: string; title: string; detail: string | null; ref_type: string | null; ref_id: string | null; severity: number | null; at: string }
export interface Medication { id: string; name: string; strength: string | null; instructions: string | null; prescriber: string | null; active: boolean; reminder_times: string[]; started_on: string | null; stopped_on: string | null; source?: 'dispensed' | 'patient_record'; source_prescription_id?: string | null; info_url: string; allergy_warnings: { allergy: string; reason: string }[]; logs: { scheduled_for: string; status: string; at: string }[] }
export interface PrescriptionItem {
  id: string;
  name: string;
  strength: string | null;
  form: string;
  dosage: string;
  route: string;
  frequency: string;
  duration: string;
  quantity: number;
  instructions?: string | null;
}
export interface Prescription {
  id: string;
  profile_id: string;
  patient_name: string | null;
  clinician_name: string | null;
  clinician_user_id: string | null;
  pharmacy_name: string | null;
  organization_id: string | null;
  items: PrescriptionItem[];
  instructions: string | null;
  status: string;
  pharmacy_response: string | null;
  dispensed_items: PrescriptionItem[];
  patient_authorized_at: string | null;
  dispensed_at: string | null;
  created_at: string;
}
export interface Appointment { id: string; title: string; clinician_name: string | null; location: string | null; starts_at: string; notes: string | null; prep_questions: string[]; report_id: string | null; handoff_clinician_id: string | null; status: 'planned' | 'done' | 'cancelled' }
export interface JournalEntry { id: string; transcript: string; mood: number | null; energy: number | null; source: string; duration_s: number | null; tags: string[]; at: string }
export interface Notification { id: string; kind: string; title: string; body: string | null; link: string | null; read: boolean; at: string }
export interface SystemStatus {
  data_mode: string; llm: { provider: string; model: string | null; available: boolean; external: boolean };
  stt: { provider: string; available: boolean }; tts: { provider: string; available: boolean }; embeddings: string;
  knowledge: { sources: number; chunks: number }; safety: { protocol_version: string; clinically_reviewed: boolean; rules: number }; region_default: string;
}
