import { useEffect, useState, type FormEvent } from "react";
import { api } from "../lib/api";
import { PgPage } from "../poneglyph/PgPage";
import type { Page } from "../poneglyph/types";

type Entry = { id: number; entry_date: string; kind: string; title: string; body: string; tags: string[]; review_date: string | null; author: string; asset_name: string | null };
type Saved = { id: number; kind: string; title: string; asof: string };
const KINDS: [string, string][] = [["decision", "판단"], ["review", "복기"], ["note", "메모"]];
const today = () => new Date().toISOString().slice(0, 10);

export default function Records() {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [saved, setSaved] = useState<Saved[]>([]);
  const [open, setOpen] = useState<Page | null>(null);
  const [dueOnly, setDueOnly] = useState(false);
  const [error, setError] = useState("");
  const load = () => {
    api<Entry[]>(`/records/journal${dueOnly ? "?due=true" : ""}`).then(setEntries).catch((e) => setError(e.message));
    api<Saved[]>("/records/poneglyph").then(setSaved).catch((e) => setError(e.message));
  };
  useEffect(load, [dueOnly]);

  const exportAll = async () => {
    const data = await api("/records/export");
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    const a = document.createElement("a"); a.href = url; a.download = `laughtale_기록_${today()}.json`; a.click(); URL.revokeObjectURL(url);
  };
  const remove = async (e: Entry) => {
    if (!window.confirm(`'${e.title}' 기록을 지울까요?`)) return;
    await api(`/records/journal/${e.id}`, { method: "DELETE" }); load();
  };

  return (
    <section>
      <div className="row-between">
        <div>
          <h2>기록</h2>
          <p className="muted">판단과 이유를 남기고, 다시 볼 날에 복기. 모든 기록은 데이터로 저장되어 에이전트가 읽고 분석 가능</p>
        </div>
        <button className="ghost" onClick={exportAll}>전체 기록 내보내기 (JSON)</button>
      </div>
      {error && <div className="error">{error}</div>}
      <NewEntry onAdded={load} />
      <div className="block">
        <div className="row-between">
          <h3>판단 일지</h3>
          <label className="muted"><input type="checkbox" checked={dueOnly} onChange={(e) => setDueOnly(e.target.checked)} /> 복기할 것만</label>
        </div>
        {entries.length === 0 ? <p className="muted">{dueOnly ? "오늘 복기할 기록 없음" : "아직 기록 없음. 위에서 첫 판단을 남기기"}</p> : (
          <table className="stats wide">
            <thead><tr><th>날짜</th><th>종류</th><th>제목</th><th>내용</th><th>태그</th><th>다시 볼 날</th><th></th></tr></thead>
            <tbody>{entries.map((e) => (
              <tr key={e.id}>
                <td>{e.entry_date}</td><td>{KINDS.find((k) => k[0] === e.kind)?.[1]}</td>
                <td><b>{e.title}</b>{e.author === "agent" && <span className="tag">에이전트</span>}</td>
                <td className="body-cell">{e.body}</td>
                <td>{e.tags.map((t) => <span key={t} className="tag">{t}</span>)}</td>
                <td className={e.review_date && e.review_date <= today() ? "up" : ""}>{e.review_date ?? ""}</td>
                <td><button className="link danger" onClick={() => remove(e)}>삭제</button></td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </div>
      <div className="block">
        <h3>저장된 한 장 요약</h3>
        {saved.length === 0 ? <p className="muted">요약 화면에서 "오늘 요약 기록"을 누르면 날짜별로 쌓임</p> : (
          <table className="stats">
            <thead><tr><th>기준일</th><th>제목</th><th>종류</th></tr></thead>
            <tbody>{saved.map((s) => (
              <tr key={s.id} className="clickable" onClick={() => api<Page>(`/records/poneglyph/${s.id}`).then(setOpen)}>
                <td>{s.asof}</td><td>{s.title}</td><td className="muted">{s.kind}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </div>
      {open && <div className="block"><PgPage page={open} actions={<button className="ghost" onClick={() => setOpen(null)}>닫기</button>} /></div>}
    </section>
  );
}

function NewEntry({ onAdded }: { onAdded: () => void }) {
  const [f, setF] = useState({ entry_date: today(), kind: "decision", title: "", body: "", tags: "", review_date: "" });
  const [error, setError] = useState("");
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api("/records/journal", { method: "POST", json: {
        ...f, tags: f.tags.split(",").map((s) => s.trim()).filter(Boolean), review_date: f.review_date || null,
      } });
      setF({ ...f, title: "", body: "", tags: "", review_date: "" });
      onAdded();
    } catch (err) { setError(err instanceof Error ? err.message : "실패"); }
  };
  return (
    <form className="block" onSubmit={submit}>
      <h3>새 기록</h3>
      <table className="form-table">
        <tbody>
          <tr><th>날짜</th><td><input type="date" value={f.entry_date} onChange={set("entry_date")} /></td>
              <th>종류</th><td><select value={f.kind} onChange={set("kind")}>{KINDS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></td></tr>
          <tr><th>제목</th><td colSpan={3}><input value={f.title} onChange={set("title")} placeholder="예: SPY 분할 매수 시작" style={{ width: "100%" }} /></td></tr>
          <tr><th>이유, 근거</th><td colSpan={3}><textarea rows={3} value={f.body} onChange={set("body")} placeholder="왜 이렇게 판단했는지, 틀렸다고 볼 조건은 무엇인지" /></td></tr>
          <tr><th>태그</th><td><input value={f.tags} onChange={set("tags")} placeholder="쉼표로 구분" /></td>
              <th>다시 볼 날</th><td><input type="date" value={f.review_date} onChange={set("review_date")} /></td></tr>
        </tbody>
      </table>
      {error && <div className="error">{error}</div>}
      <button disabled={!f.title.trim()}>기록 저장</button>
    </form>
  );
}
