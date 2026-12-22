import { notePath, renderAnalyst, suggestedFocus } from "./analyst.js?v=2";
import { renderTranslation } from "./forecast-translation.js?v=55";
import { renderJoint } from "./joint.js?v=20261215-v16";
import { exampleLabels, questionBank } from "./question-bank.js";
import { disposeHypothesisTree, renderHypothesisTree } from "./hypothesis-tree.js?v=20261130-1";

const $ = (selector) => document.querySelector(selector);
const all = (selector) => [...document.querySelectorAll(selector)];
const historyKey = "hypogen-workbench-v1";

function readHistory() {
  try {
    const value = JSON.parse(localStorage.getItem(historyKey) || "[]");
    return Array.isArray(value) ? value.filter((entry) => entry && entry.id && entry.revision) : [];
  } catch {
    return [];
  }
}

const state = { report: null, tab: "overview", action: "question", busy: false, history: readHistory(), config: {} };
let pendingExercise = null;
let previewSelection = null;
const modes = { fixture: "公開資料預覽", codex: "Codex CLI", live: "模型 API" };
const profiles = [12, 16, 17, 18, 19, 20];
const automaticProfiles = ["v18", "v19", "v20"];
const directions = { long_if: "條件式偏多", short_if: "條件式偏空", watch: "觀察" };
const stances = { bull: "多方", bear: "空方", wait: "觀望" };
const roles = { upstream: "上游", downstream: "下游", alternative: "替代與同業" };
const money = new Intl.NumberFormat("zh-TW", { maximumFractionDigits: 8 });

function node(tag, value, className) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (value !== undefined && value !== null) element.textContent = value;
  return element;
}

function dateText(value) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? (value || "—") : new Intl.DateTimeFormat("zh-TW", {
    year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", timeZoneName: "short",
  }).format(date);
}

function numberText(value, signed = false) {
  if (value === null || value === undefined) return "—";
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return String(value);
  return (signed && numeric > 0 ? "+" : "") + money.format(numeric);
}

async function request(path, body) {
  const options = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  };
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = Array.isArray(data.detail)
      ? data.detail.map((item) => `${item.loc?.slice(1).join(".")}: ${item.msg}`).join("；")
      : data.detail;
    throw new Error(error || `伺服器回傳 HTTP ${response.status}`);
  }
  return data;
}

function status(message = "", error = false) {
  $("#status").textContent = message;
  $("#status").classList.toggle("error", error);
}

async function perform(task, loading, onError = (error) => status(error.message, true)) {
  if (state.busy) return;
  state.busy = true;
  all("button[type=submit], [data-example]").forEach((button) => { button.disabled = true; });
  status(loading);
  try {
    await task();
    status();
  } catch (error) {
    status();
    onError(error);
  } finally {
    state.busy = false;
    all("button[type=submit], [data-example]").forEach((button) => { button.disabled = false; });
  }
}

function switchPage(view) {
  $("#research").hidden = view !== "report";
  $("#empty").hidden = view !== "empty";
  $("#history").hidden = view !== "history";
  $("#example-preview").hidden = view !== "preview";
  $("#go-home").classList.toggle("selected", view !== "history");
  $("#go-history").classList.toggle("selected", view === "history");
}

function keepReport(report) {
  const entry = {
    id: report.report_id, revision: report.revision, target: report.target,
    kind: report.revision_kind, asOf: report.as_of, prompt: report.adapter?.prompt_version,
  };
  state.history = [entry, ...state.history.filter((item) => item.id !== entry.id || item.revision !== entry.revision)].slice(0, 50);
  try {
    localStorage.setItem(historyKey, JSON.stringify(state.history));
  } catch {
    // The current page still retains history when browser storage is unavailable.
  }
}

function versionName(entry) {
  if (entry.revision === 1) return profiles.includes(entry.prompt) ? "V" + entry.prompt + " 原稿" : "原稿";
  if (entry.kind === "regeneration") return "V16 重新生成";
  return { earnings_scenario: "盈利重算", earnings_consensus: "共識快照", scenario: "情境重算",
    evidence_follow_up: "補搜證據", linkage_follow_up: "業務連動追問" }[entry.kind] || "研究版本";
}

function versionButton(entry, includeTarget) {
  const button = node("button", null, "version-row");
  button.type = "button";
  button.append(node("span", (includeTarget ? `${entry.target} · ` : "") + versionName(entry)),
    node("span", `v${entry.revision}`, "badge"));
  if (state.report?.report_id === entry.id && state.report?.revision === entry.revision) button.setAttribute("aria-current", "page");
  button.addEventListener("click", () => perform(() => loadReport(entry.id, entry.revision), "正在開啟版本…"));
  return button;
}

function renderHistory() {
  const entries = state.history;
  $("#history-list").replaceChildren(...(entries.length
    ? entries.map((entry) => versionButton(entry, true))
    : [node("p", "尚未開啟任何報告。", "notice")]));
  const matching = entries.filter((entry) => entry.id === state.report?.report_id).sort((a, b) => a.revision - b.revision);
  if (state.report && !matching.some((entry) => entry.revision === 1)) {
    matching.unshift({ id: state.report.report_id, target: state.report.target, revision: 1 });
  }
  $("#versions").replaceChildren(...matching.map((entry) => versionButton(entry, false)));
}

function metric(label, value, unit) {
  const box = node("article", null, "metric");
  box.append(node("div", label, "metric-label"),
    node("div", value, "metric-value" + (String(value).startsWith("-") ? " negative" : "")),
    node("div", unit, "metric-unit"));
  return box;
}

function heading(title, hint) {
  const element = node("div", null, "section-title");
  element.append(node("h2", title));
  if (hint) element.append(node("span", hint));
  return element;
}

function fields(rows) {
  const result = node("dl", null, "details");
  for (const [label, value] of rows) {
    if (!value) continue;
    const group = node("div");
    group.append(node("dt", label), node("dd", value));
    result.append(group);
  }
  return result;
}

function openEvidence(ref) {
  selectTab("evidence");
  const evidence = document.getElementById(`evidence-${ref}`);
  if (evidence) {
    evidence.open = true;
    evidence.scrollIntoView({ block: "center" });
    evidence.querySelector("summary").focus({ preventScroll: true });
  }
}

function evidenceLinks(refs = []) {
  const links = node("p", null, "small");
  for (const ref of refs) {
    const link = node("a", ref);
    link.href = `#evidence-${encodeURIComponent(ref)}`;
    link.addEventListener("click", (event) => {
      event.preventDefault();
      openEvidence(ref);
    });
    if (links.childNodes.length) links.append(" · ");
    links.append(link);
  }
  return links;
}

const reviewCache = new WeakMap();

function objectivePanel(report, cards) {
  const box = node("details", null, "item");
  const actions = node("div", null, "item-header");
  actions.style.flexWrap = "wrap";
  const output = node("div");
  output.setAttribute("aria-live", "polite");
  box.append(node("summary", "依證據重選與修訂假說"), node("p",
    "依可查核欄位、標的與證據重疊重選。分數只反映結構完整度。保留原稿，離開報告前可下載覆核紀錄。", "form-note"),
    actions, output);
  function show(result) {
    const statusText = {
      improved: "採用新稿", no_gain: "保留原選擇", generation_failed: "模型未完成，保留上次結果",
      unknown_parent: "找不到原稿", citation_outside_parent: "超出原稿引文範圍",
      missing_exact_span: "缺少原文依據", partial_number: "引文截斷數字",
      blank_duplicate_or_length: "欄位不完整或重複", unverified_number: "數字未通過查核",
      unverified_reference: "引用未通過查核",
    };
    const selected = result.final.selected_ids.map(id => result.candidates.find(c => c.id === id)).filter(Boolean);
    const score = value => Number(value.toFixed(2));
    output.replaceChildren(heading("覆核後的選擇", "初選結構分 " + score(result.initial.objective)));
    for (const step of result.trace) {
      output.append(node("p", `第 ${step.round} 輪 · ${statusText[step.status] || "未採用"} · ${score(step.before.objective)} → ${score(step.after.objective)}`, "small"));
    }
    const save = node("button", "下載覆核紀錄 JSON", "button quiet");
    save.type = "button";
    save.addEventListener("click", () => {
      const link = node("a");
      link.href = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: "application/json" }));
      link.download = `review-${report.report_id}-v${report.revision}.json`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    });
    output.append(save, cards(selected, true));
    box.open = true;
  }
  function action(label, rounds) {
    const button = node("button", label, "button quiet");
    button.type = "button";
    button.addEventListener("click", () => perform(async () => {
      const path = `/reports/${encodeURIComponent(report.report_id)}/revisions/${report.revision}/hypothesis-review`;
      const result = await request(path, { rounds });
      reviewCache.set(report, result);
      if (box.isConnected) show(result);
      else if (state.report === report && ["overview", "earnings"].includes(state.tab)) selectTab(state.tab);
    }, rounds ? "模型正在逐輪修訂，請稍候…" : "正在檢查候選與證據…"));
    actions.append(button);
  }
  action("只重選，不呼叫模型", 0);
  if (["codex", "live"].includes(state.config.mode)) action("交給模型修訂兩輪", 2);
  if (reviewCache.has(report)) show(reviewCache.get(report));
  return box;
}

function hypothesisShortlistBlock(report) {
  const fragment = document.createDocumentFragment();
  const shortlist = report.hypothesis_shortlist;
  if (!shortlist) return fragment;

  const sourceLabels = { business_linkages: "連動業務", hypotheses: "主假說", stance_cases: "多立場情境" };
  const stanceLabels = { ...stances, base: "基準" };
  const candidates = shortlist.candidates || [];
  const byId = new Map(candidates.map((candidate) => [candidate.id, candidate]));
  const selected = [...new Set(shortlist.selected_ids || [])].map((id) => byId.get(id)).filter(Boolean);
  const selectedIds = new Set(selected.map((candidate) => candidate.id));
  const remaining = candidates.filter((candidate) => !selectedIds.has(candidate.id));
  const section = node("section", null, "hypothesis-shortlist");
  section.setAttribute("aria-label", "跨欄假說清單");
  section.append(heading("跨欄假說清單", `先列 ${selected.length} 條 · 共 ${candidates.length} 條候選`),
    node("p", shortlist.selection_method === "reviewed_mechanisms"
      ? "V17 · 優先查核直接指標、明確門檻及較早可驗證的劇本。同類驅動延後。順位不代表獲利機率。"
      : shortlist.selection_method === "joint_prior"
      ? "V16 依預設先驗及聯合效用選取。最新查核結果請見聯合決策。"
      : (report.adapter?.prompt_version === 12 ? "V12 · " : "") + "依原稿欄位順序整理；完整候選與原始假說保留。", "small"),
    node("p", "引用可追溯，推論待覆核。", "form-note"));

  const sourceLocation = (path) => {
    const parts = String(path).split("/").filter(Boolean);
    const label = sourceLabels[parts[0]];
    if (!label || !/^\d+$/.test(parts[1] || "")) return label || "原稿";
    const index = Number(parts[1]) + 1;
    return parts[0] === "stance_cases" && parts[2] === "cases" && /^\d+$/.test(parts[3] || "")
      ? `${label}第 ${index} 組 · 第 ${Number(parts[3]) + 1} 條`
      : `${label}第 ${index} 條`;
  };
  const cards = (rows, reviewed = false) => {
    const items = node("div", null, "cards");
    for (const candidate of rows) {
      const source = sourceLabels[candidate.source_field] || "原稿假說";
      const stance = stanceLabels[candidate.stance] || candidate.stance || "待確認立場";
      const item = node("article", null, "item");
      if (reviewed) item.dataset.reviewId = candidate.id;
      else item.dataset.shortlistId = candidate.id;
      const head = node("div", null, "item-header");
      head.append(node("h3", candidate.title || `${stance} · ${source}`),
        node("span", `${source} · ${stance}`, "badge"));
      const locations = [...new Set((candidate.source_paths || []).map(sourceLocation))];
      item.append(head, fields([
        ["研究標的", candidate.target], ["研究期間", candidate.horizon],
        ["傳導機制", candidate.mechanism], ["條件／查核時機", candidate.condition],
        ["比較基準", candidate.baseline], ["財務影響", candidate.financial_effect],
        ["可驗證預測", candidate.prediction], ["推翻條件", candidate.invalidation],
        ["公開查核", candidate.public_check], ["替代解釋", candidate.rival],
        ["區分方式", candidate.discriminator], ["比較基準出處", candidate.anchor_id],
        ["損益翻轉", candidate.flip], ["現在可查", candidate.check_now],
        ["覆核意見", candidate.reason], ["原稿位置", locations.join("、")],
        ["待查假設", (candidate.assumption_ids || []).join("、")],
      ]));
      if (candidate.evidence_ids?.length) item.append(node("p", "來源證據", "small"), evidenceLinks(candidate.evidence_ids));
      items.append(item);
    }
    return items;
  };

  if (selected.length) section.append(cards(selected));
  else section.append(node("p", candidates.length
    ? "本版本尚未指定先列假說，可展開查看全部候選。"
    : "本版本尚無可列出的跨欄假說，請查看下方原始假說與待查事項。", "notice"));
  if (remaining.length) {
    const more = node("details", null, "item");
    more.append(node("summary", `查看${selected.length ? "其餘" : "全部"} ${remaining.length} 條候選`), cards(remaining));
    section.append(more);
  }
  if (shortlist.gaps?.length) {
    const gaps = node("div", null, "notice");
    gaps.append(node("h3", "來源待查事項"));
    for (const gap of shortlist.gaps) {
      if (gap.text) gaps.append(node("p", `${sourceLabels[gap.source_field] || "原稿"}：${gap.text}`));
    }
    section.append(gaps);
  }
  if (candidates.length && report.report_id) section.append(objectivePanel(report, cards));
  fragment.append(section);
  return fragment;
}

function opportunityBlock(report) {
  const { trade_opportunities: ideas = [], trade_opportunities_gap: gap } = report.assessment || {};
  const fragment = document.createDocumentFragment();
  fragment.append(heading("延伸交易機會", `${ideas.length} 項`));
  if (!ideas.length) {
    fragment.append(node("p", gap || "本版本沒有可列名的延伸標的。", "notice"));
    return fragment;
  }
  const items = node("div", null, "cards");
  for (const idea of ideas) {
    const item = node("article", null, "item");
    const head = node("div", null, "item-header");
    head.append(node("h3", idea.company), node("span", directions[idea.direction] || "觀察", "badge"));
    item.append(head, fields([
      ["交易標的", idea.ticker || "待確認"], ["財務傳導", idea.earnings_path], ["催化劑", idea.catalyst],
      ["觸發條件", idea.trigger], ["失效條件", idea.invalidation], ["交易前待查", idea.evidence_gap],
    ]), evidenceLinks(idea.evidence_ids));
    items.append(item);
  }
  fragment.append(items);
  return fragment;
}

function businessLinkageBlock(report, scope = null) {
  const fragment = document.createDocumentFragment();
  if (!report.business_linkages) return fragment;
  const paths = scope ? report.business_linkages.filter(path => path.scope === scope) : report.business_linkages;
  if (scope && !paths.length) return fragment;
  fragment.append(heading("連動業務假說"));
  const items = node("div", null, "cards");
  for (const path of paths) {
    const item = node("article", null, "item");
    const head = node("div", null, "item-header");
    const scopeLabel = path.scope === "internal" ? "公司內部" : "其他公司";
    head.append(node("h3", `${path.origin_business} → ${path.affected_company} · ${path.affected_business}`),
      node("span", `${scopeLabel} · ${stances[path.linked_stance]}`, "badge"));
    item.append(head, fields([
      ["排序理由", path.ranking_reason],
      ["傳導機制", path.mechanism], ["必要條件", path.condition], ["比較基準", path.baseline],
      ["財務影響", path.financial_effect], ["其他解釋", path.alternative_explanation],
      ["公開查核", `${path.public_source} · ${path.observation_period} · ${path.metric}`],
      ["可驗證預測", path.prediction], ["推翻條件", path.invalidation], ["覆核期限", path.deadline],
    ]), node("p", "起點證據", "small"), evidenceLinks(path.origin_evidence_ids),
    node("p", "受影響業務證據", "small"), evidenceLinks(path.affected_evidence_ids));
    items.append(item);
  }
  if (items.childNodes.length) fragment.append(items);
  if (report.business_linkage_gap) fragment.append(node("p", report.business_linkage_gap, "notice"));
  return fragment;
}

function scenarioBlock(report) {
  const fragment = document.createDocumentFragment();
  if (!report.stance_cases) return fragment;
  const labels = { bull: "多方", base: "基準", bear: "空方", wait: "觀望" };
  const directions = { up: "增加", down: "減少", flat: "持平", unknown: "待查" };
  fragment.append(heading("多立場情境與劇本"));
  for (const group of report.stance_cases) {
    fragment.append(node("h3", labels[group.stance]));
    for (const scenario of group.cases) {
      const item = node("details", null, "item");
      item.append(node("summary", scenario.title), fields([
        ["驅動因素", scenario.driver], ["成立條件", scenario.conditions.join("、")],
        ["傳導機制", scenario.mechanism], ["比較基準", scenario.baseline],
        ["財務影響", `${scenario.financial_metric}${directions[scenario.direction]}。${scenario.scale_basis_or_gap}`],
        ["公開查核", `${scenario.public_source} · ${scenario.observation_period} · ${scenario.public_metric}`],
        ["覆核日", scenario.review_by], ["可驗證預測", scenario.prediction], ["推翻條件", scenario.falsifier],
      ]), evidenceLinks(scenario.evidence_ids));
      fragment.append(item);
    }
    if (group.evidence_gap) fragment.append(node("p", group.evidence_gap, "notice"));
  }
  return fragment;
}

const axisLabels = {
  price: "價格", volume: "數量", unit_cost: "單位成本", fixed_cost: "固定成本",
  mix: "產品組合", timing: "時點", substitution: "替代", bottleneck: "瓶頸",
  expectations: "市場預期", second_order: "間接影響", financing: "融資", other: "其他",
};
const intensityLabels = { low: "低", medium: "中", high: "高" };

function discriminationCheck(audit) {
  const routes = {
    single: "查核主要指標",
    paired: "兩項指標須合併判讀",
    control: "優先查核對照指標",
  };
  const box = node("div", null, "auto-check");
  box.append(node("strong", routes[audit.route]));
  const control = audit.control;
  const rows = [];
  if (control) {
    rows.push([audit.route === "single" ? "選查對照" : "對照指標", [control.scope, control.metric, control.period].join(" · ")],
      ["對照來源", control.source], ["對照條件", control.yes + " ／ " + control.no]);
    if (control.access === "uncertain") rows.push(["資料限制", "尚待確認該來源是否公開所需欄位。"]);
  }
  rows.push(["混淆因素", audit.confounder], ["成立假設", audit.assumption]);
  box.append(fields(rows));
  return box;
}

function observationPaths(row) {
  const compare = node("div", null, "auto-paths");
  const labels = {
    mechanism: "符合原解釋", rival: "符合競爭解釋",
    both: "兩種解釋皆可能", neither: "兩種解釋皆不符",
  };
  const cases = row.audit ? row.audit.cells : [
    { decision: "mechanism", observation: row.expected, update: row.update },
    { decision: "rival", observation: row.alternative, update: row.alternative_update },
  ];
  for (const cell of cases) {
    const path = node("div");
    path.dataset.decision = cell.decision;
    path.append(node("strong", labels[cell.decision]), node("p", cell.observation), node("p", "→ " + cell.update));
    compare.append(path);
  }
  return compare;
}

function researchQuestion(row, tied) {
  const item = node("article", null, "auto-card");
  const head = node("div", null, "auto-head");
  head.append(node("span", (tied ? "並列 " : "") + "第 " + row.rank + " 順位", "auto-rank"),
    node("span", row.stance + " · " + (axisLabels[row.axis] || row.axis), "auto-stance"),
    node("span", row.action === "ask" ? "擬立即查核" : "擬等待揭露",
      row.action === "ask" ? "badge" : "badge auto-wait"));
  item.append(head, node("h3", row.question));
  if (!row.audit) item.append(node("p", row.mechanism));
  item.append(fields([
    ["原解釋", row.audit && row.mechanism], ["競爭解釋", row.audit && row.rival],
    ["損益翻轉", row.profit_flip], ["查核指標", [row.scope, row.metric, row.period].join(" · ")],
    ["預定來源", row.source],
  ]));
  if (row.business_model_review) {
    item.append(node("p", row.business_model_review.notice, "small"));
    for (const lead of (row.business_model_review.cited_literal_leads || [])) {
      item.append(node("p", "商業模式字面線索　" + lead.literal + "（" + lead.evidence_id + "；語境待核）", "small"));
    }
  }
  if (row.public_lookup) {
    const risk = row.public_lookup.risks?.length ? " 請留意：" + row.public_lookup.risks.join("、") + "可能不公開。" : "";
    item.append(node("p", row.public_lookup.notice + risk, "small"));
    for (const p of row.public_lookup.visible_metric_candidates || []) {
      item.append(node("p", "輸入中的指標線索（口徑及可取得性待核）：" + p.metric_label + " · " + p.excerpt + "（" + p.evidence_id + "）", "small"));
    }
  }
  if (row.proxy) item.append(node("p", "這是代理指標，無法單獨判斷成因。", "small"));
  if (row.audit) item.append(discriminationCheck(row.audit));
  const contrast = node("details");
  const title = "反問與改判條件" + (row.audit ? " · " + row.audit.cells.length + " 種觀察結果" : "");
  contrast.append(node("summary", title),
    fields([["關鍵變數", row.driver], ["比較基準", row.baseline],
      ["競爭解釋", !row.audit && row.rival], ["反問", row.counter_question]]), observationPaths(row),
    node("p", "估計影響 " + intensityLabels[row.impact] + " · 查核成本 " + intensityLabels[row.effort] +
      " · 排序分數 " + numberText(row.score), "small"));
  if (row.rationale) contrast.append(node("p", row.rationale, "small"));
  if (row.evidence_ids?.length) contrast.append(evidenceLinks(row.evidence_ids));
  const fill = node("button", "帶入追問欄", "button quiet");
  fill.type = "button";
  fill.addEventListener("click", () => {
    selectAction("question");
    $("#question").value = row.question;
    $("#question").focus();
  });
  contrast.append(fill);
  item.append(contrast);
  return item;
}

function industryBlock(graph, selected) {
  const box = node("section", null, "industry-map");
  box.setAttribute("aria-label", "產業關係探索");
  const routes = graph.routes;
  const names = routes.filter(r => r.basis === "mention").length;
  box.append(heading("產業關係探索", names + " 條具名線索 · " + (routes.length - names) + " 條角色假設"),
    node("p", graph.notice, "small"));
  for (const gap of graph.gaps) box.append(node("p", gap, "notice"));
  if (!routes.length) return box;
  const controls = node("div", null, "industry-tabs");
  const list = node("div", null, "industry-paths");
  const picks = new Set(selected.map(row => row.route_id));
  for (const [kind, title] of [["all", "所有路徑"], ["mention", "具名線索"], ["role", "角色假設"]]) {
    const button = node("button", title);
    button.type = "button";
    button.setAttribute("aria-pressed", String(kind === "all"));
    if (kind !== "all" && !routes.some(r => r.basis === kind)) button.disabled = true;
    button.addEventListener("click", () => {
      for (const tab of controls.children) tab.setAttribute("aria-pressed", String(tab === button));
      for (const row of list.children) row.hidden = kind !== "all" && row.dataset.basis !== kind;
    });
    controls.append(button);
  }
  for (const r of routes) {
    const card = node("details", null, "industry-path");
    card.dataset.basis = r.basis;
    const title = node("summary");
    const q = r.check;
    const trail = node("span", null, "industry-trail");
    for (const [index, name] of r.path.entries()) {
      if (index) trail.append(node("span", "→", "industry-arrow"));
      trail.append(node("span", name));
    }
    title.append(node("strong", r.label), trail,
      node("small", (r.basis === "mention" ? "具名待核" : "角色假設") + (picks.has(r.id) ? " · 入選" : "")));
    card.append(title, node("h3", q.question), fields([
      ["競爭解釋", q.rival], ["查核", q.metric + " · " + q.period], ["公開來源", q.source],
      ["交叉核對", r.cross_check],
      ...(graph.priority_slots ? [["大於零", q.update], ["零或負值", q.alternative_update]] :
        [["限制", "這條線索尚未通過反證查核，不能單憑指標正負改判。"]]),
      ["損益翻轉", q.profit_flip],
    ]));
    if (r.evidence_ids.length) card.append(evidenceLinks(r.evidence_ids));
    const ask = node("button", "帶入追問欄", "button quiet");
    ask.type = "button";
    ask.addEventListener("click", () => {
      selectAction("question");
      $("#question").value = q.question;
      $("#question").focus();
    });
    card.append(ask);
    list.append(card);
  }
  box.append(controls, list);
  return box;
}

function autoQuestionBlock(auto) {
  const section = node("section", null, "auto-questions");
  section.id = "auto-questions";
  section.setAttribute("aria-label", "自動產生的交易研究問題");
  section.append(heading("交易研究問題", auto.event_type),
    node("p", auto.verified_sources ? "已附截止前的來源，原文和因果關係仍需核對。" :
      "輸入內容尚未核實。下列問題與試算均以輸入成立為前提。", "auto-basis"));
  if (auto.discrimination) {
    section.append(node("p", "只在列出的假設與兩種解釋下判讀。資料缺漏時暫不改判，觀察結果也無法單獨證明因果。", "small"));
  }
  if (auto.industry) {
    section.append(industryBlock(auto.industry, auto.selected),
      heading("優先查核", auto.discrimination ? "僅列通過反證查核的問題" : "產業問題預留 " + auto.industry.priority_slots + " 題，空缺可遞補"));
  }
  if (auto.selected.length) {
    section.append(node("p", "順位反映查核優先度，無法推估交易報酬。" +
      (auto.top_tied ? " 最高順位並列，同分題目沒有先後之分。" : "") +
      (auto.cutoff_tied ? " 題數限制使部分同分題目未列出。" : ""), "small"));
    const cards = node("div", null, "cards");
    for (const row of auto.selected) {
      const tied = (auto.top_tied && row.rank === auto.selected[0].rank) ||
        auto.selected.some(other => other !== row && other.rank === row.rank);
      cards.append(researchQuestion(row, tied));
    }
    section.append(cards);
  } else {
    section.append(node("p", "目前沒有足夠證據選出可區分解釋的問題。", "notice"));
  }
  if (auto.selection) section.append(node("p", auto.selection.notice, "small"));
  if (auto.pending?.length) {
    section.append(heading("待補資料", auto.pending.length + " 題尚無法區分解釋"));
    for (const row of auto.pending) {
      const block = node("details", null, "item auto-pending");
      block.open = !!row.lead || (!auto.selection && !auto.selected.length);
      block.append(node("summary", row.question));
      if (row.lead) {
        const lead = row.lead;
        if (row.priority) block.append(node("p", row.priority.reason, "small"));
        if (row.path) block.append(fields([["原文線索", row.path.signal]]));
        block.append(node("p", "探索線索 · 尚不能據此改判", "small"), fields([
          ["比較基準", lead.baseline], ["反問", lead.counter_question],
          ["可能解釋", lead.mechanism], ["另一種可能", lead.rival],
          ["待核指標", [lead.scope, lead.metric, lead.period].join(" · ")],
          ["擬查來源", lead.source], ["損益翻轉", lead.profit_flip],
        ]));
      }
      block.append(fields([
        ["暫緩原因", row.reason], ["混淆因素", row.confounder], ["還需查核", row.needed],
      ]));
      if (row.lead) {
        if (row.path && row.lead.evidence_ids?.length) block.append(evidenceLinks(row.lead.evidence_ids));
        const ask = node("button", "追查缺少的資料", "button quiet");
        ask.type = "button";
        ask.addEventListener("click", () => {
          selectAction("question");
          $("#question").value = row.question + " 請先核對資料缺口。 " + row.needed;
          $("#question").focus();
        });
        block.append(ask);
      }
      section.append(block);
    }
  }
  const calculations = auto.finance.calculations;
  if (calculations.length) {
    section.append(heading("財務試算", "展開可查看算式及成立條件"));
    for (const calc of calculations) {
      const block = node("details", null, "item auto-calculation");
      const title = node("summary", calc.label + "　");
      title.append(node("strong", calc.value));
      block.append(title, fields([["算式", calc.formula], ["假設與限制", calc.assumption]]));
      if (calc.evidence_ids?.length) block.append(evidenceLinks(calc.evidence_ids));
      section.append(block);
    }
  }
  if (auto.market?.length) {
    const market = node("details", null, "item");
    market.append(node("summary", "市場預期與財務情境"));
    for (const line of auto.market) market.append(node("p", line, "form-note"));
    section.append(market);
  }
  const gaps = [...new Set([...(auto.gaps || []), ...(auto.finance.gaps || [])])];
  if (gaps.length || auto.rejected?.length) {
    const audit = node("details", null, "item auto-audit");
    audit.open = auto.selected.length === 0;
    audit.append(node("summary", "資料缺口與未入選原因"));
    for (const gap of gaps) audit.append(node("p", gap, "form-note"));
    for (const entry of auto.rejected || []) {
      audit.append(node("p", entry.question), node("p", entry.reason, "form-note"));
    }
    section.append(audit);
  }
  return section;
}

function supplyFollowUp(question) {
  const fill = node("button", "帶入追問欄", "button quiet");
  fill.type = "button";
  fill.addEventListener("click", () => {
    selectAction("question");
    $("#question").value = question;
    $("#question").focus();
  });
  return fill;
}

function capacityBlock(row) {
  const block = node("article", null, "auto-card capacity-summary");
  const gate = row.binding.join("、");
  block.append(node("h3", row.period + " · " + gate + "限制交付上限"));
  const maximum = Math.max(1, ...row.stages.map(stage => stage.value));
  for (const stage of row.stages) {
    const line = node("div", null, "capacity-line");
    const bar = node("span", null, "capacity-track");
    const value = node("span");
    value.style.width = (100 * stage.value / maximum) + "%";
    bar.append(value);
    line.classList.toggle("binding", row.binding.includes(stage.name));
    line.append(node("span", stage.name), bar, node("span", numberText(stage.value) + " " + row.unit));
    block.append(line);
  }
  const totals = node("div", null, "capacity-totals");
  for (const [label, value] of [["可交付上限", row.throughput], ["需求缺口", row.unmet], ["放寬單站最多可增", row.unlock]]) {
    const cell = node("div");
    cell.append(node("span", label), node("strong", numberText(value) + " " + row.unit));
    totals.append(cell);
  }
  block.append(totals);
  if (row.next_binding?.length) block.append(node("p", "下一個限制　" + row.next_binding.join("、")));
  block.append(node("p", row.assumption, "small"));
  const details = node("details");
  details.append(node("summary", "查看試算依據"), node("p", row.formula));
  if (row.evidence_ids.length) details.append(evidenceLinks(row.evidence_ids));
  else details.append(node("p", "根據待核輸入試算。", "small"));
  block.append(details, supplyFollowUp(`${row.period}的交付量受${gate}限制。若只調整一個環節，還缺哪些條件才能增加實際交付與毛利？`));
  return block;
}

function supplyResearchBlock(supply) {
  const { search, paths, capacity, chains = [], gaps } = supply;
  const section = node("section", null, "auto-questions supply-research");
  section.id = "supply-research";
  section.append(heading("供應鏈與瓶頸", `${paths.length} 條影響路徑`));
  const audit = node("div", null, "auto-basis");
  const states = {
    history: "歷史回放", local: "可依輸入試算", covered: "已有查核線索",
    quiet: "暫無補查需求", unavailable: "無法補查",
    hit: "沿用快取來源", negative_hit: "前次未找到資料，暫不重查", searched: "已補查",
    empty: "補查無結果", failed: "補查未完成", in_flight: "同一事件補查中",
    past_cutoff: "已過查核時點", off: "未開啟補查",
  };
  audit.append(node("strong", states[search.status] || (search.calls ? "補查紀錄" : "未補查")),
    node("p", search.reason));
  if (search.focus) audit.append(node("p", "查核重點　" + search.focus));
  audit.append(node("p", `建稿時 · 補查 ${search.calls} 輪 · 網頁操作 ${search.web_actions} 次 · 採用 ${search.accepted} 份來源`, "small"));
  if (search.domains?.length) audit.append(node("p", "限定網域　" + search.domains.join("、"), "small"));
  if (search.source_ids?.length) audit.append(evidenceLinks(search.source_ids));
  if (search.expires_at) audit.append(node("p", "補查快取到期時間　" + new Date(search.expires_at).toLocaleString("zh-TW"), "small"));
  if (supply.signals?.length) {
    const hints = node("details");
    hints.append(node("summary", "查看觸發線索的字句"));
    hints.append(node("p", "系統從輸入與可見資料比對用語。請查核它是否指向本次事件、同一產品和期間。", "small"));
    const shown = new Set();
    for (const signal of supply.signals) {
      const key = JSON.stringify([signal.evidence_id, signal.signal]);
      if (shown.has(key)) continue;
      shown.add(key);
      const labels = supply.signals.filter(s => s.evidence_id === signal.evidence_id && s.signal === signal.signal);
      hints.append(node("strong", labels.map(s => s.label).join("、")), node("p", signal.signal));
      hints.append(signal.evidence_id ? evidenceLinks([signal.evidence_id]) : node("p", "輸入待核", "small"));
    }
    audit.append(hints);
  }
  section.append(audit);
  for (const row of capacity) section.append(capacityBlock(row));
  for (const path of paths) {
    const card = node("article", null, "auto-card supply-path");
    const head = node("div", null, "auto-head");
    head.append(node("span", path.kind_label, "auto-rank"), node("span", path.product, "auto-stance"),
      node("span", path.status_label, "badge"));
    card.append(head, node("h3", path.question), node("p", [path.actor, path.affected].join(" → "), "supply-flow"),
      fields([["事件線索", path.signal], ["如何查核", path.check], ["查核期間", path.when]]));
    const details = node("details");
    details.append(node("summary", "比較解釋與損益條件"),
      fields([["影響機制", path.mechanism], ["競爭解釋", path.rival], ["損益翻轉", path.flip]]));
    if (path.evidence_ids.length) card.append(evidenceLinks(path.evidence_ids));
    else details.append(node("p", "尚無原文引證，需核對關係與事件曝險。", "small"));
    card.append(details, supplyFollowUp(path.question));
    section.append(card);
  }
  if (chains.length) section.append(heading("跨環節追查"));
  for (const chain of chains) {
    const item = node("article", null, "auto-card");
    item.append(node("p", chain.route, "supply-flow"), node("h3", chain.question));
    if (chain.evidence_ids.length) item.append(evidenceLinks(chain.evidence_ids));
    item.append(supplyFollowUp(chain.question));
    section.append(item);
  }
  if (gaps.length) {
    const missing = node("details", null, "item auto-audit");
    missing.open = !paths.length;
    missing.append(node("summary", `供應鏈資料缺口 · ${gaps.length} 項`));
    for (const gap of gaps) missing.append(node("p", gap, "form-note"));
    section.append(missing);
  }
  return section;
}

function memoryReportLink({ report_id, revision, evidence_ids, source_evidence_ids }) {
  const params = new URLSearchParams({ report: report_id, revision });
  const link = node("a", `來源報告 ${report_id.slice(0, 8)} · 第 ${revision} 版`, "small");
  const evidence = source_evidence_ids?.[0] || evidence_ids?.[0];
  if (evidence) {
    params.set("evidence", evidence);
    link.append(" · 查看引文 " + evidence);
  }
  link.href = "?" + params;
  link.target = "_blank";
  link.rel = "noopener";
  return link;
}

function worldMemoryBlock(memory) {
  const { lessons, leads, guidance } = memory;
  const links = [...memory.links];
  const mode = memory.mode === "replay" ? "含歷史回放練習" : "排除歷史回放";
  const kinds = { refuted: "機制被反證", conflicting: "證據衝突", competing: "另有解釋也獲支持",
    supported: "機制獲支持", unknown: "尚待查證", calibration: "預測校準", relation: "產業關係" };
  const section = node("section", null, "auto-questions");
  section.id = "world-memory-report";
  section.append(heading("跨事件研究記憶", `${mode} · 截止 ${dateText(memory.as_of)}`),
    node("p", memory.notice, "small"));
  if (!leads.length) section.append(node("p", "截至研究時點，同一資料庫中沒有可延伸的相關線索。", "notice"));
  for (const lead of leads) {
    const item = node("details", null, "item memory-lead");
    const kind = { chain: "兩段供應關係", split: "同產品供應商比較" }[lead.route] || kinds[lead.kind] || lead.kind;
    item.append(node("summary", lead.question), fields([
      ["線索來源", kind], ["查核方向", lead.mechanism],
      ["另一解釋", lead.rival], ["查核方法", lead.source], ["改判條件", lead.flip],
    ]));
    item.append(memoryReportLink(lead));
    const via = lead.via_reference;
    if (via) {
      const next = node("p", `${via.source} → ${via.destination} · ${via.product} · `, "small");
      if (via.report_id === lead.report_id && via.revision === lead.revision &&
        via.evidence_ids[0] === lead.source_evidence_ids[0]) {
        next.append("兩家供應商出自同一段引文。");
      } else {
        next.append(memoryReportLink(via));
      }
      item.append(next);
      if (!links.some(link => link.report_id === via.report_id && link.revision === via.revision &&
        link.source === via.source && link.destination === via.destination && link.product === via.product)) {
        links.push(via);
      }
    }
    section.append(item);
  }
  const sources = node("details", null, "item auto-audit memory-sources");
  sources.append(node("summary", `查閱來源 · ${links.length} 條關係、${lessons.length} 筆查核紀錄`));
  if (memory.mode === "replay") sources.append(node("p", $("#world-memory-replay").textContent, "form-note"));
  for (const row of links) {
    const source = node("article", null, "auto-check");
    const pair = [row.source, row.destination].join(row.relation === "supply" ? " → " : " 與 ");
    source.append(node("strong", pair), fields([
      ["產品", row.product], ["關係", row.label],
      ["依據", row.basis === "disclosed_edge" ? "原文揭露關係" : "具名線索，關係待核"],
      ["公開時間", dateText(row.published_at)], ["取得時間", dateText(row.obtained_at)],
      ["報告存入時間", dateText(row.stored_at)],
    ]), memoryReportLink(row));
    sources.append(source);
  }
  for (const row of lessons) {
    const source = node("article", null, "auto-check");
    source.append(node("strong", row.question), fields([
      ["研究標的", row.target], ["查核結果", row.label],
      ["用途", row.purpose === "live" ? "正式事前登記" : "歷史回放練習"],
      ["登記時間", dateText(row.recorded_at)],
    ]), memoryReportLink(row));
    sources.append(source);
  }
  if (guidance.length || memory.prompt_guidance?.length) {
    sources.append(node("p", $("#world-memory-note").textContent, "form-note"));
    const prompts = memory.prompt_guidance || [];
    if (prompts.length) sources.append(fields(prompts.map(text => ["本次模型提示", text])));
    else sources.append(node("p", "本次未向模型提供研究記憶提示。", "small"));
    sources.append(fields(guidance.filter(text => !prompts.includes(text)).map(text => ["本機查核建議", text])));
  }
  if (memory.fingerprint) sources.append(node("p", "記憶指紋 · " + memory.fingerprint, "form-note"));
  section.append(sources);
  return section;
}

function renderOverview(body, report) {
  if (report.world_memory) body.append(worldMemoryBlock(report.world_memory));
  const cards = report.forecast_translation?.cards;
  const baselines = report.forecast_translation?.baselines || [];
  if (baselines.length) {
    const b = baselines.find(b => b.event_update?.eps_gap || b.eps_gap) || baselines[0];
    const v = b.event_update?.values || b.values;
    const gap = b.event_update ? b.event_update.eps_gap : b.eps_gap;
    const msg = [b.key.issuer, b.key.period_end || b.key.period_label, b.key.currency,
      v?.eps ? (b.event_update ? "事件試算 EPS " : "基準 EPS ") + v.eps : "EPS 資料不足",
      gap ? "減共識中點 " + gap.vs_mid : "尚無可比 EPS 差額",
      b.unverified || b.event_update?.source?.unverified_excerpt ? "原文待核" : ""];
    body.append(node("p", msg.filter(Boolean).join(" · "), "notice"));
  }
  if (cards?.length) {
    const open = node("button", "查看財報轉譯 · " + cards.filter(c => c.rows).length + " 組試算，" +
      cards.filter(c => c.status === "needs_inputs").length + " 條待補數字", "button quiet");
    open.type = "button";
    open.onclick = () => selectTab("translation");
    body.append(open);
  }
  if (report.supply_research) body.append(supplyResearchBlock(report.supply_research));
  const auto = report.auto_questions;
  if (auto) {
    body.append(autoQuestionBlock(auto));
    if (report.competition?.calls && report.competition.accepted.length) {
      const review = node("details", null, "item");
      review.append(node("summary", "已覆核的假說與公開指標追蹤"), competingBlock(report), scenarioBlock(report));
      body.append(review);
    }
    return;
  }
  const assessment = report.assessment || {};
  const intro = node("div", null, "thesis");
  intro.append(node("h2", "核心判斷"), node("p", assessment.thesis || "查閱報告全文以取得原始研究結論。"));
  body.append(intro, fields([["首要待查", assessment.key_gap], ["下一步", assessment.next_check]]));
  if (report.competition) body.append(competingBlock(report));
  body.append(hypothesisShortlistBlock(report));
  if (report.perspective_questions?.length) {
    body.append(heading("多立場研究問題"));
    for (const group of report.perspective_questions) {
      const item = node("details", null, "item");
      item.append(node("summary", group.stance + "｜" + group.question),
        fields([["待驗前提", group.premise], ["反問", group.counter_question],
          ["查核", [group.check.source, group.check.metric, group.check.period].join("／")],
          ["依據", group.evidence_ids.join("、") || "僅依事件描述，前提待查"],
          ...group.expectations.map(row => [row.explanation, row.expected + " → " + row.update])]));
      body.append(item);
    }
  }
  if (report.hypotheses?.length) {
    body.append(heading("多空假說"));
    const items = node("div", null, "cards");
    for (const hypothesis of report.hypotheses) {
      const item = node("details", null, "item");
      item.append(node("summary", stances[hypothesis.stance] || hypothesis.stance),
        fields([["傳導機制", hypothesis.mechanism], ["催化劑", hypothesis.catalyst],
          ["可驗證預測", hypothesis.prediction], ["失效條件", hypothesis.invalidation]]));
      items.append(item);
    }
    body.append(items);
  }
  body.append(businessLinkageBlock(report), scenarioBlock(report), opportunityBlock(report));
}

function renderSupply(body, report) {
  if (report.supply_research) body.append(supplyResearchBlock(report.supply_research));
  if (!report.supply_research || report.assessment?.trade_opportunities?.length) body.append(opportunityBlock(report));
  body.append(businessLinkageBlock(report, "counterparty"));
  const companies = report.assessment?.supply_chain || [];
  if (report.supply_research && !companies.length) return;
  body.append(heading("供應鏈公司", `${companies.length} 家`));
  if (!companies.length) body.append(node("p", "本版本沒有可列名的公司關係。", "notice"));
  const items = node("div", null, "cards");
  for (const company of companies) {
    const item = node("article", null, "item");
    const head = node("div", null, "item-header");
    head.append(node("h3", company.company), node("span", roles[company.role] || company.role, "badge"));
    item.append(head, fields([
      ["覆蓋產品", company.product_scope], ["關係", company.relationship], ["事件傳導", company.transmission],
      ["重要性", company.materiality], ["公開查核", company.public_check], ["缺口", company.gap],
    ]), evidenceLinks(company.evidence_ids));
    items.append(item);
  }
  body.append(items);
}

function renderEvidence(body, report) {
  const records = report.evidence || [];
  body.append(heading("時點可見的證據", `${records.length} 筆`));
  if (!records.length) body.append(node("p", "本版本沒有可見文件。", "notice"));
  const items = node("div", null, "cards");
  for (const evidence of records) {
    const item = node("details", null, "item");
    item.id = `evidence-${evidence.id}`;
    let link;
    try {
      const source = new URL(evidence.source);
      if (source.protocol === "https:" || source.protocol === "http:") {
        link = node("a", "開啟來源");
        link.href = source.href;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
      }
    } catch {
      // Some fixture sources are titles rather than URLs.
    }
    item.append(node("summary", evidence.id), fields([
      ["來源", evidence.source], ["公開時點", dateText(evidence.published_at)],
      [evidence.availability_basis === "replay_day_end" ? "回放時點" : "取得時點", dateText(evidence.obtained_at)],
      [evidence.text_format === "summary" ? "來源摘要" : "原文", evidence.quote],
    ]));
    if (link) item.append(link);
    items.append(item);
  }
  body.append(items);
}

const financialMetric = { revenue: "營收", gross_margin: "毛利率", operating_income: "營業利益", eps: "稀釋 EPS" };

function jsonAction(title, value, handler) {
  const details = node("details", null, "item");
  const form = node("form");
  const label = node("label", "JSON");
  const input = node("textarea");
  input.rows = 8;
  input.spellcheck = false;
  input.required = true;
  input.value = JSON.stringify(value, null, 2);
  label.append(input);
  const button = node("button", title, "button primary");
  button.type = "submit";
  form.append(label, button);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    perform(() => handler(JSON.parse(input.value)), "正在更新盈利研究…");
  });
  details.append(node("summary", title), form);
  return details;
}

function fullFilingAction(path, quarter, report) {
  const details = node("details", null, "item");
  const title = `從完整公告覆核 ${quarter.period_end}`;
  const form = node("form");
  const fieldsForUpload = [
    ["html", "公司公告 HTML", "file", ""],
    ["source_url", "公告來源網址", "url", ""],
    ["published_at", "公開時間（ISO 8601）", "text", ""],
    ["obtained_at", "當時取得時間（ISO 8601）", "text", ""],
    ["event_at", "事件時間（ISO 8601）", "text", report.earnings.inputs.event_at],
    ["fiscal_label", "公告內的財季名稱（選填）", "text", ""],
  ];
  const controls = {};
  for (const [key, labelText, type, value] of fieldsForUpload) {
    const label = node("label", labelText);
    const input = node("input");
    input.type = type;
    input.required = key !== "fiscal_label";
    input.value = value;
    if (type === "file") input.accept = ".html,.htm,text/html";
    controls[key] = input;
    label.append(input);
    form.append(label);
  }
  const button = node("button", "覆核公告", "button primary");
  button.type = "submit";
  form.append(button);
  const result = node("div");
  result.setAttribute("aria-live", "polite");
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    perform(async () => {
      const file = controls.html.files[0];
      if (file.size > 2000000) throw new Error("請選擇 2 MB 以內的 HTML 公告。");
      const payload = Object.fromEntries(Object.entries(controls).map(([key, input]) => [key, input.value || null]));
      payload.period_end = quarter.period_end;
      payload.html = await file.text();
      result.replaceChildren();
      const { audit, incumbent } = await request(`${path}/earnings/full-revision-check`, payload);
      const fmt = (value) => value === null ? "—" : numberText(Number(value) / 1e6);
      const statuses = { eligible: "可試算剩餘差額", noop: "維持現估", blocked: "暫緩調整" };
      const { column } = audit.location || {};
      result.append(fields([
        ["核對結果", statuses[audit.status]], ["說明", audit.reason], ["封存現估（百萬美元）", fmt(incumbent)],
        ["新指引區間（百萬美元）", audit.new_low === null ? "—" : `${fmt(audit.new_low)}–${fmt(audit.new_high)}`],
        ["剩餘差額（百萬美元）", fmt(audit.remaining_delta)],
        ["表格數值欄", Number.isInteger(column) ? `第 ${column + 1} 欄` : null],
      ]));
      const proof = audit.unit_proof;
      if (proof) {
        const multipliers = [...new Set(proof.multipliers)].map((value) => `×${numberText(value)}`);
        result.append(fields([
          ["金額原文", proof.raw_text], ["核對幣別", proof.currency], ["金額倍率", multipliers.join("、")],
          ["換算後區間（美元）", proof.normalized_low !== null
            ? `${numberText(proof.normalized_low)}–${numberText(proof.normalized_high)}` : null],
        ]));
        const labels = { inline: "金額原文", shared_left_label: "共用列標籤", column_header: "欄位表頭",
          table_title: "表格標題", row_label: "營收列標籤" };
        for (const source of proof.sources) {
          const link = node("a", `${labels[source.scope]} · ${source.quote}`);
          link.href = source.link;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          const row = node("p");
          row.append(link);
          result.append(row);
        }
      }
      for (const citation of audit.citations) {
        const evidence = node("details", null, "item");
        const link = node("a", "開啟公告中的原文");
        link.href = citation.link;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        evidence.append(node("summary", citation.id), node("blockquote", citation.quote), link);
        result.append(evidence);
      }
    }, "正在定位公告和試算營收…");
  });
  details.append(node("summary", title), node("p", "試驗版。覆核時請比對原文的財季、表頭及金額單位。"), form, result);
  return details;
}

function renderEarnings(body, report) {
  const { earnings } = report;
  const currency = earnings.inputs.currency;
  const path = `/reports/${encodeURIComponent(report.report_id)}/revisions/${report.revision}`;
  const earningsBranch = async (payload) => {
    const child = await request(`/reports/${encodeURIComponent(report.report_id)}/earnings/branches`,
      { ...payload, parent_revision: report.revision });
    renderReport(child);
  };
  body.append(heading("盈利預估", `${currency} 百萬／EPS 為每股`));
  body.append(hypothesisShortlistBlock(report), businessLinkageBlock(report), scenarioBlock(report));
  for (const quarter of earnings.quarters) {
    body.append(node("h3", quarter.period_end));
    const table = node("table", null, "compare");
    const head = node("thead");
    const header = node("tr");
    for (const title of ["指標", "舊預估", "空方", "基準", "多方"]) header.append(node("th", title));
    head.append(header);
    const rows = node("tbody");
    const format = (value, key) => value === undefined ? "—" : key === "gross_margin"
      ? `${(Number(value) * 100).toFixed(2)}%` : numberText(key === "eps" ? Number(value).toFixed(2) : Number(value) / 1e6);
    for (const [key, label] of Object.entries(financialMetric)) {
      const row = node("tr");
      row.append(node("th", label), node("td", format(quarter.baseline[key], key)));
      for (const name of ["bear", "base", "bull"]) row.append(node("td", format(quarter.scenarios[name]?.revised[key], key)));
      rows.append(row);
    }
    table.append(head, rows);
    const wrapper = node("div", null, "scroll-table");
    wrapper.append(table);
    body.append(wrapper);
    const expectation = quarter.revenue_expectations;
    if (expectation?.before !== undefined) {
      const view = node("div", null, "item");
      view.append(fields([
        [expectation.before_label, format(expectation.before, "revenue")],
        ["事件後營收基準", format(expectation.after, "revenue")],
      ]), evidenceLinks(expectation.before_evidence_ids));
      for (const item of expectation.consensus) {
        const ref = item.reference;
        view.append(fields([[ref.label, `${format(ref.low, "revenue")}–${format(ref.high, "revenue")}｜與中點差 ${format(item.delta, "revenue")}`]]),
          evidenceLinks(ref.evidence_ids));
      }
      if (!expectation.consensus.length) view.append(node("p", "這一季未取得同口徑點時市場共識。"));
      body.append(view);
    }
    const bridge = earnings.revenue_bridge;
    if (bridge?.period_end === quarter.period_end) {
      const item = node("details", null, "item");
      const labels = {
        latest_run_rate: "最近單季營收", seasonal_prior: "去年同季營收", guided_seasonal: "指引中點乘歷史季節比率",
        guided_absolute: "指引中點加歷史季節差額", year_on_year: "以最新年增率調整去年同季",
        confirmed_turn: "雙訊號轉折調整", residual_a: "A · 近期衝擊延續", residual_b: "B · 衝擊延續與分部調整",
      };
      item.append(node("summary", "第二預測季營收橋接"), fields([
        ["模型草擬", format(bridge.original_draft, "revenue")],
        [labels[bridge.method], format(bridge.anchor, "revenue")],
        ["最後營收", format(bridge.after_hypothesis_links, "revenue")],
      ]), evidenceLinks(bridge.anchor_evidence_ids));
      if (bridge.turn) {
        const turn = bridge.turn;
        const states = { up: "上行", down: "下行", unconfirmed: "訊號未達門檻", missing_signal: "缺少可比訊號" };
        item.append(fields([
          ["轉折判定", states[turn.status]],
          ["指引偏離", format(turn.guidance_surprise ?? undefined, "gross_margin")],
          ["已公布營收偏離", format(turn.reported_surprise ?? undefined, "gross_margin")],
          ["自動調整", format(turn.delta, "revenue")],
          ["公開查核", turn.public_check], ["撤回條件", turn.falsifier],
        ]));
        if (turn.reason) item.append(node("p", turn.reason));
        for (const signal of turn.operating_signals || []) {
          item.append(node("p", signal.observation), evidenceLinks(signal.evidence_ids));
        }
      }
      if (bridge.residual) {
        const trial = bridge.residual;
        const statuses = {
          applied: "採用", no_adjustment: "沿用基準", missing_history: "缺少可比歷史",
          issuer_guidance: "已有當季公司指引", missing_baseline: "缺少基準", infeasible: "財務假設無法對帳",
        };
        item.append(fields([
          ["修正狀態", statuses[trial.status]],
          ["現版基準", format(trial.baseline ?? undefined, "revenue")],
          ["營收修正", format(trial.delta ?? undefined, "revenue")],
          ["修正後營收", format(trial.estimate ?? undefined, "revenue")],
        ]), evidenceLinks(trial.evidence_ids || []));
        if (trial.reason) item.append(node("p", trial.reason));
        if (trial.public_check && trial.falsifier) {
          item.append(fields([["下一個公開查核", trial.public_check], ["撤回條件", trial.falsifier]]));
        }
        for (const part of trial.components || []) {
          const name = part.segment || "近期衝擊";
          const details = [[name, format(part.delta ?? undefined, "revenue")]];
          if (part.reason || part.rationale) details.push(["依據", part.reason || part.rationale]);
          if (part.public_check && part.falsifier) details.push(["公開查核", part.public_check], ["撤回條件", part.falsifier]);
          item.append(fields(details), evidenceLinks(part.evidence_ids || []));
        }
        if (trial.method === "residual_b" && !(trial.components || []).some((part) =>
          part.kind === "segment" && part.status === "applied")) {
          item.append(node("p", "尚無確認為現版未納入的分部調整。"));
        }
        for (const part of trial.ablation || []) {
          if (part.without) {
            item.append(fields([[
              `移除 ${part.id}`,
              `營收 ${format(part.without.revenue, "revenue")} 百萬，EPS ${format(part.without.eps, "eps")}`,
            ]]));
          }
        }
      }
      for (const adjustment of bridge.residual ? [] : bridge.adjustments) {
        item.append(fields([
          [adjustment.segment, format(adjustment.value, "revenue")],
          ["依據", adjustment.method], ["公開查核", adjustment.public_check], ["反證", adjustment.falsifier],
        ]), evidenceLinks(adjustment.evidence_ids));
      }
      if (!bridge.adjustments.length && !bridge.residual) item.append(node("p", "本季沒有可單列且可量化的分部增減項。"));
      body.append(item);
    }
    for (const entry of (earnings.guidance_calibration || []).filter((row) => row.period_end === quarter.period_end)) {
      const record = node("div", null, "item");
      record.append(fields([[
        `公司指引校準 · ${financialMetric[entry.metric]}`,
        `${format(entry.draft_base, entry.metric)} → ${format(entry.calibrated_base, entry.metric)}`,
      ]]), evidenceLinks(entry.reference.evidence_ids));
      body.append(record);
    }
    if (quarter.scenarios.base) {
      const key = { metric: "revenue", period_end: quarter.period_end, duration: "quarter", scope: "consolidated",
        basis: earnings.inputs.basis, currency };
      const guidance = (entries) => {
        const ref = entries.find(({ kind, key: scope }) => kind === "issuer_guidance" &&
          Object.keys(key).every((field) => key[field] === scope[field]));
        return ref ? { key, available_at: ref.available_at, low: ref.low, high: ref.high, evidence_ids: ref.evidence_ids } : null;
      };
      const result = node("div");
      result.setAttribute("aria-live", "polite");
      const check = jsonAction(`核對 ${quarter.period_end} 新披露`, {
        period_end: quarter.period_end, event_at: earnings.inputs.event_at, fiscal_label: null,
        original: guidance(earnings.inputs.references || []),
        disclosure: guidance(earnings.inputs.event_values || []),
      }, async (payload) => {
        result.replaceChildren();
        const { audit, financial_impact } = await request(`${path}/earnings/revision-check`, payload);
        const status = { eligible: "可試算剩餘差額", noop: "維持現估", blocked: "暫緩調整" };
        const range = (quote) => quote ? `${format(quote.low, "revenue")}–${format(quote.high, "revenue")}` : "—";
        result.append(fields([
          ["核對結果", status[audit.status]],
          ["說明", audit.reason],
          ["公告使用的財季名稱", audit.fiscal_label],
          ["事件前指引區間", range(audit.original)],
          ["公告指引中點變動", format(audit.event_change?.midpoint_delta ?? undefined, "revenue")],
          ["現版營收", format(audit.incumbent.low, "revenue")],
          ["新指引區間", range(audit.disclosure)],
          ["剩餘差額", format(audit.remaining_delta ?? undefined, "revenue")],
        ]), evidenceLinks(audit.evidence_ids));
        if (financial_impact) {
          result.append(fields(Object.entries(financial_impact).map(([metric, values]) =>
            [financialMetric[metric], `${format(values.before, metric)} → ${format(values.after, metric)}`])));
        }
      });
      check.querySelector("summary").after(node("p", "使用此版已封存的證據。引文跨段時，填入公告的財季名稱和原文定位；表格依原欄順序填欄位。"));
      check.append(result);
      body.append(check);
      if (key.currency === "USD" && key.basis === "US_GAAP") body.append(fullFilingAction(path, quarter, report));
    }
    const profile = (earnings.inputs.eps_assumptions || []).find((row) => row.period_end === quarter.period_end);
    if (profile) {
      const item = node("details", null, "item");
      item.append(node("summary", "EPS 假設與來源"));
      const inputs = [
        ["常態有效稅率", profile.tax_rate, "gross_margin"],
        ["稀釋股數（百萬股）", profile.diluted_shares, "revenue"],
        ["經常性營業外損益", profile.recurring_nonoperating, "revenue"],
        ...profile.one_offs.map((entry) => [entry.label, entry, "revenue"]),
      ];
      for (const [label, entry, kind] of inputs) {
        item.append(fields([[label, `${format(entry.value, kind)}。${entry.method}`]]), evidenceLinks(entry.evidence_ids));
      }
      if (!profile.one_offs.length) item.append(node("p", "預估未單列一次性項目。"));
      if (!profile.recognize_loss_tax_benefit) item.append(node("p", "稅前虧損情境未假設可認列稅務利益。"));
      body.append(item);
    }
  }
  if (earnings.valuation) {
    body.append(heading("每股情境價值", currency));
    body.append(fields(Object.entries(earnings.valuation.scenarios).map(([scenario, value]) =>
      [({ bear: "空方", base: "基準", bull: "多方" })[scenario], value.value ? Number(value.value).toFixed(2) : "年度 EPS 非正"])));
  }
  if (earnings.driver_audit?.length || earnings.unlinked_driver_inputs?.length) {
    body.append(heading("假說與驅動追溯"));
    for (const link of earnings.driver_audit || []) {
      const item = node("details", null, "item");
      const impacts = link.effects.map((row) => [
        row.period_end, `營收 ${numberText(Number(row.revenue) / 1e6, true)} 百萬，EPS ${Number(row.eps).toFixed(2)}`,
      ]);
      item.append(node("summary", link.hypothesis_summary), fields([
        ["模型條件", link.assumption], ["公開查核", link.public_check], ["反證", link.falsifier], ...impacts,
      ]), evidenceLinks(link.evidence_ids));
      if (!link.source_overlap.length) item.append(node("p", "與原假說引文無交集，待覆核。", "notice"));
      for (const path of link.related_business_linkages || []) {
        item.append(node("p", `共用連動證據 · ${path.affected_company} · ${path.affected_business}`, "small"),
          evidenceLinks(path.evidence_ids));
      }
      body.append(item);
    }
    if (earnings.unlinked_driver_inputs?.length) {
      body.append(node("p", `另有 ${earnings.unlinked_driver_inputs.length} 個季度情境含未連結調整。`, "notice"));
    }
  }
  const driver = earnings.inputs.drivers[0];
  if (driver) {
    body.append(jsonAction("建立盈利重算子版", { drivers: [driver] }, earningsBranch));
  }
  if (earnings.quarters.length === 2 && earnings.inputs.quarters[0].segment_revenue) {
    const [firstQuarter, secondQuarter] = earnings.quarters;
    const segment = Object.keys(firstQuarter.baseline.segment_revenue)[0];
    body.append(jsonAction("新增跨季認列假說", { driver_links: [{
      id: "recognition-shift", hypothesis_stance: "bear", scenario: "bear", hypothesis_summary: "",
      evidence_ids: [], assumption: "", public_check: "", falsifier: "", impacts: [],
      recognition_shift: { from_period: firstQuarter.period_end, to_period: secondQuarter.period_end,
        segment, units: 1, revenue_per_unit: "", recognition_basis: "" },
    }] }, earningsBranch));
  }
  if (earnings.inputs.quarters.length && driver) {
    const [first] = earnings.inputs.quarters;
    const sourced = (value) => ({ value, available_at: first.available_at, evidence_ids: first.evidence_ids, method: "" });
    const profiles = (earnings.inputs.eps_assumptions || []).length ? earnings.inputs.eps_assumptions : [{
      period_end: first.period_end, tax_rate: sourced(first.tax_rate), diluted_shares: sourced(first.diluted_shares),
      recurring_nonoperating: sourced("0"), one_offs: [], recognize_loss_tax_benefit: false,
    }];
    body.append(jsonAction("修改 EPS 假設與一次性項目", { eps_assumptions: profiles }, earningsBranch));
    body.append(jsonAction("用公司指引校準", { calibrate_guidance: true, issuer_guidance: [{
      key: { metric: "revenue", period_end: first.period_end, duration: "quarter", scope: "consolidated",
        basis: earnings.inputs.basis, currency },
      kind: "issuer_guidance", label: "", available_at: report.as_of, low: "", high: "", evidence_ids: [],
    }] }, earningsBranch));
    if (earnings.inputs.quarters.length === 2) {
      const [, far] = earnings.quarters;
      const bridge = earnings.inputs.revenue_bridge || {
        period_end: far.period_end, currency, basis: earnings.inputs.basis,
        near_fiscal_quarter: null, far_fiscal_quarter: null, method: "guided_absolute", history: [{
          period_end: "", fiscal_quarter: null, value: "", available_at: first.available_at, evidence_ids: [], method: "",
        }], adjustments: [],
      };
      body.append(jsonAction("編輯第二預測季營收橋接", { revenue_bridge: bridge }, earningsBranch));
      if (earnings.inputs.revenue_bridge && bridge.method !== "confirmed_turn") {
        body.append(jsonAction("套用 T+2 轉折偵測", { revenue_bridge: { ...bridge, method: "confirmed_turn" } }, earningsBranch));
      }
      if (earnings.inputs.revenue_bridge && !bridge.adjustments.length) {
        if (bridge.method !== "residual_a") {
          body.append(jsonAction("試算 T+2 修正 A", { revenue_bridge: { ...bridge, method: "residual_a", residual_inputs: [] } },
            earningsBranch));
        }
        if (bridge.method !== "residual_b") {
          body.append(jsonAction("試算 T+2 修正 B", { revenue_bridge: { ...bridge, method: "residual_b" } }, earningsBranch));
        }
      }
    }
  }
  body.append(jsonAction("匯入點時共識 CSV", {
    target: report.target, provider: "", source_url: "", captured_at: "",
    purpose: "historical_replay", csv_text: "metric,period_end,duration,scope,basis,currency,unit,low,high,available_at\n",
  }, async (payload) => {
    const child = await request(`/reports/${encodeURIComponent(report.report_id)}/earnings/consensus`,
      { ...payload, parent_revision: report.revision });
    renderReport(child);
  }));
  const first = earnings.quarters[0];
  const refresh = async (action, value) => {
    await request(`${path}/${action}`, value);
    selectTab("earnings");
  };
  if (first) {
    const deadline = new Date(`${first.period_end}T23:59:59Z`);
    deadline.setUTCDate(deadline.getUTCDate() + 60);
    const point = first.scenarios.base?.revised.revenue ?? first.baseline.revenue;
    const evidence = earnings.inputs.quarters.find((entry) => entry.period_end === first.period_end);
    body.append(jsonAction("登記預測", {
      key: { metric: "revenue", period_end: first.period_end, duration: "quarter",
        scope: "consolidated", basis: earnings.inputs.basis, currency },
      low: point, high: point, deadline: deadline.toISOString(), resolution_source: "公司同期間財報",
      probability: null, evidence_ids: evidence.evidence_ids,
      purpose: deadline < new Date() ? "historical_replay" : "live",
    }, (value) => refresh("forecasts", value)));
  }
  body.append(jsonAction("記錄研究員覆核", { reviewer: "", decision: "changes_requested", note: "" },
    (value) => refresh("reviews", value)));
  const records = node("div", null, "cards");
  body.append(heading("預測核對與覆核紀錄"), records);
  request(`${path}/earnings`).then((data) => {
    for (const forecast of data.forecasts) {
      const label = { pending: "待核對", overdue: "已到期", hit: "命中", miss: "落空",
        late: "逾期披露", not_disclosed: "未披露", redefined: "口徑變更" }[forecast.status];
      records.append(node("p", `${forecast.key.period_end} ${(forecast.key.metric === "gross_profit" ? "毛利" : financialMetric[forecast.key.metric])} · ${label} · ${forecast.purpose}`, "notice"));
      if (!forecast.resolution) {
        records.append(jsonAction("核對實績", {
          status: "reported", key: forecast.key, value: "", paragraph_id: "actual", note: "",
          document: { id: "actual", source: "", kind: "disclosure", published_at: "", obtained_at: "",
            paragraphs: { actual: "" } },
        }, (value) => refresh(`forecasts/${encodeURIComponent(forecast.id)}/resolve`, value)));
      }
    }
    for (const review of data.reviews) {
      records.append(node("p", `${review.reviewer} · ${review.decision === "approved" ? "通過" : "需修改"} · ${review.note}`, "notice"));
    }
    if (!data.forecasts.length && !data.reviews.length) records.append(node("p", "本版尚無登記或覆核。", "notice"));
  }).catch((error) => records.append(node("p", error.message, "error-text")));
}

function selectTab(name, initialNote) {
  if (name === "earnings" && !state.report?.earnings) name = "overview";
  state.tab = name;
  all("[data-tab]").forEach((button) => {
    if (button.dataset.tab === name) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  const body = $("#tab-body");
  disposeHypothesisTree(body);
  body.replaceChildren();
  body.closest(".content-grid").dataset.view = name;
  $("#research").dataset.view = name;
  const report = state.report;
  if (!report) return;
  if (name === "overview") renderOverview(body, report);
  if (name === "analyst") renderAnalyst(body, { report, request, node, config: state.config, initialNote });
  if (name === "translation") renderTranslation(body, { report, request, node, fields, evidenceLinks, renderReport })
    .catch(error => body.append(node("p", error.message, "error-text")));
  if (name === "joint") renderJoint(body, { report, request, node, fields, loadReport });
  if (name === "tree") renderHypothesisTree(body, {
    report, request, node, fields, evidenceLinks, enabled: ["codex", "live"].includes(state.config.mode),
  });
  if (name === "opportunities") renderSupply(body, report);
  if (name === "earnings") renderEarnings(body, report);
  if (name === "evidence") renderEvidence(body, report);
  if (name === "source") body.append(node("pre", report.markdown || ""));
}

function selectAction(name) {
  state.action = name;
  all("[data-action]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.action === name));
  });
  $("#question-form").hidden = name !== "question";
  $("#scenario-form").hidden = name !== "scenario";
}

function renderReport(report, initialNote) {
  state.report = report;
  $("[data-tab=earnings]").hidden = !report.earnings;
  keepReport(report);
  switchPage("report");
  const synthetic = report.evidence?.some((item) => item.synthetic);
  const promptVersion = report.adapter?.prompt_version;
  $("#report-label").textContent = (synthetic ? "虛構示範" : "事件研究") +
    (profiles.includes(promptVersion) ? " · 生成 V" + promptVersion : "");
  const auto = report.auto_questions;
  const target = auto?.target || report.target;
  $("#research").classList.toggle("auto-mode", Boolean(auto));
  $("#report-title").textContent = target === "由事件與可見證據識別" ? "事件研究報告" : target;
  const original = $("#auto-original");
  original.hidden = !auto || !auto.summary;
  original.open = false;
  original.querySelector("p").textContent = original.hidden ? "" : report.event_text;
  $("#event-text").textContent = auto?.summary || report.event_text;
  $("#report-date").textContent = `截止 ${dateText(report.as_of)}`;
  $("#report-horizon").textContent = auto?.horizon || report.horizon;
  $("#report-revision").textContent = `報告第 ${report.revision} 版`;
  const outputs = report.model_outputs;
  const inputs = report.model_inputs;
  $("#metrics").classList.toggle("auto-counts", Boolean(auto && !(inputs && outputs)));
  $("#metrics").replaceChildren(...(inputs && outputs ? [
    metric("稀釋 EPS 增量", numberText(outputs.incremental_eps, true), `${inputs.currency}／股`),
    metric("增量營業利益", numberText(outputs.incremental_operating_profit, true), inputs.currency),
    metric("認列批量", numberText(inputs.lots), `批 · 損益兩平 ${numberText(outputs.break_even_lots)} 批`),
  ] : auto ? [
    metric("研究問題", auto.selected.length, "題 · 模型評估機制與查核"),
    metric("擬立即查核", auto.selected.filter(row => row.action === "ask").length, "題 · 可查性待核"),
    metric("財務試算", auto.finance.calculations.length, "項 · 依輸入資料"),
  ] : [
    metric("供應鏈公司", report.assessment?.supply_chain?.length || 0, "家"),
    metric("延伸交易機會", report.assessment?.trade_opportunities?.length || 0, "項"),
    metric("時點可見證據", report.evidence?.length || 0, "筆"),
  ]));
  const scenario = $("[data-action=scenario]");
  scenario.disabled = !inputs;
  scenario.title = inputs ? "" : "此報告未提供財務情境參數";
  $("#scenario-note").textContent = inputs ? `目前為 ${numberText(inputs.lots)} 批。重算將另存子版。` : "";
  const searchable = state.config.mode === "codex" && Boolean(report.discovery) &&
    promptVersion !== 20 && !report.supply_research;
  $("#auto-search").disabled = !searchable;
  $("#auto-search").hidden = !searchable;
  $("#search-label").textContent = searchable ? "必要時補搜證據" : "此版本使用既有證據";
  if (!inputs) selectAction("question");
  $("#answer").replaceChildren();
  $("#answer").hidden = true;
  renderHistory();
  selectTab(state.tab, initialNote);
}

async function loadReport(id, revision) {
  renderReport(await request(`/reports/${encodeURIComponent(id)}/revisions/${revision}`));
}

async function submitEvent(payload, exercise = null, generation = "", autoIntake = false) {
  const mode = generation || state.config.generation;
  const profile = autoIntake ? mode : generation;
  let path = autoIntake ? "/events/auto" : "/events";
  if (profile) path += "?generation=" + encodeURIComponent(profile);
  const result = await request(path, payload);
  state.tab = !automaticProfiles.includes(mode) && payload.earnings_plan ? "earnings" : "overview";
  await loadReport(result.report_id, result.revision);
  if (exercise) {
    selectAction("question");
    if (exercise.tab) selectTab(exercise.tab);
    $("#question").value = exercise.question;
    $("#question").focus();
  }
}

function showAnswer(result) {
  const panel = $("#answer");
  panel.hidden = false;
  panel.replaceChildren(node("h3", result.child_revision ? `已建立子版 v${result.child_revision}` : "追問結果"),
    node("p", result.answer));
  if (result.evidence_ids?.length) panel.append(evidenceLinks(result.evidence_ids));
  if (result.gaps?.length) {
    const gaps = node("ul", null, "small");
    result.gaps.forEach((gap) => gaps.append(node("li", gap)));
    panel.append(gaps);
  }
  panel.append(businessLinkageBlock(result), scenarioBlock(result));
  const messages = {
    no_new_sources: "補搜未取得可納入的新來源。",
    unresolved: "找到其他來源，仍無法回答此問題。",
    failed: "補搜執行失敗，顯示原版本的回答。",
  };
  if (messages[result.evidence_search?.status]) {
    panel.append(node("p", messages[result.evidence_search.status], "small"));
  }
  if (result.incremental_eps_delta !== undefined) {
    panel.append(node("p", `相對母版 EPS 差額 ${numberText(result.incremental_eps_delta, true)}`, "small"));
    const comparable = {
      "model_inputs.lots": "認列批量",
      "model_outputs.incremental_operating_profit": "營業利益增量",
      "model_outputs.incremental_eps": "稀釋 EPS 增量",
    };
    const changes = (result.changes || []).filter((entry) => comparable[entry.field]);
    if (changes.length) {
      const table = node("table", null, "compare");
      const header = node("tr");
      for (const title of ["指標", "母版", "子版"]) header.append(node("th", title));
      const head = node("thead");
      head.append(header);
      const body = node("tbody");
      for (const change of changes) {
        const row = node("tr");
        row.append(node("th", comparable[change.field]), node("td", numberText(change.before)),
          node("td", numberText(change.after)));
        body.append(row);
      }
      const container = node("div", null, "scroll-table");
      table.append(head, body);
      container.append(table);
      panel.append(container);
    }
  }
}

async function ask(body) {
  const report = state.report;
  const result = await request(`/reports/${encodeURIComponent(report.report_id)}/questions`, {
    parent_revision: report.revision, ...body,
  });
  if (result.child_revision) await loadReport(report.report_id, result.child_revision);
  showAnswer(result);
}

function selectInput(name) {
  all("[data-input]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.input === name));
  });
  const simple = name === "simple";
  $("#simple-input").hidden = !simple;
  $("#json-input").hidden = simple;
  $("#event-json").disabled = simple;
  $("#world-memory").disabled = !simple;
  showProfileNote();
}

function showDialog(payload, exercise = null) {
  pendingExercise = exercise;
  $("#event-error").textContent = "";
  $("#event-form").reset();
  $("#world-memory-replay").hidden = true;
  $("#generation-field").hidden = !state.config.generation;
  if (state.config.generation) {
    $("#generation").options[0].textContent = "沿用伺服器設定 · " + state.config.generation.toUpperCase();
  }
  if (state.config.mode === "fixture") $("#perspective-count").value = "0";
  const localNow = new Date(Date.now() - new Date().getTimezoneOffset() * 60_000);
  $("#cutoff").value = localNow.toISOString().slice(0, 19);
  $("#domains-row").hidden = true;
  $("#event-json").value = payload ? JSON.stringify(payload, null, 2) : "";
  selectInput(payload ? "json" : "simple");
  $("#event-dialog").showModal();
}

function industryOptions() {
  const mode = $("#generation").value || state.config.generation;
  const visible = mode === "v18" || mode === "v19";
  $("#industry-note").textContent = mode === "v19" ?
    "全部路徑列為探索線索，只有另外通過反證查核的問題才能入選。" :
    "優先保留約一半名額給產業問題，所有線索都可展開。";
  $("#industry-options").hidden = !visible;
  const publicText = visible && $("#industry-enabled").checked && !$("#simple-input").hidden &&
    state.config.mode === "codex" && !$("#auto-pdf").files.length &&
    !/^[a-z][a-z0-9+.-]*:\/\//i.test($("#intake").value.trim());
  $("#industry-public").hidden = !publicText;
  if (!publicText) $("#industry-search").checked = false;
  const search = publicText && $("#industry-search").checked;
  $("#industry-replay").hidden = !search;
  for (const id of ["#industry-day", "#industry-domains"]) {
    $(id).disabled = !search;
    $(id).required = search;
  }
  const day = $("#industry-day");
  day.max = new Date(Date.now() - 86400000).toISOString().slice(0, 10);
  if (!day.value) day.value = day.max;
}

for (const field of ["#industry-enabled", "#industry-search", "#intake"]) {
  $(field).addEventListener("input", industryOptions);
}

async function automaticInput() {
  const max_questions = $("#auto-limit").valueAsNumber;
  const text = $("#intake").value.trim();
  const file = $("#auto-pdf").files[0];
  if (file && text) throw new Error("一次分析一份資料。請清空文字欄或移除 PDF。");
  if (file) {
    if (!/\.pdf$/i.test(file.name) || !file.size || file.size > 5 * 1024 * 1024) {
      throw new Error("請選擇非空白、大小不超過 5 MiB 的 PDF。");
    }
    const pdf_base64 = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(",")[1]);
      reader.onerror = reader.onabort = () => reject(new Error("無法讀取檔案，請重新選取。"));
      reader.readAsDataURL(file);
    });
    return { pdf_base64, filename: file.name, max_questions };
  }
  if (!text) throw new Error("請貼上新聞、財報或一個公開網址，也可以選取 PDF。");
  if (/^[a-z][a-z\d+.-]*:\/\/\S+$/i.test(text)) {
    if (!/^https:\/\//i.test(text)) throw new Error("網址必須使用 HTTPS。");
    return { url: text, max_questions };
  }
  if ([...text].length > 60000) throw new Error("請貼上不超過 60,000 字元的內容。");
  if (canSearchSupply() && $("#v20-search").checked) {
    const domains = $("#v20-domains").value.split(/[,，]/).map(domain => domain.trim().toLowerCase());
    if (domains.length > 8 || domains.some(domain => !/^(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$/.test(domain))) {
      throw new Error("請填寫 1 至 8 個有效來源網域，例如 sec.gov，不含網址路徑。");
    }
    return { text, max_questions, public_domains: [...new Set(domains)] };
  }
  return { text, max_questions };
}

function eventInput() {
  if (!$("#json-input").hidden) return JSON.parse($("#event-json").value);
  const payload = { event_text: $("#intake").value.trim(), as_of: new Date($("#cutoff").value).toISOString() };
  payload.perspective_count = $("#perspective-count").valueAsNumber;
  if (!$("#disclosure-input").hidden) {
    const source = $("#disclosure-url").value.trim(), excerpt = $("#disclosure-quote").value.trim();
    const published = $("#disclosure-date").value, seen = $("#disclosure-seen").value;
    if (source || excerpt || published || seen) {
      $("#disclosure-input").open = true;
      if (!source.startsWith("https://") || !excerpt || !published || !seen)
        throw new Error("請填妥 HTTPS 網址、原文、公開及取得時間。");
      const published_at = new Date(published).toISOString(), obtained_at = new Date(seen).toISOString();
      if (published_at > obtained_at || obtained_at > payload.as_of)
        throw new Error("請確認公開時間不晚於取得時間，且取得時間不晚於研究截止時點。");
      payload.documents = [{ id: "announcement", kind: "disclosure", source, published_at,
        obtained_at, paragraphs: { excerpt } }];
    }
  }
  const target = $("#target").value.trim();
  const horizon = $("#horizon").value.trim();
  const mode = $("#search-mode").value;
  if (target) payload.research_target = target;
  if (horizon) payload.research_horizon = horizon;
  if (mode) payload.search_mode = mode;
  if (mode && mode !== "off") {
    payload.search_domains = $("#domains").value.split(",").map((value) => value.trim()).filter(Boolean);
  }
  return payload;
}

function previewExample(name, payload, exercise) {
  previewSelection = { payload, exercise };
  switchPage("preview");
  $("#preview-analyst").hidden = state.config.mode !== "fixture";
  $("#preview-title").textContent = exampleLabels[name];
  $("#preview-event").textContent = payload.event_text;
  $("#preview-note").textContent = `截止 ${dateText(payload.as_of)}。來源日期以 UTC 日末作為回放代理。`;
  const params = new URLSearchParams({ example: name });
  if (exercise) params.set("question", String(questionBank.indexOf(exercise) + 1));
  const button = $("#preview-run");
  button.href = state.config.mode === "fixture" ? `http://127.0.0.1:8000/?${params}` : `?${params}`;
  button.textContent = state.config.mode === "fixture" ? "在 Codex 工作台分析" : "使用這個案例";
  const sources = $("#preview-evidence");
  sources.replaceChildren();
  if (exercise) sources.append(node("p", exercise.question, "notice"));
  const cutoff = Date.parse(payload.as_of);
  const evidence = payload.documents
    .filter((doc) => Math.max(Date.parse(doc.published_at), Date.parse(doc.obtained_at)) <= cutoff)
    .flatMap((doc) => Object.entries(doc.paragraphs).map(([paragraph, quote]) => ({
      ...doc, id: `${doc.id}:${paragraph}`, quote,
    })));
  renderEvidence(sources, { evidence });
}

async function loadExample(name, exercise = null, preview = false) {
  const payload = await request(`/workbench/examples/${name}`);
  if (exercise?.asOf) payload.as_of = exercise.asOf;
  if (preview || state.config.mode === "fixture") previewExample(name, payload, exercise);
  else showDialog(payload, exercise);
}

function showQuestionBank() {
  $("#bank-list").replaceChildren(...questionBank.map((exercise, index) => {
    const item = node("article", null, "item bank-item");
    const title = node("div", null, "item-header");
    title.append(node("h3", `${index + 1}. ${exercise.title}`),
      node("span", exampleLabels[exercise.example], "badge"));
    const button = node("button", "載入此題", "button quiet");
    button.type = "button";
    button.addEventListener("click", () => {
      $("#question-bank").close();
      perform(() => loadExample(exercise.example, exercise), "正在載入題目與案例…");
    });
    item.append(title, node("p", exercise.question), button);
    return item;
  }));
  $("#question-bank").showModal();
}

all("[data-tab]").forEach((button) => button.addEventListener("click", () => selectTab(button.dataset.tab)));
all("[data-action]").forEach((button) => button.addEventListener("click", () => selectAction(button.dataset.action)));
all("[data-input]").forEach((button) => button.addEventListener("click", () => selectInput(button.dataset.input)));
all("[data-example]").forEach((button) => button.addEventListener("click", () =>
  perform(() => loadExample(button.dataset.example, null, true), "正在載入公開案例…")));
$("#go-home").addEventListener("click", () => switchPage(state.report ? "report" : previewSelection ? "preview" : "empty"));
$("#go-history").addEventListener("click", () => { renderHistory(); switchPage("history"); });
$("#new-analysis").addEventListener("click", () => showDialog());
$("#open-question-bank").addEventListener("click", showQuestionBank);
$("#close-question-bank").addEventListener("click", () => $("#question-bank").close());
$("#preview-analyst").addEventListener("click", () => perform(async () => {
  if (state.config.mode !== "fixture" || !previewSelection) return;
  const info = await request("/events", { ...previewSelection.payload, search_mode: "off" });
  const report = await request(`/reports/${info.report_id}/revisions/${info.revision}`);
  const entry = await request(notePath(report), { focus: suggestedFocus(report), use_model: false });
  state.tab = "analyst";
  renderReport(report, entry);
}, "正在整理本機案例…"));
$("#preview-run").addEventListener("click", (event) => {
  if (state.config.mode === "fixture" || !previewSelection) return;
  event.preventDefault();
  showDialog(previewSelection.payload, previewSelection.exercise);
});
$("#close-dialog").addEventListener("click", () => $("#event-dialog").close());
$("#cancel-dialog").addEventListener("click", () => $("#event-dialog").close());
$("#world-memory").addEventListener("change", (event) => {
  $("#world-memory-replay").hidden = event.target.value !== "replay";
});
$("#search-mode").addEventListener("change", (event) => {
  const mode = event.target.value;
  $("#domains-row").hidden = !mode || mode === "off";
  $("#search-help").textContent = mode === "live"
    ? "請保留搜尋時間。截止後才取得的文件會被排除。"
    : "以公告日期的 UTC 日末作為歷史可得時點代理。";
});
const originalPlaceholder = $("#intake").placeholder;
function canSearchSupply() {
  const mode = $("#generation").value || state.config.generation;
  return mode === "v20" && state.config.mode === "codex" && !$("#simple-input").hidden &&
    !$("#auto-pdf").files.length && !/^[a-z][a-z\d+.-]*:\/\//i.test($("#intake").value.trim());
}

function updateSupplySearch() {
  const enabled = canSearchSupply();
  $("#v20-opt-in").hidden = $("#v20-opt-in").disabled = !enabled;
  if (!enabled) $("#v20-search").checked = false;
  $("#v20-domain-row").hidden = $("#v20-domains").disabled = !enabled || !$("#v20-search").checked;
}

function showProfileNote() {
  industryOptions();
  const mode = $("#generation").value || state.config.generation;
  const simple = !$("#simple-input").hidden;
  const autoQuestions = automaticProfiles.includes(mode);
  const automatic = simple && autoQuestions;
  const classic = simple && !automatic;
  $("#profile-note").hidden = mode !== "v17";
  $("#discrimination-note").hidden = mode !== "v19";
  $("#supply-note").hidden = mode !== "v20";
  $("#v21-option").hidden = !state.config.generation;
  $("#economic-option").hidden = mode !== "v20";
  if (mode !== "v20") $("#economic-selection").checked = false;
  $("#auto-json-note").hidden = !autoQuestions || simple;
  $("#auto-input").hidden = $("#auto-input").disabled = !automatic;
  updateSupplySearch();
  $("#classic-input").hidden = $("#classic-input").disabled = !classic;
  $("#intake-label").textContent = automatic ? "新聞、財報文字或一個 HTTPS 網址" : "事件敘述";
  $("#intake").placeholder = automatic ? "直接貼上原文或網址，系統會辨識標的、拆解損益並提出問題。" : originalPlaceholder;
  $("#intake").disabled = !simple;
  $("#intake").required = classic;
  $("#auto-remove").hidden = !$("#auto-pdf").files.length;
  $("#event-form button[type=submit]").textContent = autoQuestions ? "產生研究問題" : "開始分析";
  $("#perspective-count").disabled = !classic || state.config.mode === "fixture";
  $("#search-mode").disabled = !classic || state.config.mode !== "codex";
  $("#disclosure-input").hidden = mode !== "v17" || !simple;
  $("#disclosure-input").querySelectorAll("input,textarea").forEach(input => {
    input.disabled = $("#disclosure-input").hidden;
  });
}
$("#generation").addEventListener("change", showProfileNote);
$("#intake").addEventListener("input", updateSupplySearch);
$("#v20-search").addEventListener("change", updateSupplySearch);
$("#auto-pdf").addEventListener("change", showProfileNote);
$("#auto-remove").addEventListener("click", () => {
  $("#auto-pdf").value = "";
  showProfileNote();
  $("#intake").focus();
});
$("#event-form").addEventListener("submit", (event) => {
  event.preventDefault();
  $("#event-error").textContent = "";
  perform(async () => {
    const exercise = pendingExercise;
    const generation = $("#generation").value;
    const auto = !$("#auto-input").hidden;
    const memory = $("#world-memory").disabled ? "" : $("#world-memory").value;
    $("#event-progress").hidden = false;
    try {
      let payload = auto ? await automaticInput() : eventInput();
      const industry = !$("#industry-options").hidden && $("#industry-enabled").checked;
      if (industry) payload.industry = true;
      if (!$("#economic-option").hidden && $("#economic-selection").checked) payload.economic_selection = true;
      let quick = auto;
      if (auto && industry && $("#industry-search").checked) {
        if (!payload.text || state.config.mode !== "codex") throw new Error("公開搜尋只接受可分享的純文字。");
        const domains = $("#industry-domains").value.split(/[,，]/).map(x => x.trim()).filter(Boolean);
        if (!domains.length || domains.length > 8) throw new Error("請填一至八個官方網域。");
        payload = {event_text: payload.text, industry: true, perspective_count: payload.max_questions,
          search_mode: "historical_replay", search_domains: domains,
          as_of: $("#industry-day").value + "T23:59:59Z"};
        quick = false;
      }
      if (!$("#v21-option").hidden && $("#v21-enrichment").checked) payload.v21_enrichment = true;
      if (memory) payload.world_memory = memory;
      if (quick && $("#baseline-time").value)
        payload.baseline_event_at = new Date($("#baseline-time").value).toISOString();
      await submitEvent(payload, exercise, generation, quick);
    } finally {
      $("#event-progress").hidden = true;
    }
    $("#event-dialog").close();
    if (exercise) $("#question").focus();
  }, "正在建立分析…", (error) => { $("#event-error").textContent = error.message; });
});
$("#question-form").addEventListener("submit", (event) => {
  event.preventDefault();
  perform(() => ask({
    question: $("#question").value.trim(),
    evidence_search: !$("#auto-search").disabled && $("#auto-search").checked ? "auto" : "off",
  }), "正在查閱證據與回答…");
});
$("#scenario-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const lots = $("#lots").valueAsNumber;
  perform(() => ask({ question: `若本季認列 ${lots} 批，結果如何？`, overrides: { lots } }), "正在重算情境…");
});
$("#download").addEventListener("click", () => {
  const report = state.report;
  const url = URL.createObjectURL(new Blob([report.markdown], { type: "text/markdown;charset=utf-8" }));
  const link = node("a");
  link.href = url;
  link.download = `hypogen-${report.report_id}-v${report.revision}.md`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

async function boot() {
  await perform(async () => {
    state.config = await request("/workbench/config");
    const { mode, model } = state.config;
    $("#mode-label").textContent = `${modes[mode] || mode}${model ? ` · ${model}` : ""}`;
    $("#new-analysis").disabled = mode === "fixture";
    const params = new URLSearchParams(location.search);
    const requestedReport = params.get("report") || "";
    if (/^[a-f0-9]{32}$/.test(requestedReport)) {
      if (["tree", "joint", "analyst"].includes(params.get("view"))) state.tab = params.get("view");
      const revision = Number(params.get("revision") || "1");
      if (Number.isSafeInteger(revision) && revision > 0) {
        await loadReport(requestedReport, revision);
        if (params.get("evidence")) openEvidence(params.get("evidence"));
        return;
      }
    }
    const selected = params.get("example");
    if (Object.prototype.hasOwnProperty.call(exampleLabels, selected)) {
      const exercise = questionBank[Number(params.get("question")) - 1];
      await loadExample(selected, exercise?.example === selected ? exercise : null, true);
      return;
    }
    const latest = state.history[0];
    if (latest) {
      try {
        const report = await request(`/reports/${encodeURIComponent(latest.id)}/revisions/${latest.revision}`);
        if (!report.evidence?.some((item) => item.synthetic)) {
          renderReport(report);
          return;
        }
      } catch {
        // A different local database may not have the last opened report.
      }
    }
    await loadExample("asml-q3", null, true);
  }, "正在連線研究服務…", (error) => {
    $("#mode-dot").classList.add("error");
    $("#mode-label").textContent = "連線失敗";
    switchPage("empty");
    status(error.message, true);
  });
}

boot();

function competingBlock(report) {
  const audit = report.competition;
  const block = node("section", null, "v17");
  block.setAttribute("aria-label", "V17 交叉覆核");
  block.append(heading("V17 · 四立場交叉覆核", "通過 " + audit.accepted.length + " / 4"));
  const roles = { bull: "多方", base: "基準", bear: "空方", wait: "觀望" };
  const summary = node("div", null, "v17-roles");
  for (const [id, name] of Object.entries(roles)) {
    const ok = audit.accepted.includes(id);
    const result = node("details", null, "v17-role" + (ok ? " accepted" : ""));
    const label = node("summary", name);
    label.append(node("span", ok ? "保留" : "暫緩"));
    result.append(label);
    const review = audit.review[id];
    result.append(fields([
      ["原稿", audit.drafts[id]?.title], ["初稿待核數字", audit.flags[id]?.join("、")],
      ["處理理由", audit.gaps[id] || review?.reason], ["查核方式", review?.discriminator],
      ["損益翻轉", review?.flip], ["先查", review?.check_now],
    ]));
    for (const edit of review?.patches || []) {
      if (!ok) continue;
      const patch = node("details");
      patch.append(node("summary", "修訂 · " + edit.field),
        fields([["原文", audit.drafts[id][edit.field]], ["修訂", edit.value]]));
      result.append(patch);
    }
    summary.append(result);
  }
  block.append(summary, node("p", "展開立場可查看修補內容與暫緩理由。假說階段呼叫 " + audit.calls + " 次。", "small"));
  const prices = node("details", null, "item");
  prices.append(node("summary", "財務情境與市場預期差"),
    node("p", "僅依已提供的財務假設試算，不能據此判定調整已反映於市場。", "small"));
  for (const line of audit.readings) prices.append(node("p", line));
  block.append(prices);
  if (report.report_id && audit.accepted.length) {
    const checks = node("div", null, "v17-checks");
    block.append(checks);
    const path = "/reports/" + encodeURIComponent(report.report_id) + "/revisions/" + report.revision + "/observations";
    refreshChecks(checks, path, roles);
  }
  return block;
}

async function refreshChecks(box, path, roles) {
  const status = { manual: "人工判讀", pending: "待揭露", overdue: "逾期未核", met: "達門檻", missed: "未達門檻" };
  const op = { gt: ">", lt: "<", eq: "=", le: "≤", ge: "≥" };
  let rows;
  try {
    rows = (await request(path)).items;
  } catch (error) {
    box.replaceChildren(node("p", error.message, "notice"));
    return;
  }
  box.replaceChildren(node("h3", "公開指標追蹤"));
  for (const row of rows) {
    const test = row.test;
    const line = node("details", null, "item");
    const label = node("summary", roles[row.stance] + " · " + row.metric +
      (test ? " " + op[test.op] + " " + test.threshold + test.unit : ""));
    label.append(node("span", status[row.status], "badge"));
    line.append(label, fields([["期間", row.period], ["覆核期限", row.due], ["預定來源", row.source],
      ["性質", row.proxy ? "代理指標，無法單獨證明因果" : "直接指標，仍須確認歸因"]]));
    if (row.resolution) {
      const fact = row.resolution.observation;
      line.append(fields([["觀察值", fact.value + fact.unit], ["公布時間", dateText(fact.published_at)],
        ["來源", fact.source], ["摘錄", fact.excerpt], ["登錄時間", dateText(row.resolution.recorded_at)]]));
    } else if (test) {
      const form = node("form", null, "v17-fact");
      const inputs = [
        ["value", "實際值（" + test.unit + "）", "number"], ["published", "公布時間（當地時區）", "datetime-local"],
        ["source", "公開來源 HTTPS 網址", "url"], ["excerpt", "可核對數值的原文", "text"],
      ];
      for (const [name, prompt, type] of inputs) {
        const label = node("label", prompt);
        const field = node("input");
        field.type = type;
        field.name = name;
        field.required = true;
        if (type === "number") field.step = "any";
        label.append(field);
        form.append(label);
      }
      const save = node("button", "確認同口徑並鎖定紀錄", "button primary");
      save.type = "submit";
      const error = node("p", "", "form-note");
      error.setAttribute("role", "alert");
      form.append(node("p", "請先核對原文與期間。寫入後無法改寫。系統不會抓取或驗證網址。", "small"), save, error);
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        save.disabled = true;
        const data = new FormData(form);
        try {
          await request(path, { card_id: row.card_id, metric: row.metric, period: row.period, unit: test.unit,
            value: data.get("value"), published_at: new Date(data.get("published")).toISOString(),
            source: data.get("source"), excerpt: data.get("excerpt") });
          await refreshChecks(box, path, roles);
        } catch (err) {
          error.textContent = err.message;
          save.disabled = false;
        }
      });
      line.append(form);
    }
    box.append(line);
  }
}
