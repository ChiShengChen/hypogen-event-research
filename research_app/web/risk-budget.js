// Offline batch replay lives alongside the separate single-issuer ledger.
export function riskBudget(root, {path, request, node, fields, input, fold, button, error, report, cards = []}) {
  const panel = fold(root, "V33 · 分配追加查證預算與檢查去年同期基準");
  panel.append(node("p", "每家先查營收。選「停手、重估或查新欄位」，可用已讀資料修正預測，再決定哪些公司值得花名額。歷史試算不改動原報告。"));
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
  const options = cards.filter(c => c.question && c.mechanism).map(c => [c.id, c.id + " · " + c.question]);
  const hypothesis = input(controls, "batch-question", "Hypogen 2.0 · 保留一個名額查原題", "", "", {
    "": "不保留，全部用於財報欄位", ...Object.fromEntries(options)
  });
  hypothesis.parentElement.hidden = !options.length;
  if (options.length) panel.append(node("p", "選原題時請留空歷史截止日，並提供報告標的的快照。原題留待人工查核，剩餘名額照常分配。", "small"));
  const policy = input(controls, "batch-policy", "分配方式", "reserve", "", {
    reserve: "先留三分之一給高風險公司", gain: "依預期誤差改善", risk: "依歷史高誤差風險", random: "隨機抽取",
    stop: "低於或等於門檻就停（每家最多一項）", adaptive: "逐次重排並提早停止（每家最多兩項）",
    think_or_ask: "停手、重估或查新欄位（每家最多兩項）"
  });
  const seed = input(controls, "batch-seed", "隨機種子", "27", "number");
  seed.min = 0;
  seed.max = 4294967295;
  seed.step = 1;
  const cost = input(controls, "batch-cost", "每次查證須超過的預期誤差改善（美元／股）", "0.01", "number");
  const rethinkCost = input(controls, "batch-rethink-cost", "重估一次的等值成本（美元／股）", "0", "number");
  for (const price of [cost, rethinkCost]) {
    price.min = 0;
    price.max = "99999999.99999999";
    price.step = "0.00000001";
  }
  const guards = {
    off: "維持原本查證方式", multistep: "先計入下一項查證的價值（V33）",
    calibrated: "依其他公司實績校準查證效益（V32）",
    downside: "先評估風險，再重排欄位（V31）", veto: "只檢查原首選，不改查其他欄位"
  };
  const guard = input(controls, "batch-guard", "追加查證評估", "off", "", guards);
  const guardHelp = node("p", "先模擬在類似的歷史季度，追加欄位相對停手或重估會多錯多少。取最差兩成對平均誤差的貢獻，從預期改善扣除。扣除風險與成本後，優於原選擇才追加。", "small");
  const riskText = guardHelp.textContent;
  panel.append(guardHelp);
  const modes = {
    unchanged: "保留原估（V27.9）", tagged: "淨利率異常且有申報科目才調整", statistical: "只按歷史淨利率試算",
    adaptive: "依異常延續幅度調整（V29）", seasonal: "比較同財季與特殊損益（V30）"
  };
  const baseline = input(controls, "batch-baseline", "去年同期基準", "unchanged", "", modes);
  const checkOrder = input(controls, "batch-order", "順序敏感度檢查", "off", "", {
    off: "關閉", on: "用已查的兩個欄位交換順序試算"
  });
  const source = input(panel, "batch-base-file", "去年同期特殊損益 JSON（按公司代號索引）", "", "file");
  source.accept = "application/json,.json";
  const info = node("p", "", "small");
  panel.append(info);
  const canStop = () => ["stop", "adaptive", "think_or_ask"].includes(policy.value);
  const help = node("p", "比較查新欄位與重估已讀數字各能減少多少誤差，再扣除各自成本。若都不划算就停手。重估不占查證名額，執行後不再追問該公司。", "small");
  panel.append(help);
  policy.onchange = baseline.onchange = guard.onchange = () => {
    const enabled = policy.value === "think_or_ask";
    checkOrder.parentElement.hidden = guard.parentElement.hidden = baseline.parentElement.hidden = !enabled;
    guardHelp.textContent = guard.value === "multistep"
      ? "先用其他公司過去的查證結果，估計每個首選會帶來哪些追問。保留兩個名額，先查第一項，再依答案決定是否值得追問。只剩一個名額時沿用 V32。"
      : guard.value === "calibrated"
      ? "比較多查一項與立即停手或重估的誤差。只用事件申報日前已公布實績的其他公司，按查證次序、欄位和原估改善分組。少於 12 家時以零計。"
      : riskText;
    guardHelp.hidden = !enabled || guard.value === "off";
    info.hidden = source.parentElement.hidden = !enabled || baseline.value === "unchanged";
    info.textContent = baseline.value === "tagged"
      ? "只採用去年同期同份申報的減損、處分或停業損益。缺附件的公司保留原估，仍顯示淨利率試算。"
      : baseline.value === "seasonal"
      ? "向前比對五年內的同一財季。若提供特殊損益附件，會把科目金額與季節性修正分開顯示，僅採用較大的修正。"
      : baseline.value === "adaptive"
      ? "檢查去年同期到事件季之間的申報。淨利率與營業利益率都支持的異常幅度才保留，缺中間季時取兩種估計的中點。附件僅供對照。"
      : "將偏離歷史範圍的淨利率移回最近邊界。特殊損益附件選填，可同時對照有科目支持的試算。";
    seed.parentElement.hidden = policy.value !== "random";
    cost.parentElement.hidden = !canStop();
    help.hidden = rethinkCost.parentElement.hidden = policy.value !== "think_or_ask";
    budget.max = ["adaptive", "think_or_ask"].includes(policy.value) ? 200 : 100;
  };
  policy.onchange();
  panel.append(node("p", "報告截點 " + report.as_of + "。資料要能還原當時可見的第一或第二財季。新查到的欄位先採信調整的一半。", "small"));
  const view = node("div");
  let version = 0;
  panel.oninput = () => { version++; view.replaceChildren(); };
  const reason = {gain: "預期改善", risk: "高風險", random: "隨機"};
  const money = x => x == null ? "資料不足" : Number(x).toLocaleString("zh-TW", {maximumFractionDigits: 8});
  function alternative(d) {
    if (d.action === "rethink") return "重估" + d.candidate.label + "，採信 " +
      Math.round(100 * Number(d.candidate.weight)) + "%";
    return ({failed: "查證失敗，保留原估", limit: "已查兩項", no_anchor: "無可用營收試算",
      unsupported: "無可用重估", keep: "停手，保留目前估計"})[d.reason] || "停手";
  }
  const benefit = x => x.continuation
    ? "含後續價值 " + money(x.total_value_eps) : x.calibration
    ? "校準後相對改善 " + money(x.calibration.value_eps) : "預期改善 " + money(x.gain_eps);
  function showCalibration(box, options, check, heading, old, best) {
    if (best.continuation) {
      const single = options.find(r => r.v32_rank === 1);
      const why = Number(best.surplus_eps) <= 0 ? "兩步合計仍未超過成本"
        : Number(single.calibration.value_eps) <= Number(cost.value) ? "計入追問後才值得開始"
        : best.v32_rank !== 1 ? "計入追問後改查其他欄位" : "保留單步首選";
      box.append(node("h4", "兩步查證 · " + why), fields([
        ["只看一步的首選", single.label], ["考慮兩步的首選", best.label],
        ["第一項相對改善", money(best.calibration.value_eps)], ["後續選擇價值", money(best.credit_eps)],
        ["第一項成本", money(cost.value)], ["兩步合計淨改善", money(best.surplus_eps)]
      ]));
    }
    const why = !options.some(x => x.calibration.supported) ? "各組公司數都不足"
      : check.blocked ? "校準後未超過成本"
      : Number(check.surplus_eps) <= 0 ? "停手或重估較划算或相同"
      : Number(check.raw_surplus_eps) <= 0 ? "校準後可競爭名額"
      : check.changed ? "改由其他欄位競爭名額" : "原首選仍可競爭名額";
    if (!best.continuation) box.append(node("h4", heading + " · " + why),
      fields([["原首選", old.label], ["校準後首選", best.label],
        ["原首選淨改善", money(check.raw_surplus_eps)], ["校準後最佳淨改善", money(check.surplus_eps)]]));
    const details = fold(box, "查證前的效益校準（美元／股）");
    const bands = {nonpositive: "零或負值", small: "正值至 0.1%（含）", large: "超過 0.1%"};
    for (const row of options) {
      const c = row.calibration;
      const future = row.continuation;
      details.append(node("h4", row.label + " · 原第 " + row.original_rank + " 順位"), fields([
        ["第幾次追加", String(c.stage)], ["原估相對改善", money(c.raw_eps)],
        ["占基準每股營收", bands[c.band]], ["同組公司數", String(c.issuers)], ["歷史查證次數", String(c.paths)],
        ["最晚實績申報日", c.latest_filed || "無"], ["事件申報日（不含）", c.cutoff],
        ["各公司等權平均", money(c.empirical_eps)],
        ["校準後相對改善", c.supported ? money(c.value_eps) : "不足 12 家，以零計"],
        ...(future ? [
          ["單步順位", String(row.v32_rank)], ["可追問的歷史路徑", future.available + " / " + future.paths],
          ["追問可超過成本的路徑", future.positive + " / " + future.paths],
          ["後續選擇價值", money(row.credit_eps)], ["含後續價值", money(row.total_value_eps)]
        ] : []),
        [future ? "兩步合計淨改善" : "扣除成本後", money(row.surplus_eps)]
      ]));
    }
    if (best.continuation) details.append(node("p", "後續價值已扣掉第二次查證的成本。先在每條歷史路徑比較追問和停手，再讓每家公司等權，沒有追問機會的路徑也計入。兩步合計只再扣一次首查成本。", "small"));
    else details.append(node("p", "相對改善已計入放棄停手或重估的影響。各公司等權平均再乘以公司數 ÷（公司數＋20），最後扣一次查證成本。淨改善須大於零才有機會分到名額。", "small"));
  }
  function showGuard(box, options, check, stage) {
    if (!check || !options?.length) return;
    const old = options.find(row => row.original_rank === 1);
    const best = options[0];
    const heading = stage ? "第一次追加後" : "讀取營收後";
    if (best.calibration) return showCalibration(box, options, check, heading, old, best);
    const why = check.blocked ? "扣除風險後不再值得追加"
      : Number(check.surplus_eps) <= 0 ? "原本就未超過門檻"
      : check.changed ? "改由其他欄位競爭名額" : "原首選仍可競爭名額";
    box.append(node("h4", heading + " · " + why),
      fields([["原首選", old.label], ["評估後首選", best.label],
        ["原首選淨改善", money(check.raw_surplus_eps)], ["評估後最佳淨改善", money(check.surplus_eps)]]));
    const details = fold(box, "查證前的風險試算（美元／股）");
    for (const row of options) {
      const d = row.downside;
      details.append(node("h4", row.label + " · 原第 " + row.original_rank + " 順位"), fields([
        ["預期改善", money(row.gain_eps)], ["最差兩成平均新增誤差", money(d.tail_eps)],
        ["風險扣減", money(d.penalty_eps)], ["扣減後預期改善", money(row.adjusted_gain_eps)],
        ["與停手或重估相比的淨改善", money(row.surplus_eps)], ["歷史變差筆數", d.worse + " / " + d.history],
        ["無法套用的歷史提案", String(d.missing)]
      ]));
    }
    details.append(node("p", "淨改善已扣除風險、查證成本及放棄停手或重估的代價。歷史筆數未加權，風險扣減按相似度加權。", "small"));
  }
  const itemNames = {
    GoodwillImpairmentLoss: "商譽減損", AssetImpairmentCharges: "資產減損",
    ImpairmentOfLongLivedAssetsHeldForUse: "持有使用的長期資產減損",
    ImpairmentOfIntangibleAssetsExcludingGoodwill: "其他無形資產減損",
    GainLossOnSaleOfBusiness: "出售業務損益", GainLossOnDispositionOfAssets: "處分資產損益",
    GainLossOnDispositionOfAssets1: "處分資產損益",
    DiscontinuedOperationIncomeLossFromDiscontinuedOperationNetOfTaxPerDilutedShare: "停業部門稅後每股損益"
  };
  function sourceLink(q) {
    const ref = node("a", q.period_end + " 季末 · " + q.filed + " 申報 · SEC 10-Q");
    ref.href = q.source;
    ref.target = "_blank";
    ref.rel = "noopener noreferrer";
    return ref;
  }
  function showSeason(box, a, pct) {
    const s = a.seasonality;
    const points = x => (100 * Number(x)).toFixed(2) + " 個百分點";
    const share = x => x == null ? "資料不足" : pct(x);
    box.append(node("h4", "同財季比較與特殊損益"), node("p", s.reason + "。"));
    if (s.retained != null) {
      box.append(fields([
        ["V29 EPS", money(a.adaptive_eps)], ["只加季節性 EPS", money(a.season_only_eps)],
        ["V29 只加申報科目 EPS", money(a.tag_floor_eps)], ["V30 EPS", money(a.seasonal_eps)],
        ["同財季重複的比例", share(s.recurring)], ["中間季支持的比例", share(s.continuation)],
        ["最終保留比例", share(s.retained)], ["同向重大科目", s.component ? itemNames[s.component.tag] : "未採用"]
      ]));
      if (s.component) box.append(fields([
        ["科目估計影響（美元／股）", money(s.component.effect_eps)],
        ["科目是否改變結果", s.component_binds ? "是，修正一次" : "否，已有足夠修正"]
      ]));
      if (!s.complete) box.append(node("p", "中間季或同財季資料不足，這一項沿用 V29 比例。", "small"));
    }
    if (s.bridge) {
      const c = s.bridge.contributions;
      box.append(node("h4", "與上次同財季相比，淨利率為何改變？"), sourceLink(s.bridge.reference),
        fields([["毛利率貢獻", points(c.gross)], ["營業費用率貢獻", points(c.expense)],
          ["營業外、稅負與其他差額", points(c.other)], ["淨利率變化", points(s.bridge.net_change)]]),
        node("p", "正值表示推高淨利率。費用率下降時，費用率貢獻為正。這些差額供查證使用，不會另加到 EPS。", "small"));
    }
    if (s.question) box.append(node("h4", "下一季要查證的問題"), node("p", s.question));
    const details = fold(box, "核對各年同財季申報");
    for (const q of [s.base, ...s.intervening]) {
      details.append(node("h4", q.period_end + " · " + q.quarter + " · " + q.references.length + " 年可比"));
      if (q.enough) {
        details.append(fields([["同季淨利率中位數", pct(q.median)], ["同季營業利益率中位數", pct(q.operating)],
          ["同季淨利率範圍", pct(q.low) + " 至 " + pct(q.high)]]));
      } else details.append(node("p", "少於三年，不採用這一季的季節性判斷。", "small"));
      if (q !== s.base) details.append(sourceLink(q));
      for (const r of q.references) details.append(sourceLink(r),
        fields([["淨利率", pct(r.margin)], ["營業利益率", pct(r.operating)]]));
    }
  }
  function showBaseline(box, a, mode) {
    const pct = x => (100 * Number(x)).toFixed(2) + "%";
    const b = a.base;
    box.append(node("h4", "去年同期可比性"), fields([
      ["基準季末", b.period_end], ["申報 EPS", money(b.eps)], ["基準淨利率", pct(a.margin)],
      ["歷史範圍（" + a.references.length + " 季）", a.band ? pct(a.band.low) + " 至 " + pct(a.band.high) : "資料不足"],
      ["V27.9 原估", money(a.original_eps)], ["只按淨利率", money(a.statistical_eps)],
      ["要求科目支持", money(a.tagged_eps)], ["本次 EPS 調整", money(a[mode + "_delta"])],
      ["申報科目判斷", a.reason]
    ]));
    const p = a.persistence;
    if (a.seasonality) showSeason(box, a, pct);
    else if (p) {
      box.append(node("h4", "去年同期的異常延續了多少？"), node("p", p.reason + "。"));
      if (p.retained != null) {
        box.append(fields([
          ["異常幅度保留比例", pct(p.retained)], ["V29 EPS", money(a.adaptive_eps)],
          ["歷史淨利率邊界", pct(p.edge)], ["基準超出幅度", (100 * Number(p.excess)).toFixed(2) + " 個百分點"],
          ["歷史營業利益率中位數", pct(p.operating_center)], ["基準營業利益率", pct(p.base_operating)]
        ]));
        if (p.support) {
          box.append(fields([
            ["中間季淨利率中位數", pct(p.later_margin)], ["中間季營業利益率中位數", pct(p.later_operating)],
            ["中間季淨利率支持比例", pct(p.support.net)], ["基準營業利益率支持比例", pct(p.support.base_operating)],
            ["中間季營業利益率支持比例", pct(p.support.later_operating)]
          ]), node("p", "取三項支持比例的最小值。保留比例不代表發生機率。", "small"));
        }
        for (const q of p.intervening) {
          box.append(sourceLink(q), fields([["淨利率", pct(q.margin)], ["營業利益率", pct(q.operating_margin)]]));
        }
        box.append(node("h4", "下一季要查證的問題"), node("p", p.question));
      }
    }
    const audit = fold(box, "核對原始申報和歷史淨利率");
    const link = node("a", b.filed + " · SEC 10-Q · " + b.accession);
    link.href = b.source;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    audit.append(link, fields([["重大科目門檻（美元／股）", money(a.material_floor_eps)]]));
    for (const [tag, item] of Object.entries(a.items)) {
      const label = itemNames[tag] + (tag === a.selected ? "（調整上限）" : item.material ? "" : "（未達門檻）");
      audit.append(fields([[label, money(item.value) + (item.unit === "USD" ? " 美元" : " 美元／股")],
        ["估計對基準 EPS 的影響", money(item.effect_eps)]]));
    }
    if (!a.raw_sha256) audit.append(node("p", "未提供基準科目附件。", "small"));
    if (a.rejected.length) audit.append(node("p", "排除無法核對的科目　" + a.rejected.map(x => itemNames[x]).join("、"), "small"));
    audit.append(fields(a.references.map(q => [q.end + " 淨利率", pct(q.margin)])));
  }
  function display(r) {
    view.replaceChildren(node("h4", Object.keys(r.cases).length + " 家公司 · 共查 " + r.queries + " 個欄位"));
    if (r.hypothesis) {
      const h = r.hypothesis, plan = h.route;
      view.append(node("h4", "Hypogen 2.0 · " + h.issuer + " · " + plan.question),
        fields([["追加總額度", String(h.total_budget)], ["預留給原題", String(h.reserved)],
          ["分配給財報", String(h.financial_budget)], ["原題指定科目", h.focus_label || "不限制"],
          ["待查", plan.next?.question || plan.stop]]),
        node("p", h.notice, "small"));
    }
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
    if (r.baseline_mode) {
      view.append(fields([["基準試算", modes[r.baseline_mode]],
        ["提供科目附件", String(r.supplied)], ["淨利率異常", String(r.outliers)], ["調整公司", String(r.adjusted)]]));
      if (r.baseline_mode === "tagged" && r.supplied < Object.keys(r.cases).length) {
        view.append(node("p", "未提供基準科目的公司保留原估。", "notice"));
      }
    }
    if (r.steps) {
      if (r.rethought != null) {
        view.append(fields([["重估公司", String(r.rethought)], ["重估成本（美元／股）", money(r.rethink_cost_eps)]]));
      }
      const calibrated = ["calibrated", "multistep"].includes(r.acquisition_guard);
      if (r.acquisition_guard === "multistep") {
        view.append(fields([["按兩步規劃首查", String(r.planned_first)],
          ["改變單步首選", String(r.switched_first)], ["所選欄位單看首查未過門檻", String(r.enabled_first)]]));
        if (r.requested < 2) view.append(node("p", "名額不足兩個，本次依 V32 單步評估。", "small"));
      }
      if (calibrated) view.append(fields([
        ["查證評估", guards.calibrated], ["校準後未再過門檻", String(r.blocked_bids)],
        ["校準後新過門檻", String(r.promoted_bids)], ["實際改查其他欄位", String(r.substituted)]
      ]));
      else if (r.acquisition_guard) view.append(fields([
        ["查證風險控制", guards[r.acquisition_guard]], ["因風險未過門檻的提案", String(r.blocked_bids)],
        ["改查其他欄位的次數", String(r.substituted)]
      ]));
      const stops = {alternative: "追加查證扣除成本後，未優於停手或重估", budget: "已達上限", cost: "最佳候選未超過門檻", exhausted: "沒有仍可查證的候選"};
      if (r.acquisition_guard && !calibrated) stops.alternative = "扣除風險與成本後，追加查證未優於停手或重估";
      const next = r.next_action;
      view.append(fields([["停止原因", stops[r.stopped]], ["查證門檻", money(r.cost_eps)],
        ["下一順位（未查）", next ? next.issuer + " · " + next.label + " · " + benefit(next) : "無"]]));
      if (next?.downside) view.append(fields([
        ["風險扣減", money(next.downside.penalty_eps)], ["扣減後預期改善", money(next.adjusted_gain_eps)]]));
      if (next?.fallback) view.append(fields([
        ["不再追加時", alternative(next.fallback)], ["追加的相對淨改善", money(next.surplus_eps)]]));
      if (r.steps.length) {
        const trace = fold(view, "依序查看 " + r.steps.length + " 次追加查證");
        for (const step of r.steps) {
          const a = step.answer;
          const line = fold(trace, "#" + step.step + " " + step.issuer + " · " + step.label + " · EPS " +
            money(step.before_eps) + " → " + money(a.eps));
          line.append(fields([["查證依據", step.check], step.calibration ? ["校準後相對改善", money(step.calibration.value_eps)] : ["預期改善", money(step.gain_eps)],
            ["歷史支持筆數", String(step.support)], ["全額試算 EPS", a.applied ? money(a.full_eps) : "無法套用"]]));
          if (step.continuation) line.append(fields([["後續選擇價值", money(step.credit_eps)],
            ["含後續價值", money(step.total_value_eps)]]));
          if (step.downside) line.append(fields([
            ["風險扣減", money(step.downside.penalty_eps)], ["扣減後預期改善", money(step.adjusted_gain_eps)]]));
          if (step.fallback) line.append(fields([["不查新欄位時", alternative(step.fallback)],
            ["不查新欄位的淨改善", money(step.fallback.net_eps)], ["追加的相對淨改善", money(step.surplus_eps)]]));
          if (a.failure) line.append(node("p", a.failure + "，已計一次並保留查前值。", "notice"));
          if (a.applied) line.append(node("p", "去年同期 → 本季　" + a.observed.previous + " → " +
            a.observed.current + (a.driver === "opex" ? " 美元" : "（小數）"), "small"));
          if (step.next_candidates.length) line.append(fields(
            step.next_candidates.map(x => ["重排後 · " + x.label, benefit(x)])));
        }
      }
    }
    const ordered = [...Object.keys(r.selection), ...Object.keys(r.cases).filter(key => !r.cases[key].reason)];
    for (const ticker of ordered) {
      const item = r.cases[ticker];
      const best = item.candidates[0];
      const next = item.followup;
      const paid = item.followups?.map(n => "#" + n + " " + r.steps[n - 1].label).join("、");
      const d = item.decision;
      const rethink = d?.action === "rethink";
      const action = rethink ? (paid ? paid + " → " : "") + alternative(d) : paid || (next ? reason[item.reason] + " · 查" + best.label : best ? "只查營收" : "無可用候選");
      const audit = item.baseline;
      const changed = audit && audit.original_eps !== item.eps;
      const note = changed ? " · 基準調整" : (audit?.seasonality || audit?.persistence)?.retained === "1"
        ? " · 保留全部異常幅度" : audit && audit.statistical_delta !== "0" ? " · 基準待核" : "";
      const detail = fold(view, ticker + " · " + action + note + " · EPS " + money(item.anchor_eps) +
        (next || paid || rethink || changed ? " → " + money(item.eps) : ""));
      detail.append(fields([["事件季", item.period], ["營收年增", money(100 * Number(item.revenue_growth)) + "%"],
        ["歷史風險（美元／股）", money(item.risk_eps)], ["歷史配對數", String(item.history)],
        [best?.continuation ? "兩步首選" : best?.calibration ? "校準後首選" : r.acquisition_guard ? "風險評估後首選" : "初始首選", best?.label],
        best?.continuation ? ["含後續價值（美元／股）", money(best.total_value_eps)]
          : best?.calibration ? ["校準後相對改善（美元／股）", money(best.calibration.value_eps)]
          : ["預期誤差改善（美元／股）", best && money(best.gain_eps)],
        ["查證依據", best?.check], ...(next ? [["全額更新 EPS", money(next.full_eps)]] : []),
        ["本次 EPS", money(item.eps)]]));
      if (d) {
        detail.append(fields([["最後處理", alternative(d)], ["處理前 EPS", money(d.before_eps)],
          ["預期淨改善", money(d.net_eps)]]));
        if (d.candidate) detail.append(fields([["重估依據", d.candidate.label + " · 歷史支持 " +
          d.candidate.support + " 筆"], ["重估預期改善", money(d.candidate.gain_eps)]]));
      }
      if (item.order_audit) {
        const a = item.order_audit;
        if (a.status === "ok") {
          const labels = item.followups.map(n => r.steps[n - 1].label);
          const compare = fold(detail, "交換查證順序，EPS 會差多少？");
          compare.append(fields([
            [labels.join(" → "), money(a.forward)], [[labels[1], labels[0]].join(" → "), money(a.reverse)],
            ["反向減原順序", money(a.difference)], ["兩種順序平均", money(a.symmetric)]
          ]), node("p", "沿用兩次已查到的數字與相同基準，固定查完兩項。每次採信一半，因此第一項仍會影響最後的 EPS。這項試算不增加查證次數，也不改動原預測。", "small"));
        } else {
          detail.append(node("p", a.status === "needs_two" ? "成功追加兩項後才能比較順序。" : "無法用相同數字重建兩種順序。", "small"));
        }
      }
      if (item.guard_checks?.length) {
        showGuard(detail, item.candidates, item.guard_checks[0], 0);
        if (item.guard_checks.length > 1) {
          showGuard(detail, r.steps[item.followups[0] - 1].next_candidates, item.guard_checks[1], 1);
        }
      }
      if (item.no_extra?.extra_attempts) {
        const alt = item.no_extra;
        detail.append(node("h4", "追加查證改變了多少？"), fields([
          ["若不追加", alt.action === "rethink" ? "重估已讀營收" : "保留營收試算"],
          ["不追加 EPS", money(alt.eps)], ["追加後 EPS", money(item.eps)],
          ["兩者差額", money(alt.effect_eps)]
        ]), node("p", "兩者使用相同的基準修正。差額表示預測改變多少，仍須等實績才能核對準確度。", "small"));
      }
      if (audit) showBaseline(detail, audit, r.baseline_mode);
      if (!item.anchor_applied) detail.append(node("p", "營收試算未能套用，沿用基準。", "notice"));
      if (next?.failure) detail.append(node("p", next.failure + "，名額已計入，保留原估。", "notice"));
      if (next?.applied) detail.append(node("p", "當季與去年同季的" + best.label + "原值分別為 " +
        next.observed.current + " 與 " + next.observed.previous +
        (next.driver === "opex" ? " 美元。" : "（小數）。"), "small"));
      if (item.candidates.length > 1) detail.append(fields(
        item.candidates.slice(1).map(a => [a.label, benefit(a) + " 美元／股"])));
    }
  }
  button(panel, "分配並試算", async () => {
    const current = ++version;
    view.replaceChildren(node("p", "正在回放歷史配對…", "small"));
    try {
      if (!files.files.length) throw Error("請選擇季報快照。");
      if (!budget.value || !budget.checkValidity()) throw Error("請填 0 到 " + budget.max + " 的整數名額。");
      const body = {snapshots: [], policy: policy.value, additional_budget: Number(budget.value)};
      if (hypothesis.value) {
        if (date.value) throw Error("選原題時請留空歷史截止日，使用報告截點。");
        body.hypothesis_card_id = hypothesis.value;
      }
      if (canStop()) {
        if (!cost.value || !cost.checkValidity()) throw Error("門檻請填非負數，最多八位小數。");
        body.cost_eps = cost.value;
      }
      if (body.policy === "think_or_ask") {
        if (!rethinkCost.value || !rethinkCost.checkValidity()) throw Error("重估成本請填非負數，最多八位小數。");
        body.rethink_cost_eps = rethinkCost.value;
        if (guard.value !== "off") body.acquisition_guard = guard.value;
        if (checkOrder.value === "on") body.audit_order = true;
        if (baseline.value !== "unchanged") {
          body.baseline_mode = baseline.value;
          body.compare_reuse = true;
          if (source.files.length) body.base_filings = JSON.parse(await source.files[0].text());
        }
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
