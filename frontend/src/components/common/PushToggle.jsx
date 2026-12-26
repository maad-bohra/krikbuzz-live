import { useEffect, useState } from "react";
import api from "../../services/api.js";

const supported = "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

const toKey = (base64) => {
  const raw = atob((base64 + "=".repeat((4 - (base64.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
};

export default function PushToggle() {
  const [state, setState] = useState(supported ? "loading" : "unavailable");

  useEffect(() => {
    if (!supported) return;
    navigator.serviceWorker.ready
      .then((reg) => reg.pushManager.getSubscription())
      .then((sub) => setState(sub ? "on" : Notification.permission === "denied" ? "blocked" : "off"))
      .catch(() => setState("unavailable"));
  }, []);

  const enable = async () => {
    try {
      const { data } = await api.get("/push/public-key");
      if ((await Notification.requestPermission()) !== "granted") return setState("blocked");
      const reg = await navigator.serviceWorker.ready;
      const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: toKey(data.key) });
      await api.post("/push/subscribe", sub.toJSON());
      setState("on");
    } catch {
      setState("unavailable");  // for example, the server has no push keys
    }
  };

  const disable = async () => {
    const reg = await navigator.serviceWorker.ready;
    const sub = await reg.pushManager.getSubscription();
    if (sub) {
      await api.delete("/push/subscribe", { params: { endpoint: sub.endpoint } }).catch(() => {});
      await sub.unsubscribe();
    }
    setState("off");
  };

  if (state === "loading" || state === "unavailable") return null;
  const label = { on: "Wicket alerts on", off: "Turn on wicket alerts", blocked: "Alerts blocked" }[state];
  return (
    <button onClick={state === "on" ? disable : enable} disabled={state === "blocked"}
      className="whitespace-nowrap rounded border border-white/40 px-3 py-1 text-xs font-medium text-white disabled:opacity-50">
      {label}
    </button>
  );
}
