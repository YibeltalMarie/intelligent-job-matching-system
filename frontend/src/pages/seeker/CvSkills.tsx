import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { seeker, type Correction, type SkillRef } from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { Icon } from "../../components/icons";
import { Badge, Button, Callout, Card, ErrorCallout, Loading, PageHeader, SkillPicker, fmtDate, useAsync, useToast, years } from "../../components/ui";

export default function CvSkills() {
  const { data, error, loading, reload } = useAsync(seeker.cv, []);
  const { refresh } = useAuth();
  const [params] = useSearchParams();
  const [corrections, setCorrections] = useState<Correction[]>([]);
  const [uploadError, setUploadError] = useState<unknown>(null);
  const [uploading, setUploading] = useState(false);
  const [over, setOver] = useState(false);
  const [skills, setSkills] = useState<SkillRef[]>([]);
  const [saving, setSaving] = useState(false);
  const [showCv, setShowCv] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const toast = useToast();

  useEffect(() => {
    if (data) setSkills(data.skills);
  }, [data]);

  const upload = async (file: File | undefined) => {
    if (!file) return;
    setUploading(true);
    setUploadError(null);
    try {
      const result = await seeker.uploadCv(file);
      setCorrections(result.corrections);
      toast(`CV read: ${result.profile.skills.length} skills found`);
      reload();
      void refresh();
    } catch (e) {
      setUploadError(e);
    } finally {
      setUploading(false);
      if (input.current) input.current.value = "";
    }
  };

  const changed = data && (skills.length !== data.skills.length || skills.some((s, i) => s.id !== data.skills[i]?.id));
  const save = async () => {
    setSaving(true);
    try {
      const r = await seeker.setSkills(skills.map((s) => s.id));
      setSkills(r.skills);
      toast("Skills saved. Your matches are updated.");
      reload();
      void refresh();
    } catch (e) {
      toast((e as Error).message, true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeader title="CV and skills" description="Your active CV is what companies see when you apply, and what your matches are ranked against." />
      {params.get("welcome") && !data?.cv_text && (
        <div style={{ marginBottom: 16 }}>
          <Callout tone="success">Welcome. Upload your CV to get your first matched jobs.</Callout>
        </div>
      )}
      <ErrorCallout error={error} />
      {loading ? (
        <Loading />
      ) : (
        data && (
          <div className="split">
            <div className="stack">
              <Card title={data.cv_text ? "Active CV" : "Upload your CV"} subtitle={data.cv_text ? `${data.filename ?? "CV"} · uploaded ${fmtDate(data.updated_at, true)}` : "PDF, DOCX or TXT, up to 5 MB"}>
                <div className="stack">
                  <div
                    className={`dropzone ${over ? "over" : ""}`}
                    onClick={() => input.current?.click()}
                    onDragOver={(e) => {
                      e.preventDefault();
                      setOver(true);
                    }}
                    onDragLeave={() => setOver(false)}
                    onDrop={(e) => {
                      e.preventDefault();
                      setOver(false);
                      void upload(e.dataTransfer.files[0]);
                    }}
                    role="button"
                    tabIndex={0}
                  >
                    {uploading ? <span className="spinner" /> : <Icon name="upload" size={24} />}
                    <span className="strong">{uploading ? "Reading your CV…" : data.cv_text ? "Upload a new CV" : "Drop your CV here or click to choose"}</span>
                    <span className="t-small muted">The previous CV moves to your history. Applications you already sent keep their copy.</span>
                    <input ref={input} type="file" accept=".pdf,.docx,.txt,.md" hidden onChange={(e) => void upload(e.target.files?.[0])} />
                  </div>
                  <ErrorCallout error={uploadError} />
                  {corrections.length > 0 && (
                    <Callout>
                      We corrected likely typos:{" "}
                      {corrections.map((c, i) => (
                        <span key={i}>
                          {i > 0 && ", "}
                          <b>{c.found}</b> → {data.skills.find((k) => k.id === c.skill)?.name ?? c.matched}
                        </span>
                      ))}
                      . Check the skill list below.
                    </Callout>
                  )}
                  {data.cv_text && (
                    <div className="stack-8">
                      <button className="link-btn row" style={{ gap: 4 }} onClick={() => setShowCv((v) => !v)}>
                        <Icon name={showCv ? "eye-off" : "eye"} size={14} />
                        {showCv ? "Hide CV text" : "Show the text we read"}
                      </button>
                      {showCv && <div className="cv-box">{data.cv_text}</div>}
                    </div>
                  )}
                </div>
              </Card>
              <Card
                title="Skills"
                subtitle="Found in your CV. Remove anything wrong and add what we missed."
                actions={
                  changed && (
                    <div className="row">
                      <Button size="sm" variant="ghost" onClick={() => setSkills(data.skills)}>
                        Reset
                      </Button>
                      <Button size="sm" variant="primary" busy={saving} onClick={save}>
                        Save skills
                      </Button>
                    </div>
                  )
                }
              >
                {data.cv_text ? <SkillPicker value={skills} onChange={setSkills} placeholder="Search skills to add" /> : <p className="t-small muted">Upload a CV first.</p>}
              </Card>
            </div>
            <div className="stack">
              <Card title="Summary">
                <dl className="dl">
                  <dt>Skills</dt>
                  <dd>{data.skills.length}</dd>
                  <dt>Experience</dt>
                  <dd>{years(data.years_experience)}</dd>
                </dl>
                <p className="t-caption muted" style={{ marginTop: 12 }}>
                  Skills are found with Aho-Corasick over the skill dictionary, and misspellings with edit distance. You can change your years of experience in Settings.
                </p>
              </Card>
              <Card title="CV history">
                {data.history.length === 0 ? (
                  <p className="t-small muted">No earlier CVs.</p>
                ) : (
                  <div className="stack-12">
                    {data.history.map((h) => (
                      <div key={h.id} className="row" style={{ alignItems: "flex-start" }}>
                        <Icon name="file" size={16} className="muted" />
                        <div style={{ flex: 1, minWidth: 0 }}>
                          <div className="t-small strong truncate">{h.filename ?? "CV"}</div>
                          <div className="t-caption muted">
                            {fmtDate(h.created_at)} · {h.skills.length} skills
                          </div>
                        </div>
                        <Badge>Earlier</Badge>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          </div>
        )
      )}
    </>
  );
}
