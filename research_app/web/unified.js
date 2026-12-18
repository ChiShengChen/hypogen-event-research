// An event-only candidate pool and frozen, versioned decisions per report revision.
const routes = { switch: "切換條件", direct: "直接找差異", measure: "母體與口徑", repair: "補提" };
const attempts = { accepted: "保留", duplicate: "重複", abstain: "棄答", invalid: "無效" };
const reasons = {
  settlement_only: "期限已過，僅可將待查項目結案。逾期結果無法支持任一方向。",
  deadline: "已到查核截止時間，不再開新題。",
  positive_net_value: "繼續查核的預期淨增益為正。",
  budget: "剩餘預算不足以再查一項。",
  no_positive_value: "可負擔的查核都沒有正的預期淨增益。",
  exhausted: "已查完所有納入項目。",
  no_candidates: "沒有可查的項目。",
};
const outcomes = { support: "支持", contradict: "反對", unknown: "無法判定" };
const signs = { upper: "大於零", lower: "小於零" };
const mode = { historical_replay: "歷史回放", live: "前瞻登記" };
const time = value => value && new Date(value).toLocaleString("zh-TW", { timeZoneName: "short" });
const number = x => x == null ? "—" : Number(x.toPrecision(6)).toString();
const percent = x => x.toLocaleString("zh-TW", { style: "percent", maximumFractionDigits: 2 });
const selected = stop => stop.selected_ids.join("、") || "暫不選取";
const dateValue = el => el.value ? new Date(el.value).toISOString() : null;

export function unifiedForecast(root, { path, request, node, fields, input, fold, button, error, report }) {
  const url = path + "/unified";
  const panel = fold(root, "Hypogen · Unified Engine｜比較多項指標，決定下一步查什麼");
  panel.classList.add("unified");
  const pools = new Map();
  const note = text => node("p", text, "form-note");
  const entry = (parent, name, ...args) => input(parent, "unified-" + name, ...args);
  function box(parent, cls, tag = "div") {
    const el = node(tag, null, cls);
    parent.append(el);
    return el;
  }
  function status(parent) {
    const el = box(parent);
    el.setAttribute("aria-live", "polite");
    return el;
  }
  function check(parent, name, label) {
    const el = entry(parent, name, label, "", "checkbox");
    el.parentNode.className = "checkbox";
    el.parentNode.prepend(el);
    return el;
  }
  function quantity(parent, name, title, value, min = 0, max = 100) {
    const el = entry(parent, name, title, value, "number");
    el.min = min;
    el.max = max;
    el.required = true;
    return el;
  }
  function numeric(el) {
    if (!el.checkValidity()) {
      el.closest("details").open = true;
      el.reportValidity();
      throw Error("請填入「" + el.parentNode.textContent + "」，範圍為 " + el.min + " 至 " + el.max + "。");
    }
    if (el.name.endsWith("-availability") && el.valueAsNumber >= 1)
      throw Error("可判定率必須小於 1，請保留無法判定的可能。");
    return el.valueAsNumber;
  }
  function dateField(parent, name, title) {
    const el = entry(parent, name, title + "（本機時間）", "", "datetime-local");
    el.step = "1";
    return el;
  }
  function reveal(item) {
    item.open = true;
    item.querySelector("summary").focus();
  }

  const intro = status(panel), history = box(panel), library = box(panel);
  let loading = false, loaded = false;
  panel.ontoggle = async () => {
    if (!panel.open || loading || loaded) return;
    loading = true;
    intro.replaceChildren(note("讀取事件與本版的查核紀錄…"));
    try {
      const data = await request(url);
      intro.replaceChildren(note(data.notice));
      if (data.event_body?.trim()) generation(data);
      else intro.append(note("本版沒有可用的事件正文，無法生成指標。"));
      history.replaceChildren();
      library.replaceChildren();
      for (const pool of data.pools) showPool(pool);
      for (const session of data.sessions) showSession(session);
      loaded = true;
    } catch (e) { error(intro, e); }
    finally { loading = false; }
  };

  function generation(data) {
    const section = fold(intro, "從原始事件建立一組候選指標");
    section.open = !data.pools.length;
    const event = node("blockquote", data.event_body, "unified-event");
    event.tabIndex = 0;
    section.append(fields([["研究標的", report.target], ["觀察期間", report.horizon]]), event,
      note("按下生成後，模型會收到上方事件、標的和期間。補提時另附已用指標，匿名比較時另附候選提案。已登記的查核紀錄不會送出。"));
    const control = box(section, null, "fieldset");
    const limit = entry(control, "calls", "模型呼叫上限（含比較）", "4", "", {
      3: "3 次 · 僅生成", 4: "4 次 · 生成與匿名比較", 5: "5 次 · 不足兩項時先補提一次再比較",
    });
    const feedback = status(control);
    button(control, "生成候選指標", async () => {
      control.disabled = true;
      feedback.replaceChildren(note("正在從不同角度提出指標…"));
      try {
        const pool = await request(url + "/generate", { max_calls: Number(limit.value) });
        feedback.replaceChildren();
        section.open = false;
        showPool(pool, true);
      } catch (e) { error(feedback, e); }
      finally { control.disabled = false; }
    });
  }

  function showPool(pool, fresh = false) {
    pools.set(pool.key, pool);
    const item = fold(library, "候選組 · " + time(pool.recorded_at) + " · " + pool.candidates.length +
      " 項指標 · 呼叫 " + pool.calls + " 次");
    item.append(fields([["匿名比較", pool.suggestion.id || "未選出"], ["理由", pool.suggestion.reason]]),
      note("模型建議僅供對照。結構檢查只能確認欄位、原句與文字差異，不能保證經濟解釋正確或指標適用。"));
    if (pool.attempts.length) {
      fold(item, "各次生成結果").append(fields(pool.attempts.map(a =>
        [routes[a.route], attempts[a.status] + " · " + a.reason])));
    }
    const form = box(item, null, "fieldset");
    const cards = box(form, "unified-grid");
    for (const candidate of pool.candidates) showCard(cards, candidate);
    if (pool.ready) configure(form, pool);
    else item.append(note("至少需要兩項不同指標，這組暫時無法試算。"));
    if (fresh) {
      library.prepend(item);
      reveal(item);
    }
  }

  function showCard(parent, { id, route, plan: p, question }) {
    const card = box(parent, "unified-card", "article");
    card.append(node("span", id + " · " + routes[route], "badge"), node("h3", question),
      fields([["事件原句", p.discovery.clue], ["共同指標", p.metric + "（" + p.unit + "）"], ["比較基準", p.baseline]]));
    for (const key of ["upper", "lower"]) {
      const side = box(card, "contrast-side");
      side.append(node("strong", signs[key] + " · " + p[key + "_mechanism"]), node("p", p[key + "_reason"]));
    }
    card.append(fields([["查核來源", p.source], ["必要假設", p.assumption], ["混淆因素", p.confounder],
      ["何時改查", p.discovery.switch_if], ["替代指標", p.discovery.alternative_metric]]));
  }

  function dependencies(form, controls) {
    const section = fold(form, "方向主張間的依賴（選填）");
    section.append(note("預設彼此獨立。若上游主張成立，下游成立的勝算會乘上指定倍數。此時下游先驗指所有上游主張都不成立時的機率。不可形成迴圈。"));
    const pairs = [];
    controls.forEach(({ id: a, enabled: useA }, i) => {
      for (const { id: b, enabled: useB } of controls.slice(i + 1)) {
        const pair = box(section, "unified-grid");
        const dir = entry(pair, a + "-" + b, a + " 和 " + b, "", "", {
          "": "不指定依賴", [a]: a + " → " + b, [b]: b + " → " + a,
        });
        const odds = quantity(pair, a + "-" + b + "-odds", "勝算倍數", 1, 0.01);
        odds.disabled = true;
        dir.onchange = () => { odds.disabled = !dir.value; };
        const sync = () => { pair.hidden = !useA.checked || !useB.checked; };
        useA.addEventListener("change", sync);
        useB.addEventListener("change", sync);
        pairs.push(() => pair.hidden || !dir.value ? [] : [{
          parent: dir.value, child: dir.value === a ? b : a, odds_ratio: numeric(odds),
        }]);
      }
    });
    return () => pairs.flatMap(read => read());
  }

  function configure(form, pool) {
    form.append(node("h3", "共用口徑與期限"));
    const shared = box(form, "forecast-grid");
    const target = ["由事件與可見證據識別", "事件標的"].includes(report.target) ? "" : report.target;
    const horizon = ["依事件與可見證據識別", "原題指定期間"].includes(report.horizon) ? "" : report.horizon;
    const scope = entry(shared, "scope", "標的與適用母體", target || "");
    const period = entry(shared, "period", "觀察期間", horizon || "");
    period.readOnly = !!horizon;
    const purpose = entry(shared, "purpose", "用途", "historical_replay", "", mode);
    const end = entry(shared, "period-end", "期間末日（前瞻必填，UTC）", "", "date");
    const deadline = dateField(shared, "deadline", "查核截止");
    form.append(note("限縮範圍請在公司名稱後加「 · 」及產品名稱。前瞻登記只接受登記後公開的資料。"),
      node("h3", "選擇方向並檢查假設"),
      node("p", "以下數值都是未經驗證的示例，請依情境修改。先驗描述所選方向成立的機率。可判定率是取得明確結果的機率（須小於 1），可靠度是在可判定時觀測方向正確的機率。成本與預算使用相同的效用單位。", "notice"));
    const controls = pool.candidates.map(({ id, plan }) => {
      const row = box(form, "unified-settings");
      const enabled = check(row, id, id + " · 納入 " + plan.metric);
      enabled.checked = true;
      const grid = box(row, "unified-params", "fieldset");
      enabled.onchange = () => { grid.disabled = !enabled.checked; };
      const side = entry(grid, id + "-side", "關注方向", "upper", "", signs);
      const prior = quantity(grid, id + "-prior", "先驗", 0.5, 0.001, 0.999);
      const reliability = quantity(grid, id + "-reliability", "可靠度", 0.8, 0.5, 0.999);
      const availability = quantity(grid, id + "-availability", "可判定率", 0.9, 0, 1);
      const cost = quantity(grid, id + "-cost", "查核成本", 0.04);
      return { id, enabled, read: () => ({ id, side: side.value, prior: numeric(prior), reliability: numeric(reliability),
        availability: numeric(availability), cost: numeric(cost) }) };
    });
    const limits = box(form, "forecast-grid");
    const budget = quantity(limits, "budget", "總查核預算", 0.12);
    const depth = entry(limits, "depth", "往前試算", "1", "", { 1: "一步", 2: "兩步" });
    const size = entry(limits, "size", "最多選入幾項主張", "3", "", { 1: "一項", 2: "兩項", 3: "三項" });
    const edges = dependencies(form, controls);
    const confirm = check(form, "confirm", "我已核對母體、期間、分母與比較基準，確認所選指標實質不同、可獨立查核，並已檢查方向與各項假設。");
    const feedback = status(form), preview = box(form);
    form.oninput = e => {
      if (e.target !== confirm) confirm.checked = false;
      feedback.replaceChildren();
      preview.replaceChildren();
    };
    button(form, "試算查核順序", async () => {
      preview.replaceChildren();
      try {
        const chosen = controls.filter(c => c.enabled.checked);
        if (chosen.length < 2) throw Error("請至少勾選兩項不同的指標。");
        if (!scope.value.trim() || !period.value.trim() || !deadline.value || (purpose.value === "live" && !end.value))
          throw Error("請填齊母體、觀察期間與截止時間。前瞻登記還需要期間末日。");
        if (!confirm.checked) throw Error("請先核對口徑與假設，並勾選確認。");
        const config = { pool_key: pool.key, scope: scope.value.trim(), period: period.value.trim(),
          purpose: purpose.value, period_end: end.value || null, deadline: dateValue(deadline), confirmed: true,
          settings: chosen.map(c => c.read()), budget: numeric(budget), depth: Number(depth.value),
          size: Number(size.value), edges: edges() };
        form.disabled = true;
        const draft = await request(url + "/preview", config);
        feedback.replaceChildren();
        preview.append(node("h3", "試算結果 · 尚未登記"));
        decision(preview, draft);
        const failure = status(preview);
        button(preview, "依此設定登記查核", async () => {
          form.disabled = true;
          try {
            const session = await request(url + "/start", config);
            showSession(session, true);
            form.closest("details").open = false;
            confirm.checked = false;
            preview.replaceChildren();
            feedback.replaceChildren();
          } catch (e) { error(failure, e); }
          finally { form.disabled = false; }
        });
      } catch (e) { error(feedback, e); }
      finally { form.disabled = false; }
    });
    form.append(preview);
  }

  function decision(parent, { config, state: s, checks }) {
    const pool = pools.get(config.pool_key);
    const plan = id => pool.candidates.find(c => c.id === id).plan;
    const name = id => id + " · " + plan(id).metric;
    const grid = box(parent, "unified-grid");
    const stop = box(grid, "contrast-side"), next = box(grid, "contrast-side");
    stop.append(node("strong", "現在收手 · " + selected(s.stop)), node("p", "組合期望效用 " + number(s.stop.utility)));
    next.append(node("strong", s.next_id ? (s.action === "settle" ? "待結案 " : "下一步查 ") + name(s.next_id) : "建議停止查核"), node("p", reasons[s.reason]));
    parent.append(note("依所選方向與假設計算組合期望效用。方向成立的機率無法衡量指標是否適用。下一項查核取決於預期增益扣除成本後的淨值。"),
      fields([["已用預算", number(s.spent) + " ／ " + number(config.budget)], ["剩餘預算", number(s.remaining)],
        ["試算範圍", s.worlds + " 種情境 · " + s.evaluated_sets + " 種組合 · 前瞻 " + config.depth + " 步"]]));
    if (s.tied_ids.length) next.append(node("p", s.tied_ids.join("、") + " 的淨增益與單步淨增益相同，依代碼順序決定先後。沒有證據顯示第一項更好。", "notice"));
    if (s.sensitivity.length) {
      const stress = fold(parent, "如果高估查核品質，決策會改變嗎？");
      stress.append(note("固定同一批觀測，改用下列假設重算。僅供比較，不會改動登記或預算。"),
        fields(s.sensitivity.map(row => [row.assumption === "no_signal" ? "可靠度一律為 50%" : "可判定率降至原先四分之一",
          "收手選擇 " + selected(row) + " · " + (row.next_id ? "續查 " + row.next_id : "停止") + " · 續查淨增益 " + number(row.net)])));
      if (s.next_id && s.sensitivity.find(row => row.assumption === "rare_answers").next_id !== s.next_id)
        next.append(node("p", "若可判定率降至四分之一，下一步會改變。建議先核對資料是否拿得到。", "notice"));
    }
    parent.append(node("h3", "方向主張的邊際機率 · 初始 → 目前"),
      fields(config.settings.map(({ id, side }) => [id + " " + signs[side],
        plan(id).metric + " · " + percent(s.prior[id]) + " → " + percent(s.posterior[id])])));
    if (s.questions.length) {
      parent.append(node("h3", "各項查核的預期價值"));
      for (const q of s.questions) {
        const detail = fold(parent, q.id + (q.id === s.next_id ? " · 建議先查" : "") + " · 成本 " + number(q.cost) +
          (q.affordable ? " · 淨增益 " + number(q.net) : " · 預算不足"));
        detail.append(node("p", name(q.id)));
        if (q.affordable) detail.append(note("預期增益 " + number(q.gain) + " · 若只查一步，淨增益 " + number(q.one_step_net)));
        detail.append(fields(q.outcomes.map(branch => [outcomes[branch.outcome],
          percent(branch.probability) + " · 收手選擇 " + selected(branch) + " · 效用 " + number(branch.utility) +
          (branch.next_id ? " · 可續查 " + branch.next_id : "")])));
      }
    }
    const snapshot = fold(parent, "檢視口徑與試算假設");
    snapshot.append(fields([["適用母體", config.scope], ["期間", config.period], ["期間末日", config.period_end],
      ["用途", mode[config.purpose]], ["截止", time(config.deadline)], ["組合上限", config.size + " 項"],
      ["依賴關係", config.edges.map(e => e.parent + " → " + e.child + " 勝算 × " + e.odds_ratio).join("、") || "彼此獨立"]]));
    for (const setting of config.settings) {
      const { id, side, prior, reliability, availability, cost } = setting;
      snapshot.append(node("strong", name(id) + " " + signs[side]), note("先驗 " + percent(prior) + " · 可靠度 " +
        percent(reliability) + " · 可判定率 " + percent(availability) + " · 成本 " + number(cost)));
      showCard(fold(snapshot, id + " 原始提案"), pool.candidates.find(c => c.id === id));
    }
    if (checks.length) parent.append(node("h3", "查核與決策紀錄"));
    checks.forEach((c, idx) => {
      const t = s.trace[idx], obs = c.observation;
      const row = fold(parent, (idx + 1) + " · " + c.id + " " + signs[c.side] + " · " + outcomes[c.outcome] + " · " + c.label);
      row.append(note(c.explanation), fields([
        ["觀測", obs.metric + " · " + (obs.status === "missing" ? "未取得" : obs.value + " ± " + obs.error + " " + obs.unit)],
        ["來源", obs.source], [obs.status === "missing" ? "查核說明" : "原文", obs.quote], ["公開", time(obs.published_at)],
        ["查核", time(obs.obtained_at)], ["記錄", time(c.recorded_at)], ["成本", number(t.cost)],
        ["收手選擇", selected(t.before_set) + " → " + selected(t.after_set)],
        ...config.settings.map(({ id }) => [id, percent(t.before[id]) + " → " + percent(t.after[id])]),
      ]));
    });
  }

  function showSession(session, fresh = false, previous = null) {
    const { config, state, recorded_at } = session;
    const item = fold(history, mode[config.purpose] + " · " + time(recorded_at) + " · " +
      config.scope + " · " + (state.next_id ? "待查 " + state.next_id : "已停止"));
    if (previous) previous.replaceWith(item);
    else if (fresh) history.prepend(item);
    item.append(note(config.period + " · 查核截止 " + time(config.deadline) + " · 版本 " + session.version));
    const pool = pools.get(config.pool_key);
    if (!pool) {
      item.append(note("無法載入這份登記的原始提案。請重新整理。"));
      return;
    }
    decision(item, session);
    if (state.next_id) observe(item, session, pool.candidates.find(c => c.id === state.next_id).plan);
    if (fresh) reveal(item);
    return item;
  }

  function observe(item, { config, state, version, key }, plan) {
    const id = state.next_id;
    const side = config.settings.find(c => c.id === id).side;
    const form = box(item, "unified-settings", "fieldset");
    form.append(node("h3", "查核 " + id + " · " + plan.metric + " " + signs[side]),
      fields([["口徑", config.scope + " · " + config.period], ["比較基準", plan.baseline],
        ["建議來源", plan.source], ["必要假設", plan.assumption], ["混淆因素", plan.confounder]]),
      note("系統依數值、誤差與期限判讀方向。缺資料、誤差跨零或逾期均無法判定，每項只能查一次。"));
    const kind = entry(form, "status", "查核狀態", "observed", "", { observed: "取得觀測值", missing: "到期仍未取得" });
    const numbers = box(form, "unified-grid");
    const value = entry(numbers, "value", "觀測值（" + plan.unit + "）", "", "number");
    const uncertainty = entry(numbers, "error", "絕對誤差 ±", "0", "number");
    uncertainty.min = "0";
    const source = entry(form, "source", "獨立來源或原始公告連結");
    const quote = entry(form, "quote", "含觀測值的原文或可追溯算式", "", "textarea");
    source.maxLength = 2000;
    quote.maxLength = 5000;
    const dates = box(form, "forecast-grid");
    const published = dateField(dates, "published", "公告公開");
    const obtained = dateField(dates, "obtained", "實際取得");
    kind.onchange = () => {
      const missing = kind.value === "missing";
      numbers.hidden = published.parentNode.hidden = missing;
      quote.parentNode.firstChild.textContent = missing ? "未取得原因與查詢範圍" : "含觀測值的原文或可追溯算式";
      obtained.parentNode.firstChild.textContent = missing ? "到期後查核（本機時間）" : "實際取得（本機時間）";
    };
    const confirm = check(form, "observe-confirm", "已核對母體、單位、期間與來源。送出即計入成本，未取得也算一次。");
    const feedback = status(form);
    form.oninput = e => {
      if (e.target !== confirm) confirm.checked = false;
      feedback.replaceChildren();
    };
    button(form, "提交觀測並更新決策", async () => {
      const missing = kind.value === "missing";
      try {
        if (!source.value.trim() || !quote.value.trim() || !obtained.value ||
            (!missing && (!value.value || !uncertainty.value || !uncertainty.checkValidity() || !published.value)))
          throw Error(missing ? "請填齊來源、未取得原因與查核時間。" : "請填齊數值、非負誤差、來源、原文與兩個時間。");
        if (!confirm.checked) throw Error("請核對資料後勾選確認。");
        form.disabled = true;
        const session = await request(url + "/" + encodeURIComponent(key) + "/observe", {
          version, id, observation: {
            status: kind.value, scope: config.scope, period: config.period, metric: plan.metric, unit: plan.unit,
            value: missing ? null : value.value, error: missing ? "0" : uncertainty.value,
            source: source.value.trim(), quote: quote.value.trim(),
            published_at: missing ? null : dateValue(published), obtained_at: dateValue(obtained),
          },
        });
        showSession(session, true, item);
      } catch (e) {
        error(feedback, e);
        if (!form.disabled) return;
        // Never replay a stale observation against a new recommendation.
        const data = await request(url).catch(() => null);
        const latest = data?.sessions.find(s => s.key === key);
        if (latest && latest.version !== version) {
          const updated = showSession(latest, true, item);
          updated.querySelector("summary").after(node("p", "紀錄已有更新，已載入最新決策。請核對查核紀錄，系統不會自動重送。", "notice"));
        }
      } finally { form.disabled = false; }
    });
  }
}
