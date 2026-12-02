import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  groups,
  prettyGroup,
  sceneNames,
  statusName,
  date,
  api,
} from "./types";
import type { Lab, Run, User } from "./types";
import { Workbench } from "./Workbench";
import { Teaching } from "./Classroom";
import { ArchiveRates } from "./ArchiveRates";
import "./style.css";

function MapIcon() {
  return (
    <svg viewBox="0 0 36 36" aria-hidden="true">
      <path
        d="M9 24 18 8l10 16H9m9-16v21"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
      />
      {[
        [9, 24],
        [18, 8],
        [28, 24],
        [18, 29],
      ].map(([x, y]) => (
        <circle key={x + "," + y} cx={x} cy={y} r="3" fill="currentColor" />
      ))}
    </svg>
  );
}
function Catalog({ labs }: { labs: Lab[] }) {
  const [group, setGroup] = useState("全部"),
    [q, setQ] = useState("");
  const shown = labs.filter(
    (l) =>
      (group === "全部" || l.group === group) &&
      (l.title + " " + l.question + " " + l.id)
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  return (
    <>
      <header className="pagehead">
        <div>
          <span className="overline">计算机网络课程</span>
          <h1>课程实验工作台</h1>
          <p>选择实验，记录预测，从一次运行中找到支持结论的报文和日志。</p>
        </div>
      </header>
      <section className="feature">
        <div>
          <span className="eyebrow">综合实验　/　应用与链路</span>
          <h2>
            同一份文件，
            <br />
            为什么下载变慢？
          </h2>
          <p>
            从 8 MiB 下载的原始测量出发，比较首字节等待、链路限速与服务端排队。
          </p>
          <a href="#lab/17">打开 HTTP 测量实验　→</a>
        </div>
        <ArchiveRates />
      </section>
      <div className="sectionhead">
        <h2>
          课程目录 <small>{labs.length} 项实验</small>
        </h2>
        <input
          aria-label="搜索实验"
          placeholder="按题目或协议搜索"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
      </div>
      <nav className="chips">
        {["全部", ...groups].map((g) => (
          <button
            key={g}
            className={group === g ? "on" : ""}
            onClick={() => setGroup(g)}
          >
            {g === "全部" ? g : prettyGroup[g]}
          </button>
        ))}
      </nav>
      <div className="labgrid">
        {shown.map((l) => (
          <a className="labcard" href={"#lab/" + l.id} key={l.id}>
            <div className="sectionhead">
              <span className="courseid">实验 {l.id}</span>
              <span className="group">{l.group}</span>
            </div>
            <h3>{l.title}</h3>
            <p>{l.question}</p>
            <div className="cardfoot">
              <small>
                {l.scenarios.length ? "回放与现场执行" : "公开样例复核"}
              </small>
              <span>↗</span>
            </div>
          </a>
        ))}
      </div>
      {!shown.length && <p>没有匹配的实验。</p>}
    </>
  );
}
function History({
  labs,
  notify,
}: {
  labs: Lab[];
  notify: (s: string) => void;
}) {
  const [runs, setRuns] = useState<Run[]>([]),
    [left, setLeft] = useState(""),
    [right, setRight] = useState(""),
    [compare, setCompare] = useState<Run[]>([]);
  useEffect(() => {
    api<Run[]>("/runs")
      .then(setRuns)
      .catch((e) => notify(e.message));
  }, []);
  const getTwo = async () => {
    try {
      setCompare(
        await Promise.all([
          api<Run>("/runs/" + left),
          api<Run>("/runs/" + right),
        ]),
      );
    } catch (e) {
      notify(String(e));
    }
  };
  const [a, b] = compare;
  const same =
    a &&
    b &&
    a.lab_id === b.lab_id &&
    a.scenario === b.scenario &&
    a.mode === b.mode;
  const metricsA = a?.result?.metrics || [],
    metricsB = b?.result?.metrics || [];
  return (
    <>
      <header className="pagehead">
        <div>
          <span className="overline">实验记录</span>
          <h1>运行与对照</h1>
        </div>
      </header>
      <section className="panel">
        <h2>双轮对照</h2>
        <div className="row">
          {[left, right].map((v, i) => (
            <label key={i}>
              {i ? "对照运行" : "基准运行"}
              <select
                value={v}
                onChange={(e) => {
                  (i ? setRight : setLeft)(e.target.value);
                  setCompare([]);
                }}
              >
                <option value="">选择运行记录</option>
                {runs
                  .filter((r) => r.status === "succeeded")
                  .map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.lab_id} / {sceneNames[r.scenario] || r.mode} /{" "}
                      {r.id.slice(0, 8)}
                    </option>
                  ))}
              </select>
            </label>
          ))}
          <button disabled={!left || !right || left === right} onClick={getTwo}>
            对照结果
          </button>
        </div>
        {a && b && (
          <>
            <p>
              {a.id.slice(0, 8)} {JSON.stringify(a.params || {})}　↔　
              {b.id.slice(0, 8)} {JSON.stringify(b.params || {})}
            </p>
            {!same ? (
              <p className="note">
                场景或测量来源不同，无法按相同条件计算差值。
              </p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>指标</th>
                    <th>基准</th>
                    <th>对照</th>
                    <th>差值</th>
                  </tr>
                </thead>
                <tbody>
                  {metricsA.map((m, i) => {
                    const v = metricsB.find(
                      (n) => n.label === m.label && n.unit === m.unit,
                    );
                    return (
                      <tr key={i}>
                        <td>
                          {m.label}（{m.unit}）
                        </td>
                        <td>{m.value}</td>
                        <td>{v?.value ?? "缺少观测"}</td>
                        <td>
                          {typeof v?.value === "number" &&
                          typeof m.value === "number"
                            ? +(v.value - m.value).toFixed(6)
                            : "—"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </>
        )}
      </section>
      <section className="panel">
        <div className="sectionhead">
          <h2>我的运行</h2>
          <small>{runs.length} 条</small>
        </div>
        {runs.length ? (
          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>实验</th>
                  <th>场景</th>
                  <th>状态</th>
                  <th>时间</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <a href={"#lab/" + r.lab_id + "/" + r.id}>
                        {labs.find((l) => l.id === r.lab_id)?.title}
                      </a>
                    </td>
                    <td>{sceneNames[r.scenario] || r.mode}</td>
                    <td>{statusName[r.status] || r.status}</td>
                    <td>{date(r.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted">运行一次实验后，可以在这里比较不同条件。</p>
        )}
      </section>
    </>
  );
}
function Login({ onLogin }: { onLogin: () => void }) {
  const [name, sn] = useState(""),
    [pass, sp] = useState(""),
    [err, se] = useState("");
  return (
    <main className="login">
      <form
        className="panel"
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            await api("/login", { username: name, password: pass });
            onLogin();
          } catch (x) {
            se(String(x));
          }
        }}
      >
        <MapIcon />
        <h1>登录课程实验室</h1>
        <label>
          用户名
          <input
            autoComplete="username"
            value={name}
            onChange={(e) => sn(e.target.value)}
          />
        </label>
        <label>
          密码
          <input
            type="password"
            autoComplete="current-password"
            value={pass}
            onChange={(e) => sp(e.target.value)}
          />
        </label>
        <button className="primary">登录</button>
        {err && <p role="alert">{err}</p>}
      </form>
    </main>
  );
}
function App() {
  const [hash, setHash] = useState(location.hash.slice(1) || "catalog"),
    [labs, setLabs] = useState<Lab[]>([]),
    [user, setUser] = useState<User | null>(),
    [error, setError] = useState(""),
    [msg, setMsg] = useState("");
  function init() {
    setError("");
    fetch("/api/me")
      .then(async (r) => {
        if (r.status === 401) {
          setUser(null);
          return;
        }
        if (!r.ok) throw Error("课程服务暂时不可用");
        setUser(await r.json());
        setLabs(await api<Lab[]>("/labs"));
      })
      .catch((e) => setError(String(e)));
  }
  useEffect(() => {
    init();
    const f = () => {
      setHash(location.hash.slice(1) || "catalog");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  useEffect(() => {
    if (!msg) return;
    const id = setTimeout(() => setMsg(""), 6000);
    return () => clearTimeout(id);
  }, [msg]);
  if (error)
    return (
      <main className="login">
        <section className="panel">
          <h2>连接课程服务</h2>
          <p>{error}</p>
          <button onClick={init}>重试</button>
        </section>
      </main>
    );
  if (user === null) return <Login onLogin={init} />;
  if (!user || !labs.length)
    return (
      <main className="login">
        <p>正在读取课程目录…</p>
      </main>
    );
  const [page, labid, rid] = hash.split("/");
  const lab = labs.find((l) => l.id === labid);
  return (
    <div className="shell">
      <aside>
        <a className="brand" href="#catalog">
          <MapIcon />
          <div>
            网络实验室<small>NETWORK LAB</small>
          </div>
        </a>
        <nav>
          {[
            ["catalog", "课程目录", "▦"],
            ["runs", "运行与对照", "◴"],
            ["teaching", "班级与作业", "▤"],
          ].map(([k, t, i]) => (
            <a
              key={k}
              className={
                page === k || (k === "catalog" && page === "lab")
                  ? "current"
                  : ""
              }
              href={"#" + k}
            >
              <span>{i}</span>
              {t}
            </a>
          ))}
        </nav>
        <div className="asidefoot">
          <i />
          {user.username} · {user.role === "student" ? "学生" : "教师"}
          <button
            onClick={() =>
              api("/logout", {})
                .then(() => setUser(null))
                .catch((e) => setMsg(e.message))
            }
          >
            切换账号
          </button>
        </div>
      </aside>
      <main className="content">
        {page === "lab" && lab ? (
          <Workbench key={labid} lab={lab} rid={rid} notify={setMsg} />
        ) : page === "teaching" ? (
          <Teaching labs={labs} user={user} notify={setMsg} />
        ) : page === "runs" ? (
          <History labs={labs} notify={setMsg} />
        ) : (
          <Catalog labs={labs} />
        )}
      </main>
      {msg && (
        <div className="toast" role="status">
          {msg}
          <button onClick={() => setMsg("")}>×</button>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
