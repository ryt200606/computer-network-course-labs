export type Interval = [number, number];
export type Segment = [number, number, number, number | null, number, number];
export type Flow = {
  stream: number;
  endpoints: [string, string];
  bases: [number, number];
  syn_seen: [boolean, boolean];
  segments: Segment[];
};
export type Datagram = {
  id: string;
  src: string;
  dst: string;
  ip_bytes: number;
  application_bytes: number;
  sha256: string;
  parts: { frame: number; start: number; end: number; more: boolean }[];
};
export type PacketAnalysisData =
  | { kind: "ipv4"; capture: string; datagrams: Datagram[] }
  | { kind: "tcp"; capture: string; flows: Flow[] };

export function union(parts: Interval[]): Interval[] {
  const merged: Interval[] = [];
  for (const [start, end] of [...parts].sort((a, b) => a[0] - b[0])) {
    if (end <= start) continue;
    const prev = merged.at(-1);
    if (prev && start <= prev[1]) prev[1] = Math.max(prev[1], end);
    else merged.push([start, end]);
  }
  return merged;
}

export function intersection(p: Interval, q: Interval): Interval | null {
  const start = Math.max(p[0], q[0]), end = Math.min(p[1], q[1]);
  return start < end ? [start, end] : null;
}

export function missing(parts: Interval[], total: number): Interval[] {
  const gaps: Interval[] = [];
  let next = 0;
  for (const [a, b] of union(parts)) {
    if (next < a) gaps.push([next, Math.min(total, a)]);
    next = Math.max(next, b);
    if (next >= total) break;
  }
  if (next < total) gaps.push([next, total]);
  return gaps;
}

const bytes = (ranges: Interval[]) => ranges.reduce((sum, [a, b]) => sum + b - a, 0);
export const formatRange = ([a, b]: Interval) => `[${a}, ${b})`;
const overlaps = (r: Interval, seen: Interval[]) =>
  seen.map((s) => intersection(r, s)).filter((v): v is Interval => v !== null);

export function inspectAck(flow: Flow, direction: number, frame: number) {
  const selected = flow.segments.find(s => s[0] === frame && s[1] !== direction && s[3] !== null);
  if (!selected || selected[3] === null) return null;
  const ack = selected[3];
  let watermark: number | null = flow.syn_seen[direction] ? 0 : null;
  const sameAckFrames: number[] = [];
  let payloadSeen: Interval[] = [];
  const controls: {frame: number; name: string; range: Interval}[] = [];
  const transmissions: {frame: number; data: Interval; repeated: Interval[]}[] = [];
  for (const [number, dir, seq, peerAck, flags, length] of flow.segments) {
    if (number >= frame) break;
    if (dir !== direction) {
      if (peerAck !== null) watermark = watermark === null ? peerAck : Math.max(watermark, peerAck);
      if (peerAck === ack) sameAckFrames.push(number);
      continue;
    }
    const dataStart = seq + ((flags & 2) ? 1 : 0);
    if (flags & 2) controls.push({frame:number, name:"SYN", range:[seq,seq + 1]});
    if (length) {
      const data: Interval = [dataStart, dataStart + length];
      transmissions.push({frame:number, data, repeated:overlaps(data, payloadSeen)});
      payloadSeen = union([...payloadSeen, data]);
    }
    if (flags & 1) controls.push({frame:number, name:"FIN", range:[dataStart+length,dataStart+length+1]});
  }
  const prior = watermark ?? ack;
  const newly: Interval = [prior, Math.max(prior, ack)];
  const unique = bytes(overlaps(newly, payloadSeen));
  const confirmedControls = controls.filter(c => intersection(c.range, newly));
  const repeated = transmissions.filter(t => t.repeated.length);
  return { ack, prior:watermark, sameAckFrames, newly, unique, controls:confirmedControls,
    unavailable: newly[1] - newly[0] - unique - bytes(union(confirmedControls.map(c => c.range))),
    rows:transmissions.filter(t => intersection(t.data,newly)), repeated,
    repeatedBytes: repeated.reduce((n,t) => n+bytes(t.repeated),0) };
}
