import AsyncStorage from "@react-native-async-storage/async-storage";
import { useEffect, useState } from "react";
import { Button, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";

type Reading = { ts: string; temperature: number; vibration: number };
type Alert = { id: number; machine_id: number; message: string; acknowledged: number };
type Pending = { id: number; note: string };
type Call = (path: string, body?: unknown) => Promise<any>;

/** Send acknowledgements that were saved while offline. */
export async function flush(call: Call) {
  const queue: Pending[] = JSON.parse((await AsyncStorage.getItem("queue")) ?? "[]");
  while (queue.length) {
    await call(`/api/alerts/${queue[0].id}/ack`, { note: queue[0].note });
    queue.shift();
    await AsyncStorage.setItem("queue", JSON.stringify(queue));
  }
}

function Bars({ label, values }: { label: string; values: number[] }) {
  const max = Math.max(...values, 1);
  return (
    <View>
      <Text>{label} (max {max})</Text>
      <View style={styles.chart}>
        {values.map((v, i) => <View key={i} style={[styles.bar, { height: (Math.max(v, 0) / max) * 80 }]} />)}
      </View>
    </View>
  );
}

export default function Detail({ id, name, call, onBack }: { id: number; name: string; call: Call; onBack: () => void }) {
  const [history, setHistory] = useState<Reading[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [note, setNote] = useState("");
  const [status, setStatus] = useState("");

  async function load() {
    const key = `machine-${id}`;
    try {
      await flush(call);
      const data = { history: await call(`/api/machines/${id}/readings?limit=40`),
        alerts: (await call("/api/alerts")).filter((a: Alert) => a.machine_id === id) };
      await AsyncStorage.setItem(key, JSON.stringify(data));
      setHistory(data.history); setAlerts(data.alerts); setStatus("");
    } catch {
      const saved = await AsyncStorage.getItem(key);
      if (saved) { const data = JSON.parse(saved); setHistory(data.history); setAlerts(data.alerts); }
      setStatus("Offline: showing saved data");
    }
  }
  useEffect(() => { load(); }, [id]);

  async function acknowledge(alertId: number) {
    const queue: Pending[] = JSON.parse((await AsyncStorage.getItem("queue")) ?? "[]");
    await AsyncStorage.setItem("queue", JSON.stringify([...queue, { id: alertId, note }]));
    setNote("");
    setAlerts((all) => all.map((a) => (a.id === alertId ? { ...a, acknowledged: 1 } : a)));
    try { await flush(call); setStatus("Saved"); } catch { setStatus("Saved on phone, will sync later"); }
  }

  return (
    <ScrollView contentContainerStyle={styles.body}>
      <Button title="Back" onPress={onBack} />
      <Text style={styles.title}>{name}</Text>
      <Text>{status}</Text>
      <Bars label="Temperature" values={history.map((r) => r.temperature)} />
      <Bars label="Vibration" values={history.map((r) => r.vibration)} />
      <TextInput style={styles.input} placeholder="Maintenance note" value={note} onChangeText={setNote} />
      {alerts.map((a) => (
        <View key={a.id}>
          <Text>{a.message}</Text>
          {a.acknowledged ? <Text>Acknowledged</Text> : <Button title="Acknowledge" onPress={() => acknowledge(a.id)} />}
        </View>))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  body: { gap: 12, paddingBottom: 40 },
  title: { fontSize: 20, fontWeight: "700" },
  chart: { flexDirection: "row", alignItems: "flex-end", height: 80, gap: 2 },
  bar: { flex: 1, backgroundColor: "#2451b7" },
  input: { borderWidth: 1, borderColor: "#bbb", borderRadius: 6, padding: 10 },
});
