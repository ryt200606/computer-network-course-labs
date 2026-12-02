import { useMemo, useState } from "react";
import { formatRange, inspectAck, missing } from "./packetRanges";
import type { Datagram, Flow, PacketAnalysisData } from "./packetRanges";
export type { PacketAnalysisData } from "./packetRanges";

function Fragment({ datagram }: { datagram: Datagram }) {
  const [omit, setOmit] = useState("");
  const kept = datagram.parts.filter(p => String(p.frame) !== omit);
  const gaps = missing(kept.map(p => [p.start, p.end]),datagram.ip_bytes);
  const count = gaps.reduce((n,[a,b])=>n+b-a,0);
  return <>
    <label>演示中忽略的分片
      <select value={omit} onChange={e=>setOmit(e.target.value)}>
        <option value="">保留完整捕获</option>
        {datagram.parts.map(p=><option key={p.frame} value={p.frame}>帧 #{p.frame} · {formatRange([p.start,p.end])}</option>)}
      </select>
    </label>
    <p aria-live="polite">{gaps.length
      ? `缺口 ${gaps.map(formatRange).join("、")}，共 ${count} B。当前子集无法复算完整正文摘要。`
      : `完整覆盖 [0, ${datagram.ip_bytes})，UDP 正文 ${datagram.application_bytes} B，占用 IP 负载 [8, ${datagram.ip_bytes})。`}</p>
    <div className="tablewrap"><table><thead><tr><th>原始帧</th><th>偏移字段 × 8</th><th>IP 负载字节区间</th><th>MF</th><th>当前选择</th></tr></thead>
      <tbody>{datagram.parts.map(p=><tr key={p.frame}><td>#{p.frame}</td><td>{p.start/8} × 8</td><td>{formatRange([p.start,p.end])}</td>
        <td>{Number(p.more)}</td><td>{String(p.frame)===omit?"演示忽略":"保留"}</td></tr>)}</tbody>
    </table></div>
    <details><summary>完整原包的正文 SHA-256</summary><p style={{overflowWrap:"anywhere"}}><code>{datagram.sha256}</code></p></details>
  </>;
}

function TcpDirection({flow,direction}:{flow:Flow;direction:number}) {
  const acks=flow.segments.filter(s=>s[1]!==direction && s[3]!==null);
  const [frame,setFrame]=useState(acks[0]?.[0] ?? 0);
  const [showDuplicates,setShowDuplicates]=useState(false);
  const [simulate,setSimulate]=useState<string>("");
  const [limit,setLimit]=useState(15);
  const state=useMemo(()=>inspectAck(flow,direction,frame),[flow,direction,frame]);
  if (!state) return <p>原包在此方向没有可核对的累计 ACK。</p>;
  const rows=showDuplicates ? state.repeated : state.rows;
  const example=state.rows.find(t=>String(t.frame)===simulate);
  function chooseFrame(value:number) {setFrame(value);setLimit(15);setSimulate("");}
  return <>
    <label>反向确认帧
      <select value={frame} onChange={e=>chooseFrame(Number(e.target.value))}>
        {acks.map(s=><option key={s[0]} value={s[0]}>帧 #{s[0]} · ACK {s[3]}</option>)}
      </select>
    </label>
    <div className="row">
      <button onClick={()=>{const found=acks.find(a=>{const item=inspectAck(flow,direction,a[0]);return item&&item.unique>0;});if(found)chooseFrame(found[0]);}}>定位正文确认</button>
      <button onClick={()=>{const seen=new Set<number|null>();const found=acks.find(s=>{const duplicate=seen.has(s[3]);seen.add(s[3]);return duplicate;});if(found)chooseFrame(found[0]);}}>定位相同 ACK</button>
    </div>
    <p aria-live="polite">{state.prior===null ? "此前累计确认边界未观测到。" :
      `此前累计边界 ${state.prior}，选中 ACK ${state.ack}。`}
      {state.newly[1]>state.newly[0] ? ` 本次新增确认 ${formatRange(state.newly)}，其中已捕获正文 ${state.unique} B。` :
        " 本帧未扩展已观测的累计确认范围。"}
      {state.unavailable>0 && ` 原包中缺少 ${state.unavailable} 个已确认序号位置的发送记录。`}</p>
    {state.sameAckFrames.length>0 && <p>此前同值 ACK 已出现 {state.sameAckFrames.length} 次，最近一次位于帧 #{state.sameAckFrames.at(-1)}。相同 ACK 的出现与原包中是否捕获到两份相同正文需要分别核对。</p>}
    {state.controls.length>0 && <p>此 ACK 还确认了 {state.controls.map(c=>`#${c.frame} ${c.name} ${formatRange(c.range)}`).join("、")}。每个控制标记占一个序号位置。</p>}
    <label>显示的发送段<select value={showDuplicates?"duplicate":"new"} onChange={e=>{setShowDuplicates(e.target.value==="duplicate");setLimit(15)}}>
      <option value="new">本次新确认区间涉及的发送段</option><option value="duplicate">此前发送序号重叠的段</option>
    </select></label>
    <p>截至该 ACK，原包在所选发送方向累计观察到 {state.repeatedBytes} B 重复发送范围，按每次重复传输计数。</p>
    {rows.length>0 && <div className="tablewrap"><table><thead><tr><th>发送帧</th><th>该帧正文序号区间</th><th>此前已出现的区间</th></tr></thead>
      <tbody>{rows.slice(0,limit).map(m=><tr key={m.frame}><td>#{m.frame}</td><td>{formatRange(m.data)}</td><td>{m.repeated.map(formatRange).join("、")||"无"}</td></tr>)}</tbody></table>
      {rows.length>limit && <button onClick={()=>setLimit(n=>n+30)}>继续显示发送段（共 {rows.length} 个）</button>}
    </div>}
    {state.rows.length>0 && <details><summary>推演同一正文段再次到达</summary>
      <label>用作重复演示的发送帧<select value={simulate} onChange={e=>setSimulate(e.target.value)}>
        <option value="">选择一个原始发送段</option>{state.rows.map(t=><option key={t.frame} value={t.frame}>#{t.frame} · {formatRange(t.data)}</option>)}
      </select></label>
      {example && <p>教学推演中再加入一份帧 #{example.frame} 的正文，重叠范围 {formatRange(example.data)}，重复 {example.data[1]-example.data[0]} B，新增唯一正文 0 B。上方数值来自原包。</p>}
    </details>}
  </>;
}

function TcpFlow({flow}:{flow:Flow}) {
  const [direction,setDirection]=useState(0);
  return <>
    <label>发送方向<select value={direction} onChange={e=>setDirection(Number(e.target.value))}>
      {[0,1].map(d=><option key={d} value={d}>{flow.endpoints[d]} → {flow.endpoints[1-d]}</option>)}
    </select></label>
    <p>该方向以{flow.syn_seen[direction]?"原包 SYN 的初始序号":"原包中第一个可见的发送序号"} {flow.bases[direction]} 为相对零点。区间含左端、不含右端。</p>
    <TcpDirection key={direction} direction={direction} flow={flow}/>
  </>;
}

export function PacketAnalysis({analysis}:{analysis?:PacketAnalysisData}) {
  const [index,setIndex]=useState(0);
  if (!analysis) return null;
  if (analysis.kind==="ipv4") {
    const d=analysis.datagrams[index] ?? analysis.datagrams[0];
    if (!d) return null;
    return <section className="panel"><h2>分片重组与字节缺口</h2>
      <p>{analysis.capture} · 以本例完整数据报的 IP 负载长度为参考。选择忽略某一片可推演数据缺口。</p>
      <label>数据报<select value={index} onChange={e=>setIndex(Number(e.target.value))}>
        {analysis.datagrams.map((v,i)=><option key={i} value={i}>{v.id} · {v.src} → {v.dst}</option>)}
      </select></label><Fragment key={d.id} datagram={d}/></section>;
  }
  const f=analysis.flows[index] ?? analysis.flows[0];
  if (!f) return null;
  return <section className="panel"><h2>TCP 累计确认与重复字节</h2>
    <p>{analysis.capture} · 先选数据发送方向，再检查对端返回的 ACK。</p>
    <label>TCP 流<select value={index} onChange={e=>setIndex(Number(e.target.value))}>
      {analysis.flows.map((v,i)=><option key={v.stream} value={i}>流 {v.stream} · {v.endpoints.join(" ↔ ")}</option>)}
    </select></label><TcpFlow key={f.stream} flow={f}/></section>;
}
