import { FormEvent, useEffect, useState } from "react";
import { Machine, api } from "./api";

type Summary = { factories: { factory: string; machines: number; avg_health: number | null; anomalies: number }[];
  risk: { name: string; factory: string; risk: number; tickets: number }[] };
type Ticket = { id: number; name: string; description: string; status: string; created_by: string; repair_note: string | null };
type Run = { id: number; started_at: string; processed: number; duplicate: number; failed: number };

type Ops = { abnormalities: Record<string, number>; machines: { name: string; department: string;
  tickets: number; failure_probability: number | null; downtime_minutes: number; utilisation: number | null }[] };

function OperationsReport({ token }: { token: string }) {
  const [data, setData] = useState<Ops>();
  useEffect(() => { api<Ops>("/api/operations", token).then(setData).catch(() => undefined); }, [token]);
  if (!data) return null;
  return (<>
    <h2>Equipment (latest 500 readings)</h2>
    <p>Failure probability comes from a model trained on synthetic data.</p>
    <table><thead><tr><th>Machine</th><th>Department</th><th>Utilisation %</th><th>Downtime min</th><th>Tickets</th><th>Failure %</th></tr></thead>
      <tbody>{data.machines.map((m) => (<tr key={m.name}><td>{m.name}</td><td>{m.department}</td>
        <td>{m.utilisation ?? "–"}</td><td>{m.downtime_minutes}</td><td>{m.tickets}</td><td>{m.failure_probability ?? "–"}</td></tr>))}</tbody></table>
    <h2>Abnormal readings by type</h2>
    <ul>{Object.entries(data.abnormalities).map(([k, v]) => <li key={k}>{k.replace("_", " ")}: {v}</li>)}</ul>
  </>);
}

type Timing = { label: string; milliseconds: number; plan: string };

export function Database({ token }: { token: string }) {
  const [data, setData] = useState<Timing[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Timing[]>("/api/db/performance", token).then(setData).catch(() => setError("Admins only"));
  }, [token]);
  return (<>
    <h2>Query performance: machine history</h2>
    <p role="status">{error}</p>
    <table><thead><tr><th>Case</th><th>Average ms (20 runs)</th><th>Query plan</th></tr></thead>
      <tbody>{data.map((t) => (<tr key={t.label}><td>{t.label}</td><td>{t.milliseconds}</td><td>{t.plan}</td></tr>))}</tbody></table>
  </>);
}

export function Analytics({ token }: { token: string }) {
  const [data, setData] = useState<Summary>();
  useEffect(() => { api<Summary>("/api/analytics", token).then(setData).catch(() => undefined); }, [token]);
  if (!data) return <p>Loading…</p>;
  return (<>
    <OperationsReport token={token} />
    <h2>Factory performance</h2>
    <table><thead><tr><th>Factory</th><th>Machines</th><th>Average health</th><th>Anomalies</th></tr></thead>
      <tbody>{data.factories.map((f) => (<tr key={f.factory}><td>{f.factory}</td><td>{f.machines}</td>
        <td>{f.avg_health ?? "–"}</td><td>{f.anomalies}</td></tr>))}</tbody></table>
    <h2>Failure risk (rule-based score)</h2>
    <table><thead><tr><th>Machine</th><th>Factory</th><th>Risk</th><th>Tickets</th></tr></thead>
      <tbody>{data.risk.map((r) => (<tr key={r.name}><td>{r.name}</td><td>{r.factory}</td>
        <td><meter min={0} max={100} low={30} high={60} optimum={0} value={r.risk} /> {r.risk}</td><td>{r.tickets}</td></tr>))}</tbody></table>
  </>);
}

export function Operations({ token, machines }: { token: string; machines: Machine[] }) {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [runs, setRuns] = useState<Run[]>([]);
  const [message, setMessage] = useState("");

  async function load() {
    setTickets(await api<Ticket[]>("/api/maintenance", token));
    setRuns(await api<Run[]>("/api/etl/runs?size=10", token));
  }
  useEffect(() => { load().catch(() => setMessage("Could not load")); }, [token]);

  async function send(e: FormEvent<HTMLFormElement>, path: string) {
    e.preventDefault();
    const form = e.currentTarget;
    const data: Record<string, unknown> = Object.fromEntries(new FormData(form));
    if (data.machine_id) data.machine_id = Number(data.machine_id);
    try { await api(path, token, data); form.reset(); setMessage("Saved"); await load(); }
    catch (err) { setMessage((err as Error).message === "403" ? "Admins only" : "Could not save"); }
  }

  return (<>
    <p role="status">{message}</p>
    <h2>Maintenance</h2>
    <form className="row" onSubmit={(e) => send(e, "/api/maintenance")}>
      <select name="machine_id">{machines.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select>
      <input name="description" placeholder="Work needed or done" required />
      <button>Add ticket</button>
    </form>
    <ul>{tickets.map((t) => (<li key={t.id}>{t.name}: {t.description} ({t.status}, {t.created_by}){t.repair_note && ` · Repair: ${t.repair_note}`}{" "}
      {t.status === "open" && <form className="row" onSubmit={(e) => send(e, `/api/maintenance/${t.id}/close`)}>
        <input name="note" placeholder="Repair note" aria-label="Repair note" />
        <button>Close</button></form>}
    </li>))}</ul>
    <h2>ETL runs</h2>
    <table><thead><tr><th>Started</th><th>Processed</th><th>Duplicate</th><th>Failed</th></tr></thead>
      <tbody>{runs.map((r) => (<tr key={r.id}><td>{r.started_at}</td><td>{r.processed}</td><td>{r.duplicate}</td><td>{r.failed}</td></tr>))}</tbody></table>
    <h2>Add machine (admin)</h2>
    <form className="row" onSubmit={(e) => send(e, "/api/machines")}>
      <input name="name" placeholder="Name" required /><input name="factory" placeholder="Factory" required />
      <input name="department" placeholder="Department" /><button>Add</button>
    </form>
    <h2>Add user (admin)</h2>
    <form className="row" onSubmit={(e) => send(e, "/api/users")}>
      <input name="email" type="email" placeholder="Email" required />
      <input name="password" type="password" minLength={8} placeholder="Password" required />
      <select name="role"><option>engineer</option><option>admin</option></select><button>Add</button>
    </form>
  </>);
}
