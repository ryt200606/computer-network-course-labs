import { useEffect, useState } from "react";
import { api } from "./types";
type Imported = {
  id: string;
  title?: string;
  source_score?: number;
  local_score?: number;
  score?: number;
  answer?: string;
  snapshot?: unknown;
};
export function Imports({ notify }: { notify: (s: string) => void }) {
  const [file, setFile] = useState<File>(),
    [list, setList] = useState<Imported[]>([]),
    [record, setRecord] = useState<Imported>(),
    [score, setScore] = useState(80),
    [feedback, setFeedback] = useState("");
  const refresh = () =>
    api<Imported[]>("/imports")
      .then(setList)
      .catch((e) => notify(e.message));
  useEffect(() => {
    refresh();
  }, []);
  async function upload() {
    if (!file) return;
    try {
      const r = await fetch("/api/imports", {
        method: "POST",
        headers: { "Content-Type": "application/zip" },
        body: file,
      });
      const data = await r.json();
      if (!r.ok) throw Error(data.detail);
      setRecord(data);
      refresh();
      notify("已导入并核对提交包");
    } catch (e) {
      notify(String(e));
    }
  }
  return (
    <section className="panel">
      <h2>离线提交包评阅</h2>
      <div className="row">
        <input
          aria-label="私有提交包"
          type="file"
          accept=".zip"
          onChange={(e) => setFile(e.target.files?.[0])}
        />
        <button disabled={!file} onClick={upload}>
          导入提交包
        </button>
      </div>
      {list.map((x) => (
        <div key={x.id}>
          <button
            className="linkbtn"
            onClick={() =>
              api<Imported>("/imports/" + x.id)
                .then(setRecord)
                .catch((e) => notify(e.message))
            }
          >
            {x.title || x.id}
          </button>
        </div>
      ))}
      {record && (
        <div className="detail">
          <details open>
            <summary>提交内容与归档评分</summary>
            <pre
              style={{
                whiteSpace: "pre-wrap",
                overflowWrap: "anywhere",
                maxHeight: 340,
                overflow: "auto",
              }}
            >
              {JSON.stringify(record, null, 2)}
            </pre>
          </details>
          <div className="row">
            <label>
              本次分数
              <input
                type="number"
                min="0"
                max="100"
                value={score}
                onChange={(e) => setScore(+e.target.value)}
              />
            </label>
            <input
              aria-label="复核意见"
              value={feedback}
              onChange={(e) => setFeedback(e.target.value)}
              placeholder="本地复核意见"
            />
            <button
              onClick={() =>
                api("/imports/" + record.id + "/grade", { score, feedback })
                  .then(() => api<Imported>("/imports/" + record.id))
                  .then((v) => {
                    setRecord(v);
                    notify("本地评阅已保存");
                  })
                  .catch((e) => notify(e.message))
              }
            >
              保存复核
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
