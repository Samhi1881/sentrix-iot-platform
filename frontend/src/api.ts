const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:5000";

export type Machine = { id: number; name: string; factory: string; temperature: number | null;
  vibration: number | null; pressure: number | null; humidity: number | null;
  power: number | null; speed: number | null; department: string; ts: string | null; health: number | null; avg_health: number | null };
export type Reading = { ts: string; temperature: number; vibration: number; health: number;
  pressure: number; humidity: number; power: number; speed: number };
export type Hour = { hour: string; temperature: number; vibration: number; health: number };
export type Alert = { id: number; name: string; message: string; acknowledged: number };

export async function api<T>(path: string, token?: string, body?: unknown): Promise<T> {
  const res = await fetch(BASE + path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json", ...(token && { Authorization: `Bearer ${token}` }) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}
