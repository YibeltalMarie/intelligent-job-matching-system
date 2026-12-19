// Response shapes of the FastAPI backend.

export type Role = "seeker" | "company" | "admin";
export type JobStatus = "draft" | "open" | "closed";
export type EmploymentType = "full_time" | "part_time" | "contract" | "internship";
export type AppStatus = "applied" | "viewed" | "shortlisted" | "interview" | "offered" | "hired" | "rejected" | "withdrawn";
export type ContactStatus = "sent" | "accepted" | "declined" | "expired";
export type CompanyStatus = "pending" | "verified" | "rejected";

export interface SkillRef {
  id: string;
  name: string;
}

export interface Correction {
  found: string;
  matched: string;
  skill: string;
  distance: number;
}

export interface SeekerProfile {
  id: number;
  name: string;
  email: string | null;
  phone: string | null;
  location: string | null;
  headline: string | null;
  years_experience: number;
  remote_ok: boolean;
  open_to_offers: boolean;
  skills: SkillRef[];
  has_cv: boolean;
  cv_filename: string | null;
  cv_updated_at: string | null;
  created_at: string;
  cv_text?: string;
}

export interface CompanyProfile {
  id: number;
  name: string;
  website: string | null;
  location: string | null;
  about: string | null;
  status: CompanyStatus;
  created_at: string;
}

export interface Account {
  id: number;
  email: string;
  role: Role;
  name: string;
  suspended: boolean;
  created_at: string;
  last_login_at: string | null;
  unread_notifications: number;
  seeker?: SeekerProfile | null;
  company?: CompanyProfile | null;
}

export interface Session {
  access_token: string;
  user: Account;
}

export interface Job {
  id: number;
  title: string;
  company: string | null;
  company_id: number | null;
  company_website: string | null;
  location: string | null;
  remote: boolean;
  employment_type: EmploymentType;
  description: string;
  required_skills: SkillRef[];
  preferred_skills: SkillRef[];
  min_years: number;
  openings: number;
  closing_date: string | null;
  status: JobStatus;
  published_at: string | null;
  created_at: string;
  top_k?: number;
  applicants?: number;
  awaiting_review?: number;
}

export interface JobSummary {
  id: number;
  title: string;
  company: string | null;
  location: string | null;
  remote: boolean;
  employment_type: EmploymentType;
  min_years: number;
  status: JobStatus;
  closing_date: string | null;
}

export interface GapDetail {
  skill: SkillRef;
  distance: number;
  nearest_known: SkillRef | null;
  path: string[];
}

export interface Match {
  score: number;
  features: Record<string, number>;
  contributions: Record<string, number>;
  matched_skills: SkillRef[];
  missing_skills: SkillRef[];
  gap_details: GapDetail[];
}

export interface SeekerMatches {
  algorithm: string;
  pool: number;
  results: { job: Job; match: Match; application_status: AppStatus | null }[];
}

export interface SeekerApplication {
  id: number;
  status: AppStatus;
  job: JobSummary;
  cover_note: string | null;
  created_at: string;
  updated_at: string;
}

export interface SeekerJobDetail {
  job: Job;
  match: Match | null;
  learning_path: SkillRef[] | null;
  application: SeekerApplication | null;
  can_apply: boolean;
}

export interface SeekerContact {
  id: number;
  company: string;
  company_website: string | null;
  job: JobSummary;
  message: string;
  status: ContactStatus;
  invited: boolean;
  created_at: string;
  responded_at: string | null;
}

export interface CvInfo {
  filename: string | null;
  updated_at: string | null;
  cv_text: string;
  skills: SkillRef[];
  years_experience: number;
  history: { id: number; filename: string | null; created_at: string; skills: SkillRef[] }[];
}

export interface Applicant {
  application_id: number;
  status: AppStatus;
  applied_at: string;
  years_experience: number;
  candidate_id: number | null;
  name: string;
  headline: string | null;
  location: string | null;
  email: string | null;
  match: Match;
}

export interface ApplicantRanking {
  job: JobSummary;
  k: number | null;
  algorithm: string;
  total_applicants: number;
  by_status: Partial<Record<AppStatus, number>>;
  results: Applicant[];
}

export interface ApplicationDetail {
  id: number;
  status: AppStatus;
  next_statuses: AppStatus[];
  applied_at: string;
  updated_at: string;
  cover_note: string | null;
  job: JobSummary;
  applicant: {
    candidate_id: number | null;
    name: string;
    headline: string | null;
    location: string | null;
    email: string | null;
    phone?: string | null;
    years_experience?: number;
  };
  cv_text: string;
  skills: SkillRef[];
  years_experience: number;
  match: Match;
  learning_path: SkillRef[];
  notes: { id: number; text: string; created_at: string }[];
}

export interface SuggestedCard {
  anon_id: string;
  skills: SkillRef[];
  years_experience: number;
  region: string | null;
  match: Match;
  contact: { id: number; status: ContactStatus; invited: boolean } | null;
  profile?: { candidate_id: number; name: string; headline: string | null; email: string | null };
}

export interface SuggestedList {
  job: JobSummary;
  k: number;
  pool: number;
  algorithm: string;
  results: SuggestedCard[];
}

export interface CompanyContact {
  id: number;
  job: JobSummary;
  anon_id: string;
  message: string;
  status: ContactStatus;
  invited: boolean;
  created_at: string;
  responded_at: string | null;
  profile?: { candidate_id: number; name: string; headline: string | null; email: string | null };
}

export interface CompanyOverview {
  company: CompanyProfile;
  jobs: Partial<Record<JobStatus, number>>;
  applications: number;
  by_status: Partial<Record<AppStatus, number>>;
  awaiting_review: number;
  pending_contacts: number;
  recent: {
    id: number;
    job_id: number;
    job: string;
    status: AppStatus;
    created_at: string;
    candidate_id: number | null;
    name: string;
    headline: string | null;
  }[];
}

export interface Notification {
  id: number;
  text: string;
  link: string | null;
  read: boolean;
  created_at: string;
}

export interface Page<T> {
  total: number;
  items: T[];
}

export interface AuditEntry {
  id: number;
  actor: string | null;
  action: string;
  target: string | null;
  detail: Record<string, unknown>;
  created_at: string;
}

export interface AdminOverview {
  users: Partial<Record<Role, number>>;
  suspended: number;
  companies: Partial<Record<CompanyStatus, number>>;
  jobs: Partial<Record<JobStatus, number>>;
  applications: Partial<Record<AppStatus, number>>;
  seekers_with_cv: number;
  open_to_offers: number;
  skills: number;
  related_edges: number;
  prerequisite_edges: number;
  semantic_backend: string;
  recent_activity: AuditEntry[];
}

export interface AdminCompany extends CompanyProfile {
  email: string;
  suspended: boolean;
  user_id: number;
  jobs: number;
}

export interface AdminUser {
  id: number;
  candidate_id: number | null;
  email: string;
  role: Role;
  name: string;
  suspended: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface AdminApplication {
  id: number;
  status: AppStatus;
  created_at: string;
  job_id: number;
  job: string;
  company: string | null;
  candidate_id: number | null;
  candidate: string;
}

export interface DuplicateGroup {
  signature: string;
  members: { candidate_id: number; name: string; email: string | null; user_id: number | null; suspended: boolean; created_at: string }[];
  pairs: { a: number; b: number; similarity: number; shared_passage: string; shared_length: number }[];
}

export interface Taxonomy {
  skills: { id: string; name: string; category: string; aliases: string[] }[];
  related: [string, string, number][];
  prerequisites: [string, string][];
  changes: { id: number; op: string; payload: Record<string, unknown>; created_at: string }[];
}

export interface SeedSummary {
  companies: number;
  seekers: number;
  jobs: number;
  applications: number;
  logins: Record<string, string>;
}

// ------------------------------------------------------------ Simulation Lab
export type Tone = "default" | "active" | "done" | "frontier" | "highlight" | "danger" | "muted";

export interface GraphPanel {
  type: "graph";
  title: string;
  directed: boolean;
  nodes: { id: string; label: string; x: number; y: number; tone: Tone; sub: string | null }[];
  edges: { source: string; target: string; label: string | null; tone: Tone; dashed: boolean }[];
}
export interface GridPanel {
  type: "grid";
  title: string;
  columns: string[];
  rows: { v: string; tone: Tone | null }[][];
  row_labels: string[] | null;
}
export interface TextPanel {
  type: "text";
  title: string;
  text: string;
  marks: { start: number; end: number; tone: Tone }[];
  pointer: number | null;
}
export interface ListPanel {
  type: "list";
  title: string;
  items: { label: string; tone: Tone }[];
}
export interface KvPanel {
  type: "kv";
  title: string;
  items: [string, string][];
}
export type Panel = GraphPanel | GridPanel | TextPanel | ListPanel | KvPanel;

export interface LabAlgorithm {
  id: string;
  name: string;
  chapter: string;
  category: string;
  summary: string;
  complexity: Record<string, string>;
  pseudocode: string[];
  example: Record<string, unknown>;
  input_help: string;
  dataset_example: boolean;
}

export interface LabEvent {
  step: number;
  kind: string;
  message: string;
  line: number | null;
  counters: Record<string, number>;
  panels: Panel[];
}

export interface LabRun {
  algorithm: LabAlgorithm;
  result: unknown;
  events: LabEvent[];
  truncated: boolean;
  counters: Record<string, number>;
}

export interface Experiment {
  id: string;
  title: string;
  description: string;
  x_label: string;
  default_sizes: number[];
  max_size: number;
  contenders: string[];
  expected: string;
}

export interface BenchmarkResult {
  experiment: Experiment;
  sizes: number[];
  repeats: number;
  series: { name: string; points: { x: number; time_ms: number; ops: number }[] }[];
}

export interface MatchingScenario {
  stable: { matching: Record<string, string[]>; size: number; blocking_pairs: [string, string][] };
  maximum: { matching: Record<string, string[]>; size: number; blocking_pairs: [string, string][] };
  candidates: number;
  vacancies: number;
  capacity: Record<string, number>;
  note: string;
}

export interface TeamScenario {
  required: string[];
  candidates_considered: number;
  greedy?: string[];
  exact?: string[] | null;
  sets?: Record<string, string[]>;
  error?: string;
  note?: string;
}

// ------------------------------------------------------------ walkthroughs
export interface StageEvent {
  step: number;
  kind: string;
  message: string;
  line: number | null;
  counters: Record<string, number>;
  panels: Panel[];
}

export interface Stage {
  id: string;
  title: string;
  algorithms: string[];
  summary: string;
  pseudocode: string[] | null;
  lab: string | null;
  facts: [string, string][];
  events: StageEvent[];
}

export interface WalkthroughOption {
  id: number;
  label: string;
  detail: string;
}

export interface Comparison {
  what: string;
  k: number;
  ablation: {
    label: string;
    rank_with_gap: number;
    rank_without_gap: number;
    change: number;
    score_with_gap: number;
    score_without_gap: number;
    in_top_k: [boolean, boolean];
  }[];
  ablation_note: string;
  cost: { n: number; heap: Record<string, number>; merge_sort: Record<string, number> };
}

export interface MatchWalkthrough {
  kind: "seeker" | "company";
  subject: Record<string, string | number | null>;
  k: number;
  chosen: { id: number; label: string | null } | null;
  result: { id: number; label: string; score: number }[];
  stages: Stage[];
  comparison: Comparison | null;
}

export interface DuplicateWalkthrough {
  kind: "duplicates";
  subject: { a: string; b: string; similarity: number; group: string[] };
  stages: Stage[];
}

export interface DuplicateOption {
  signature: string;
  label: string;
  detail: string;
}

export interface CycleCheck {
  before: string;
  after: string;
  creates_cycle: boolean;
  cycle: string[] | null;
  events: StageEvent[];
}
