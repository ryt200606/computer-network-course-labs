import { useEffect, useState, useRef } from "react";
import { Imports } from "./Imports";
import { api, route, prettyGroup, date } from "./types";
import type {
  Lab,
  User,
  Run,
  Classroom,
  Assignment,
  Submission,
} from "./types";
type Props = { labs: Lab[]; user: User; notify: (s: string) => void };
export function Teaching({ labs, user, notify }: Props) {
  const [classes, setClasses] = useState<Classroom[]>([]),
    [cid, setCid] = useState(""),
    [tasks, setTasks] = useState<Assignment[]>([]),
    [aid, setAid] = useState(""),
    [subs, setSubs] = useState<Submission[]>([]),
    [runs, setRuns] = useState<Run[]>([]);
  const [className, setClassName] = useState(""),
    [title, setTitle] = useState(""),
    [student, setStudent] = useState(""),
    [pass, setPass] = useState(""),
    [lab, setLab] = useState("17"),
    [mode, setMode] = useState("replay");
  const [prompt, setPrompt] = useState(""),
    [rubric, setRubric] = useState("");
  const [rid, setRid] = useState(""),
    [answer, setAnswer] = useState(""),
    [ref, setRef] = useState(""),
    [score, setScore] = useState(85),
    [feedback, setFeedback] = useState("");
  const chosenClass = useRef(cid),
    chosenTask = useRef(aid);
  chosenClass.current = cid;
  chosenTask.current = aid;
  const teacher = ["teacher", "admin"].includes(user.role);
  const task = tasks.find((a) => a.id === aid);
  const definition = task?.snapshot || labs.find((l) => l.id === task?.lab_id);
  function loadClasses() {
    api<Classroom[]>("/classes")
      .then((v) => {
        setClasses(v);
        setCid((c) => c || v[0]?.id || "");
      })
      .catch((e) => notify(e.message));
  }
  function loadTasks() {
    if (!cid) {
      setTasks([]);
      setAid("");
      return;
    }
    api<Assignment[]>("/classes/" + cid + "/assignments")
      .then((v) => {
        if (chosenClass.current !== cid) return;
        setTasks(v);
        setAid((a) => (v.some((t) => t.id === a) ? a : v[0]?.id || ""));
      })
      .catch((e) => notify(e.message));
  }
  function loadSubs() {
    if (!aid) {
      setSubs([]);
      return;
    }
    api<Submission[]>("/assignments/" + aid + "/submissions")
      .then((v) => {
        if (chosenTask.current === aid) setSubs(v);
      })
      .catch((e) => notify(e.message));
  }
  useEffect(() => {
    loadClasses();
    api<Run[]>("/runs")
      .then(setRuns)
      .catch((e) => notify(e.message));
  }, []);
  useEffect(() => {
    loadTasks();
  }, [cid]);
  useEffect(() => {
    loadSubs();
  }, [aid]);
  const action = (fn: () => Promise<void>) =>
    fn().catch((e) => notify(e.message));
  return (
    <>
      <header className="pagehead">
        <div>
          <span className="overline">教学空间</span>
          <h1>班级与作业</h1>
        </div>
      </header>
      <section className="panel">
        <h2>我的班级</h2>
        <div className="row">
          <select
            aria-label="选择班级"
            value={cid}
            onChange={(e) => {
              chosenClass.current = e.target.value;
              chosenTask.current = "";
              setTasks([]);
              setSubs([]);
              setAid("");
              setCid(e.target.value);
            }}
          >
            <option value="">选择班级</option>
            {classes.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          {teacher && (
            <>
              <input
                placeholder="新班级名称"
                value={className}
                onChange={(e) => setClassName(e.target.value)}
              />
              <button
                disabled={!className.trim()}
                onClick={() =>
                  action(async () => {
                    const c = await api<Classroom>("/classes", {
                      name: className,
                    });
                    setClassName("");
                    loadClasses();
                    setCid(c.id);
                  })
                }
              >
                创建班级
              </button>
            </>
          )}
        </div>
      </section>
      {cid && teacher && (
        <section className="panel">
          <h2>班级管理</h2>
          <h3>添加学生</h3>
          <div className="row">
            <input
              aria-label="学生用户名"
              placeholder="学生用户名"
              value={student}
              onChange={(e) => setStudent(e.target.value)}
            />
            <input
              type="password"
              placeholder="初始密码"
              value={pass}
              onChange={(e) => setPass(e.target.value)}
            />
            <button
              disabled={!student || !pass}
              onClick={() =>
                action(async () => {
                  await api("/classes/" + cid + "/students", {
                    username: student,
                    password: pass,
                  });
                  setPass("");
                  setStudent("");
                  notify("学生已加入班级");
                })
              }
            >
              添加
            </button>
          </div>
          <h3>发布作业</h3>
          <label>
            题目与要求
            <input
              value={prompt}
              placeholder="留空则沿用课程原题"
              onChange={(e) => setPrompt(e.target.value)}
            />
          </label>
          <label>
            评分要点
            <textarea
              value={rubric}
              placeholder="每行一条，留空沿用课程评分要点"
              onChange={(e) => setRubric(e.target.value)}
            />
          </label>
          <div className="row">
            <input
              placeholder="作业标题"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
            <select
              aria-label="作业实验"
              value={lab}
              onChange={(e) => setLab(e.target.value)}
            >
              {labs.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.id} {l.title}
                </option>
              ))}
            </select>
            <select
              aria-label="作业方式"
              value={mode}
              onChange={(e) => setMode(e.target.value)}
            >
              <option value="replay">归档回放</option>
              <option value="live">现场执行</option>
            </select>
            <button
              disabled={!title.trim()}
              onClick={() =>
                action(async () => {
                  const a = await api<Assignment>(
                    "/classes/" + cid + "/assignments",
                    {
                      title,
                      lab_id: lab,
                      mode,
                      prompt,
                      rubric: rubric
                        .split("\n")
                        .map((s) => s.trim())
                        .filter(Boolean),
                    },
                  );
                  setTitle("");
                  loadTasks();
                  setAid(a.id);
                })
              }
            >
              发布
            </button>
          </div>
        </section>
      )}
      {cid && (
        <section className="panel">
          <h2>已发布作业</h2>
          {tasks.length ? (
            <select
              aria-label="选作业"
              value={aid}
              onChange={(e) => setAid(e.target.value)}
            >
              {tasks.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.title} · 实验 {a.lab_id}
                </option>
              ))}
            </select>
          ) : (
            <p className="muted">班级还没有作业。</p>
          )}
          {task && (
            <>
              <p>
                {prettyGroup[definition?.group || ""]} · {definition?.question}
              </p>
              <details>
                <summary>本次作业评分要点</summary>
                <ul>
                  {definition?.rubric.map((criterion, i) => (
                    <li key={i}>{criterion}</li>
                  ))}
                </ul>
              </details>
              <button
                className="linkbtn"
                onClick={() => route("lab/" + task.lab_id)}
              >
                打开实验 →
              </button>
              <h3>提交运行与解释</h3>
              <label>
                运行记录
                <select
                  aria-label="运行记录"
                  value={rid}
                  onChange={(e) => setRid(e.target.value)}
                >
                  <option value="">选择本人的同题运行</option>
                  {runs
                    .filter(
                      (r) =>
                        r.lab_id === task.lab_id &&
                        r.mode === task.mode &&
                        r.status === "succeeded",
                    )
                    .map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.id} · {date(r.created_at)}
                      </option>
                    ))}
                </select>
              </label>
              <label>
                解释
                <textarea
                  value={answer}
                  onChange={(e) => setAnswer(e.target.value)}
                  placeholder="说明观察结果与预测的差异"
                />
              </label>
              <label>
                证据位置
                <input
                  value={ref}
                  onChange={(e) => setRef(e.target.value)}
                  placeholder="文件名及帧号或日志行"
                />
              </label>
              <button
                disabled={!rid || !answer || !ref}
                onClick={() =>
                  action(async () => {
                    await api("/assignments/" + aid + "/submissions", {
                      run_id: rid,
                      answer,
                      evidence: ref,
                    });
                    loadSubs();
                    notify("作答已提交");
                  })
                }
              >
                提交作业
              </button>
              <h3>提交与评阅</h3>
              {subs.length === 0 && (
                <p className="muted">当前还没有提交记录。</p>
              )}
              {subs.map((s) => (
                <article className="sub" key={s.id}>
                  <b>{s.username || s.student || "提交记录"}</b>
                  <p>{s.answer}</p>
                  <small>
                    {typeof s.evidence === "string"
                      ? s.evidence
                      : JSON.stringify(s.evidence)}
                  </small>
                  <p>
                    <a href={"#lab/" + task.lab_id + "/" + s.run_id}>
                      查看来源运行
                    </a>
                    　得分 {s.score ?? "待评"}　{s.feedback}　
                    <a href={"/api/submissions/" + s.id + "/export"} download>
                      导出私有提交包
                    </a>
                  </p>
                  {teacher && (
                    <div className="row">
                      <input
                        type="number"
                        aria-label="成绩"
                        min="0"
                        max="100"
                        value={score}
                        onChange={(e) => setScore(+e.target.value)}
                      />
                      <input
                        placeholder="评价依据"
                        value={feedback}
                        onChange={(e) => setFeedback(e.target.value)}
                      />
                      <button
                        onClick={() =>
                          action(async () => {
                            await api("/submissions/" + s.id + "/grade", {
                              score,
                              feedback,
                            });
                            loadSubs();
                            notify("评阅已保存");
                          })
                        }
                      >
                        保存评阅
                      </button>
                    </div>
                  )}
                </article>
              ))}
            </>
          )}
        </section>
      )}
      {teacher && <Imports notify={notify} />}
    </>
  );
}
