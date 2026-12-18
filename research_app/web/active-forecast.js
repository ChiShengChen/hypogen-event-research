// One issuer-wide forecast stays separate from the mechanism and status of any linked question.
export async function activeForecast(area, { path, request, node, fields, input, fold, button,
  table, gapBox, keyTitle, error, report }) {
  const url = path + "/active";
  const data = await request(url);
  const title = node("h2", "財報查證 · 下一個值得查的數字");
  area.append(title, node("p", "實驗功能。兩批第二季回放中，V23 的誤差均高於同次數的固定順序。試算不會自動登記。", "small"));
  const verdicts = {above: "高於目標", below: "低於目標", within: "在容許範圍內", defer: "暫不判方向"};
  const directions = {same: "方向一致", opposite: "方向相反", unchanged: "至少一邊無變化", unavailable: "實績不足"};
  function economicSummary(box, p, actual) {
    const fit = p.elasticity;
    const count = Object.values(fit.levels).map(item => item.n).join(" / ");
    const mode = {routed: "由有效模型加權推估", observed_yoy: "已用查到的年差替代", elasticity: "依營收成長與彈性估算", prior_year: "沿用去年同期"};
    const sensitivity = p.sensitivity;
    const range = p.interval;
    box.append(fields([["暫不判斷的原因", p.deferred_reason],
      ["EPS 歷史誤差範圍", range ? range.low + " ～ " + range.high + " 美元" : "未提供"],
      ["稀釋股數相對基期", p.share_basis ? p.share_basis.ratio + " 倍" : null],
      ["僅替換當季股數的 EPS 敏感度", p.share_basis?.at_event_shares],
      ["費用彈性", fit.beta], ["其他公司／同業／本公司歷史配對", count],
      ["費用推估", mode[fit.expense_source] + "，年差 " + fit.expense_delta + " 美元"],
      ["達到比較目標的費用", p.flip?.opex], ["EPS 與共識中點之差", p.eps_gap?.vs_mid],
      ["實績落在歷史範圍", actual?.inside_interval == null ? null : actual.inside_interval ? "是" : "否"]]));
    if (sensitivity.status === "conditional") {
      const prices = fold(box, "年度 EPS 與本益比敏感度");
      prices.append(node("p", sensitivity.inputs.assumption), node("p", sensitivity.notice, "small"));
      for (const key of ["low", "point", "high"]) {
        const item = sensitivity.scenarios[key];
        if (!item) continue;
        const label = {low: "區間下緣", point: "中心試算", high: "區間上緣"}[key];
        prices.append(node("h4", label + " · 年度 EPS " + item.annual_eps));
        if (item.status !== "scenario") prices.append(node("p", "年度獲利非正，略過本益比換算。"));
        else prices.append(fields(item.values.map(v => [v.pe + " 倍", v.value + " 美元（變動 " + v.delta + "）"])));
      }
    } else box.append(node("p", sensitivity.notice, "small"));
  }
  const pct = n => (Number(n) * 100).toLocaleString("zh-TW", {maximumFractionDigits: 2}) + "%";
  function showRoute(box, routing, actual) {
    if (!routing) return;
    const names = {elasticity: "費用彈性", carry: "直接延續", history: "歷史幅度"};
    const topics = {revenue: "營收", gross_margin: "毛利率", opex: "營業費用", tax_rate: "有效稅率"};
    const flags = {issuer_shift: "公司近期改變", industry_shift: "同業變化", event_outlier: "本季偏離歷史"};
    box.append(node("h4", "模型權重與各自的 EPS"),
      fields(Object.entries(names).map(([key, label]) => [label,
        routing.eps[key] == null ? "無有效試算" : pct(routing.weights[key]) + " · " + routing.eps[key] + " 美元"])),
      node("p", "採用本公司 " + routing.support + " 組較早配對估計權重。先加權各項增量，再重算損益表。", "small"));
    for (const [key, item] of Object.entries(routing.nodes)) {
      const labels = item.flags.map(f => flags[f]);
      const summary = topics[key] + (labels.length ? " · " + labels.join("、") : "");
      if (item.check) box.append(node("p", summary + "。" + item.check, "notice"));
      const detail = fold(box, summary + " · 估計依據");
      const score = actual?.continuation?.[key];
      const unit = key === "opex" ? "年差占去年同季營收" : key === "revenue" ? "年增率" : "年差（百分點）";
      const signal = x => key === "revenue" || key === "opex" ? pct(x) : (Number(x) * 100).toFixed(3);
      detail.append(fields([[unit, signal(item.signal)], ["調整後", signal(item.adjusted)],
        ["公司歷史中位數", item.center == null ? null : signal(item.center)],
        ["可比同業家數", String(item.industry_pairs)],
        ["公司同向／可判讀", item.n == null ? null : item.k + " / " + item.n],
        ["其他公司同向／可判讀", item.peer_n == null ? null : item.peer_k + " / " + item.peer_n],
        ["原始延續機率", item.static_probability == null ? null : pct(item.static_probability)],
        ["依已查數字重估的可比配對", item.comparable == null ? null : String(item.comparable)],
        [key === "gross_margin" ? "營收延續時的延續機率" : "方向延續機率",
          item.probability == null ? null : pct(item.probability)],
        ["幅度樣本／收縮後倍率", item.ratios == null ? null : item.ratios + " 筆 · " + item.multiplier + " 倍"],
        ["延續機率核對", !score ? null : score.brier == null ? "前提或資料不足，略過" :
          (score.continued ? "延續" : "未延續") + " · Brier " + score.brier]]));
    }
  }
  function timeline(box, p, actual) {
    if (p.version < 23 || !p.rows) return;
    const target = p.target_kind === "consensus" ? "共識中點" : "去年同期模型";
    box.append(node("h3", "V" + p.version + " · " + p.queries + " / " + p.budget + " 項查證"),
      fields([[target + " EPS", p.target_eps + " ± " + p.band_eps + " 美元"],
        ["試算判斷", verdicts[p.verdict]], ["累計成本假設", p.total_cost_eps + " 美元／股"]]));
    if (p.version === 27) {
      if (p.followup === "stable") box.append(node("p",
        "穩健追加查證。逐一移除公司或單筆紀錄後，取最低預期淨改善。" +
        (p.tax_anchor ? "" : "基準季稅率不足，已排除稅率。"), "small"));
      if (p.adoption) box.append(node("p", (p.adoption === "adaptive" ? "依歷史表現採信" : "固定採信一半") +
        "。營收先全額採信，後續查證順序由全額試算決定。以下模型權重用於全額試算。", "small"));
      showRoute(box, p.routing, actual);
      if (p.remaining_ranking.length) {
        const next = fold(box, "其餘查證的預期淨改善");
        next.append(node("p", "依目前已查項目回放。每股誤差改善扣掉成本後，仍受預算和方向判斷限制。", "small"),
          fields(p.remaining_ranking.map(r => [r.label, r.net_eps + " 美元／股"])));
      }
    }
    if (p.version === 24 || p.version === 27) economicSummary(box, p, actual);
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
      if (step.update) {
        const u = step.update;
        const reasons = {anchor: "第一項有效數字", unavailable: "查證無可用數字", history: "歷史不足三組",
          no_change: "原估與全額更新相同", half: "固定一半", limited: "已達歷史調整上限", weighted: "依歷史表現加權"};
        record.append(fields([["全額試算 EPS", u.full_eps], ["本步採信比例", pct(u.alpha)],
          ["依據", reasons[u.reason]], ["有效歷史配對", u.n == null ? null : String(u.n)],
          ["本步調整上限（美元／股）", u.cap_eps], ["採信後 EPS", step.after]]));
        for (const [key, n] of Object.entries(step.routing?.nodes || {})) {
          if (n.static_probability == null) continue;
          const label = {revenue: "營收", gross_margin: "毛利率（營收延續時）", opex: "費用"}[key];
          record.append(node("p", label + "延續機率，原始 " + pct(n.static_probability) +
            "，截至這一步 " + pct(n.probability) + "。", "small"));
        }
      }
      if (choice.deletions) record.append(fields([
        ["完整樣本改善", choice.full_gain_eps + " 美元／股"],
        ["逐次移除", choice.deletions + (choice.unit === "company" ? " 家公司" : " 筆配對")]]));
      if (step.interval) record.append(node("p", "本步歷史範圍 " + step.interval.low + " ～ " + step.interval.high + " 美元。"));
      if (actual && step.applied) record.append(node("p", "下季核對　" + directions[actual.driver_directions[step.driver]]));
    }
    if (p.remaining_stress?.scenarios) {
      box.append(node("p", "剩餘項目的歷史情境含目前試算，EPS 範圍 " + p.remaining_stress.low +
        " ～ " + p.remaining_stress.high + " 美元。這是壓力測試，並非預測區間。", "small"));
    }
    if (p.question) box.append(node("p", p.stop, "notice"));
    if (actual) box.append(node("p", "實績" + verdicts[actual.actual_verdict] + (actual.verdict_hit == null ? "，原試算未判方向。" : actual.verdict_hit ? "，判斷命中。" : "，判斷未命中。")));
  }
  const auto = report.v27 || report.v24 || report.v23 || report.v22;
  if (auto) {
    area.append(node("p", auto.question || auto.stop));
    if (auto.rows) {
      area.append(table(auto.rows), node("p", auto.notice, "small"),
        fields(Object.values(auto.sources).map(s => [s.period_end, s.source])));
      if (auto.countercheck) area.append(node("p", auto.countercheck.question, "notice"));
      timeline(area, auto);
      if (auto.version < 23 && auto.stop && auto.question) area.append(node("p", auto.stop, "notice"));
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
    {v22: "V22 · 最多一項", v23: "V23 · 依已查數字繼續追問", v24: "V24 · 營收、費用彈性與估值",
      v27: "V27 · 歷史權重、變化偵測與追加查證"});
  const limits = node("div");
  box.append(limits);
  const budget = input(limits, "budget", "最多查幾項", "4", "", {0:"0", 1:"1", 2:"2", 3:"3", 4:"4"});
  const band = input(limits, "material_eps", "EPS 判斷幅度（± 美元）", "0.01", "number");
  band.min = 0;
  const policy = node("p", "", "small");
  const extra = node("div");
  limits.append(policy, extra);
  const followup = input(extra, "v27-followup", "追加查證條件", "expected", "",
    {expected: "預期淨改善為正", stable: "逐一刪除公司後，淨改善仍為正（探索）"});
  const adoption = input(extra, "v27-adoption", "追加數字如何調整 EPS", "full", "",
    {full: "全額更新（V27）", adaptive: "依歷史表現採信（V27.5 實驗）", half: "固定採信一半（對照）"});
  const peers = input(extra, "peer_pool", "參考公司 JSON（選填，留空只用本公司）", "", "file");
  peers.accept = "application/json,.json";
  const assumptions = fold(extra, "年度估值假設（選填）");
  assumptions.append(node("p", "需有本季同口徑共識。年度 EPS 須已包含該季共識，其他季度固定。", "small"));
  const year = input(assumptions, "fiscal_year_end", "年度期末", "", "date");
  const annual = input(assumptions, "annual_eps", "年度基準 EPS（美元）", "", "number");
  const shares = input(assumptions, "annual_shares", "年度稀釋股數（股）", "", "number");
  const pe = input(assumptions, "multiples", "本益比倍數（用逗號分隔）");
  const note = input(assumptions, "assumption", "假設及依據");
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
    limits.hidden = strategy.value === "v22";
    extra.hidden = !["v24", "v27"].includes(strategy.value);
    followup.parentElement.hidden = adoption.parentElement.hidden = strategy.value !== "v27";
    budget.value = extra.hidden ? "4" : "2";
    policy.textContent = extra.hidden ? "第一項沿用 V22，缺資料也計一次。" :
      "有預算就先查一次營收，成本門檻用於後續查證。歷史誤差範圍跨越門檻時暫不判方向。";
    if (strategy.value === "v27") policy.textContent =
      "先查營收，再估計追加查證能減少多少誤差。預設上限兩項，無可比數字也計費。只讀取快照，異常原因需另查。";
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
      if (strategy.value !== "v22") Object.assign(payload,
        {strategy: strategy.value, budget: Number(budget.value), material_eps: band.value});
      if (["v24", "v27"].includes(strategy.value)) {
        if (strategy.value === "v27") Object.assign(payload, {followup: followup.value, adoption: adoption.value});
        if (peers.files.length) payload.pool = await load(peers);
        if (current !== epoch) return;
        const inputs = [year, annual, shares, pe, note];
        if (inputs.some(el => el.value.trim())) {
          if (!end.value || inputs.some(el => !el.value.trim())) throw Error("請填齊下季期末及年度估值假設。");
          payload.sensitivity = {fiscal_year_end: year.value, annual_eps: annual.value, annual_shares: shares.value,
            multiples: pe.value.split(/[,，]/).map(m => m.trim()), assumption: note.value};
        }
      }
      const p = await request(url + "/preview", payload);
      if (current !== epoch) return;
      view.append(node("h3", p.issuer + " · " + p.quarter + " · " + (p.period_end || "期末待確認")),
        node("p", p.question || p.stop), table(p.rows));
      timeline(view, p);
      view.append(node("p", p.notice, "small"));
      if (p.version < 23 && p.question && p.stop) view.append(node("p", p.stop, "notice"));
      if (p.eps_gap) view.append(gapBox(p.eps_gap));
      else if (!p.share_basis?.review) view.append(node("p", "未比對同口徑市場共識。", "small"));
      if (p.version < 24 && p.ranking.length) view.append(node("p", "過去 " + p.history.length + " 組的平均誤差改善扣除成本（美元／股）"),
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
