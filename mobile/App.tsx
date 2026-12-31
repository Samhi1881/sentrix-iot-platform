import AsyncStorage from "@react-native-async-storage/async-storage";
import { useCallback, useEffect, useState } from "react";
import { Button, FlatList, Pressable, SafeAreaView, StyleSheet, Text, TextInput } from "react-native";
import Detail, { flush } from "./detail";
import { registerForPush } from "./push";

// Use your computer's LAN address, for example http://192.168.1.10:5000
const API = process.env.EXPO_PUBLIC_API_URL ?? "http://localhost:5000";

type Machine = { id: number; name: string; factory: string; temperature: number | null;
  vibration: number | null; health: number | null;
  humidity: number | null; power: number | null; speed: number | null };

export default function App() {
  const [token, setToken] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [machines, setMachines] = useState<Machine[]>([]);
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState<Machine>();

  const call = useCallback(async (path: string, body?: unknown) => {
    const res = await fetch(API + path, { method: body ? "POST" : "GET",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: body ? JSON.stringify(body) : undefined });
    if (res.status === 401) setToken("");
    if (!res.ok) throw new Error(String(res.status));
    return res.json();
  }, [token]);

  useEffect(() => { if (token) registerForPush(call); }, [token, call]);

  async function login() {
    try {
      const res = await fetch(`${API}/api/auth/login`, { method: "POST",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password }) });
      if (!res.ok) return setStatus("Sign in failed");
      setToken((await res.json()).token);
      setStatus("");
    } catch { setStatus("Cannot reach server"); }
  }

  const load = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/machines`, { headers: { Authorization: `Bearer ${token}` } });
      if (res.status === 401) return setToken("");
      if (!res.ok) throw new Error();
      const data: Machine[] = await res.json();
      setMachines(data);
      setStatus("Live");
      await flush(call);
      await AsyncStorage.setItem("machines", JSON.stringify(data));
    } catch {
      const cached = await AsyncStorage.getItem("machines");
      if (cached) setMachines(JSON.parse(cached));
      setStatus("Offline: showing saved data");
    }
  }, [token, call]);

  useEffect(() => {
    if (!token) return;
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [token, load]);

  if (!token) return (
    <SafeAreaView style={styles.screen}>
      <Text style={styles.title}>SENTRIX</Text>
      <TextInput style={styles.input} placeholder="Email" autoCapitalize="none" value={email} onChangeText={setEmail} />
      <TextInput style={styles.input} placeholder="Password" secureTextEntry value={password} onChangeText={setPassword} />
      <Button title="Sign in" onPress={login} />
      <Text>{status}</Text>
    </SafeAreaView>
  );

  if (selected) return (
    <SafeAreaView style={styles.screen}>
      <Detail id={selected.id} name={selected.name} call={call} onBack={() => setSelected(undefined)} />
    </SafeAreaView>
  );

  return (
    <SafeAreaView style={styles.screen}>
      <Text style={styles.title}>Machines</Text>
      <Text>{status}</Text>
      <FlatList data={machines} keyExtractor={(m) => String(m.id)} onRefresh={load} refreshing={false}
        renderItem={({ item }) => (
          <Pressable style={styles.card} onPress={() => setSelected(item)}>
            <Text style={styles.name}>{item.name} · {item.factory}</Text>
            <Text style={item.health !== null && item.health < 80 ? styles.bad : undefined}>
              Health {item.health ?? "–"} | {item.temperature ?? "–"} °C | vibration {item.vibration ?? "–"}
            </Text>
            <Text>Humidity {item.humidity ?? "–"}% | power {item.power ?? "–"} | speed {item.speed ?? "–"}</Text>
          </Pressable>)} />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, padding: 24, paddingTop: 56, gap: 10 },
  title: { fontSize: 24, fontWeight: "700" },
  input: { borderWidth: 1, borderColor: "#bbb", borderRadius: 6, padding: 10 },
  card: { paddingVertical: 12, borderBottomWidth: 1, borderColor: "#ddd" },
  name: { fontWeight: "600" },
  bad: { color: "#b00020", fontWeight: "700" },
});
