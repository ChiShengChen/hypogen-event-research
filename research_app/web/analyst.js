import { renderCoverage } from "./coverage.js?v=1";
// Local, revision-scoped drafts. Requests that can use a model require a separate opt-in.
const statuses = { draft: "草稿", reviewed: "已覆核", changes_requested: "退回修改", approved_internal: "已內部核准" };
export function suggestedFocus(report) {
  return report.earnings ? "earnings" : report.supply_edges?.some(x => x.status === "evidenced") ? "supply" : "event";
}
export const notePath = r => "/reports/" + encodeURIComponent(r.report_id) + "/revisions/" + r.revision + "/analyst-notes";

export function renderAnalyst(parent, { report, node, request, config, initialNote }) {
  const path = notePath(report);
  const root = node("div", null, "analyst");
  parent.append(root);
  function block(parent, tag, cls, text) {
    const b = node(tag, text, cls);
    parent.append(b);
    return b;
  }
  function input(parent, title, type) {
    const label = block(parent, "label", "", title);
    const el = block(label, "input");
    el.type = type;
    el.autocomplete = "off";
    return el;
  }
  function select(parent, label, items) {
    const el = block(block(parent, "label", "", label), "select");
    el.setAttribute("aria-label", label);
    for (const [key, name] of Object.entries(items)) el.add(new Option(name, key));
    return el;
  }
  function button(parent, text, fn) {
    const el = block(parent, "button", "button primary", text);
    el.type = "button";
    el.onclick = () => perform(fn);
    return el;
  }
  function fold(parent, text) {
    const d = block(parent, "details", "an-fold");
    block(d, "summary", "", text);
    return d;
  }
  const hint = (parent, text) => block(parent, "p", "form-note", text);
  const bar = block(root, "fieldset", "an-box");
  block(bar, "h2", "", "生成分析師研報");
  hint(bar, "依第 " + report.revision + " 版的資料撰稿，保存獨立草稿。原報告、試算和查證紀錄維持不變。");
  const line = block(bar, "div", "an-row");
  const focus = select(line, "研究主題", {event:"事件研究", earnings:"財報解讀", supply:"供應鏈追蹤"});
  focus.value = suggestedFocus(report);
  const run = button(line, "用本版資料生成", generate);
  const help = hint(bar, "");
  function describe() {
    help.textContent = {
      event:"比較事件的傳導機制、相反解釋和查核問題。",
      earnings:report.earnings ? "重算同口徑差額與盈利情境。公司指引和市場共識分開列出。" : "本版未附盈利計畫。研報會列出能查證的數字及資料缺口。",
      supply:"只追蹤有引文的上下游關係、產品和訂單轉移。此稿不含財報試算。",
    }[focus.value];
  }
  focus.onchange = describe;
  describe();
  let ai;
  if (["codex", "live"].includes(config.mode)) {
    const consent = fold(bar, "選用 AI 撰稿 · 一次模型呼叫");
    hint(consent, "會送出標的、期間、截止時間、主題、最多 1,200 字事件和 12 段揭露（每段最多 1,200 字）。事件與引文可能包含私密資訊。財務表由本機計算，不傳送覆核憑證、私下問答或單據。");
    const label = block(consent, "label", "checkbox");
    ai = block(label, "input");
    ai.type = "checkbox";
    label.append("同意將上述資料送至目前設定的模型，由 AI 草擬推論");
    ai.onchange = () => { run.textContent = ai.checked ? "送至模型並生成研報" : "用本版資料生成"; };
  } else hint(bar, "目前使用離線整理。設定 Codex 或模型 API 後可另選 AI 撰稿。");
  const byline = fold(bar, "選用具名作者 · 供內部覆核");
  const author = input(byline, "作者憑證（可留空）", "password");
  hint(byline, "使用伺服器已設定的研究身分。未具名草稿可閱讀，無法取得內部核准。");
  const archive = block(bar, "div", "an-history");
  const list = select(archive, "本版已存草稿", {});
  const feedback = block(root, "div", "an-feedback");
  feedback.setAttribute("role", "status");
  const view = block(root, "div");
  let pending = false;
  async function perform(task) {
    if (pending) return;
    pending = true;
    bar.disabled = true;
    view.querySelectorAll("fieldset").forEach(el => { el.disabled = true; });
    feedback.textContent = "正在處理…";
    try {
      await task();
      feedback.textContent = "";
    } catch (err) { feedback.replaceChildren(node("p", err.message, "error-text")); }
    finally {
      bar.disabled = pending = false;
      view.querySelectorAll("fieldset").forEach(el => { el.disabled = false; });
    }
  }
  async function submit(url, data, secret) {
    const token = secret.value.trim();
    secret.value = "";
    if (!token) return request(url, data);
    const res = await fetch(url, { method: "POST", headers: {
      "Content-Type": "application/json", Authorization: "Bearer " + token,
    }, body: JSON.stringify(data), redirect: "error" });
    const out = await res.json();
    if (!res.ok) throw Error(typeof out.detail === "string" ? out.detail : "送出失敗，請檢查身分和欄位。");
    return out;
  }
  async function generate() {
    const use_model = Boolean(ai?.checked);
    if (ai) { ai.checked = false; ai.onchange(); }
    const entry = await submit(path, { focus: focus.value, use_model }, author);
    await history(entry);
  }
  async function history(entry) {
    const { notes } = await request(path);
    if (!root.isConnected) return;
    list.replaceChildren();
    archive.hidden = !notes.length;
    for (const x of notes) {
      list.add(new Option(x.focus + " · " + x.headline + " · " + x.memo_id.slice(0, 7), x.memo_id));
    }
    if (entry) show(entry);
    else if (notes.length) show(await request(path + "/" + notes[0].memo_id));
    else hint(view, "生成後可直接查看來源、下載離線 HTML 或列印成 PDF。");
  }
  list.onchange = () => perform(async () => show(await request(path + "/" + list.value)));
  function show(entry) {
    if (!root.isConnected) return;
    const memo = entry.memo;
    const url = path + "/" + entry.memo_id;
    if (![...list.options].some(x => x.value === entry.memo_id)) {
      list.add(new Option(memo.focus + " · " + memo.headline + " · " + entry.memo_id.slice(0, 7), entry.memo_id));
    }
    list.value = entry.memo_id;
    const savedFocus = [...focus.options].find(x => x.text === memo.focus);
    if (savedFocus) { focus.value = savedFocus.value; describe(); }
    view.replaceChildren();
    const row = block(view, "div", "an-row an-actions");
    block(row, "strong", "", statuses[entry.status] + " · " + (memo.author || "未具名") + " · " + memo.sources.length + " 段來源");
    const open = block(row, "a", "button quiet", "開啟列印版");
    open.href = url + "/exports/html";
    open.target = "_blank";
    open.rel = "noopener noreferrer";
    const file = block(row, "a", "button quiet", "下載 HTML");
    file.href = open.href;
    file.download = "Hypogen-v" + report.revision + "-" + entry.memo_id.slice(0, 12) + ".html";
    const json = block(row, "a", "button quiet", "下載資料");
    json.href = url;
    json.download = file.download.replace(".html", ".json");
    const review = fold(view, "內部覆核 · " + entry.reviews.length + " 筆紀錄");
    hint(review, "草稿建立時間 " + new Date(entry.created_at).toLocaleString("zh-TW") + " · " + entry.memo_id.slice(0, 12));
    for (const r of entry.reviews) {
      block(review, "p", "", [r.actor, r.decision === "approved" ? "通過" : "退回", r.note].join(" · "));
    }
    if (entry.status !== "approved_internal") {
      const form = block(review, "fieldset", "an-box");
      const token = input(form, "覆核者或核准者憑證", "password");
      const decision = select(form, "處理方式", {changes_requested:"退回修改",approved:"通過"});
      const conflict = select(form, "利益衝突", {unresolved:"待釐清",clear:"無衝突",disclosed:"已揭露"});
      const note = block(block(form, "label", "", "覆核意見"), "textarea");
      note.maxLength = 6000;
      hint(form, "先由另一位研究員覆核，才可由核准者確認。未具名或有重大缺口的草稿不能核准。系統不會對外發布。");
      button(form, "送出覆核紀錄", async () => {
        if (!token.value.trim() || !note.value.trim()) throw Error("請填入覆核憑證與意見。");
        show(await submit(url + "/signoffs", { decision: decision.value, conflict_check: conflict.value, note: note.value }, token));
      });
    }
    renderCoverage(view, { entry, url, block, fold, select, input, hint, button, request, perform });
    const frame = block(view, "iframe", "an-paper");
    frame.title = "分析師研報全文";
    frame.setAttribute("sandbox", "allow-same-origin allow-popups allow-popups-to-escape-sandbox");
    frame.onload = () => {
      const main = frame.contentDocument?.querySelector("main");
      if (main) new ResizeObserver(() => { frame.style.height = Math.ceil(main.getBoundingClientRect().height + 3) + "px"; }).observe(main);
    };
    frame.src = open.href;
  }
  perform(() => history(initialNote));
}
