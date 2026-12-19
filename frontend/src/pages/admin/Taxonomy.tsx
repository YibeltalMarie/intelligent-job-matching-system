import { useMemo, useState } from "react";
import { admin, type CycleCheck } from "../../api";
import { StepPlayer } from "../../lab/StepPlayer";
import { Icon } from "../../components/icons";
import { Badge, Button, Callout, Card, ErrorCallout, Field, Loading, Modal, PageHeader, Segmented, fmtDate, label, useAsync, useToast } from "../../components/ui";

type Op = "add_skill" | "add_alias" | "add_related" | "add_prerequisite";

export default function Taxonomy() {
  const { data, error, loading, reload } = useAsync(admin.taxonomy, []);
  const [q, setQ] = useState("");
  const [op, setOp] = useState<Op>("add_skill");
  const [form, setForm] = useState<Record<string, string>>({ category: "other", weight: "1" });
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<unknown>(null);
  const [check, setCheck] = useState<CycleCheck | null>(null);
  const [checking, setChecking] = useState(false);
  const toast = useToast();

  const runCheck = async () => {
    if (!form.before || !form.after) return;
    setChecking(true);
    try {
      setCheck(await admin.cycleCheck(form.before, form.after));
    } catch (e) {
      setFormError(e);
    } finally {
      setChecking(false);
    }
  };

  const skills = data?.skills ?? [];
  const names = useMemo(() => Object.fromEntries(skills.map((s) => [s.id, s.name])), [skills]);
  const categories = useMemo(() => [...new Set(skills.map((s) => s.category))].sort(), [skills]);
  const shown = skills.filter((s) => !q || s.name.toLowerCase().includes(q.toLowerCase()) || s.aliases.some((a) => a.toLowerCase().includes(q.toLowerCase())));
  const related = (id: string) => (data?.related ?? []).filter(([a, b]) => a === id || b === id).map(([a, b, w]) => ({ other: a === id ? b : a, w }));
  const prereqs = (id: string) => (data?.prerequisites ?? []).filter(([, b]) => b === id).map(([a]) => a);

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [k]: e.target.value });
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setFormError(null);
    const payload: Record<Op, Record<string, unknown>> = {
      add_skill: { name: form.name, category: form.category, aliases: (form.aliases ?? "").split(",").map((a) => a.trim()).filter(Boolean) },
      add_alias: { skill_id: form.skill, alias: form.alias },
      add_related: { a: form.a, b: form.b, weight: Number(form.weight) },
      add_prerequisite: { before: form.before, after: form.after },
    };
    try {
      const r = await admin.editTaxonomy(op, payload[op]);
      toast(`Saved. ${r.skills} skills, ${r.related_edges} related links, ${r.prerequisite_edges} prerequisites.`);
      setForm({ category: "other", weight: "1" });
      reload();
    } catch (err) {
      setFormError(err);
      if (op === "add_prerequisite" && String((err as Error).message).includes("cycle")) void runCheck();
    } finally {
      setBusy(false);
    }
  };

  const skillSelect = (key: string, text: string) => (
    <Field label={text}>
      <select className="select" required value={form[key] ?? ""} onChange={set(key)}>
        <option value="" disabled>
          Choose a skill
        </option>
        {[...skills].sort((a, b) => a.name.localeCompare(b.name)).map((s) => (
          <option key={s.id} value={s.id}>
            {s.name}
          </option>
        ))}
      </select>
    </Field>
  );

  return (
    <>
      <PageHeader
        title="Skill taxonomy"
        description="Skills, the spellings that mean the same skill, related skills (the Dijkstra graph) and prerequisites (the topological sort graph). Every edit rebuilds and checks the whole taxonomy."
      />
      <ErrorCallout error={error} />
      {loading || !data ? (
        <Loading />
      ) : (
        <div className="split">
          <Card flush>
            <div className="card-header">
              <div className="input-icon" style={{ flex: 1 }}>
                <Icon name="search" size={16} />
                <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder={`Search ${skills.length} skills or aliases`} />
              </div>
            </div>
            <div className="table-wrap" style={{ maxHeight: 640, overflowY: "auto" }}>
              <table className="table">
                <thead>
                  <tr>
                    <th>Skill</th>
                    <th>Aliases</th>
                    <th>Related</th>
                    <th>Needs first</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.map((s) => (
                    <tr key={s.id}>
                      <td>
                        <div className="strong">{s.name}</div>
                        <div className="t-caption muted">{s.category}</div>
                      </td>
                      <td className="t-small secondary" style={{ maxWidth: 200 }}>
                        {s.aliases.join(", ") || "–"}
                      </td>
                      <td style={{ maxWidth: 260 }}>
                        <div className="chips">
                          {related(s.id).map((r) => (
                            <Badge key={r.other}>
                              {names[r.other]} <span className="muted">{r.w}</span>
                            </Badge>
                          ))}
                        </div>
                      </td>
                      <td>
                        <div className="chips">
                          {prereqs(s.id).map((p) => (
                            <Badge key={p} tone="highlight">
                              {names[p]}
                            </Badge>
                          ))}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
          <div className="stack">
            <Card title="Edit">
              <form className="stack" onSubmit={submit}>
                <Segmented
                  value={op}
                  onChange={(v) => {
                    setOp(v);
                    setFormError(null);
                  }}
                  options={[
                    { value: "add_skill", label: "Skill" },
                    { value: "add_alias", label: "Alias" },
                    { value: "add_related", label: "Related" },
                    { value: "add_prerequisite", label: "Prereq" },
                  ]}
                />
                {op === "add_skill" && (
                  <>
                    <Field label="Skill name">
                      <input className="input" required value={form.name ?? ""} onChange={set("name")} placeholder="Odoo" />
                    </Field>
                    <Field label="Category">
                      <select className="select" value={form.category} onChange={set("category")}>
                        {[...new Set([...categories, "other"])].map((c) => (
                          <option key={c} value={c}>
                            {label(c)}
                          </option>
                        ))}
                      </select>
                    </Field>
                    <Field label="Aliases" help="Comma separated other spellings">
                      <input className="input" value={form.aliases ?? ""} onChange={set("aliases")} placeholder="odoo erp" />
                    </Field>
                  </>
                )}
                {op === "add_alias" && (
                  <>
                    {skillSelect("skill", "Skill")}
                    <Field label="Alias" help="Must not already belong to another skill">
                      <input className="input" required value={form.alias ?? ""} onChange={set("alias")} />
                    </Field>
                  </>
                )}
                {op === "add_related" && (
                  <>
                    {skillSelect("a", "Skill")}
                    {skillSelect("b", "Related to")}
                    <Field label="Distance" help="Smaller means closer. 1 is a close neighbour.">
                      <input className="input" type="number" min={0.1} max={10} step={0.1} value={form.weight} onChange={set("weight")} />
                    </Field>
                  </>
                )}
                {op === "add_prerequisite" && (
                  <>
                    {skillSelect("before", "Learn first")}
                    {skillSelect("after", "Before this skill")}
                    <p className="t-caption muted">Rejected if it would create a cycle. A depth first search checks it before saving.</p>
                    <Button type="button" icon="graph" busy={checking} disabled={!form.before || !form.after} onClick={runCheck}>
                      Check with DFS
                    </Button>
                  </>
                )}
                <ErrorCallout error={formError} />
                <Button variant="primary" type="submit" busy={busy}>
                  Save edit
                </Button>
              </form>
            </Card>
            <Card title="Recent edits">
              {data.changes.length === 0 ? (
                <p className="t-small muted">No edits yet. The base taxonomy comes from skills.json.</p>
              ) : (
                <div className="stack-8">
                  {data.changes.slice(0, 10).map((c) => (
                    <div key={c.id} className="row-between t-small">
                      <span>
                        <Badge tone="brand">{label(c.op)}</Badge>{" "}
                        <span className="secondary">{Object.values(c.payload).filter((v) => typeof v === "string").join(" → ")}</span>
                      </span>
                      <span className="muted nowrap">{fmtDate(c.created_at)}</span>
                    </div>
                  ))}
                </div>
              )}
            </Card>
            <Callout>Edits are stored as a change log and replayed over skills.json at startup. The original file never changes.</Callout>
          </div>
        </div>
      )}
      {check && (
        <Modal
          width={1040}
          title={check.creates_cycle ? "This prerequisite would create a cycle" : "This prerequisite is safe"}
          description={
            check.creates_cycle
              ? `Depth first search found the loop ${check.cycle?.join(" → ")}. A learning path could never start, so the edit is refused.`
              : "Depth first search found no path back to the new edge's start, so the prerequisites stay acyclic."
          }
          onClose={() => setCheck(null)}
        >
          <StepPlayer events={check.events} side={false} />
        </Modal>
      )}
    </>
  );
}
