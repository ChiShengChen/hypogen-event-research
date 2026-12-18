// Local drafts stay separate from open question selection and from frozen analyst plans.
import { historicalDirect, estimates } from "./historical.js?v=1";
const states = { supported: "各步有直接支持", competing: "另有解釋也獲支持", refuted: "機制被反證",
  unverified: "機制尚待查證", conflicting: "證據衝突", unknown: "待查", support: "支持", contradict: "反證" };
const pct = p => (100 * p).toLocaleString("zh-TW", { maximumFractionDigits: 2 }) + "%";
const drivers = { recognized: "認列量", net_price: "每件淨價", unit_cogs: "單位銷貨成本", revenue: "營收",
  gross_margin: "毛利率（小數）", opex: "營業費用" };
const productKeys = ["recognized", "net_price", "unit_cogs"];
const issuerKeys = ["revenue", "gross_margin", "opex"];
const byId = (rows, id) => rows.find(n => n.id === id);
const valueMap = controls => Object.fromEntries(Object.entries(controls).map(([k, el]) => [k, el.value]));

export function causalForecast(root, tools) {
  const { path, request, node, input, fields, fold, button, error, table, report, documentFields } = tools;
  const url = path + "/causal";
  const panel = fold(root, "V25 · 從原題追查中間原因與 EPS");
  const content = node("div");
  const ledger = node("div");
  const grid = parent => { const group = node("div", null, "forecast-grid"); parent.append(group); return group; };
  const num = (box, key, label, val = "") => input(box, "cause-" + key, label, val, "number");
  const pick = (box, key, label, choices, val = Object.keys(choices)[0]) =>
    input(box, "cause-" + key, label, val, "", choices);
  const tip = text => node("p", text, "small");
  const flag = text => node("p", text, "notice");
  const check = (el, label) => {
    if (!el.value.trim()) {
      for (let owner = el.parentElement; owner; owner = owner.parentElement)
        if (owner.tagName === "DETAILS") owner.open = true;
      el.focus();
      throw Error("請填寫" + label + "。");
    }
    return el.value.trim();
  };
  panel.append(content, ledger);
  const partLabels = { volume: "銷量", price: "淨價", unit_cost: "單位成本", sales: "營收", margin: "毛利率",
    expense: "營業費用", other: "稅率、業外、股數及尾差" };
  function attribution(box, row, actual) {
    const delta = (value, end) => (Number(value) > 0 ? "+" : "") + value +
      (end == null ? "" : " ／ " + (Number(end) > 0 ? "+" : "") + end);
    box.append(fields([...Object.entries(row.parts).map(([key, value]) =>
      [partLabels[key], delta(value, actual?.parts[key])]), ["EPS 變動合計", delta(row.delta, actual?.delta)]]));
  }
  let data;
  panel.ontoggle = async () => {
    if (!panel.open || data) return;
    try {
      content.replaceChildren(tip("讀取原題與查證紀錄…"));
      data = await request(url);
      content.replaceChildren(flag(data.notice));
      for (const r of data.accounting) {
        const area = fold(content, "既有預估的 EPS 來源 · V" + r.version + " · " + r.issuer + " · " + r.period);
        area.append(tip((r.actual ? "原估 ／ 實績" : "原估") + " · 固定基準稅率與股數，先算營收，再算毛利率和費用。"));
        if (r.share_review) area.append(flag("股數口徑待核，請先確認可比性。"));
        attribution(area, r.forecast, r.actual);
        if (r.opposite.length) area.append(flag("與預估方向相反的項目有 " + r.opposite.map(x => partLabels[x]).join("、")));
      }
      showRecords();
      if (!data.drafts.length) return content.append(tip("這一版沒有可拆解的原題。"));
      const options = Object.fromEntries(data.drafts.map(d => [d.card_id, d.card_id + " · " + d.question]));
      const choice = pick(content, "card", "原始問題", options);
      const drafts = new Map();
      const area = node("div");
      content.append(area);
      choice.onchange = () => {
        if (!drafts.has(choice.value)) {
          const box = node("div");
          drafts.set(choice.value, box);
          draft(box, data.drafts.find(d => d.card_id === choice.value));
        }
        area.replaceChildren(drafts.get(choice.value));
      };
      choice.onchange();
    } catch (e) { data = null; error(content, e); }
  };

  function describe(box, n) {
    box.append(fields([["為什麼", n.mechanism], ["觀測指標", n.metric + " · " + n.unit], ["怎麼查", n.check],
      ["何時推翻", n.falsifier], ["其他解釋", n.rival], ["原題線索", n.evidence_ids.join("、")]]));
  }

  // Keep the analyst's limits across ledger redraws, but never reuse a previous version's advice.
  const limits = new Map();
  const routePanel = box => fold(box, "Hypogen 2.0 · 下一項查證");
  function route(box, ref, select) {
    const previous = limits.get(ref.key);
    box.append(tip(select ? "總次數包含已登記的查證，無法判斷也算一次。只評估優先順序，不會搜尋或送出證據。" :
      "只看原題拆解，不使用下方試填的假設。草稿尚無先驗機率，不估算 Brier 降幅與每股價值。"));
    const controls = grid(box);
    const budget = num(controls, "route-budget", "查證總次數（0–24）", previous?.budget ?? "2");
    budget.min = 0;
    budget.max = 24;
    budget.step = 1;
    const cost = select && num(controls, "route-cost", "每股總成本上限（選填）", previous?.max_cost_eps);
    if (cost) cost.min = 0;
    const output = node("div");
    output.setAttribute("aria-live", "polite");
    let setup;
    let epoch = 0;
    controls.oninput = () => { epoch++; output.replaceChildren(); };
    button(box, "評估下一項查證", async () => {
      const now = ++epoch;
      try {
        const body = { ...ref, budget: Number(check(budget, "查證總次數")) };
        if (!budget.checkValidity()) throw Error("查證總次數請填 0 到 24 的整數。");
        if (cost && !cost.checkValidity()) throw Error("每股總成本上限須為零或正數。");
        if (cost?.value) body.max_cost_eps = cost.value;
        if (select) limits.set(ref.key, body);
        output.replaceChildren(tip("比較可查項目…"));
        const result = await request(url + "/route", body);
        if (epoch !== now) return;
        showRoute(output, result, select);
        if (!select && result.draft) button(output, "用這份拆解設定假設", () => {
          // Keep unsaved inputs separate from both the original form and the ranking display.
          if (!setup) {
            setup = fold(box, "原題查核 · 假設與財務影響");
            draft(setup, result.draft, false);
          }
          setup.open = true;
          setup.scrollIntoView({ block: "start" });
        });
      } catch (e) { if (epoch === now) error(output, e); }
    });
    box.append(output);
  }

  function showRoute(box, result, select) {
    const { next, audit, used, budget, remaining, spent_eps } = result;
    const title = c => [c.node_id, c.role === "alternative" ? "其他解釋" : "主因", c.claim].join(" · ");
    function explain(area, c) {
      area.append(node("p", c.question), fields([["觀測指標", c.metric + " · " + c.unit],
        ["反證條件", c.falsifier], ["選題理由", c.reason]]));
      if (select) area.append(tip("預期 Brier 降幅 " +
        (c.gain_brier == null ? "未知" : c.gain_brier.toLocaleString("zh-TW", { maximumSignificantDigits: 5 })) +
        " · 每股成本 " + (c.cost_eps ?? "未知") + " · 每股淨查證價值 " + (c.net_eps ?? "未知")));
    }
    box.replaceChildren(tip(`已用 ${used} / ${budget} 次 · 剩餘 ${remaining} 次` +
      (select ? " · 每股累計成本 " + (spent_eps ?? "未知") : "")));
    if (result.action === "ask" && next) {
      box.append(flag("建議先查 " + title(next)));
      explain(box, next);
      if (select && next.eligible) button(box, "帶入查證表單", () => select(next.node_id));
    } else box.append(flag("停止查證 · " + result.stop));
    box.append(tip(result.notice));
    if (select) box.append(tip("Brier 降幅衡量查證後，主因與其他解釋的聯合機率預測誤差預計能減少多少。"));
    const others = result.candidates.filter(c => c.node_id !== next?.node_id);
    if (others.length) {
      const list = fold(box, "比較其餘項目與理由 · " + others.length);
      for (const c of others) {
        list.append(node("h4", (c.eligible ? "可查 · " : "暫不查 · ") + title(c)));
        explain(list, c);
      }
    }
    if (!audit) return;
    const { coverage, eps, at_resolution } = audit;
    const verdict = a => a.label + " · " + a.explanation;
    box.append(node("h4", "查證與實績核對"), fields([
      ["目前判讀", verdict(audit)], ["已有結論", coverage.decided + " / " + coverage.total + " 項"],
      ["登記實績當時", at_resolution ? verdict(at_resolution) : "尚未登記實績"],
      ["EPS 預估／實績", (eps?.predicted ?? "未知") + " ／ " + (eps?.actual ?? "待查")],
      ["EPS 誤差／容差", (eps?.error ?? "待查") + " ／ " + (eps?.tolerance ?? "未知")],
      ["EPS 判定", eps?.hit == null ? "待查" : eps.hit ? "命中" : "未命中"]]));
  }

  function draft(box, d, allowModel = true) {
    const nodes = d.graph.nodes;
    const method = d.method === "original" ? "原題查核" : d.method === "model" ? "模型拆解" : "本機查核";
    box.append(node("h4", d.question), tip(method +
      (d.fallback ? " · 模型未通過檢查或無法使用" : "") + " · " + (d.period || "期間待定")),
      node("p", d.mechanism));
    if (allowModel) route(routePanel(box), { card_id: d.card_id });
    if (d.context_ids.length) {
      const original = fold(box, "查看原題可用引文");
      for (const e of report.evidence.filter(x => d.context_ids.includes(x.id)))
        original.append(node("p", e.id + " · " + e.quote), tip(e.source));
    }
    for (const n of nodes) {
      const heading = n.role === "alternative" ? "其他解釋" : n.parents.length ? "承接 " + n.parents.join("、") : "起點";
      const link = fold(box, n.id + " · " + n.claim);
      link.append(tip(heading));
      describe(link, n);
    }
    if (allowModel) {
      const result = node("div");
      button(box, "用模型另拆一次原題", async () => {
        try {
          const extra = await request(url + "/generate", { card_id: d.card_id });
          result.replaceChildren();
          if (extra.method !== "model") return result.append(flag("模型無法使用或未通過檢查，保留本機查核。"));
          const alternative = fold(result, "查看另一份拆解並試算");
          alternative.open = true;
          draft(alternative, extra, false);
        } catch (e) { error(result, e); }
      });
      box.append(result);
    }
    const form = fold(box, "設定各步假設與財務影響");
    if (!allowModel && d.method === "original") form.open = true;
    form.append(tip("先填沒有事件的單季合併基準。金額與股數用原單位，稅率與毛利率填小數。"));
    const linked = pick(form, "anchor", "基準來源", { "": "自行填入", ...Object.fromEntries(data.anchors.map(a =>
      [a.active_id, a.baseline.key.issuer + " · " + a.baseline.key.period_end + " · " + a.baseline.source.slice(0, 15)])) });
    const identity = grid(form);
    const key = { issuer: input(identity, "cause-issuer", "公司", report.target),
      period_end: input(identity, "cause-period", "季末", "", "date"),
      basis: pick(identity, "basis", "會計準則", { US_GAAP: "US GAAP", IFRS: "IFRS", adjusted: "調整後" }),
      currency: input(identity, "cause-currency", "幣別代碼") };
    const base = { source: input(identity, "cause-source", "基準出處") };
    for (const k of issuerKeys) base[k] = num(identity, k, drivers[k]);
    base.tax_rate = num(identity, "tax_rate", "有效稅率（小數）");
    base.diluted_shares = num(identity, "diluted_shares", "稀釋股數");
    base.other_after_tax = num(identity, "other_after_tax", "其他稅後損益");
    linked.onchange = () => {
      const b = data.anchors.find(a => a.active_id === linked.value)?.baseline;
      for (const [k, el] of Object.entries({ ...key, ...base })) {
        el.disabled = Boolean(b);
        if (b) el.value = b[k] ?? b.key[k];
      }
    };
    const tolerance = num(identity, "tolerance", "命中容差（每股）");
    const purpose = pick(identity, "purpose", "用途", { historical_replay: "歷史回放", live: "正式事前登記" });
    const mode = pick(form, "mode", "影響方式", { total: "合併損益", product: "單一產品量價成本" });
    const productBox = node("div");
    form.append(productBox);
    const productGrid = grid(productBox);
    const product = Object.fromEntries(productKeys.map(k => [k, num(productGrid, k, "原" + drivers[k])]));
    const parents = new Set(nodes.flatMap(n => n.parents));
    form.append(tip("條件機率是前提都成立時的估計。每條主因的最後一步必填損益增減。各步填相對原基準的額外增減，空白按零計，避免重複計入。"));
    const steps = nodes.map(n => {
      const leaf = !parents.has(n.id) && n.role === "main";
      const item = fold(form, n.id + " · " + n.claim + (leaf ? "（須填增減）" : ""));
      item.append(tip(n.metric + " · " + n.check));
      const values = grid(item);
      const control = (k, title, val) => num(values, n.id + "-" + k, title, val);
      const prior = control("prior", "條件機率（%）");
      const rationale = input(values, "cause-" + n.id + "-reason", "估計依據");
      const test = pick(values, n.id + "-test", "支持條件", { ge: "大於等於", le: "小於等於" });
      const threshold = control("threshold", "門檻（" + n.unit + "，空白採人工判讀）");
      const effects = Object.fromEntries(Object.entries(drivers).map(([k, label]) =>
        [k, control(k, label + "增減")]));
      const advanced = fold(item, "查證設定（預設值為示例）");
      const reliability = num(advanced, n.id + "-reliability", "有結論時正確率（%）", "80");
      const availability = num(advanced, n.id + "-availability", "可取得率（%）", "90");
      const cost = num(advanced, n.id + "-cost", "查證成本（換算每股）", "0");
      const checkSettings = () => ({ test: test.value, threshold: threshold.value || null, cost_eps: check(cost, "查證成本"),
        reliability: Number(check(reliability, "正確率")) / 100, availability: Number(check(availability, "可取得率")) / 100 });
      return { settings: () => [n.id, checkSettings()], toggle(isProduct) {
        for (const [k, el] of Object.entries(effects))
          el.parentElement.hidden = k !== "opex" && productKeys.includes(k) !== isProduct;
      }, read() {
        const changes = Object.fromEntries(Object.entries(effects)
          .filter(([, el]) => !el.parentElement.hidden && el.value).map(([k, el]) => [k, el.value]));
        if (leaf && !Object.values(changes).some(Number)) {
          item.open = true;
          throw Error("請填入 " + n.id + " 的財務增減。");
        }
        return [n.id, { prior: Number(check(prior, n.id + " 條件機率")) / 100,
          rationale: check(rationale, n.id + " 估計依據"), effects: changes, ...checkSettings() }];
      } };
    });
    mode.onchange = () => {
      productBox.hidden = mode.value !== "product";
      steps.forEach(s => s.toggle(!productBox.hidden));
    };
    mode.onchange();
    function baseline() {
      for (const el of [...Object.values(key), ...Object.values(base), tolerance,
        ...(productBox.hidden ? [] : Object.values(product))]) check(el, el.parentElement.firstChild.textContent);
      return { card_id: d.card_id, original_sha256: d.original_sha256, graph: d.graph,
        active_id: linked.value || null, tolerance: tolerance.value, purpose: purpose.value,
        baseline: { key: { ...valueMap(key), scope: "consolidated", metric: "eps", duration: "quarter" },
          ...valueMap(base), product: productBox.hidden ? null : valueMap(product) } };
    }
    historicalDirect(form, tools, d, () => ({ ...baseline(), checks: Object.fromEntries(steps.map(s => s.settings())) }),
      summary, save);
    const preview = node("div");
    let epoch = 0;
    form.oninput = () => { epoch++; preview.replaceChildren(); };
    button(form, "試算因果假說", async () => {
      const now = ++epoch;
      preview.replaceChildren();
      try {
        const payload = { ...baseline(), assumptions: Object.fromEntries(steps.map(s => s.read())) };
        const result = await request(url + "/preview", payload);
        if (epoch !== now) return;
        summary(preview, payload, result);
        const alert = node("div");
        button(preview, purpose.value === "live" ? "封存事前因果假說" : "封存因果回放", async () => {
          try {
            const record = await request(url + "/register", payload);
            save(record);
            if (epoch === now) preview.replaceChildren(flag("已封存，下方可逐步查證。"));
          } catch (e) { error(alert, e); }
        });
        preview.append(alert);
      } catch (e) { if (epoch === now) error(preview, e); }
    });
    form.append(preview);
  }

  function summary(box, plan, result) {
    const nodes = plan.graph.nodes;
    const next = byId(nodes, result.next_check);
    box.append(flag(states[result.mechanism] + " · 全部主因同時成立 " + pct(result.chain_probability)),
      fields([["無事件 EPS", result.scenarios.thesis.eps.baseline], ["主因全成立 EPS", result.scenarios.thesis.eps.revised],
        ["其他解釋單獨成立 EPS", result.alternative_quantified ? result.scenarios.alternative.eps.revised : "未另估金額"], ["全情境期望 EPS", result.expected_eps],
        ["中位數 EPS", result.median_eps], ["最弱環節", byId(nodes, result.weakest).claim],
        ["按 EPS 誤差選題（V25）", next ? next.check : result.stop]]));
    if (next) {
      const stat = byId(result.nodes, next.id);
      box.append(tip(next.metric + " · 查到支持時期望 EPS " + stat.after_check.support +
        "，反證時 " + stat.after_check.contradict + "。扣除成本後預期每股絕對誤差減少 " + stat.net_eps + "。"));
    }
    const breakdown = fold(box, "主因如何改變 EPS · 每股貢獻");
    breakdown.append(tip(plan.baseline.product ? "銷量用原單位毛利，淨價及成本用修正後銷量。" :
      "營收用原毛利率，毛利率用修正後營收。"));
    attribution(breakdown, result.attribution);
    box.append(tip("機率依輸入假設推算。條件 EPS 差含前提及相依分支，不可相加。"));
    const scenarios = fold(box, "檢視情境的完整損益");
    if (!result.alternative_quantified) scenarios.append(tip("其他解釋尚未量化，以下沿用零增量。"));
    for (const [k, title] of Object.entries({ thesis: "只計主因", alternative: "只計其他解釋", combined: "同時發生" }))
      scenarios.append(node("h4", title), table(result.scenarios[k]));
    for (const stat of result.nodes) {
      const n = byId(nodes, stat.id);
      const a = plan.assumptions[n.id];
      const item = fold(box, n.id + " · " + n.claim + " · " + states[stat.status] + " " + pct(stat.probability));
      describe(item, n);
      item.append(fields([["必要前提", n.parents.join("、")], ["條件先驗 → 目前", pct(a.prior) + " → " + pct(stat.conditional)],
        ["估計依據", a.rationale], ["成立時的增減", Object.entries(a.effects).map(([k,v]) => drivers[k] + " " + v).join("、")],
        ["成立／不成立 EPS", stat.eps_if_true + " ／ " + stat.eps_if_false], ["條件差", stat.spread],
        ["淨查證價值", stat.net_eps], ["門檻", a.threshold == null ? "人工判讀" :
          (a.test === "ge" ? "≥ " : "≤ ") + a.threshold + " " + n.unit]]));
    }
  }

  function save(record) {
    data.records = data.records.filter(r => r.id !== record.id).concat(record);
    showRecords(record.id);
  }
  function showRecords(openId) {
    ledger.replaceChildren();
    if (!data.records.length) return;
    ledger.append(node("h4", "已封存的因果假說"));
    for (const r of [...data.records].reverse()) {
      const { plan, current, score } = r;
      const b = plan.baseline;
      const box = fold(ledger, [plan.card_id, b.key.issuer, b.key.period_end, states[current.mechanism],
        plan.purpose === "live" ? "正式登記" : "回放"].join(" · "));
      box.open = r.id === openId;
      box.append(node("h4", r.question), tip([r.recorded_at, b.key.currency, b.key.basis, b.source].join(" · ")),
        fields([["登記時期望 EPS", r.frozen.expected_eps], ["登記時全鏈機率", pct(r.frozen.chain_probability)]]));
      const guide = routePanel(box);
      if (score) {
        const outcome = s => s.predicted + " · 誤差 " + s.error + (s.hit ? " · 命中" : " · 未命中");
        box.append(flag("原情境" + (score.thesis.hit ? "命中" : "未命中") + "，" + states[score.mechanism]),
          fields([["實績 EPS", score.actual], ["容差", plan.tolerance], ["基準", outcome(score.baseline)],
            ["原情境", outcome(score.thesis)], ["原期望", outcome(score.expected)], ["原中位數", outcome(score.median)],
            ["登記實績當時", states[r.score_at_resolution.mechanism]]]));
      }
      if (r.history) {
        const audit = fold(box, "V26 · 歷史資料與增量依據");
        audit.append(tip(r.history.inputs.comparability));
        estimates(audit, { ...r.history.estimate, plan }, tools, null, true);
        for (const row of r.history.inputs.cases)
          audit.append(node("p", row.case_id + " · " + row.quote), tip(row.source + " · " + row.obtained_at));
      }
      summary(box, plan, current);
      if (r.events.length) {
        const history = fold(box, "逐筆紀錄 · " + r.events.length);
        let i = 0;
        for (const event of r.events) {
          const item = event.finding || event.actual;
          const step = event.finding && current.steps[i++];
          history.append(node("h4", step ? step.node_id + " · " + states[step.judgment] : "實績 EPS " + item.eps),
            node("p", item.quote), tip(item.source + " · 公開 " + item.published_at + " · 取得 " + item.obtained_at));
          if (step) history.append(tip(item.note + " · 期望 EPS " + step.before + " → " + step.after));
          if (step?.credibility != null) history.append(tip("採信 " + pct(step.credibility) +
            " · 有效可靠度 " + pct(step.effective_reliability) + " · 節點機率 " +
            pct(step.probability_before) + " → " + pct(step.probability_after)));
        }
      }
      const add = fold(box, "加入查證或財報實績");
      const select = editor(add, r);
      route(guide, { key: r.id, version: r.version }, select);
    }
  }

  function editor(box, r) {
    const nodes = r.plan.graph.nodes;
    const choices = Object.fromEntries(nodes.map(n => [n.id, n.id + " · " + n.claim]));
    if (!r.actual) choices["#eps"] = "單季合併稀釋 EPS 實績";
    const target = pick(box, "target", "核對項目", choices, r.current.next_check || nodes[0].id);
    const detail = node("div");
    box.append(detail);
    const base = url + "/" + r.id;
    let read;
    target.onchange = () => {
      detail.replaceChildren();
      const n = byId(nodes, target.value);
      if (!n) {
        const key = r.plan.baseline.key;
        detail.append(flag([key.issuer, key.period_end, key.currency, key.basis].join(" · ") + "。請核對同口徑實績，送出後無法覆寫。"));
        const eps = num(detail, "actual", "稀釋 EPS");
        read = source => ({ actual: { ...source, key, eps: check(eps, "實績") } });
        return;
      }
      const a = r.plan.assumptions[n.id];
      detail.append(node("p", n.check), tip("反證條件 · " + n.falsifier));
      if (data.live_lookup) {
        const output = node("div");
        button(detail, "在授權網域查一次公開線索", async () => {
          try {
            const result = await request(base + "/lookup", { node_id: n.id, budget: 1 });
            output.replaceChildren(tip(result.notice || "本次未搜尋"));
            if (!result.sources.length) output.append(tip("沒有可用來源。"));
            for (const doc of result.sources) output.append(node("p", doc.paragraphs.summary), tip(doc.source));
          } catch (e) { error(output, e); }
        });
        detail.append(output);
      }
      const measured = a.threshold != null;
      const judgment = pick(detail, "judgment", "觀測結果", measured
        ? { value: "輸入觀測值", unknown: "尚無法判斷" }
        : { unknown: "尚無法判斷", support: "支持", contradict: "反證" });
      const value = measured && num(detail, "value", n.metric + "（" + n.unit + "），支持門檻 " +
        (a.test === "ge" ? "≥ " : "≤ ") + a.threshold);
      if (value) judgment.onchange = () => { value.disabled = judgment.value !== "value"; };
      const credit = num(detail, "credibility", "本筆證據採信比例（%）", "100");
      credit.min = 0;
      credit.max = 100;
      detail.append(tip("此比例由你判斷。0% 只留紀錄，低於 100% 仍可另查，單靠這筆無法確認或否定機制。"));
      const note = input(detail, "cause-note", "判讀理由");
      read = source => ({ finding: { ...source, node_id: n.id,
        credibility: Number(check(credit, "採信比例")) / 100, note: check(note, "判讀理由"),
        ...(judgment.value === "value" ? { value: check(value, "觀測值"), unit: n.unit } : { judgment: judgment.value }) } });
    };
    target.onchange();
    const source = documentFields(box);
    const alert = node("div");
    box.append(tip("每次只記一筆。原文需包含所填數值，來源、口徑和解讀須自行核實。"));
    button(box, "追加並重算", async () => {
      try {
        const doc = source("review");
        if (!doc) throw Error("須提供可追查的來源及原文。");
        const body = read({ source: doc.source, quote: doc.paragraphs.excerpt,
          published_at: doc.published_at, obtained_at: doc.obtained_at });
        save(await request(base + "/update", { version: r.version, ...body }));
      } catch (e) { error(alert, e); }
    });
    box.append(alert);
    return id => {
      box.open = true;
      if (target.value !== id) {
        target.value = id;
        target.onchange();
      }
      target.focus();
    };
  }
}
