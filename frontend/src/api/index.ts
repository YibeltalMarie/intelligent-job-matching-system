// Endpoints grouped by role. Each function maps to one backend route.

import { del, get, patch, post, put, request } from "./client";
import type * as T from "./types";

export * from "./types";
export { ApiError, tokenStore } from "./client";

type JobInput = {
  title: string;
  description: string;
  required_skills?: string[] | null;
  preferred_skills?: string[];
  min_years?: number | null;
  location?: string | null;
  remote?: boolean;
  employment_type?: T.EmploymentType;
  openings?: number;
  top_k?: number;
  closing_date?: string | null;
};

export const auth = {
  login: (email: string, password: string) => post<T.Session>("/api/auth/login", { email, password }),
  registerSeeker: (b: { name: string; email: string; password: string; location?: string }) =>
    post<T.Session>("/api/auth/register/seeker", b),
  registerCompany: (b: { company_name: string; email: string; password: string; website?: string; location?: string }) =>
    post<T.Session>("/api/auth/register/company", b),
  me: () => get<T.Account>("/api/me"),
  changePassword: (current_password: string, new_password: string) =>
    post<void>("/api/me/password", { current_password, new_password }),
  notifications: () => get<T.Notification[]>("/api/me/notifications"),
  markRead: () => post<void>("/api/me/notifications/read"),
};

export const shared = {
  skills: () => get<{ id: string; name: string; category: string }[]>("/api/skills"),
  extract: (text: string) =>
    post<{ skills: T.SkillRef[]; corrections: T.Correction[]; years_experience: number }>("/api/skills/extract", { text }),
};

export const seeker = {
  profile: () => get<T.SeekerProfile>("/api/seeker/profile"),
  updateProfile: (b: Partial<Omit<T.SeekerProfile, "skills">>) => patch<T.SeekerProfile>("/api/seeker/profile", b),
  deleteAccount: () => del<void>("/api/seeker/account"),
  uploadCv: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ profile: T.SeekerProfile; corrections: T.Correction[] }>("/api/seeker/cv", { method: "POST", body: form });
  },
  cv: () => get<T.CvInfo>("/api/seeker/cv"),
  setSkills: (skills: string[]) => put<{ skills: T.SkillRef[] }>("/api/seeker/cv/skills", { skills }),
  matches: (p: { k?: number; location?: string; remote?: boolean; employment_type?: string }) =>
    get<T.SeekerMatches>("/api/seeker/matches", p),
  job: (id: number) => get<T.SeekerJobDetail>(`/api/seeker/jobs/${id}`),
  apply: (id: number, cover_note?: string) => post<T.SeekerApplication>(`/api/seeker/jobs/${id}/apply`, { cover_note }),
  applications: () => get<T.SeekerApplication[]>("/api/seeker/applications"),
  withdraw: (id: number) => post<T.SeekerApplication>(`/api/seeker/applications/${id}/withdraw`),
  contacts: () => get<T.SeekerContact[]>("/api/seeker/contact-requests"),
  respond: (id: number, accept: boolean) =>
    post<T.SeekerContact>(`/api/seeker/contact-requests/${id}/${accept ? "accept" : "decline"}`),
};

export const company = {
  profile: () => get<T.CompanyProfile>("/api/company/profile"),
  updateProfile: (b: Partial<T.CompanyProfile>) => patch<T.CompanyProfile>("/api/company/profile", b),
  overview: () => get<T.CompanyOverview>("/api/company/overview"),
  jobs: (status?: string) => get<T.Job[]>("/api/company/jobs", { status }),
  job: (id: number) => get<T.Job>(`/api/company/jobs/${id}`),
  createJob: (b: JobInput, publish: boolean) => post<T.Job>(`/api/company/jobs?publish=${publish}`, b),
  updateJob: (id: number, b: Partial<JobInput>) => patch<T.Job>(`/api/company/jobs/${id}`, b),
  publish: (id: number) => post<T.Job>(`/api/company/jobs/${id}/publish`),
  close: (id: number) => post<T.Job>(`/api/company/jobs/${id}/close`),
  deleteJob: (id: number) => del<void>(`/api/company/jobs/${id}`),
  applicants: (id: number, p: { k?: number; all?: boolean; include_closed?: boolean }) =>
    get<T.ApplicantRanking>(`/api/company/jobs/${id}/applicants`, p),
  application: (id: number) => get<T.ApplicationDetail>(`/api/company/applications/${id}`),
  setStatus: (id: number, status: T.AppStatus) =>
    post<{ id: number; status: T.AppStatus; next_statuses: T.AppStatus[] }>(`/api/company/applications/${id}/status`, { status }),
  addNote: (id: number, text: string) =>
    post<{ id: number; text: string; created_at: string }>(`/api/company/applications/${id}/notes`, { text }),
  suggested: (id: number, k?: number) => get<T.SuggestedList>(`/api/company/jobs/${id}/suggested`, { k }),
  contact: (id: number, anon_id: string, message: string) =>
    post<{ id: number; status: T.ContactStatus }>(`/api/company/jobs/${id}/contact`, { anon_id, message }),
  contacts: () => get<T.CompanyContact[]>("/api/company/contact-requests"),
  invite: (id: number) => post<{ id: number; invited: boolean }>(`/api/company/contact-requests/${id}/invite`),
  candidate: (id: number) => get<T.SeekerProfile>(`/api/company/candidates/${id}`),
};

export const admin = {
  overview: () => get<T.AdminOverview>("/api/admin/overview"),
  companies: (status?: string) => get<T.AdminCompany[]>("/api/admin/companies", { status }),
  verify: (id: number) => post<T.CompanyProfile>(`/api/admin/companies/${id}/verify`),
  reject: (id: number) => post<T.CompanyProfile>(`/api/admin/companies/${id}/reject`),
  users: (p: { role?: string; q?: string; suspended?: boolean; offset?: number; limit?: number }) =>
    get<T.Page<T.AdminUser>>("/api/admin/users", p),
  suspend: (id: number) => post<T.AdminUser>(`/api/admin/users/${id}/suspend`),
  restore: (id: number) => post<T.AdminUser>(`/api/admin/users/${id}/restore`),
  seeker: (id: number) =>
    get<T.SeekerProfile & { user_id: number; applications: { id: number; status: T.AppStatus; job_id: number; job: string; company: string }[] }>(
      `/api/admin/seekers/${id}`,
    ),
  jobs: (p: { status?: string; q?: string; offset?: number; limit?: number }) => get<T.Page<T.Job>>("/api/admin/jobs", p),
  applications: (p: { status?: string; offset?: number; limit?: number }) =>
    get<T.Page<T.AdminApplication>>("/api/admin/applications", p),
  duplicates: (threshold: number) =>
    get<{ threshold: number; window: number; groups: T.DuplicateGroup[]; dismissed: number }>("/api/admin/duplicates", { threshold }),
  dismiss: (signature: string) => post<{ signature: string }>("/api/admin/duplicates/dismiss", { signature }),
  taxonomy: () => get<T.Taxonomy>("/api/admin/taxonomy"),
  editTaxonomy: (op: string, payload: Record<string, unknown>) =>
    post<{ skills: number; related_edges: number; prerequisite_edges: number }>("/api/admin/taxonomy", { op, payload }),
  seed: (b: { candidates: number; vacancies: number; reset: boolean }) => post<T.SeedSummary>("/api/admin/seed", b),
  cycleCheck: (before: string, after: string) => post<T.CycleCheck>("/api/admin/taxonomy/cycle-check", { before, after }),
  audit: (p: { action?: string; offset?: number; limit?: number }) => get<T.Page<T.AuditEntry>>("/api/admin/audit", p),
};

export const lab = {
  algorithms: () => get<T.LabAlgorithm[]>("/api/lab/algorithms"),
  run: (id: string, input: unknown) => post<T.LabRun>(`/api/lab/run/${id}`, { input }),
  datasetExample: (id: string) => get<Record<string, unknown>>(`/api/lab/examples/${id}`),
  matchingScenario: (b: { threshold: number; max_vacancies: number; max_candidates: number }) =>
    post<T.MatchingScenario>("/api/lab/scenarios/matching", b),
  teamScenario: (required_skills: string[]) => post<T.TeamScenario>("/api/lab/scenarios/team", { required_skills }),
  walkthroughOptions: (kind: "seeker" | "company", q?: string) =>
    get<T.WalkthroughOption[]>("/api/lab/walkthrough/options", { kind, q }),
  seekerWalkthrough: (candidate_id: number, k: number, job_id?: number | null) =>
    post<T.MatchWalkthrough>("/api/lab/walkthrough/seeker", { candidate_id, k, job_id: job_id ?? null }),
  companyWalkthrough: (job_id: number, k?: number | null, application_id?: number | null) =>
    post<T.MatchWalkthrough>("/api/lab/walkthrough/company", { job_id, k: k ?? null, application_id: application_id ?? null }),
  duplicateGroups: () => get<T.DuplicateOption[]>("/api/lab/walkthrough/duplicates"),
  duplicateWalkthrough: (signature: string) => post<T.DuplicateWalkthrough>("/api/lab/walkthrough/duplicates", { signature }),
  experiments: () => get<T.Experiment[]>("/api/benchmarks/experiments"),
  runBenchmark: (experiment: string, sizes: number[], repeats: number) =>
    post<T.BenchmarkResult>("/api/benchmarks/run", { experiment, sizes, repeats }),
};
