// Offline batch replay lives alongside the separate single-issuer ledger.
export function riskBudget(root, {path, request, node, fields, input, fold, button, error, report}) {
  const panel = fold(root, "V27.8 · 分配多家公司的追加查證預算");
  panel.append(node("p", "每家先查營收。固定分配時每家最多追加一項。選「逐次重排」可依查證結果回頭再問同一家公司。歷史試算不改動原報告。"));
  const files = input(panel, "batch-files", "SEC 季報快照 JSON（可多選，最多 100 家）", "", "file");
  files.multiple = true;
  const peers = input(panel, "batch-peers", "共用參考公司 JSON（選填）", "", "file");
  files.accept = peers.accept = "application/json,.json";
  const controls = node("div", null, "forecast-grid");
  panel.append(controls);
  const date = input(controls, "batch-day", "歷史截止日（UTC，留空沿用報告截點）", "", "date");
  const budget = input(controls, "batch-count", "可追加的欄位數", "1", "number");
  budget.min = 0;
  budget.max = 100;
  budget.step = 1;
  const policy = input(controls, "batch-policy", "分配方式", "reserve", "", {
    reserve: "先留三分之一給高風險公司", gain: "依預期誤差改善", risk: "依歷史高誤差風險", random: "隨機抽取",
    stop: "低於或等於門檻就停（每家最多一項）", adaptive: "逐次重排並提早停止（每家最多兩項）"
  });
  const seed = input(controls, "batch-seed", "隨機種子", "27", "number");
  seed.min = 0;
  seed.max = 4294967295;
  seed.step = 1;
  const cost = input(controls, "batch-cost", "每次查證須超過的預期誤差改善（美元／股）", "0.01", "number");
  cost.min = 0;
  cost.max = "99999999.99999999";
  cost.step = "0.00000001";
  const canStop = () => ["stop", "adaptive"].includes(policy.value);
  policy.onchange = () => {
    seed.parentElement.hidden = policy.value !== "random";
    cost.parentElement.hidden = !canStop();
    budget.max = policy.value === "adaptive" ? 200 : 100;
  };
  policy.onchange();
  panel.append(node("p", "報告截點 " + report.as_of + "。資料要能還原當時可見的第一或第二財季。固定採信新增調整的一半。", "small"));
  const view = node("div");
  let version = 0;
  panel.oninput = () => { version++; view.replaceChildren(); };
  const reason = {gain: "預期改善", risk: "高風險", random: "隨機"};
  const money = x => x == null ? "資料不足" : Number(x).toLocaleString("zh-TW", {maximumFractionDigits: 8});
  function display(r) {
    view.replaceChildren(node("h4", Object.keys(r.cases).length + " 家公司 · 共查 " + r.queries + " 個欄位"));
    view.append(fields([["已分配／可追加", r.allocated + " / " + r.requested],
      ["未用名額", String(r.unused)], ["未取得可用數字", String(r.failed)], ["資料截點", r.as_of]]),
      node("p", r.notice, "small"));
    button(view, "下載本次分配 JSON", () => {
      const link = node("a");
      link.href = URL.createObjectURL(new Blob([JSON.stringify(r, null, 2)], {type: "application/json"}));
      link.download = "hypogen-v" + r.version.replace(".", "") + "-" + r.policy + ".json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    });
    if (r.steps) {
      const stops = {budget: "已達上限", cost: "最佳候選未超過門檻", exhausted: "沒有仍可查證的候選"};
      const next = r.next_action;
      view.append(fields([["停止原因", stops[r.stopped]], ["查證門檻", money(r.cost_eps)],
        ["下一順位（未查）", next ? next.issuer + " · " + next.label + " · 預期改善 " + money(next.gain_eps) : "無"]]));
      if (r.steps.length) {
        const trace = fold(view, "依序查看 " + r.steps.length + " 次追加查證");
        for (const step of r.steps) {
          const a = step.answer;
          const line = fold(trace, "#" + step.step + " " + step.issuer + " · " + step.label + " · EPS " +
            money(step.before_eps) + " → " + money(a.eps));
          line.append(fields([["查證依據", step.check], ["預期改善", money(step.gain_eps)],
            ["歷史支持筆數", String(step.support)], ["全額試算 EPS", a.applied ? money(a.full_eps) : "無法套用"]]));
          if (a.failure) line.append(node("p", a.failure + "，已計一次並保留查前值。", "notice"));
          if (a.applied) line.append(node("p", "去年同期 → 本季　" + a.observed.previous + " → " +
            a.observed.current + (a.driver === "opex" ? " 美元" : "（小數）"), "small"));
          if (step.next_candidates.length) line.append(fields(
            step.next_candidates.map(x => ["重排後 · " + x.label, "預期改善 " + money(x.gain_eps)])));
        }
      }
    }
    const ordered = [...Object.keys(r.selection), ...Object.keys(r.cases).filter(key => !r.cases[key].reason)];
    for (const ticker of ordered) {
      const item = r.cases[ticker];
      const best = item.candidates[0];
      const next = item.followup;
      const paid = item.followups?.map(n => "#" + n + " " + r.steps[n - 1].label).join("、");
      const action = paid || (next ? reason[item.reason] + " · 查" + best.label : best ? "只查營收" : "無可用候選");
      const detail = fold(view, ticker + " · " + action + " · EPS " + money(item.anchor_eps) +
        (next || paid ? " → " + money(item.eps) : ""));
      detail.append(fields([["事件季", item.period], ["營收年增", money(100 * Number(item.revenue_growth)) + "%"],
        ["歷史風險（美元／股）", money(item.risk_eps)], ["歷史配對數", String(item.history)],
        ["初始首選", best?.label], ["預期誤差改善（美元／股）", best && money(best.gain_eps)],
        ["查證依據", best?.check], ...(next ? [["全額更新 EPS", money(next.full_eps)]] : []),
        ["本次 EPS", money(item.eps)]]));
      if (!item.anchor_applied) detail.append(node("p", "營收試算未能套用，沿用基準。", "notice"));
      if (next?.failure) detail.append(node("p", next.failure + "，名額已計入，保留原估。", "notice"));
      if (next?.applied) detail.append(node("p", "當季與去年同季的" + best.label + "原值分別為 " +
        next.observed.current + " 與 " + next.observed.previous +
        (next.driver === "opex" ? " 美元。" : "（小數）。"), "small"));
      if (item.candidates.length > 1) detail.append(fields(
        item.candidates.slice(1).map(a => [a.label + "預期改善", money(a.gain_eps) + " 美元／股"])));
    }
  }
  button(panel, "分配並試算", async () => {
    const current = ++version;
    view.replaceChildren(node("p", "正在回放歷史配對…", "small"));
    try {
      if (!files.files.length) throw Error("請選擇季報快照。");
      if (!budget.value || !budget.checkValidity()) throw Error("請填 0 到 " + budget.max + " 的整數名額。");
      const body = {snapshots: [], policy: policy.value, additional_budget: Number(budget.value)};
      if (canStop()) {
        if (!cost.value || !cost.checkValidity()) throw Error("門檻請填非負數，最多八位小數。");
        body.cost_eps = cost.value;
      }
      if (date.value) body.cutoff = date.value + "T23:59:59Z";
      if (body.policy === "random") {
        if (!seed.value || !seed.checkValidity()) throw Error("隨機種子須為 0 到 4294967295 的整數。");
        body.seed = Number(seed.value);
      }
      for (const file of files.files) {
        const data = JSON.parse(await file.text());
        body.snapshots.push(...(Array.isArray(data) ? data : data?.cases ? Object.values(data.cases) : [data]));
      }
      if (peers.files.length) body.pool = JSON.parse(await peers.files[0].text());
      if (version !== current) return;
      const result = await request(path + "/active/allocate", body);
      if (version === current) display(result);
    } catch (e) { if (version === current) error(view, e); }
  });
  panel.append(view);
}
