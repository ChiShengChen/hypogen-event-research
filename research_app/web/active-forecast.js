// One issuer-wide forecast stays separate from the mechanism and status of any linked question.
export async function activeForecast(area, { path, request, node, fields, input, fold, button,
  table, gapBox, keyTitle, error, report }) {
  const url = path + "/active";
  const data = await request(url);
  const title = node("h2", "財報查證 · 下一個值得查的數字");
  area.append(title, node("p", "實驗功能。兩批第二季回放中，V23 的誤差均高於同次數的固定順序。試算不會自動登記。", "small"));
  const verdicts = {above: "高於目標", below: "低於目標", within: "在容許範圍內"};
  const directions = {same: "方向一致", opposite: "方向相反", unchanged: "至少一邊無變化", unavailable: "實績不足"};
  function timeline(box, p, actual) {
    if (p.version !== 23 || !p.rows) return;
    const target = p.target_kind === "consensus" ? "共識中點" : "去年同期模型";
    box.append(node("h3", "V23 · " + p.queries + " / " + p.budget + " 項查證"),
      fields([[target + " EPS", p.target_eps + " ± " + p.band_eps + " 美元"],
        ["試算判斷", verdicts[p.verdict]], ["累計成本假設", p.total_cost_eps + " 美元／股"]]));
    for (const step of p.steps) {
      const choice = step.ranking[0];
      const value = step.value;
      const scale = step.driver === "opex" ? " 美元" : step.driver === "revenue" ? "%" : " 個百分點";
      const change = value.failure || (Number(value.change) * (step.driver === "opex" ? 1 : 100))
        .toLocaleString("zh-TW", {maximumFractionDigits: 4}) + scale;
      const record = fold(box, step.number + " · " + step.label + "　EPS " + step.before + " → " + step.after);
      record.append(node("p", step.question), fields([["查到的年變化", change],
        ["歷史樣本", String(choice.support ?? p.history.length) + " 組"],
        ["淨改善估計", choice.net_eps + " 美元／股"], ["本步判斷", verdicts[step.verdict]]]));
      if (actual && step.applied) record.append(node("p", "下季核對　" + directions[actual.driver_directions[step.driver]]));
    }
    if (p.remaining_stress?.scenarios) {
      box.append(node("p", "剩餘項目的歷史情境含目前試算，EPS 範圍 " + p.remaining_stress.low +
        " ～ " + p.remaining_stress.high + " 美元。這是壓力測試，並非預測區間。", "small"));
    }
    if (p.question) box.append(node("p", p.stop, "notice"));
    if (actual) box.append(node("p", "實績" + verdicts[actual.actual_verdict] + (actual.verdict_hit ? "，判斷命中。" : "，判斷未命中。")));
  }
  const auto = report.v23 || report.v22;
  if (auto) {
    area.append(node("p", auto.question || auto.stop));
    if (auto.rows) {
      area.append(table(auto.rows), node("p", auto.notice, "small"),
        fields(Object.values(auto.sources).map(s => [s.period_end, s.source])));
      if (auto.countercheck) area.append(node("p", auto.countercheck.question, "notice"));
      timeline(area, auto);
      if (auto.version !== 23 && auto.stop && auto.question) area.append(node("p", auto.stop, "notice"));
    }
  }
  for (const group of data.priorities) {
    const best = group.candidates[0];
    const box = fold(area, [keyTitle(group), group.product || "合併損益"].join(" · "));
    box.append(node("p", best.question), fields([["優先核對", best.public_check],
      ["改判條件", best.falsifier], ["兩端等權的可避免損失", best.stress_value_eps + " " + group.key.currency + "／股"]]),
      node("p", group.assumption, "small"));
  }
  const choices = Object.fromEntries(data.checks.map(c => [c.card_id, c.card_id + " · " + c.variable]));
  const picker = data.checks.length && input(area, "active-card", "待查原題", data.checks[0].card_id, "", choices);
  const detail = node("div");
  area.append(detail);
  function showGap() {
    const c = data.checks.find(item => item.card_id === picker.value);
    detail.replaceChildren(node("p", c.original), fields([["追問", c.question], ["期間", c.period], ["損益推導", c.bridge], ["要找的數字", c.inputs],
      ["如何區分", c.discriminator], ["改判條件", c.falsifier]]), node("p", c.verification, "small"));
    if (!data.live_lookup) return;
    const result = node("div");
    button(detail, "在原授權網域補查一次", async () => {
      try {
        const r = await request(url + "/lookup", { card_id: c.card_id });
        result.replaceChildren(node("p", r.notice || "搜尋未執行", "small"));
        if (!r.sources.length) result.append(node("p", "尚無合格來源，保留原問題。" + r.status));
        for (const doc of r.sources) {
          const link = node("a", doc.source);
          link.href = doc.source;
          link.rel = "noopener noreferrer";
          link.target = "_blank";
          result.append(node("p", doc.paragraphs.summary), link, node("p", doc.obtained_at, "small"));
        }
      } catch (e) { error(result, e); }
    });
    detail.append(result);
  }
  const box = fold(area, "用 SEC 季報試算下一季 EPS");
  box.append(node("p", "載入與標的 " + report.target +
    " 相符的 SEC 季報快照。系統以歷史 EPS 誤差改善排序，可提早停止。"));
  const strategy = input(box, "strategy", "查證方式", "v22", "",
    {v22: "V22 · 最多一項", v23: "V23 · 依已查數字繼續追問"});
  const limits = node("div");
  box.append(limits);
  const budget = input(limits, "budget", "最多查幾項", "4", "", {0:"0", 1:"1", 2:"2", 3:"3", 4:"4"});
  const band = input(limits, "material_eps", "EPS 判斷幅度（± 美元）", "0.01", "number");
  band.min = 0;
  limits.append(node("p", "第一項沿用 V22。後續可追查營收、毛利率、費用或有效稅率，缺數字也計一次。", "small"));
  limits.hidden = true;
  const file = input(box, "sec", "季報快照 JSON", "", "file");
  file.accept = "application/json,.json";
  const purpose = input(box, "v22-purpose", "用途", "historical_replay", "",
    {historical_replay: "歷史回放", live: "事前預估"});
  const end = input(box, "v22-end", "下季期末（比對共識或正式登記必填）", "", "date");
  const cost = input(box, "v22-cost", "最低改善要求（美元／股）", "0", "number");
  cost.min = 0;
  const view = node("div");
  const ledger = node("div");
  let epoch = 0;
  function invalidate() { ++epoch; view.replaceChildren(); }
  if (picker) {
    picker.onchange = () => { invalidate(); showGap(); };
    showGap();
  }
  box.oninput = invalidate;
  async function load(el) {
    if (!el.files.length) throw Error("請選取 SEC 快照。");
    return JSON.parse(await el.files[0].text());
  }
  function showRecords(records) {
    ledger.replaceChildren();
    for (const r of records) {
      const p = r.forecast;
      const item = fold(ledger, ["V" + p.version, p.issuer, p.period_end || p.quarter, p.purpose === "live" ? "正式" : "回放",
        r.actual ? "已核對" : "待核對"].join(" · "));
      item.append(node("p", p.question || p.stop), node("p", r.recorded_at, "small"), table(p.rows));
      timeline(item, p, r.actual);
      if (r.actual) {
        const eps = r.actual.residuals.eps;
        const changes = r.actual.operating_bridge;
        item.append(fields([["實際 EPS", eps.actual], ["主要變數的年變化", directions[r.actual.driver_direction]],
          ["毛利年差", changes.gross_profit], ["費用年差", changes.opex], ["營業利益年差", changes.operating_income], ["實績減預估", eps.vs_revised],
          ["絕對誤差減少", eps.improvement], ["公告", r.actual.source.source]]), node("p", r.actual.mechanism));
      } else {
        const actual = input(item, "actual", "含下季實績的更新快照", "", "file");
        const message = node("div");
        button(item, "核對並保存實績", async () => {
          try {
            await request(url + "/" + r.id + "/resolve", await load(actual));
            showRecords((await request(url)).records);
          } catch (e) { error(message, e); }
        });
        item.append(message);
      }
    }
  }
  const run = node("div");
  box.append(run);
  function configure() {
    invalidate();
    run.replaceChildren();
    limits.hidden = strategy.value !== "v23";
    button(run, limits.hidden ? "選一項查證並試算" : "逐步查證並試算", simulate);
  }
  strategy.onchange = configure;
  configure();
  async function simulate() {
    invalidate();
    const current = epoch;
    try {
      const payload = { period_end: end.value || null, purpose: purpose.value,
        card_id: picker ? picker.value : null, cost_eps: cost.value, snapshot: await load(file) };
      if (current !== epoch) return;
      if (strategy.value === "v23") Object.assign(payload,
        {strategy: "v23", budget: Number(budget.value), material_eps: band.value});
      const p = await request(url + "/preview", payload);
      if (current !== epoch) return;
      view.append(node("h3", p.issuer + " · " + p.quarter + " · " + (p.period_end || "期末待確認")),
        node("p", p.question || p.stop), table(p.rows));
      timeline(view, p);
      view.append(node("p", p.notice, "small"));
      if (p.version !== 23 && p.question && p.stop) view.append(node("p", p.stop, "notice"));
      if (p.eps_gap) view.append(gapBox(p.eps_gap));
      else view.append(node("p", "未比對同口徑市場共識。", "small"));
      if (p.ranking.length) view.append(node("p", "過去 " + p.history.length + " 組的平均誤差改善扣除成本（美元／股）"),
        fields(p.ranking.map(d => [d.label, d.net_eps])));
      if (p.countercheck) view.append(node("p", p.countercheck.question, "notice"));
      if (p.falsifier) view.append(node("p", p.falsifier));
      view.append(fields(Object.values(p.sources).map(s => [s.period_end, s.source])));
      const message = node("div");
      button(view, p.purpose === "live" ? "正式登記這份預估" : "保存歷史回放", async () => {
        try {
          await request(url + "/register", payload);
          showRecords((await request(url)).records);
          message.replaceChildren(node("p", "已保存，可在下方核對實績。"));
        } catch (e) { error(message, e); }
      });
      view.append(message);
    } catch (e) { if (current === epoch) error(view, e); }
  }
  box.append(view);
  area.append(ledger);
  showRecords(data.records);
}
