import { FormEvent, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Alert, Hour, Machine, Reading, api } from "./api";
import { Analytics, Database, Operations } from "./panels";
import "./style.css";

function Login({ onToken }: { onToken: (t: string) => void }) {
  const [error, setError] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    try { onToken((await api<{ token: string }>("/api/auth/login", undefined, data)).token); }
    catch { setError("Sign in failed"); }
  }
  return (
    <form className="login" onSubmit={submit}>
      <h1>SENTRIX</h1>
      <input name="email" type="email" placeholder="Email" required />
      <input name="password" type="password" placeholder="Password" required />
      <button>Sign in</button>
      {error && <p className="bad">{error}</p>}
    </form>
  );
}

function Chart({ data, field }: { data: Reading[]; field: "temperature" | "vibration" | "pressure" | "humidity" | "power" | "speed" | "health" }) {
  const values = data.map((d) => d[field]);
  const min = values.length ? Math.min(...values) : 0;
  const span = (values.length ? Math.max(...values) - min : 0) || 1;
  const points = values.map((v, i) => `${(i / Math.max(values.length - 1, 1)) * 300},${77 - ((v - min) / span) * 74}`);
  return (
    <figure>
      <figcaption>{field}: {values.at(-1) ?? "–"}</figcaption>
      <svg viewBox="0 0 300 80" role="img" aria-label={field}><polyline points={points.join(" ")} /></svg>
    </figure>
  );
}

function Dashboard({ token, onExpired }: { token: string; onExpired: () => void }) {
  const [machines, setMachines] = useState<Machine[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [etl, setEtl] = useState<Record<string, number>>({});
  const [selected, setSelected] = useState(1);
  const [history, setHistory] = useState<Reading[]>([]);
  const [hourly, setHourly] = useState<Hour[]>([]);
  const [factory, setFactory] = useState("");
  const [page, setPage] = useState("Machines");

  async function load() {
    try {
      const [m, a, e, h, t] = await Promise.all([
        api<Machine[]>("/api/machines", token), api<Alert[]>("/api/alerts", token),
        api<Record<string, number>>("/api/etl/status", token),
        api<Reading[]>(`/api/machines/${selected}/readings`, token),
        api<Hour[]>(`/api/machines/${selected}/trends`, token)]);
      setMachines(m); setAlerts(a); setEtl(e); setHistory(h); setHourly(t);
    } catch (err) {
      if ((err as Error).message === "401") onExpired();
    }
  }
  useEffect(() => {
    load();
    const timer = setInterval(load, 2000);
    return () => clearInterval(timer);
  }, [selected]);

  const warning = machines.filter((m) => m.health !== null && m.health < 80).length;
  const online = machines.filter((m) => m.ts && Date.now() - Date.parse(m.ts) < 30000).length;
  const critical = machines.filter((m) => m.health !== null && m.health < 50).length;
  return (
    <main>
      <h1>SENTRIX</h1>
      <nav>{["Machines", "Analytics", "Operations", "Database"].map((p) => (
        <button key={p} onClick={() => setPage(p)} className={p === page ? "on" : ""}>{p}</button>))}</nav>
      {page === "Analytics" && <Analytics token={token} />}
      {page === "Operations" && <Operations token={token} machines={machines} />}
      {page === "Database" && <Database token={token} />}
      {page === "Machines" && <>
      <select value={factory} onChange={(e) => setFactory(e.target.value)} aria-label="Factory">
        <option value="">All factories</option>
        {[...new Set(machines.map((m) => m.factory))].map((f) => <option key={f}>{f}</option>)}
      </select>
      <div className="cards">
        <div><b>{online}/{machines.length}</b>machines online</div>
        <div><b>{warning}</b>need attention ({critical} critical)</div>
        <div><b>{etl.processed ?? 0}</b>readings processed</div>
        <div><b>{etl.failed ?? 0}</b>rejected ({etl.pending ?? 0} pending)</div>
      </div>
      <table>
        <thead><tr><th>Machine</th><th>Factory</th><th>Temp</th><th>Vibration</th><th>Pressure</th><th>Humidity</th><th>Power</th><th>Speed</th><th>Health</th></tr></thead>
        <tbody>{machines.filter((m) => !factory || m.factory === factory).map((m) => (
          <tr key={m.id} onClick={() => setSelected(m.id)} className={m.id === selected ? "on" : ""}>
            <td><button onClick={() => setSelected(m.id)}>{m.name}</button></td><td>{m.factory}</td>
            <td>{m.temperature ?? "–"}</td><td>{m.vibration ?? "–"}</td><td>{m.pressure ?? "–"}</td>
            <td>{m.humidity ?? "–"}</td><td>{m.power ?? "–"}</td><td>{m.speed ?? "–"}</td>
            <td className={m.health !== null && m.health < 80 ? "bad" : ""}>{m.health ?? "–"}</td>
          </tr>))}</tbody>
      </table>
      <h2>Machine {selected} trends</h2>
      <Chart data={history} field="temperature" />
      <Chart data={history} field="vibration" />
      {(["pressure", "humidity", "power", "speed", "health"] as const).map((f) => (
        <Chart key={f} data={history} field={f} />))}
      <h2>Machine {selected} hourly history (UTC)</h2>
      <table><thead><tr><th>Hour</th><th>Average temp</th><th>Average vibration</th><th>Average health</th></tr></thead>
        <tbody>{hourly.map((h) => (<tr key={h.hour}><td>{h.hour.replace("T", " ")}:00</td>
          <td>{h.temperature.toFixed(1)}</td><td>{h.vibration.toFixed(2)}</td><td>{h.health.toFixed(1)}</td></tr>))}</tbody></table>
      <h2>Alerts</h2>
      <ul>{alerts.map((a) => (
        <li key={a.id}>{a.name}: {a.message}{" "}
          {a.acknowledged ? "(acknowledged)" : (
            <button onClick={async () => { await api(`/api/alerts/${a.id}/ack`, token, {}); load(); }}>Acknowledge</button>)}
        </li>))}</ul>
      </>}
    </main>
  );
}

function App() {
  const [token, setToken] = useState("");
  return token ? <Dashboard token={token} onExpired={() => setToken("")} /> : <Login onToken={setToken} />;
}

createRoot(document.getElementById("root")!).render(<App />);
