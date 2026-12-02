import { useEffect, useState, useRef } from "react";
import {
  api,
  route,
  sceneNames,
  statusName,
  pending,
  prettyGroup,
  date,
} from "./types";
import type { Lab, Run, Artifact, Result, Observation } from "./types";

type NumericParam = [string, string, number, number, number];
const primary: Record<string, NumericParam> = {
  mail: ["count", "实验邮件数量", 2, 8, 3],
  shaping: ["pairs", "每个服务端的配对轮数", 1, 10, 10],
  web: ["workers", "并发工作线程", 2, 8, 2],
  http: ["payload_bytes", "回环样本字节数", 64, 1048576, 4096],
  wifi: ["count", "每轮发送包数", 3, 30, 5],
  multicast: ["count", "每轮数据报数", 3, 40, 6],
  iris: ["k", "扩展会话的 K 值", 1, 15, 3],
};
const extra: Record<string, NumericParam[]> = {
  shaping: [
    ["low_mbps", "较低限速（Mbit/s）", 5, 100, 10],
    ["high_mbps", "较高限速（Mbit/s）", 6, 100, 20],
  ],
  http: [["header_delay_ms", "正常响应的首部等待（ms）", 50, 2000, 100]],
};
function fields(scenario: string): NumericParam[] {
  return primary[scenario]
    ? [primary[scenario], ...(extra[scenario] || [])]
    : [];
}
export function Topology({ nodes }: { nodes: string[] }) {
  return (
    <div className="topology" aria-label="实验拓扑">
      {nodes.map((n, i) => (
        <div key={i} className="node">
          <span>{i === 0 ? "◉" : i === nodes.length - 1 ? "▣" : "◇"}</span>
          {n}
        </div>
      ))}
    </div>
  );
}
function matches(row: Observation, query: string) {
  const s = query.trim().toLowerCase();
  if (!s) return true;
  const equal = s.match(/^([\w.]+)\s*==\s*["']?([^"']+)["']?$/);
  if (equal)
    return (
      (equal[1] === "frame.number"
        ? String(row.frame)
        : row.fields[equal[1]] || ""
      ).toLowerCase() === equal[2].trim()
    );
  return JSON.stringify(row).toLowerCase().includes(s);
}
function Packets({
  rows,
  open,
}: {
  rows: Observation[];
  open: (name: string, line?: number) => void;
}) {
  const [filter, setFilter] = useState(""),
    [page, setPage] = useState(0),
    [selected, select] = useState<Observation>();
  const list = rows.filter((r) => matches(r, filter));
  const visible = list.slice(page * 12, page * 12 + 12);
  if (!rows.length) return null;
  return (
    <section className="panel">
      <div className="sectionhead">
        <h2>报文与字段</h2>
        <small>{list.length} 条匹配</small>
      </div>
      <input
        className="wide"
        aria-label="过滤报文"
        value={filter}
        onChange={(e) => {
          setFilter(e.target.value);
          setPage(0);
          select(undefined);
        }}
        placeholder="字段或过滤条件，例如 http.response.code == 304"
      />
      <div className="tablewrap">
        <table>
          <thead>
            <tr>
              <th>帧号</th>
              <th>观测字段</th>
              <th>来源</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((r, i) => (
              <tr key={i}>
                <td>
                  <button className="linkbtn" onClick={() => select(r)}>
                    #{r.frame}
                  </button>
                </td>
                <td className="mono">
                  {Object.entries(r.fields)
                    .filter(([k]) => k !== "frame.number")
                    .slice(0, 3)
                    .map(([k, v]) => k + "=" + v)
                    .join("　")}
                </td>
                <td>{r.capture || r.source}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pager">
        <button disabled={!page} onClick={() => setPage(page - 1)}>
          上一页
        </button>
        <span>
          {page + 1} / {Math.max(1, Math.ceil(list.length / 12))}
        </span>
        <button
          disabled={(page + 1) * 12 >= list.length}
          onClick={() => setPage(page + 1)}
        >
          下一页
        </button>
      </div>
      {selected && (
        <div className="detail">
          <div className="sectionhead">
            <h3>帧 #{selected.frame}</h3>
            <button onClick={() => open(selected.source, selected.line)}>
              查看字段原文
            </button>
          </div>
          <dl>
            {Object.entries(selected.fields).map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
    </section>
  );
}
export function ResultView({
  result,
  items,
  rid,
}: {
  result: Result;
  items: Artifact[];
  rid: string;
}) {
  const [group, setGroup] = useState(""),
    [preview, setPreview] = useState<{
      title: string;
      text: string;
      line?: number;
    }>(),
    [showSources, setShowSources] = useState(false);
  useEffect(() => {
    setGroup("");
    setPreview(undefined);
    setShowSources(false);
  }, [rid]);
  const show = async (name: string, line?: number) => {
    const artifact = items.find(
      (a) => a.name === name || a.name.endsWith("/" + name),
    );
    if (!artifact) {
      setPreview({
        title: name,
        text: "该项只有归档索引。请用下方 SHA-256 核对冻结包成员。",
      });
      return;
    }
    try {
      const response = await fetch(
        "/api/runs/" + rid + "/artifacts/" + artifact.id,
      );
      if (!response.ok) throw Error("无法读取证据");
      const text = await response.text();
      const lines = text.split(/\r?\n/);
      setPreview({
        title: name,
        line,
        text: lines
          .slice(line ? Math.max(0, line - 4) : 0, line ? line + 3 : 100)
          .map((s, i) => i + (line ? Math.max(0, line - 4) : 0) + 1 + "　" + s)
          .join("\n"),
      });
    } catch (e) {
      setPreview({ title: name, text: String(e) });
    }
  };
  const samples = result.samples || [];
  const selected = group ? samples.filter((s) => s.group === group) : samples;
  return (
    <>
      <section className="panel">
        <div className="sectionhead">
          <h2>实验结果</h2>
          <span className="pill">{result.source || "运行记录"}</span>
        </div>
        <div className="metrics">
          {(result.metrics || []).map((m, i) => (
            <button
              key={i}
              className="metric"
              onClick={() => {
                const g = samples.find(
                  (s) => s.group && m.label.startsWith(s.group),
                );
                setGroup(g?.group || "");
              }}
            >
              <small>{m.label}</small>
              <b>
                {String(m.value)} <em>{m.unit}</em>
              </b>
            </button>
          ))}
        </div>
        {(result.assertions || []).map((a, i) => (
          <div className="assert" key={i}>
            <span className={a.passed ? "pass" : "fail"}>
              {a.passed ? "✓ 通过" : a.passed === null ? "待核实" : "× 未通过"}
            </span>
            <div>
              <b>{a.label}</b>
              <small>{a.detail}</small>
            </div>
          </div>
        ))}
        {result.note && <p className="note">{result.note}</p>}
      </section>
      {samples.length > 0 && (
        <section className="panel">
          <div className="sectionhead">
            <h2>原始测量</h2>
            <select
              aria-label="筛选速率"
              value={group}
              onChange={(e) => setGroup(e.target.value)}
            >
              <option value="">全部条件</option>
              {Array.from(
                new Set(samples.map((s) => s.group).filter(Boolean)),
              ).map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </div>
          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>条件 / 次序</th>
                  <th>正文 B</th>
                  <th>总耗时 ms</th>
                  <th>有效吞吐 Mbit/s</th>
                  <th>日志</th>
                </tr>
              </thead>
              <tbody>
                {selected.map((s, i) => (
                  <tr key={i}>
                    <td>
                      {s.group} / {s.attempt}
                    </td>
                    <td>{s.bytes}</td>
                    <td>{s.elapsed_ms}</td>
                    <td>{s.value}</td>
                    <td>
                      <button
                        className="linkbtn"
                        onClick={() => show(s.source || "", s.line)}
                      >
                        第 {s.line} 行
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
      <Packets rows={result.observations || []} open={show} />
      <section className="panel">
        <div className="sectionhead">
          <h2>证据文件</h2>
          <button onClick={() => setShowSources(!showSources)}>
            {showSources ? "收起索引" : "展开来源索引"}
          </button>
        </div>
        {showSources &&
          (result.evidence || []).map((e, i) => (
            <div className="evidence" key={i}>
              <b>{e.member}</b>
              <code>{e.sha256}</code>
            </div>
          ))}
        <div className="files">
          {items.map((a) => (
            <div key={a.id}>
              <span>{a.name}</span>
              <small>{((a.size || 0) / 1024).toFixed(1)} KB</small>
              {/\.(txt|log|jsonl?|csv|tsv|md)$/i.test(a.name) && (
                <button className="linkbtn" onClick={() => show(a.name)}>
                  预览
                </button>
              )}
              <a href={"/api/runs/" + rid + "/artifacts/" + a.id} download>
                下载
              </a>
            </div>
          ))}
        </div>
      </section>
      {preview && (
        <dialog open className="overlay" aria-label="证据原文">
          <div className="sectionhead">
            <h2>{preview.title}</h2>
            <button onClick={() => setPreview(undefined)}>关闭</button>
          </div>
          <pre>{preview.text}</pre>
        </dialog>
      )}
    </>
  );
}
export function Workbench({
  lab,
  rid,
  notify,
}: {
  lab: Lab;
  rid?: string;
  notify: (s: string) => void;
}) {
  const [scenario, setScenario] = useState("replay"),
    [params, setParams] = useState<Record<string, number>>({}),
    [prediction, setPrediction] = useState(""),
    [busy, setBusy] = useState(false),
    [run, setRun] = useState<Run>(),
    [items, setItems] = useState<Artifact[]>([]),
    [events, setEvents] = useState<
      { id: string; message?: string; kind?: string }[]
    >([]);
  const key = useRef("");
  const inputFields = fields(scenario);
  const invalid =
    inputFields.some(
      ([key, , min, max]) =>
        !Number.isInteger(params[key]) ||
        params[key] < min ||
        params[key] > max,
    ) ||
    (scenario === "shaping" && params.high_mbps <= params.low_mbps);
  useEffect(() => {
    setScenario("replay");
    setPrediction("");
    key.current = "";
  }, [lab.id]);
  useEffect(() => {
    setParams(
      Object.fromEntries(
        fields(scenario).map(([key, , , , initial]) => [key, initial]),
      ),
    );
    key.current = "";
  }, [scenario]);
  useEffect(() => {
    let cursor = "";
    let active = true,
      timer: ReturnType<typeof setTimeout>;
    setRun(undefined);
    setItems([]);
    setEvents([]);
    if (!rid) return;
    async function update() {
      try {
        const r = await api<Run>("/runs/" + rid);
        const ev = await api<typeof events>(
          "/runs/" +
            rid +
            "/events" +
            (cursor ? "?after=" + encodeURIComponent(cursor) : ""),
        );
        if (!active) return;
        setRun(r);
        if (ev.length) {
          cursor = ev[ev.length - 1].id;
          setEvents((prev) => [...prev, ...ev]);
        }
        if (pending(r.status)) timer = setTimeout(update, 650);
        else {
          const as = await api<Artifact[]>("/runs/" + rid + "/artifacts");
          if (active) setItems(as);
        }
      } catch (e) {
        if (active) notify(String(e));
      }
    }
    update();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [rid]);
  async function start() {
    if (busy) return;
    setBusy(true);
    const idem = key.current || crypto.randomUUID();
    key.current = idem;
    try {
      const r = await api<Run>("/runs", {
        lab_id: lab.id,
        mode: scenario === "replay" ? "replay" : "live",
        scenario,
        params,
        prediction,
        idempotency_key: idem,
      });
      key.current = "";
      route("lab/" + lab.id + "/" + r.id);
    } catch (e) {
      notify(String(e));
    } finally {
      setBusy(false);
    }
  }
  const [tab, setTab] = useState("work");
  const archived = run?.snapshot || lab;
  return (
    <>
      <header className="pagehead">
        <div>
          <a className="overline" href="#catalog">
            课程目录
          </a>
          <span className="overline">
            　/　{prettyGroup[lab.group]}　/　{lab.id}
          </span>
          <h1>{lab.title}</h1>
          <p>{lab.question}</p>
        </div>
      </header>
      <div className="tabs">
        <button
          className={tab === "work" ? "active" : ""}
          onClick={() => setTab("work")}
        >
          实验工作台
        </button>
        <button
          className={tab === "guide" ? "active" : ""}
          onClick={() => setTab("guide")}
        >
          任务与评分依据
        </button>
      </div>
      {tab === "guide" ? (
        <section className="panel">
          <h2>操作步骤</h2>
          <ol>
            {archived.steps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
          <h2>评价依据</h2>
          <ul>
            {archived.rubric.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
        </section>
      ) : (
        <>
          <section className="panel">
            <h2>实验路径</h2>
            <Topology nodes={lab.topology} />
            <div className="row">
              <label>
                执行方式
                <select
                  value={scenario}
                  onChange={(e) => setScenario(e.target.value)}
                >
                  {["replay", ...lab.scenarios].map((s) => (
                    <option key={s} value={s}>
                      {sceneNames[s] || s}
                    </option>
                  ))}
                </select>
              </label>
              {inputFields.map(([name, label, min, max]) => (
                <label key={name}>
                  {label}
                  <input
                    type="number"
                    min={min}
                    max={max}
                    value={Number.isFinite(params[name]) ? params[name] : ""}
                    onChange={(e) => {
                      setParams((old) => ({
                        ...old,
                        [name]: e.target.valueAsNumber,
                      }));
                      key.current = "";
                    }}
                  />
                </label>
              ))}
            </div>
            <label>
              运行前预测
              <textarea
                value={prediction}
                onChange={(e) => {
                  setPrediction(e.target.value);
                  key.current = "";
                }}
                placeholder={lab.question}
              />
            </label>
            <button
              className="primary"
              onClick={start}
              disabled={busy || invalid}
            >
              {busy
                ? "正在创建…"
                : scenario === "replay"
                  ? "运行归档核验"
                  : "开始现场实验"}
              　→
            </button>
          </section>
          {run && (
            <section className="panel">
              <div className="sectionhead">
                <h2>本轮运行</h2>
                <span className="pill">
                  {statusName[run.status] || run.status}
                </span>
              </div>
              <code>{run.id}</code>
              <p>
                {date(run.created_at)}　{sceneNames[run.scenario] || run.mode}
              </p>
              {run.prediction && <p>预测　{run.prediction}</p>}
              {run.error && <p role="alert">{run.error}</p>}
              <details>
                <summary>运行事件（{events.length}）</summary>
                <ol>
                  {events.map((ev) => (
                    <li key={ev.id}>
                      {ev.message || ev.kind || JSON.stringify(ev)}
                    </li>
                  ))}
                </ol>
              </details>
              <div className="row">
                {pending(run.status) ? (
                  <button
                    onClick={() =>
                      api("/runs/" + run.id + "/cancel", {}).catch((e) =>
                        notify(e.message),
                      )
                    }
                  >
                    取消本次运行
                  </button>
                ) : (
                  <a
                    className="action"
                    href={"/api/runs/" + run.id + "/share"}
                    download
                  >
                    导出运行摘要
                  </a>
                )}
                {run.result && (
                  <>
                    <a href={"/api/runs/" + run.id + "/report.docx"} download>
                      Word 报告
                    </a>
                    <a href={"/api/runs/" + run.id + "/report.pdf"} download>
                      PDF 报告
                    </a>
                  </>
                )}
                <a href="#teaching">前往班级作答 →</a>
              </div>
            </section>
          )}
          {run?.result && (
            <ResultView
              key={run.id}
              rid={run.id}
              result={run.result}
              items={items}
            />
          )}
        </>
      )}
    </>
  );
}
