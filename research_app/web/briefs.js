// The text of a brief comes from a model that read the open web. It is only ever added as text, never as HTML.
const $ = id => document.getElementById(id);
const STATUS = { running: "寫作中", done: "完成", failed: "失敗", interrupted: "中斷" };
const DOUBTS = {
  no_source: "引用了，但沒有列出來源：",
  not_searched: "來源網址沒有出現在這次的搜尋紀錄，請先打開確認：",
};
const OUTCOMES = { supports: "支持主假說", against: "不利主假說", other: "看法要調整", none: "沒碰到門檻", unsure: "待確認", lost: "查不到", waiting: "還沒到期" };
const SIGNS = { ">=": "≥", ">": ">", "<=": "≤", "<": "<" };
let timer, shown, sources = new Map();

function el(tag, cls, ...children) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  node.append(...children);
  return node;
}
function button(text, action, cls) {
  const node = el("button", cls, text);
  node.type = "button";
  node.addEventListener("click", action);
  return node;
}
function link(url, text) {
  if (!/^https?:\/\//.test(url)) return text;
  const node = el("a", "", text);
  Object.assign(node, { href: url, target: "_blank", rel: "noopener noreferrer" });
  return node;
}
const host = url => { try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return url; } };
const time = iso => new Date(iso).toLocaleString("zh-TW", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
const minutes = (from, to) => Math.max(1, Math.round((new Date(to || Date.now()) - new Date(from)) / 60000)) + " 分鐘";

// Markdown, as far as the briefs use it.
const INLINE = /(\*\*.+?\*\*|`[^`]+`|\[[ET]\d{1,3}(?:\s*[,，、]\s*[ET]\d{1,3})*\]|\[[^\]]+\]\(https?:\/\/[^\s)]+\)|https?:\/\/[^\s<>"'）)，。；、」]+)/;
const ITEM = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;
const RULE = /^\s*([-*_])(\s*\1){2,}\s*$/;
const numbered = line => /\d/.test(line.match(ITEM)[2]);

function inline(text) {
  return text.split(INLINE).filter(Boolean).flatMap(part => {
    let found;
    if (/^\*\*.+\*\*$/.test(part)) return el("strong", "", ...inline(part.slice(2, -2)));
    if (/^`[^`]+`$/.test(part)) return el("code", "", part.slice(1, -1));
    if (/^\[[ET]\d[\dET\s,，、]*\]$/.test(part)) return part.match(/[ET]\d+/g).map(cite);
    if ((found = part.match(/^\[([^\]]+)\]\((https?:.+)\)$/))) return link(found[2], found[1]);
    return /^https?:\/\/\S+$/.test(part) ? link(part, part) : part;
  });
}
function cite(id) {
  // A link and not a button, so that a line never starts with the full stop behind it.
  const known = sources.has(id), node = el("a", known ? "cite" : "cite none", id);
  Object.assign(node, { href: location.hash, title: known ? "看來源" : "沒有列出來源" });
  node.addEventListener("click", event => { event.preventDefault(); peek(id); });
  return node;
}
function table(rows) {
  const cells = row => row.trim().replace(/^\||\|$/g, "").split("|").map(cell => cell.trim());
  const titled = rows.length > 1 && /^[\s|:-]+$/.test(rows[1]), body = rows.slice(titled ? 2 : 0).map(cells);
  // A column that is mostly numbers is set flush right, together with its heading.
  const number = cell => /^[-−+~約]*\d[\d,.]*\s?(%|倍|x)?$/.test(cell ?? "");
  const right = at => body.filter(row => number(row[at])).length * 2 > body.length;
  const line = (row, tag) => el("tr", "", ...row.map((cell, at) => el(tag, right(at) ? "num" : "", ...inline(cell))));
  return el("div", "table", el("table", "", ...(titled ? [el("thead", "", line(cells(rows[0]), "th"))] : []),
    el("tbody", "", ...body.map(row => line(row, "td")))));
}
function list(lines) {
  const depth = lines[0].match(ITEM)[1].length, node = el(numbered(lines[0]) ? "ol" : "ul");
  if (node.tagName === "OL") node.start = parseInt(lines[0].trim(), 10);
  let item, inner = [];
  const close = () => { item?.append(...render(inner.join("\n")).childNodes); inner = []; };
  for (const line of lines) {
    const found = line.match(ITEM);
    if (found && found[1].length <= depth) {
      close();
      node.append(item = el("li", "", ...inline(found[3])));
    } else inner.push(line.replace(new RegExp(`^\\s{0,${depth + 3}}`), ""));
  }
  close();
  return node;
}
function render(text) {
  const out = document.createDocumentFragment(), lines = text.replace(/\r/g, "").split("\n");
  let i = 0;
  const take = keep => { const from = i++; while (i < lines.length && keep(lines[i])) i++; return lines.slice(from, i); };
  const plain = line => line.trim() && !/^(#{1,6}\s|\s*\||>)/.test(line) && !ITEM.test(line) && !RULE.test(line);
  while (i < lines.length) {
    const line = lines[i], heading = line.match(/^(#{1,6})\s+(.*)$/);
    if (!line.trim()) i++;
    else if (heading) { out.append(el("h" + Math.min(heading[1].length, 4), "", ...inline(heading[2]))); i++; }
    else if (RULE.test(line)) { out.append(el("hr")); i++; }
    else if (/^\s*\|/.test(line)) out.append(table(take(next => /^\s*\|/.test(next))));
    else if (line.startsWith(">")) out.append(el("blockquote", "", render(take(next => next.startsWith(">")).map(row => row.replace(/^>\s?/, "")).join("\n"))));
    else if (ITEM.test(line)) {
      const depth = line.match(ITEM)[1].length, kind = numbered(line);
      out.append(list(take(next => {
        const found = next.match(ITEM);
        // A blank line ends a list only when no further item or indented line follows it.
        if (!next.trim()) return i + 1 < lines.length && (ITEM.test(lines[i + 1]) || /^\s{2,}\S/.test(lines[i + 1]));
        return found ? found[1].length > depth || numbered(next) === kind : /^\s{2,}\S/.test(next);
      })));
    } else {
      const words = take(plain).join("\n");
      out.append(/^\*[^*]+\*$/.test(words) ? el("p", "", el("em", "", ...inline(words.slice(1, -1)))) : el("p", "", ...inline(words)));
    }
  }
  return out;
}

function described(row) {
  return [el("div", "", el("b", "", row.id + " "), link(row.url, host(row.url) + " ↗"), el("small", "", "　" + (row.published_on || "日期不明") + (row.id[0] === "T" ? "，程式讀取" : ""))),
    el("p", "", row.summary)];
}
function peek(id) {
  const row = sources.get(id);
  $("peek-body").replaceChildren(...(row ? described(row) : [el("p", "", id + " 沒有列在來源裡，這裡引用的內容要自己查證。")]));
  $("peek").hidden = false;
  $("peek").scrollTop = 0;
}
const unpeek = () => { $("peek").hidden = true; };

async function call(path, body) {
  let answer;
  try {
    answer = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  } catch {
    throw new Error("連不到服務，請確認它還開著。");
  }
  const data = await answer.json().catch(() => ({}));
  if (answer.ok) return data;
  const detail = Array.isArray(data.detail) ? data.detail.map(row => row.msg.replace(/^Value error, /, "")).join("；") : data.detail;
  throw Object.assign(new Error(detail || "服務回傳錯誤 " + answer.status), { final: true });
}
async function ask(request) {
  const row = await call("/briefs", request);
  location.hash = row.id;
}

const counted = (count, keys) => keys.filter(key => count[key]).map(key => OUTCOMES[key] + " " + count[key]).join("、");
function progress(count) {
  const known = counted(count, ["supports", "against", "other", "none", "unsure", "lost"]);
  const next = count.next && (known ? "" : `${count.waiting} 個查核點`) + `${known ? "、" : "，"}下一個 ${count.next.on}`;
  return known + (next || "") || "沒有可以對答案的查核點";
}
function totals(briefs) {
  const noted = briefs.filter(row => row.checks), sum = {};
  for (const { checks } of noted) for (const key in OUTCOMES) sum[key] = (sum[key] || 0) + checks[key];
  const next = noted.filter(row => row.checks.next).sort((a, b) => a.checks.next.on < b.checks.next.on ? -1 : 1).slice(0, 5);
  if (!counted(sum, Object.keys(OUTCOMES))) return [];
  return [el("h2", "", "對答案"), el("p", "", counted(sum, ["supports", "against", "other", "none"]) || "還沒有到期的查核點。"),
    ...(counted(sum, ["unsure", "lost"]) ? [el("p", "muted", counted(sum, ["unsure", "lost"]))] : []),
    ...(next.length ? [el("p", "muted", "接下來"), el("ul", "next", ...next.map(row => {
      const node = el("a", "", row.checks.next.what);
      node.href = "#" + row.id;
      return el("li", "", el("small", "", row.checks.next.on + "　"), node);
    }))] : [])];
}

async function home() {
  const { briefs } = await call("/briefs");
  $("totals").replaceChildren(...totals(briefs));
  $("list").replaceChildren(...briefs.map(row => {
    const node = el("a", "", el("strong", "", row.title),
      el("small", "", time(row.created_at) + "　"), el("small", row.status, STATUS[row.status] + (row.status === "running" ? "，" + minutes(row.created_at) : "")),
      ...(row.checks ? [el("small", "", "　" + progress(row.checks))] : []));
    node.href = "#" + row.id;
    return el("li", "", node);
  }));
  if (!briefs.length) $("list").append(el("p", "muted", "還沒有。"));
  return briefs.some(row => row.status === "running");
}

function save(row) {
  const node = el("a");
  node.href = URL.createObjectURL(new Blob([row.markdown], { type: "text/markdown;charset=utf-8" }));
  node.download = row.title.replace(/[\\/:*?"<>|\s]+/g, " ").trim().slice(0, 60) + ".md";
  node.click();
  URL.revokeObjectURL(node.href);
}
function again(row) {
  return button("再寫一次", async event => {
    if (row.status === "done" && !confirm("會重新上網查一次，要用掉一次模型用量。要開始嗎？")) return;
    event.target.disabled = true;
    try { await ask(row.request); } catch (error) { $("status").textContent = error.message; event.target.disabled = false; }
  });
}
function given(row) {
  const { text, url, ticker } = row.request;
  return el("details", "", el("summary", "", "你給的公告"), ...(text ? [el("p", "", text)] : []),
    ...(url ? [el("p", "", link(url, url))] : []), ...(ticker ? [el("p", "", "股票代號 " + ticker)] : []));
}
function execution(row) {
  const run = row.execution;
  if (!run) return [];
  const number = value => Number.isSafeInteger(value) && value >= 0 ? value.toLocaleString("en-US") : "未回報";
  const usage = run.usage || {}, web = run.web || {};
  return [el("details", "", el("summary", "", "本次執行紀錄"),
    el("p", "", "要求的模型：" + (run.requested_model || "CLI 預設") + "；執行紀錄回報的模型：" + (run.observed_model || "未回報")),
    el("p", "", "回報用量：輸入 " + number(usage.input_tokens) + " tokens，輸出 " + number(usage.output_tokens) + " tokens；快取輸入 " + number(usage.cached_input_tokens) + " tokens。未回報的欄位不代表零用量。"),
    el("p", "", "工具紀錄：搜尋 " + number(web.observed_searches) + " 次、開頁 " + number(web.observed_opens) + " 次。網址出現在紀錄裡，仍不代表內容已核對。"),
    ...(run.failure ? [el("p", "note", run.failure.message)] : []))];
}
function check(row) {
  const doubts = row.doubts || [];
  const amount = value => value.toLocaleString("en-US", { maximumFractionDigits: 4 }) + (row.unit.startsWith("%") ? "" : " ") + row.unit;
  const branches = row.branches.map(branch => el("li", branch.met ? "met" : "",
    row.unit !== "是否" ? SIGNS[branch.op] + " " + amount(branch.value) : branch.op.startsWith(">") ? "發生" : "沒發生", "：", el("span", branch.effect, OUTCOMES[branch.effect]),
    branch.then && !branch.then.includes(OUTCOMES[branch.effect]) ? "，" + branch.then : ""));
  const result = row.settled_on ? [el("p", "", "實際 ", el("b", "", row.unit !== "是否" ? amount(row.value) : row.value ? "發生" : "沒發生"), "，",
    el("b", doubts.length ? "unsure" : row.status, OUTCOMES[doubts.length ? "unsure" : row.status]), "。" + row.said + "　", row.url ? link(row.url, host(row.url) + " ↗") : "")] : [];
  return el("li", "", el("b", "", row.what), el("br"),
    el("small", "", row.settled_on ? row.settled_on + " 查到" : row.status === "lost" ? "查了幾次都查不到"
      : row.not_seen_on ? `${row.not_seen_on} 還沒看到發生，${row.next_try} 再確認一次` : `${row.next_try} 查，${row.where}`), ...result,
    ...doubts.map(doubt => el("p", "note", "待確認：" + doubt + "。")), el("ul", "", ...branches),
    el("details", "", el("summary", "", "假說原句"), ...[...new Set(row.branches.map(branch => (branch.quote || "").replace(/^\s*[-*+]\s+|^[\s|]+|[\s|]+$/g, "").replace(/\s*\|\s*/g, "　")))].filter(Boolean).map(quote => el("p", "muted", ...inline(quote)))));
}
function checks(row) {
  const state = row.checks, box = el("details", "checks");
  const now = new Date().toLocaleDateString("sv-SE"), due = state?.checks.some(one => one.status === "waiting" && one.next_try <= now);
  const go = text => button(text, async event => {
    event.target.disabled = true;
    try { await call(`/briefs/${row.id}/checks`, {}); setTimeout(show, 1000); } catch (error) { $("status").textContent = error.message; event.target.disabled = false; }
  });
  const words = !state ? "還沒整理查核點" : state.doing === "noting" ? "正在整理查核點……" : state.doing ? "正在查到期的數字……" : progress(count(state));
  box.append(el("summary", "", "對答案：" + words));
  if (state?.error) box.append(el("p", "note", "沒有做完：" + state.error));
  if (!state?.doing && (!state?.checks.length || due)) box.append(el("div", "tools", go(due ? "現在查到期的數字" : "整理查核點")));
  if (state?.checks.length) box.append(el("p", "muted", "門檻是從假說整理出來的，偶爾會整理錯，可以點「假說原句」核對。到期後由模型上網查實際數字，支不支持由程式比大小。"), el("ul", "", ...[...state.checks].sort((a, b) => Boolean(b.settled_on) - Boolean(a.settled_on)).map(check)));
  return box;
}
function count(state) {
  const sum = Object.fromEntries(Object.keys(OUTCOMES).map(key => [key, 0]));
  for (const one of state.checks) sum[one.doubts?.length ? "unsure" : one.status]++;
  const next = state.checks.filter(one => one.status === "waiting").map(one => one.next_try).sort()[0];
  return { ...sum, next: next && { on: next } };
}
async function brief(id) {
  const row = await call("/briefs/" + id);
  if (location.hash.slice(1) !== id) return false;
  if (shown === id) {  // Only what is still going on is drawn again, so that the reader keeps the place.
    const old = document.querySelector(".checks"), box = checks(row);
    box.open = old.open;
    old.replaceWith(box);
    return Boolean(row.checks?.doing);
  }
  document.title = row.title + " · Hypogen";
  if (row.status !== "done") {
    $("brief").replaceChildren(el("h1", "", row.title), row.status === "running"
      ? el("p", "muted", "寫作中，已經 " + minutes(row.created_at) + "。頁面可以先關掉，寫完會存著。")
      : el("p", "note", STATUS[row.status] + "：" + row.error),
      ...(row.status === "running" ? [] : [el("div", "tools", again(row))]), ...execution(row), given(row));
    return row.status === "running";
  }
  sources = new Map([...row.sources, ...row.official].reverse().map(source => [source.id, source]));
  const text = el("div", "text", render(row.brief)), title = text.querySelector("h1"), parts = [...text.querySelectorAll("h2")];
  const model = row.execution?.observed_model || (row.adapter.model && row.adapter.model + "（設定值）");
  const meta = [time(row.finished_at) + " 寫完，花了 " + minutes(row.created_at, row.finished_at), `模型自報搜尋 ${row.searches} 次，開 ${row.opens} 頁`, model].filter(Boolean).join(" · ");
  title?.remove();
  const doubts = Object.entries(DOUBTS).filter(([key]) => row.doubts[key].length)
    .map(([key, words]) => el("p", "note", words, ...row.doubts[key].map(cite)));
  if (row.sources.length && row.doubts.source_verification !== "available") {
    doubts.push(el("p", "note", "缺少可對帳的搜尋網址紀錄，這份報告的引用是否出現在搜尋結果中尚未確認。請打開關鍵來源核對。"));
  }
  $("brief").replaceChildren(title || el("h1", "", row.title), el("p", "muted", meta),
    el("div", "tools", button("下載 Markdown", () => save(row)), again(row)), ...doubts, ...execution(row),
    ...row.notes.map(note => el("p", "muted", note)), checks(row),
    el("details", "toc", el("summary", "", "目錄"), el("ol", "", ...parts.map(part =>
      el("li", "", button(part.textContent, () => part.scrollIntoView({ behavior: "smooth" })))))),
    text,
    el("h2", "", `資料來源（${sources.size}）`), el("ul", "sources", ...[...row.official, ...row.sources].map(source => el("li", "", ...described(source)))),
    ...(row.unread.length ? [el("h2", "", "沒有讀到內容的文件"), el("ul", "sources", ...row.unread.map(file => el("li", "", link(file.url, host(file.url) + " ↗"), el("p", "", file.what))))] : []),
    given(row));
  shown = id;
  return Boolean(row.checks?.doing);
}

async function show() {
  clearTimeout(timer);
  const id = location.hash.slice(1);
  $("home").hidden = Boolean(id);
  $("brief").hidden = $("all").hidden = !id;
  let waiting = true;
  try {
    waiting = await (id ? brief(id) : home());
    $("status").textContent = "";
  } catch (error) {
    $("status").textContent = error.message;
    waiting = !error.final;
  }
  if (waiting && location.hash.slice(1) === id) timer = setTimeout(show, 5000);
}

$("ask").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.target, go = form.querySelector(".go");
  const value = name => form.elements[name].value.trim() || null;
  go.disabled = true;
  $("problem").textContent = "";
  try {
    await ask({ text: value("text"), url: value("url"), ticker: value("ticker") });
    form.reset();
  } catch (error) {
    $("problem").textContent = error.message;
  }
  go.disabled = false;
});
$("peek-close").addEventListener("click", unpeek);
addEventListener("keydown", event => { if (event.key === "Escape") unpeek(); });
addEventListener("hashchange", () => {
  unpeek();
  shown = null;
  $("brief").replaceChildren();
  document.title = "長篇假說 · Hypogen";
  scrollTo(0, 0);
  show();
});
show();
