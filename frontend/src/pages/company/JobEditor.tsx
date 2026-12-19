import { useEffect, useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { company, shared, type EmploymentType, type SkillRef } from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { Button, Callout, Card, ErrorCallout, Field, Loading, PageHeader, SkillPicker, useToast } from "../../components/ui";

interface Form {
  title: string;
  description: string;
  required: SkillRef[];
  preferred: SkillRef[];
  min_years: string;
  location: string;
  remote: boolean;
  employment_type: EmploymentType;
  openings: string;
  top_k: string;
  closing_date: string;
}

const EMPTY: Form = {
  title: "",
  description: "",
  required: [],
  preferred: [],
  min_years: "0",
  location: "",
  remote: false,
  employment_type: "full_time",
  openings: "1",
  top_k: "10",
  closing_date: "",
};

export default function JobEditor() {
  const params = useParams();
  const editing = params.id ? Number(params.id) : null;
  const { user } = useAuth();
  const verified = user?.company?.status === "verified";
  const navigate = useNavigate();
  const toast = useToast();
  const [form, setForm] = useState<Form>(EMPTY);
  const [loading, setLoading] = useState(!!editing);
  const [status, setStatus] = useState<string>("draft");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState<"draft" | "publish" | "save" | null>(null);
  const [suggesting, setSuggesting] = useState(false);

  useEffect(() => {
    if (!editing) return;
    company.job(editing).then(
      (j) => {
        setForm({
          title: j.title,
          description: j.description,
          required: j.required_skills,
          preferred: j.preferred_skills,
          min_years: String(j.min_years),
          location: j.location ?? "",
          remote: j.remote,
          employment_type: j.employment_type,
          openings: String(j.openings),
          top_k: String(j.top_k ?? 10),
          closing_date: j.closing_date ?? "",
        });
        setStatus(j.status);
        setLoading(false);
      },
      (e) => {
        setError(e);
        setLoading(false);
      },
    );
  }, [editing]);

  const set = <K extends keyof Form>(key: K, value: Form[K]) => setForm((f) => ({ ...f, [key]: value }));

  const suggest = async () => {
    setSuggesting(true);
    try {
      const r = await shared.extract(`${form.title}\n${form.description}`);
      const have = new Set(form.required.map((s) => s.id));
      const added = r.skills.filter((s) => !have.has(s.id) && !form.preferred.some((p) => p.id === s.id));
      set("required", [...form.required, ...added]);
      if (!form.min_years || form.min_years === "0") set("min_years", String(r.years_experience || 0));
      toast(added.length ? `Added ${added.length} skills from the description` : "No new skills found in the description");
    } catch (e) {
      toast((e as Error).message, true);
    } finally {
      setSuggesting(false);
    }
  };

  const payload = () => ({
    title: form.title,
    description: form.description,
    required_skills: form.required.length ? form.required.map((s) => s.id) : null,
    preferred_skills: form.preferred.map((s) => s.id),
    min_years: Number(form.min_years) || 0,
    location: form.location || null,
    remote: form.remote,
    employment_type: form.employment_type,
    openings: Number(form.openings) || 1,
    top_k: Number(form.top_k) || 10,
    closing_date: form.closing_date || null,
  });

  const submit = async (mode: "draft" | "publish" | "save", e?: FormEvent) => {
    e?.preventDefault();
    setBusy(mode);
    setError(null);
    try {
      const job = editing ? await company.updateJob(editing, payload()) : await company.createJob(payload(), mode === "publish");
      toast(mode === "publish" ? "Job published" : editing ? "Changes saved" : "Draft saved");
      navigate(`/company/jobs/${job.id}`);
    } catch (err) {
      setError(err);
      setBusy(null);
    }
  };

  if (loading) return <Loading rows={6} />;

  return (
    <>
      <PageHeader
        crumbs={[{ label: "Jobs", to: "/company/jobs" }, { label: editing ? "Edit" : "New job" }]}
        title={editing ? `Edit ${form.title || "job"}` : "Post a job"}
        description="Fill in the system format. Required skills drive the ranking, so pick them with care."
      />
      <form className="split" onSubmit={(e) => submit(editing ? "save" : "draft", e)}>
        <div className="stack">
          <ErrorCallout error={error} />
          <Card title="Role">
            <div className="stack">
              <Field label="Job title">
                <input className="input" required maxLength={200} value={form.title} onChange={(e) => set("title", e.target.value)} placeholder="Backend Engineer" />
              </Field>
              <Field label="Description" help="At least 20 characters. Describe the work, the team and what you expect.">
                <textarea className="textarea" required minLength={20} rows={10} value={form.description} onChange={(e) => set("description", e.target.value)} />
              </Field>
            </div>
          </Card>
          <Card
            title="Skills"
            subtitle="Pick from the skill taxonomy so matching can compare like with like."
            actions={
              <Button type="button" size="sm" icon="sparkles" busy={suggesting} disabled={form.description.length < 20} onClick={suggest}>
                Suggest from description
              </Button>
            }
          >
            <div className="stack">
              <Field label="Required skills" help="Coverage and skill gap are measured against these.">
                <SkillPicker value={form.required} onChange={(v) => set("required", v)} exclude={form.preferred.map((s) => s.id)} placeholder="Add a required skill" />
              </Field>
              <Field label="Preferred skills (nice to have)">
                <SkillPicker value={form.preferred} onChange={(v) => set("preferred", v)} tone="neutral" exclude={form.required.map((s) => s.id)} placeholder="Add a preferred skill" />
              </Field>
            </div>
          </Card>
        </div>
        <div className="stack">
          <Card title="Details">
            <div className="stack">
              <Field label="Minimum years of experience">
                <input className="input" type="number" min={0} max={45} step={0.5} value={form.min_years} onChange={(e) => set("min_years", e.target.value)} />
              </Field>
              <Field label="Location">
                <input className="input" value={form.location} onChange={(e) => set("location", e.target.value)} placeholder="Addis Ababa" />
              </Field>
              <label className="check">
                <input type="checkbox" checked={form.remote} onChange={(e) => set("remote", e.target.checked)} />
                Remote work possible
              </label>
              <Field label="Employment type">
                <select className="select" value={form.employment_type} onChange={(e) => set("employment_type", e.target.value as EmploymentType)}>
                  <option value="full_time">Full time</option>
                  <option value="part_time">Part time</option>
                  <option value="contract">Contract</option>
                  <option value="internship">Internship</option>
                </select>
              </Field>
              <div className="form-grid">
                <Field label="Openings">
                  <input className="input" type="number" min={1} max={100} value={form.openings} onChange={(e) => set("openings", e.target.value)} />
                </Field>
                <Field label="Top k to show" help="Applicants ranked">
                  <input className="input" type="number" min={1} max={100} value={form.top_k} onChange={(e) => set("top_k", e.target.value)} />
                </Field>
              </div>
              <Field label="Closing date" help="The job closes on its own after this date.">
                <input className="input" type="date" value={form.closing_date} onChange={(e) => set("closing_date", e.target.value)} />
              </Field>
            </div>
          </Card>
          <Card>
            <div className="stack-12">
              {editing ? (
                <Button variant="primary" type="submit" busy={busy === "save"} block>
                  Save changes
                </Button>
              ) : (
                <>
                  <Button variant="primary" type="button" icon="send" busy={busy === "publish"} disabled={!verified || !!busy} block onClick={() => submit("publish")}>
                    Publish now
                  </Button>
                  <Button type="submit" busy={busy === "draft"} block>
                    Save as draft
                  </Button>
                  {!verified && <Callout tone="warning">Publishing opens after an administrator verifies your company.</Callout>}
                </>
              )}
              {editing && status === "open" && <p className="t-caption muted">Changing required skills reranks the applicants. Their statuses stay as they are.</p>}
            </div>
          </Card>
        </div>
      </form>
    </>
  );
}
