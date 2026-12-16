// The SEC panel is independent. Direct observations use the selected V25 graph and baseline.
const labels = { revenue: "營收", gross_margin: "毛利率", opex: "營業費用",
  recognized: "認列量", net_price: "每件淨價", unit_cogs: "單位銷貨成本" };
const pct = p => (p * 100).toLocaleString("zh-TW", { maximumFractionDigits: 2 }) + "%";
const amount = (key, x) => (Number(x) * (key === "gross_margin" ? 100 : 1))
  .toLocaleString("zh-TW", { maximumFractionDigits: ["revenue", "opex"].includes(key) ? 2 : 5 }) + (key === "gross_margin" ? " 個百分點" : "");
const url = tools => tools.path + "/causal/history";

async function load(file) {
  if (!file.files.length) throw Error("請先選取 JSON 檔。");
  return JSON.parse(await file.files[0].text());
}

export function estimates(box, result, tools, actual, sealed = false) {
  const { node, fields, fold, request, error, button } = tools;
  const sec = result.kind === "sec";
  box.append(node("p", result.notice, "small"));
  if (sec) {
    box.append(node("h4", result.issuer + " · " + result.quarter + " · " + (result.period_end || "期末待確認")),
      fields([["事件季", result.event], ["比較基準", result.baseline], ["股數比例", result.share_basis.ratio],
        ["歷史配對", result.n_cases + " 組"], ["資料截止", result.as_of]]));
  }
  if (result.gaps.length) box.append(node("p", result.gaps.join("。") + "。保留缺口，暫不估 EPS。", "notice"));
  const f = result.forecast;
  if (sec && f) {
    box.append(fields([["去年同期 EPS", f.baseline.eps], ["中位 EPS", f.median_eps], ["期望 EPS", f.expected_eps],
      ["實績 EPS", actual?.eps], ["中位數誤差", actual?.errors.median_eps], ["期望值誤差", actual?.errors.expected_eps],
      ["實績來源", actual?.source.source]]));
  }
  const claims = result.plan?.graph.nodes || [];
  const keys = sec ? ["revenue", "gross_margin", "opex"] : claims.map(n => n.id);
  for (const key of keys) {
    const stat = result.nodes[key];
    const title = sec ? labels[key] + "年變化延續" : key + " · " + claims.find(n => n.id === key).claim;
    const item = fold(box, title + " · " + stat.k + " / " + stat.n +
      (stat.prior == null ? " · 待補" : " · " + pct(stat.prior)));
    const scored = actual?.nodes[key];
    item.append(fields([["前提", stat.parents.map(k => sec ? labels[k] + "延續" : k).join("、") || "無"],
      ["前提不全", stat.blocked.length + " 筆"], ["缺觀測", stat.missing.length + " 筆"],
      ["成立／可判讀", stat.k + " / " + stat.n], ["頻率 95% 區間", stat.wilson95?.map(pct).join(" ～ ")],
      ["實績", scored && (scored.eligible ? scored.continued ? "延續" : "未延續" : "不符合條件，略過")],
      ["Brier 誤差", scored?.brier], ["成立案例", stat.positives.join("、")]]));
    for (const [driver, band] of Object.entries(stat.effects)) {
      const change = band.p50 == null ? "待補" : ["p10", "p50", "p90"].map(q => amount(driver, band[q])).join(" ／ ");
      item.append(node("p", labels[driver] + "增量 · " + band.n + " 筆 · P10 ／ 中位數 ／ P90"),
        node("p", change));
    }
  }
  if (sec && result.sensitivity) {
    const stress = result.sensitivity;
    const title = stress.n ? "少一組配對，中位 EPS 最多變動 " + amount("eps", stress.max_move) + " 美元" :
      "移除任一組配對後資料不足";
    const detail = fold(box, title);
    detail.append(node("p", "每次去掉一組歷史配對，重估機率及金額。範圍只描述對樣本的敏感度，不能當作預測區間。", "small"),
      fields([["可重估組數", stress.n + " / " + result.n_cases],
        ["中位 EPS 範圍", stress.n && stress.low + " ～ " + stress.high],
        ["變動最大的一組", stress.most_influential]]));
    for (const trial of stress.trials) {
      detail.append(node("p", "省略 " + trial.omitted + " · " + (trial.gaps.length ? trial.gaps.join("。") :
        "中位 EPS " + trial.median_eps + "（" + (Number(trial.change) > 0 ? "+" : "") + trial.change + "）")));
    }
  }
  if (sec && f) {
    const scenarios = fold(box, "六種損益情境");
    for (const s of f.scenarios) {
      scenarios.append(node("p", (s.enabled.map(k => labels[k]).join("、") || "全部維持同期基準") +
        " · " + pct(s.probability) + " · EPS " + s.rows.eps));
    }
  }
  if (sec) {
    const history = fold(box, "核對歷史申報與配對");
    for (const pair of result.training) {
      history.append(node("p", pair.case_id + " → " + pair.outcome + " · 去年 " +
        pair.previous + " → " + pair.baseline), node("p", result.sources[pair.outcome].source, "small"));
    }
  }
  box.append(node("p", (sealed ? "封存" : "試算") + "指紋 " + result.fingerprint, "small"));
  if (sealed) {
    const audit = node("div");
    button(box, "重算並核對封存指紋", async () => {
      try {
        const check = await request(url(tools) + "/" + result.fingerprint + "/verify");
        audit.replaceChildren(node("p", check.matches ? "重算結果與封存一致。" : "重算結果有差異，請核對估計版本與資料。",
          check.matches ? "notice" : "error-text"));
      } catch (e) { error(audit, e); }
    });
    box.append(audit);
  }
}

function preview(panel, watched, tools, title, read, show, save) {
  const { button, request, node, error } = tools;
  const output = node("div");
  let epoch = 0;
  watched.addEventListener("input", () => { ++epoch; output.replaceChildren(); });
  button(panel, title, async () => {
    const current = ++epoch;
    output.replaceChildren();
    try {
      const inputs = await read();
      if (epoch !== current) return;
      const result = await request(url(tools) + "/preview", inputs);
      if (epoch !== current) return;
      estimates(output, result, tools);
      if (!result.forecast) return;
      show(output, result);
      const alert = node("div");
      button(output, result.purpose === "live" ? "封存 V26 事前估計" : "封存 V26 歷史回放", async () => {
        try {
          const record = await request(url(tools) + "/register", { inputs, fingerprint: result.fingerprint });
          save(record);
          if (epoch === current) output.replaceChildren(node("p", "已封存，可在下方查核。", "notice"));
        } catch (e) { error(alert, e); }
      });
      output.append(alert);
    } catch (e) { if (epoch === current) error(output, e); }
  });
  panel.append(output);
}

export function historicalSEC(root, tools) {
  const { input, fold, button, node, request, error, report } = tools;
  const panel = fold(root, "V26 · 用歷史季報估計方向延續機率與 EPS");
  panel.append(node("p", "用 " + report.target + " 的 SEC 季報快照估算三項年變化。轉單等產品原因請到原題下方匯入直接觀測。"),
    node("p", "實驗功能。94 案回放的中位數 EPS 誤差高於 V24。", "small"));
  const form = node("div"), ledger = node("div");
  panel.append(form, ledger);
  const file = input(form, "history-sec", "SEC 季報快照 JSON", "", "file");
  file.accept = ".json,application/json";
  const purpose = input(form, "history-purpose", "用途", "historical_replay", "",
    { historical_replay: "歷史回放", live: "正式事前登記" });
  const end = input(form, "history-end", "下季期末（正式登記必填）", "", "date");
  const records = new Map();
  const show = openId => {
    ledger.replaceChildren();
    for (const r of [...records.values()].reverse()) {
      const p = r.estimate;
      const item = fold(ledger, [p.issuer, p.period_end || p.quarter, p.purpose === "live" ? "正式" : "回放",
        r.actual ? "已核對" : "待核對"].join(" · "));
      item.open = r.id === openId;
      estimates(item, p, tools, r.actual, true);
      if (r.actual) continue;
      const snapshot = input(item, "history-actual", "包含下季實績的 JSON 快照", "", "file");
      const alert = node("div");
      button(item, "核對並封存 V26 實績", async () => {
        try {
          r.actual = await request(url(tools) + "/" + r.id + "/resolve", await load(snapshot));
          show(r.id);
        } catch (e) { error(alert, e); }
      });
      item.append(alert);
    }
  };
  let loaded = false;
  panel.ontoggle = async () => {
    if (!panel.open || loaded) return;
    loaded = true;
    try {
      const data = await request(url(tools));
      for (const record of data.records) if (!records.has(record.id)) records.set(record.id, record);
      show();
    } catch (e) { loaded = false; error(ledger, e); }
  };
  preview(form, form, tools, "估計三項延續機率", async () => ({ kind: "sec", period_end: end.value || null,
    purpose: purpose.value, snapshot: await load(file) }), () => {}, r => {
    if (!records.has(r.id)) records.set(r.id, r);
    show(r.id);
  });
}

export function historicalDirect(form, tools, draft, base, summary, save) {
  const { node, fold, input, button, error } = tools;
  const panel = fold(form, "V26 · 用同類案例估計這一題的條件機率與增量");
  panel.append(node("p", "沿用以上基準、查證門檻和成本，無須手填機率或增量。只填在原稿截點前已取得的直接觀測。"),
    node("p", "states 用 true、false、null 表示成立、不成立、未知。drivers 列出各節點的損益欄位。effects 填同口徑的獨立增減。", "small"),
    node("p", Object.entries(labels).map(([k, v]) => k + "＝" + v).join("、") + "。毛利率用小數。", "small"));
  const data = input(panel, "history-direct", "案例資料 JSON", "", "textarea");
  data.rows = 9;
  const parents = new Set(draft.graph.nodes.flatMap(n => n.parents));
  const leaves = draft.graph.nodes.filter(n => n.role === "main" && !parents.has(n.id));
  const template = {
    comparability: "", drivers: Object.fromEntries(leaves.map(n => [n.id, []])),
    cases: [{ case_id: "", source: "", quote: "", published_at: "", obtained_at: "",
      states: Object.fromEntries(draft.graph.nodes.map(n => [n.id, null])), effects: {} }]
  };
  const message = node("div");
  button(panel, "填入這一題的空白格式", () => {
    if (data.value.trim()) return message.replaceChildren(node("p", "請先清空原內容，避免覆蓋。", "small"));
    data.value = JSON.stringify(template, null, 2);
    data.dispatchEvent(new Event("input", { bubbles: true }));
  });
  const file = input(panel, "history-json", "或讀取案例 JSON 檔", "", "file");
  file.accept = ".json,application/json";
  file.onchange = async () => {
    try {
      if (!file.files.length) return;
      const selected = file.files[0];
      const raw = await load(file);
      if (file.files[0] !== selected) return;
      const { comparability, drivers, cases } = raw.inputs?.kind === "direct" ? raw.inputs : raw;
      if (!Array.isArray(cases) || !drivers || !comparability) throw Error("案例檔需包含 comparability、drivers 及 cases。");
      data.value = JSON.stringify({ comparability, drivers, cases }, null, 2);
      data.dispatchEvent(new Event("input", { bubbles: true }));
      message.replaceChildren(node("p", "已載入 " + cases.length + " 筆案例，請核對欄位與單位。", "small"));
    } catch (e) { error(message, e); }
  };
  panel.append(message);
  preview(panel, form, tools, "估計各步機率與增量", () => {
    if (!data.value.trim()) throw Error("請先載入同口徑的案例。");
    return { ...JSON.parse(data.value), ...base(), kind: "direct" };
  }, (out, r) => summary(out, r.plan, r.forecast), save);
}
