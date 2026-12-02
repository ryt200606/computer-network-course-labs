import type { PacketAnalysisData } from "./packetRanges";
export type Lab = {
  id: string;
  title: string;
  group: string;
  question: string;
  objective: string;
  steps: string[];
  rubric: string[];
  topology: string[];
  scenarios: string[];
};
export type Assertion = {
  label: string;
  passed: boolean | null;
  detail?: string;
};
export type Metric = { label: string; value: number | string; unit?: string };
export type Sample = {
  group?: string;
  attempt?: number;
  bytes?: number;
  elapsed_ms?: number;
  value?: number;
  unit?: string;
  source?: string;
  line?: number;
};
export type Observation = {
  source: string;
  line: number;
  capture: string;
  frame: number;
  fields: Record<string, string>;
};
export type Result = {
  packet_analysis?: PacketAnalysisData;
  source?: string;
  assertions?: Assertion[];
  metrics?: Metric[];
  observations?: Observation[];
  samples?: Sample[];
  note?: string;
  evidence?: {
    member: string;
    sha256: string;
    size: number;
    view: string | null;
  }[];
};
export type Run = {
  id: string;
  lab_id: string;
  mode: string;
  scenario: string;
  status: string;
  created_at: number;
  finished_at?: number;
  prediction?: string;
  snapshot?: Lab;
  result?: Result;
  error?: string;
  params?: Record<string, unknown>;
};
export type Artifact = {
  id: string;
  name: string;
  sha256?: string;
  size?: number;
};
export type User = { username: string; role: string; mode?: string };
export type Classroom = { id: string; name: string };
export type Assignment = {
  id: string;
  title: string;
  lab_id: string;
  mode: string;
  snapshot?: Lab;
};
export type Submission = {
  id: string;
  run_id: string;
  username?: string;
  student?: string;
  answer?: string;
  evidence?: unknown;
  score?: number;
  feedback?: string;
};
export const groups = ["Cisco", "Wireshark", "网络开发", "ns-3"];
export const prettyGroup: Record<string, string> = {
  Cisco: "路由与交换",
  Wireshark: "协议与抓包",
  网络开发: "网络开发",
  "ns-3": "无线仿真",
};
export const sceneNames: Record<string, string> = {
  replay: "已有数据复核",
  http: "Java 受控 HTTP",
  shaping: "双点限速实测",
  dns: "DNS 四条件短测",
  netpath: "三节点跨层观测",
  web: "Python Web 并发",
  multicast: "UDP 组播",
  iris: "Streamlit 会话",
  wifi: "Wi-Fi 仿真",
  mail: "多邮件收投",
};
export const statusName: Record<string, string> = {
  succeeded: "已完成",
  failed: "失败",
  blocked: "缺少条件",
  cancelled: "已取消",
  interrupted: "已中断",
  running: "运行中",
  queued: "排队中",
  cancelling: "正在取消",
};
export const pending = (s: string) =>
  ["queued", "running", "cancelling", "pending"].includes(s);
export const route = (page: string) => {
  window.location.hash = page;
};
export const date = (t: string | number) => {
  const d = new Date(typeof t === "number" ? t * 1000 : t);
  return Number.isNaN(d.getTime())
    ? String(t)
    : d.toLocaleString("zh-CN", { hour12: false });
};
export async function api<T>(
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const res = await fetch("/api" + path, {
    method: body === undefined ? "GET" : "POST",
    credentials: "same-origin",
    signal,
    headers:
      body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    const e = await res.json().catch(() => ({}));
    throw new Error(
      typeof e.detail === "string"
        ? e.detail
        : JSON.stringify(e.detail || res.statusText),
    );
  }
  return res.json();
}
