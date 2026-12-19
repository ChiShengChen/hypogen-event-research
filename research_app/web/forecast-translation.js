import { contrastForecast } from "./contrast.js?v=2";
import { unifiedForecast } from "./unified.js?v=12";
import { riskBudget } from "./risk-budget.js?v=34";
import { causalForecast } from "./causal.js?v=4";
import { historicalSEC } from "./historical.js?v=1";
import { activeForecast } from "./active-forecast.js?v=5";
const labels = { revenue: "營收", gross_margin: "毛利率", gross_profit: "毛利", operating_income: "營業利益",
  eps: "稀釋 EPS" };
const allLabels = { ...labels, net_income: "淨利", opex: "營業費用" };
const verdict = { revised_only: "只有修正情境命中", baseline_only: "只有原基準命中",
  neither: "兩者都落空", both: "兩者都命中，無法區分", not_comparable: "無法比較" };
const status = { selected: "優先查核", pending: "待查線索", supply: "供應鏈線索",
  hypothesis: "研究假說", link: "單一假說", plan: "整體情境", memory: "研究記憶 · 待查線索" };

function format(metric, value, delta = false) {
  const rate = metric === "gross_margin";
  const n = Number(value) * (rate ? 100 : 1);
  return (delta && n > 0 ? "+" : "") + n.toLocaleString("zh-TW", { maximumFractionDigits: 8 })
    + (rate ? (delta ? " 個百分點" : "%") : "");
}

export async function renderTranslation(body, { report, request, node, fields, evidenceLinks, renderReport }) {
  const base = "/reports/" + encodeURIComponent(report.report_id) + "/revisions/" + report.revision;
  const path = base + "/forecast-translation";
  const root = node("section", null, "forecast");
  body.append(root);
  const error = (box, e) => box.replaceChildren(node("p", e.message, "error-text"));
  const data = report.forecast_translation || await request(path);
  const baselines = data.baselines || [];

  function input(box, name, title, value = "", type = "text", options) {
    const label = node("label", title);
    const el = node(options ? "select" : type === "textarea" ? "textarea" : "input");
    if (options) {
      for (const [key, text] of Object.entries(options)) el.add(new Option(text, key));
    } else if (type !== "textarea") {
      el.type = type;
      if (type === "number") el.step = "any";
    }
    el.name = name;
    el.value = value;
    label.append(el);
    box.append(label);
    return el;
  }
  function button(box, title, handler) {
    const action = node("button", title, "button primary");
    action.type = "button";
    action.onclick = async () => {
      action.disabled = true;
      try { await handler(); } finally { action.disabled = false; }
    };
    box.append(action);
  }
  function table(rows) {
    return fields(Object.entries(rows).map(([metric, item]) => [allLabels[metric],
      format(metric, item.baseline) + " → " + format(metric, item.revised)
        + "（" + format(metric, item.delta, true) + "）"]));
  }
  function ranges(item) {
    const m = item.key.metric;
    const band = b => format(m, b.low) + " ～ " + format(m, b.high);
    return fields([["指標", item.key.issuer + " · " + labels[m] + " · " + item.key.currency + " · " + item.key.basis + " · " + item.key.scope],
      ["基準區間", band(item.baseline_band)], ["修正區間", band(item.revised_band)],
      ["辨識力", item.overlap ? "區間有重疊，落在重疊處無法區分。" : "區間分離，實績也可能兩邊都落空。"],
      ["反證條件", item.falsifier]]);
  }
  function documentFields(box) {
    const source = input(box, "source", "公告或原始連結");
    const quote = input(box, "quote", "原文段落", "", "textarea");
    const published = input(box, "published", "公開時間（本機時區）", "", "datetime-local");
    const obtained = input(box, "obtained", "取得時間（本機時區）", "", "datetime-local");
    return id => {
      if (![source, quote, published, obtained].some(el => el.value)) return null;
      if (![source, quote, published, obtained].every(el => el.value.trim())) throw Error("請填齊公告、原文與兩個時間。");
      return { id, kind: "disclosure", source: source.value, paragraphs: { excerpt: quote.value },
        published_at: new Date(published.value).toISOString(), obtained_at: new Date(obtained.value).toISOString() };
    };
  }
  function fold(box, title) {
    const details = node("details", null, "item");
    details.append(node("summary", title));
    box.append(details);
    return details;
  }
  const keyTitle = b => [b.key.issuer, b.key.period_end || b.key.period_label,
    b.key.duration === "year" ? "全年" : "單季", b.key.basis || "口徑待核", b.key.currency].join(" · ");
  const sourceLabel = { internal: "內部預估", history: "去年同期", issuer_guidance: "公司指引",
    event_guidance: "本次指引", issuer_outlook: "長期展望", consensus: "市場共識", excerpt: "指引文字" };
  function prettyRef(k, r) {
    if (r.panel) return "平均 " + format(k, r.mid) + "，中位數 " + format(k, r.panel.median) +
      "（" + r.panel.count + " 份估計）";
    return format(k, r.low) + " ～ " + format(k, r.high);
  }
  function gapBox(g) {
    const ref = g.consensus;
    return fields([["模型 EPS", g.model_eps], ["市場共識", prettyRef("eps", ref) + " · " + ref.provider],
      [ref.panel ? "減共識平均" : "減共識中點", ref.panel ? g.vs_mid :
        g.vs_mid + "（" + ({ above: "高於區間", below: "低於區間", within: "區間內" })[g.relation] + "）"],
      ["減共識中位數", g.vs_median],
      ["快照", ref.published_at]]);
  }
  function reverseChecks(box, data) {
    for (const group of data.reverse_checks || []) {
      const d = fold(box, "共識反推 · " + (group.product || "合併損益") + " · EPS 目標 " + group.target_eps);
      d.append(node("p", group.notice, "small"));
      d.append(node("p", "這組條件的 EPS 為 " + group.anchor_eps + "，達標所需營業利益為 " +
        format("operating_income", group.required_operating_income) + " " + group.currency + "。"));
      if (group.product) d.append(node("p", "固定其餘產品毛利 " + format("gross_profit", group.other_gross_profit) +
        "，營業費用 " + format("opex", group.fixed.opex) + " " + group.currency + "。"));
      for (const c of [...group.checks].sort((a,b) => Number(b.priority) - Number(a.priority))) {
        d.append(node("h4", (c.priority ? "優先查核 · " : "") + c.label));
        if (c.question) d.append(node("p", c.question));
        if (c.bounds) d.append(node("p", "參考範圍 " + prettyRef(c.driver, c.bounds) +
          "，對應 EPS " + c.eps_min + " ～ " + c.eps_max));
        d.append(node("p", c.reason, c.priority ? "notice" : "small"));
        if (c.falsifier) d.append(node("p", c.public_check + "。" + c.falsifier, "small"));
      }
      if (group.joint) d.append(node("p", "同時改變量價成本，EPS 範圍 " + group.joint.eps_min +
        " ～ " + group.joint.eps_max + "。" + group.joint.note));
      if (group.input_source) d.append(node("p", group.input_source, "small"));
    }
  }
  function baselineBox() {
    root.append(node("h2", "財報基準與預期差"));
    const attach = fold(root, "匯入財報與共識快照");
    attach.append(node("p", "上傳同公司的基準 JSON，另存子版並取代該版外部快照。保留原稿，不重跑生成。", "small"));
    const file = input(attach, "book", "選取 JSON", "", "file");
    file.accept = ".json,application/json";
    const alert = node("div");
    button(attach, "載入並另存子版", async () => {
      try {
        if (!file.files.length) throw Error("請選擇基準檔。");
        const book = JSON.parse(await file.files[0].text());
        const next = await request(path + "/baselines", book);
        renderReport(next);
      } catch (e) { error(alert, e); }
    });
    attach.append(alert);
    if (!baselines.length) root.append(node("p", "沒有對應的財報基準。可載入快照或直接手動試算。", "form-note"));
    for (const [i, b] of baselines.entries()) {
      const box = fold(root, keyTitle(b));
      box.open = i === 0;
      box.append(node("p", (b.timing === "pre_event" ? "事件前" : "研究截點，未鎖定事件前") + " · " + b.cutoff, "small"));
      if (b.source?.method) box.append(node("p", b.source.method));
      if (b.unverified || b.event_update?.source?.unverified_excerpt)
        box.append(node("p", "使用貼文中點試算，來源及會計口徑待核。", "notice"));
      const updated = b.event_update?.values || {};
      const metrics = Object.keys(allLabels).filter(m => b.values[m] != null || updated[m] != null);
      if (metrics.length) {
        box.append(node("h3", b.event_update ? "基準 → 事件試算" : "基準"));
        box.append(fields(metrics.map(m => [allLabels[m], [b.values[m], updated[m]]
          .filter(x => x != null).map(x => format(m, x)).join(" → ")])));
      }
      const panel = b.references.consensus?.eps;
      if (panel?.panel) box.append(fields([["稀釋 EPS 共識", prettyRef("eps", panel)],
        ["來源", panel.provider + " · " + (panel.panel.release_date || panel.published_at.slice(0, 10))]]));
      const change = b.consensus_change;
      if (change) box.append(node("p", "同來源平均 EPS 從 " + change.previous.mid + " 變為 " +
        panel.mid + "（" + format("eps", change.delta, true) + "），兩次樣本可能不同。"));
      const q = b.remaining_quarter;
      if (q) {
        box.append(node("h3", "第四季還要賺多少？"));
        if (q.predates_interim) box.append(node("p", "這是前三季公布前的共識，僅供核對原目標。", "notice"));
        box.append(node("p", q.question), fields([
          ["所需營收", q.required_revenue && format("revenue", q.required_revenue)],
          ["股數敏感度", "全年加權平均股數每多一百萬股，所需分子變動 " +
            format("net_income", q.per_million_shares, true) + " " + b.key.currency],
          ["前三季實績", q.source.source]]));
      }
      if (b.issuer_eps_gap) box.append(fields([["公司 EPS 指引中點", b.issuer_eps_gap.guidance.mid],
        ["指引減共識", b.issuer_eps_gap.vs_mid]]));
      if (b.event_update?.eps_gap || b.eps_gap) box.append(gapBox(b.event_update?.eps_gap || b.eps_gap));
      const stress = b.event_update?.stress_eps;
      if (stress) box.append(node("p", "營收及毛利率端點試算 EPS " + stress.low + " ～ " + stress.high +
        (stress.relation ? " · " + ({ above: "全高於共識", below: "全低於共識", overlap: "與共識區間重疊" })[stress.relation] : "") +
        "。此範圍不代表機率區間。", "notice"));
      if (b.question) box.append(node("p", b.question));
      const s = b.sensitivity;
      if (s) box.append(fields([["基準敏感度", "毛利率每升 1 個百分點，EPS 增加 " + s.eps_per_margin_point],
        ["達共識所需", s.margin_to_consensus && "按基準營收，毛利率須達 " + format("gross_margin", s.margin_to_consensus)]]));
      reverseChecks(box, b);
      for (const msg of b.gaps) box.append(node("p", msg, "form-note"));
      const detail = fold(box, "基準來源與假設");
      for (const [kind, entries] of Object.entries(b.references)) {
        for (const [k, ref] of Object.entries(entries)) {
          detail.append(node("p", [sourceLabel[kind], labels[k], prettyRef(k, ref),
            ref.provider, ref.published_at, ref.source].filter(Boolean).join(" · ")));
        }
      }
      if (change) detail.append(node("p", "前次 EPS 共識 · " + change.previous.source));
      if (b.source?.source) detail.append(node("p", b.source.source));
      if (b.source?.evidence_ids) detail.append(evidenceLinks(b.source.evidence_ids));
      if (b.source?.excerpt || b.event_update?.source?.unverified_excerpt)
        detail.append(node("p", b.source?.excerpt || b.event_update.source.unverified_excerpt));
      detail.append(fields(Object.entries(b.inputs).map(([k, v]) => [allLabels[k] ||
        ({ tax_rate: "模型稅率", diluted_shares: "稀釋股數", other_after_tax: "其他稅後損益" })[k],
        format(k === "tax_rate" ? "gross_margin" : k, v) + (b.drivers[k] ? " · " + sourceLabel[b.drivers[k]] : "")])));
    }
  }
  function manual(box, card) {
    const ready = baselines.filter(b => b.key.period_end && b.inputs.revenue && b.inputs.gross_margin);
    const choose = ready.length && input(box, "baseline", "帶入同一公司的基準假設", "", "",
      { "": "手動輸入", ...Object.fromEntries(ready.map((b, i) => ["B"+i, keyTitle(b)])) });
    const grid = node("div", null, "forecast-grid");
    box.append(node("p", "金額一律填原幣元，比例填小數。未變動的差額請明填 0。", "form-note"), grid);
    const issuer = input(grid, "issuer", "查核公司（與原文一致）", card.issuer || (card.origin === "hypothesis" ? report.target : ""));
    const end = input(grid, "period_end", "財報期末", "", "date");
    const duration = input(grid, "duration", "期間", card.status === "sensitivity" ? "year" : "quarter", "", { quarter: "單季", year: "全年" });
    const currency = input(grid, "currency", "幣別代碼", card.currency || "");
    const basis = input(grid, "basis", "會計口徑", "", "", { "": "請選擇", IFRS: "IFRS", US_GAAP: "US GAAP", adjusted: "經調整" });
    const scope = input(grid, "scope", "合併或指定分部", "consolidated");
    const source = input(grid, "baseline_source", "基準來源與日期");
    const n = (area, name, title, value) => input(area, name, title, value, "number");
    const rev = n(grid, "revenue", "原營收", card.rows?.revenue?.baseline);
    const gm = n(grid, "gross_margin", "原毛利率（52% 填 0.52）", card.rows?.gross_margin?.baseline);
    const mode = input(box, "mode", "修正方法", "direct", "", { direct: "營收及毛利率變動", units: "受影響產品的認列量、淨價與成本" });
    const changes = node("div", null, "forecast-grid");
    box.append(changes);
    const delta = {};
    function method() {
      changes.replaceChildren();
      if (mode.value === "direct") {
        delta.rev = n(changes, "revenue_delta", "營收差額");
        delta.gm = n(changes, "margin_delta", "毛利率差（降 1 個百分點填 -0.01）");
      } else {
        for (const [key, text] of [["recognized", "認列量"], ["net_price", "淨售價"], ["unit_cogs", "單位銷貨成本"]]) {
          delta["before" + key] = n(changes, "before_" + key, "原" + text);
          delta["after" + key] = n(changes, "after_" + key, "新" + text);
        }
      }
    }
    method();
    mode.onchange = method;
    const extra = fold(box, "選填營業利益與 EPS 所需假設");
    const other = {};
    for (const [key, title] of Object.entries({ opex: "原營業費用", opex_delta: "費用差額",
      tax_rate: "有效稅率", diluted_shares: "稀釋股數", other_after_tax: "其他稅後損益" })) other[key] = n(extra, key, title);
    if (choose) choose.onchange = () => {
      const b = ready[Number(choose.value.substring(1))];
      const key = choose.value ? b.key : {};
      const values = choose.value ? b.inputs : {};
      for (const field of [issuer, end, duration, currency, basis, scope]) field.value = key[field.name] || "";
      rev.value = values.revenue ?? "";
      gm.value = values.gross_margin ?? "";
      for (const [k, control] of Object.entries(other)) control.value = values[k] ?? "";
      source.value = choose.value ? keyTitle(b) + " · " + b.cutoff : "";
      mode.value = "direct";
      method();
      if (choose.value && b.event_update) {
        delta.rev.value = b.event_update.deltas.revenue ?? "";
        delta.gm.value = b.event_update.deltas.gross_margin ?? "";
      }
      extra.open = Boolean(values.opex);
    };
    const assumption = input(box, "assumption", "數字為何改變", "", "textarea");
    const flip = input(box, "falsifier", "什麼觀察會推翻機制", card.falsifier || "", "textarea");
    const references = fold(box, "登記前選擇原始證據或補附公開披露");
    const refs = report.evidence.filter(e => e.kind === "disclosure" && !e.synthetic)
      .map(e => input(references, "ref", e.id + " · " + e.quote.slice(0, 60), e.id, "checkbox"));
    const document = documentFields(references);
    return metric => {
      const model = { revenue: rev.value, gross_margin: gm.value };
      if (mode.value === "direct") Object.assign(model, { revenue_delta: delta.rev.value, margin_delta: delta.gm.value });
      else for (const phase of ["before", "after"]) {
        model[phase] = Object.fromEntries(["recognized", "net_price", "unit_cogs"].map(k => [k, delta[phase + k].value]));
      }
      for (const [key, widget] of Object.entries(other)) if (widget.value) model[key] = widget.value;
      return { key: { metric, issuer: issuer.value, period_end: end.value, duration: duration.value, currency: currency.value.toUpperCase(),
        basis: basis.value, scope: scope.value }, baseline_source: source.value, model,
        assumption: assumption.value, falsifier: flip.value, evidence_ids: refs.filter(e => e.checked).map(e => e.value),
        disclosure: document("forecast-source") };
    };
  }

  const records = node("div");
  async function refresh() {
    const entries = (await request(base + "/earnings")).forecasts.filter(f => f.translation);
    records.replaceChildren(node("h3", "本版已登記 " + entries.length + " 筆"));
    for (const entry of entries) {
      const t = entry.translation;
      const comparison = entry.resolution?.comparison;
      const box = fold(records, [t.card_id, entry.key.period_end, labels[entry.key.metric],
        entry.purpose === "live" ? "正式" : "回放", comparison ? verdict[comparison.verdict] : "待核對"].join(" · "));
      box.append(node("p", t.question), fields([["基準", t.baseline_source], ["假設", t.assumption],
        ["算法", t.formula], ["來源段落", t.evidence_ids.join("、")]]), table(t.rows), ranges(t),
        node("p", entry.resolution_source + " · 截止 " + entry.deadline));
      if (t.eps_gap) box.append(gapBox(t.eps_gap));
      reverseChecks(box, t);
      if (comparison) {
        if (comparison.actual != null) box.append(fields([["實績", format(entry.key.metric, comparison.actual)],
          ["實績減基準", format(entry.key.metric, comparison.baseline_error, true)],
          ["實績減修正", format(entry.key.metric, comparison.revised_error, true)]]));
        else box.append(node("p", comparison.reason));
        const observation = entry.resolution.observation;
        box.append(fields([["查核說明", observation.note], ["來源", observation.document.source],
          ["原文", observation.document.paragraphs[observation.paragraph_id]]]));
        continue;
      }
      const kind = input(box, "status", "核對結果", "reported", "", { reported: "已披露相同口徑", not_disclosed: "未披露", redefined: "口徑變更" });
      const amount = input(box, "actual", "實績（毛利率填小數）", "", "number");
      const note = input(box, "note", "公司、口徑與機制查核說明");
      const doc = documentFields(box);
      const alert = node("div");
      button(box, "確認並鎖定實績", async () => {
        try {
          const payload = { status: kind.value, note: note.value, document: doc("actual"), paragraph_id: "excerpt" };
          if (kind.value === "reported") Object.assign(payload, { key: entry.key, value: amount.value });
          await request(base + "/forecasts/" + entry.id + "/resolve", payload);
          await refresh();
        } catch (e) { error(alert, e); }
      });
      box.append(alert);
    }
  }
  function registration(area, payload, preview) {
    if (!preview.evidence_ids.length) {
      area.append(node("p", "目前僅試算。登記時須附原稿截止時已可取得的公開披露。", "notice"));
      return;
    }
    const panel = fold(area, "登記預測並鎖定兩個區間");
    const purpose = input(panel, "purpose", "用途", "historical_replay", "", { historical_replay: "歷史回放", live: "事前正式登記" });
    const deadline = input(panel, "deadline", "核對截止（本機時區）", "", "datetime-local");
    const source = input(panel, "resolution_source", "將核對哪份財報與欄位");
    const alert = node("div");
    button(panel, "確認登記", async () => {
      try {
        if (!deadline.value || !source.value.trim()) throw Error("請填截止時間和核對來源。");
        await request(path + "/register", { ...payload, purpose: purpose.value,
          deadline: new Date(deadline.value).toISOString(), resolution_source: source.value });
        panel.replaceWith(node("p", "已登記。可在下方核對實績。", "notice"));
        await refresh();
      } catch (e) { error(alert, e); }
    });
    panel.append(alert);
  }

  const download = node("a", "下載 Excel · 假說、預估、實績與來源", "button quiet");
  download.href = path + ".xlsx";
  root.append(download);
  historicalSEC(root, { path, request, node, fields, input, fold, button, error, report });
  contrastForecast(root, { path, request, node, fields, input, fold, button, error, report });
  unifiedForecast(root, { path, request, node, fields, input, fold, button, error, report });
  causalForecast(root, { path, request, node, fields, input, fold, button, table, error, report, documentFields });
  const active = node("section");
  root.append(active);
  activeForecast(active, { path, request, node, fields, input, fold, button, table, gapBox, keyTitle, error, report })
    .catch(e => error(active, e));
  riskBudget(root, { path, request, node, fields, input, fold, button, error, report, cards: data.cards });
  baselineBox();
  if (report.v21) {
    const items = report.v21.items;
    root.append(node("h3", "V21 假說補強"), node("p", items.length
      ? "採用 " + items.filter(x => x.accepted).length + " / " + items.length + "。保留原稿、順位和證據狀態，補充仍待查核。"
      : "沒有可補強的題卡，未呼叫補強模型。", "notice"));
  }
  if (!data.cards.length) {
    root.append(node("p", "這份報告尚無可轉譯的假說或季度情境。"));
    return;
  }
  const picker = input(root, "card", "選擇要核對的假說或情境", data.cards[0].id, "",
    Object.fromEntries(data.cards.map(c => [c.id, [c.id, status[c.origin], c.period_end, c.question].filter(Boolean).join(" · ")])));
  const view = node("section");
  root.append(view, records);
  function show() {
    const c = data.cards.find(card => card.id === picker.value);
    view.replaceChildren(node("h3", c.question), fields([["研究範圍", c.scope], ["觀察期", c.period],
      ["原比較基準", c.baseline], ["機制", c.mechanism], ["另一解釋", c.rival], ["算法", c.formula], ["查核", c.public_check],
      ["改判條件", c.falsifier], ["待補", c.missing.join("、")], ["對照情境", c.scenario_ids?.join("、")]]));
    const supplement = c.supplement;
    if (supplement) {
      view.append(node("h3", "V21 · 待查核補充"), fields([
        ["無事件基準", supplement.baseline], ["增量損益", supplement.bridge], ["損益翻轉", supplement.flip],
        ["競爭解釋", supplement.rival], ["公開區辨訊號", supplement.discriminator]]));
    } else if (c.v21_id) {
      const reason = report.v21?.items.find(x => x.id === c.v21_id)?.reason;
      view.append(node("p", "V21 保留原稿 · " + (reason || "無補充"), "notice"));
    }
    if (c.evidence_ids.length) view.append(evidenceLinks(c.evidence_ids));
    if (c.rows) {
      view.append(node("p", [c.period_end_label || c.period_end, c.currency, c.basis, c.assumption].filter(Boolean).join(" · "), "notice"));
      if (c.baseline_method) view.append(node("p", c.baseline_method, "small"));
      if (c.source_excerpt) view.append(node("p", (c.reference_kind === "unverified_text" ? "貼文待核 · " : "披露 · ") + c.source_excerpt));
      view.append(table(c.rows));
      if (c.eps_gap) view.append(gapBox(c.eps_gap));
    }
    const edit = fold(view, c.status === "scenario" ? "設定查核指標與誤差" : "補入估值模型數字");
    const read = c.status === "scenario" ? null : manual(edit, c);
    const metric = input(edit, "metric", "查核指標", c.metric, "", labels);
    const tol = input(edit, "tolerance", "兩邊各容許 ±（金額用元，毛利率 1 個百分點填 0.01）", "", "number");
    const out = node("div");
    let epoch = 0;
    edit.oninput = () => { ++epoch; out.replaceChildren(); };
    button(edit, "試算並比較區間", async () => {
      const current = ++epoch;
      try {
        const payload = { card_id: c.id, metric: metric.value, tolerance: tol.value };
        if (read) payload.case = read(metric.value);
        const result = await request(path + "/preview", payload);
        if (current !== epoch) return;
        out.replaceChildren(node("p", result.formula), table(result.rows), ranges(result));
        if (result.eps_gap) out.append(gapBox(result.eps_gap));
        reverseChecks(out, result);
        if (result.break_even_recognized != null)
          out.append(node("p", "依新售價與成本，維持原營業利益至少需認列 " + result.break_even_recognized + " 單位。不可分割的單位請向上取整。", "notice"));
        registration(out, payload, result);
      } catch (e) { if (current === epoch) error(out, e); }
    });
    view.append(out, node("p", data.notice, "form-note"));
  }
  picker.onchange = show;
  show();
  await refresh();
}
