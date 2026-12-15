// One issuer-wide forecast stays separate from the mechanism and status of any linked question.
export async function activeForecast(area, { path, request, node, fields, input, fold, button,
  table, gapBox, keyTitle, error, report }) {
  const url = path + "/active";
  const data = await request(url);
  const title = node("h2", "V22 · 下一個值得查的數字");
  area.append(title, node("p", "實驗功能。最近一期回放中，自選一項的 EPS 誤差高於同期基準。試算不會自動登記。", "small"));
  const auto = report.v22;
  if (auto) {
    area.append(node("p", auto.question || auto.stop));
    if (auto.rows) {
      area.append(table(auto.rows), node("p", auto.notice, "small"),
        fields(Object.values(auto.sources).map(s => [s.period_end, s.source])));
      if (auto.countercheck) area.append(node("p", auto.countercheck.question, "notice"));
      if (auto.stop && auto.question) area.append(node("p", auto.stop, "notice"));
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
  box.append(node("p", data.notice, "small"), node("p", "載入與標的 " + report.target +
    " 相符的 SEC 季報快照。系統以過去各項查證降低的平均 EPS 誤差排序，最多查一項，也可不查。"));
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
      const item = fold(ledger, [p.issuer, p.period_end || p.quarter, p.purpose === "live" ? "正式" : "回放",
        r.actual ? "已核對" : "待核對"].join(" · "));
      item.append(node("p", p.question || p.stop), node("p", r.recorded_at, "small"), table(p.rows));
      if (r.actual) {
        const eps = r.actual.residuals.eps;
        const changes = r.actual.operating_bridge;
        const direction = {same: "方向一致", opposite: "方向相反", unchanged: "至少一邊無變化"};
        item.append(fields([["實際 EPS", eps.actual], ["主要變數的年變化", direction[r.actual.driver_direction]],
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
  button(box, "選一項查證並試算", async () => {
    invalidate();
    const current = epoch;
    try {
      const payload = { period_end: end.value || null, purpose: purpose.value,
        card_id: picker ? picker.value : null, cost_eps: cost.value, snapshot: await load(file) };
      const p = await request(url + "/preview", payload);
      if (current !== epoch) return;
      view.append(node("h3", p.issuer + " · " + p.quarter + " · " + (p.period_end || "期末待確認")),
        node("p", p.question || p.stop), table(p.rows));
      if (p.question && p.stop) view.append(node("p", p.stop, "notice"));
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
  });
  box.append(view);
  area.append(ledger);
  showRecords(data.records);
}
