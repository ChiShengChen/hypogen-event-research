// P3 and P4 share one editor and one ledger. Model calls require an explicit click.
export function contrastForecast(root, { path, request, node, fields, input, fold, button, error, report }) {
  const url = path + "/contrast";
  const hasEvent = !!report.event_text?.trim();
  const panel = fold(root, "Hypogen 2.0 " + (hasEvent ? "P3 / P4" : "P3") + " · 用一項指標區分兩個解釋");
  panel.classList.add("contrast");
  const work = node("div"), ledger = node("div");
  panel.append(work, ledger);
  const note = text => node("p", text, "form-note");
  const when = date => date ? new Date(date).toLocaleString("zh-TW", { timeZoneName: "short" }) : null;
  const pct = value => value == null ? "未知，尚無可比紀錄" :
    value.toLocaleString("zh-TW", { style: "percent", maximumFractionDigits: 1 });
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
  function check(parent, key, text) {
    const label = box(parent, "checkbox", "label");
    const el = node("input");
    el.type = "checkbox";
    el.name = "contrast-" + key;
    label.append(el, text);
    return el;
  }
  function quiet(parent, title, onClick) {
    button(parent, title, onClick);
    parent.lastChild.className = "button quiet";
  }
  function dateField(parent, key, title) {
    const el = input(parent, "contrast-" + key, title + "（本機時間）", "", "datetime-local");
    el.step = "1";
    return el;
  }
  function dateValue(el) {
    return el.value ? new Date(el.value).toISOString() : null;
  }
  function thresholds(parent, plan) {
    const pair = box(parent, "contrast-pair");
    for (const key of ["upper", "lower"]) {
      const side = box(pair, "contrast-side");
      const op = key === "upper" ? "甲 · 大於 " : "乙 · 小於 ";
      side.append(node("strong", op + plan[key + "_cut"] + " " + plan.unit),
        node("p", plan[key + "_mechanism"]), note(plan[key + "_reason"]));
    }
  }

  function showTrace(parent, trace) {
    if (!trace) return;
    const view = box(parent, "discovery-trace");
    view.append(fields([["事件原句", trace.clue], ["若情況改變", trace.switch_if], ["屆時改查", trace.alternative_metric]]),
      note("替代指標只說明何時要換個問題。本次登記只查共同指標一次。"));
  }

  function discovery(parent, eventBody) {
    const area = fold(parent, "P4 · 從事件找出要查的指標");
    const event = node("blockquote", eventBody, "discovery-event");
    event.tabIndex = 0;
    area.append(fields([["研究標的", report.target], ["觀察期間", report.horizon]]), event);
    const action = box(area), feedback = status(area);
    action.append(note("按下按鈕後，只會將這段事件原文、研究標的和期間送給已設定的模型。每次最多呼叫一次。"));
    button(action, "送給模型找出一項指標", async () => {
      feedback.replaceChildren(note("正在比對事件線索與可能的解釋…"));
      try {
        const draft = await request(url + "/discover", {});
        if (draft.method !== "discovery" || !draft.plan) {
          feedback.replaceChildren(note(draft.fallback || "這次未找到可區分兩種解釋的指標。"));
          return;
        }
        const form = editor(draft, false);
        action.remove();
        feedback.replaceChildren(note("已取得草稿。請核對原文線索，並在「指標、假設與查證方式」確認實際範圍與期間。"));
        area.append(form);
      } catch (e) { error(feedback, e); }
    });
  }

  // Reopen the panel without losing an unsaved form or issuing any model call.
  let loading = false, loaded = false;
  panel.ontoggle = async () => {
    if (!panel.open || loading || loaded) return;
    loading = true;
    work.replaceChildren(note("讀取原題與既有登記…"));
    try {
      const data = await request(url);
      work.replaceChildren(note(data.notice));
      ledger.replaceChildren(node("h3", "已登記的區辨問題"));
      for (const record of data.records) showRecord(record);
      ledger.hidden = !data.records.length;
      if (hasEvent && data.event_body) discovery(work, data.event_body);
      if (!data.drafts.length) work.append(note("這版報告沒有可供 P3 比較的研究題。"));
      else {
        const drafts = new Map(data.drafts.map(d => [d.card_id, d]));
        const options = Object.fromEntries(data.drafts.map(d => [d.card_id, d.card_id + " · " + d.question]));
        const selector = input(work, "contrast-card", "P3 · 選擇原題", data.drafts[0].card_id, "", options);
        const area = box(work), editors = new Map();
        selector.onchange = () => {
          const d = drafts.get(selector.value);
          if (!editors.has(d.card_id)) editors.set(d.card_id, editor(d));
          area.replaceChildren(editors.get(d.card_id));
        };
        selector.onchange();
      }
      loaded = true;
    } catch (e) { error(work, e); }
    finally { loading = false; }
  };

  function editor(draft, allowGeneration = true) {
    const p = draft.plan;
    const area = node("div");
    area.append(node("h3", draft.question));
    showTrace(area, p.discovery);
    const display = box(area);
    if (draft.method !== "manual") {
      display.append(node("span", draft.method === "local" ? "本機草稿" : "模型草稿", "badge"),
        fields([["共同指標", p.metric], ["比較基準", p.baseline]]));
      thresholds(display, p);
      display.append(note("落在兩個門檻之間或剛好等於門檻，保留兩種解釋。請先核對草稿與原題是否相符。"));
    } else display.append(note(draft.fallback || "原題尚不足以自動建立比較。請填入一項共用指標及兩個能讓觀測結果不同的原因。"));

    if (draft.method === "local") {
      area.append(note("本機依分項或關鍵字提供通用解釋。若原題提到多個指標，請先確認選中了要查的那一項。"));
    }
    if (allowGeneration && draft.model_allowed === true) {
      const model = fold(area, "選用模型另擬一組解釋");
      model.append(note("按下按鈕才會嘗試呼叫模型，僅使用原題與可引用的證據，不會取代下方草稿。"));
      const result = status(model);
      quiet(model, "用模型擬定另一組", async () => {
        result.replaceChildren(note("產生中…"));
        try {
          const extra = await request(url + "/generate", { card_id: draft.card_id });
          if (extra.method !== "model") {
            result.replaceChildren(note(extra.fallback || "未取得可用的模型方案，請使用下方草稿。"));
          } else {
            result.replaceChildren(editor(extra, false));
            model.querySelector(":scope > button").remove();
          }
        } catch (e) { error(result, e); }
      });
    }
    const form = box(area, null, "fieldset");
    const edits = fold(form, "指標、假設與查證方式");
    edits.open = draft.method === "manual" || (p.discovery &&
      ["由事件與可見證據識別", "依事件與可見證據識別", "事件標的", "原題指定期間", ""].some(x => x === p.period || x === p.scope));
    if (p.discovery) edits.append(note("請保留原事件的公司與期間，若原本未指定則請補齊。公司後可加「 · 」和產品名稱。"));
    edits.append(note("請使用可核對的公司、期間及明確單位。若得先計算差額，請寫明同口徑算法。"));
    const controls = {};
    const add = (parent, key, title, type = "text") => {
      const el = input(parent, "contrast-" + key, title, p[key] ?? "", type);
      if (type !== "number") el.maxLength = ["scope", "period"].includes(key) ? 1000 : 320;
      controls[key] = el;
      return el;
    };
    const identity = box(edits, "forecast-grid");
    add(identity, "scope", "公司、產品及範圍");
    add(identity, "period", "觀察期間");
    add(identity, "metric", "共同指標及算法", "textarea");
    add(identity, "unit", "單位");
    add(edits, "baseline", "比較基準", "textarea");
    const alternatives = box(edits, "contrast-pair");
    for (const key of ["upper", "lower"]) {
      const side = box(alternatives, "contrast-side");
      side.append(node("strong", key === "upper" ? "解釋甲" : "解釋乙"));
      add(side, key + "_mechanism", "經濟機制", "textarea");
      add(side, key + "_reason", "為何預期這個結果", "textarea");
      add(side, key + "_cut", key === "upper" ? "甲預期大於" : "乙預期小於", "number");
    }
    add(edits, "basis", "非零門檻的推導依據");
    add(edits, "source", "預計查核的來源與欄位", "textarea");
    add(edits, "assumption", "區分兩者所需的假設", "textarea");
    add(edits, "confounder", "哪些因素也能造成相同結果", "textarea");

    const history = fold(form, "估計資料可得性（選填）");
    history.append(note("只計原稿截止時已查過的可比期間。可得性估計為（取得期數＋1）÷（嘗試期數＋2），沒有歷史紀錄時維持未知。"));
    const counts = box(history, "forecast-grid");
    for (const [key, title] of [["attempted", "過去查過幾期"], ["obtained", "其中查到幾期"]]) {
      const el = add(counts, key, title, "number");
      el.step = "1";
      el.min = "0";
      el.max = "100000";
    }
    add(history, "history_source", "歷史期間及查詢紀錄來源");
    const setting = box(form, "forecast-grid");
    const purpose = input(setting, "contrast-purpose", "用途", p.purpose, "", {
      historical_replay: "歷史回放", live: "正式事前登記",
    });
    if (draft.origin === "memory" && report.world_memory?.mode === "replay") {
      purpose.querySelector('[value="live"]').disabled = true;
      setting.append(note("歷史回放的記憶題只可用於回放。"));
    }
    const periodEnd = input(setting, "contrast-period_end", "觀察期末日（UTC）", p.period_end ?? "", "date");
    periodEnd.readOnly = !!p.period_end;
    const deadline = dateField(setting, "deadline", "查證期限");
    const timing = note("");
    function updateTiming() {
      const live = purpose.value === "live";
      periodEnd.required = live;
      const deadlineDay = dateValue(deadline)?.slice(0, 10);
      periodEnd.min = live ? new Date(Date.now() + 86400000).toISOString().slice(0, 10) : "";
      periodEnd.max = deadlineDay || "";
      const rule = live ? "正式登記須填期末日，且須晚於今天（UTC）。" : "歷史回放可省略期末日。";
      timing.textContent = (p.period_end ? "期末日已依原題固定。" : "") +
        (live || !p.period_end ? rule : "") +
        "期末日不可晚於查證期限所在日" + (deadlineDay ? "（" + deadlineDay + " UTC）" : "（UTC）") + "。";
    }
    purpose.onchange = deadline.oninput = updateTiming;
    updateTiming();
    form.append(note("查證期限須晚於原稿截止時間 " + when(report.as_of) + "。"), timing);
    const direct = check(form, "direct", "已確認能直接量到相同對象、期間和口徑，沒有以代理指標替代。");
    const confirmed = check(form, "confirmed", "已核對兩個經濟解釋和反證條件，這項觀測可區分兩者。");
    const preview = node("div");
    preview.setAttribute("aria-live", "polite");
    let epoch = 0;
    form.oninput = e => {
      epoch++;
      preview.replaceChildren();
      if (edits.contains(e.target) || e.target === periodEnd) {
        direct.checked = confirmed.checked = false;
        const edited = Object.fromEntries(Object.entries(controls).map(([key, el]) => [key, el.value.trim() || "待填"]));
        display.replaceChildren(node("span", "已編輯 · 請重新確認", "badge"),
          fields([["共同指標", edited.metric], ["比較基準", edited.baseline]]));
        thresholds(display, edited);
      }
    };
    quiet(form, "預覽判決與可得性", async () => {
      const at = ++epoch;
      preview.replaceChildren(note("檢查中…"));
      try {
        const body = { card_id: draft.card_id, original_sha256: draft.original_sha256 ?? p.original_sha256, purpose: purpose.value,
          direct: direct.checked, confirmed: confirmed.checked, period_end: periodEnd.value || null, deadline: dateValue(deadline) };
        if (p.discovery) body.discovery = p.discovery;
        for (const [key, el] of Object.entries(controls)) {
          if (!el.checkValidity() || (el.type === "number" && !el.value)) {
            el.closest("details").open = true;
            el.focus();
            throw Error("請核對門檻與期數，期數須為非負整數。");
          }
          body[key] = ["attempted", "obtained"].includes(key) ? Number(el.value) : el.value.trim();
        }
        const result = await request(url + "/preview", body);
        if (at !== epoch) return;
        preview.replaceChildren(fields([["解釋甲", result.upper], ["解釋乙", result.lower], ["資料可得性", pct(result.availability)]]),
          note(result.notice));
        if (!result.ready) {
          for (const gap of result.gaps) preview.append(node("p", gap, "error-text"));
          return;
        }
        preview.append(note("確認後鎖定條件。每份登記只能查證一次，查不到也會用掉額度。"));
        const warning = status(preview);
        button(preview, "確認並登記這組解釋", async () => {
          if (at !== epoch) return;
          form.disabled = true;
          try {
            const record = await request(url + "/register", body);
            preview.replaceChildren(node("p", "已完成登記。", "notice"));
            showRecord(record, true);
          } catch (e) { error(warning, e); }
          finally { form.disabled = false; }
        });
      } catch (e) { if (at === epoch) error(preview, e); }
    });
    form.append(preview);
    return area;
  }

  function showRecord(record, open = false) {
    ledger.hidden = false;
    const p = record.plan, result = record.result;
    const prior = Array.from(ledger.children).find(el => el.dataset.key === record.key);
    const title = [p.card_id, p.purpose === "live" ? "正式" : "回放", result?.label || "待查證", p.metric].join(" · ");
    const item = fold(ledger, title);
    item.dataset.key = record.key;
    if (prior) prior.replaceWith(item);
    item.append(node("h3", record.question));
    showTrace(item, p.discovery);
    item.append(fields([["觀察範圍", p.scope], ["期間", p.period], ["期末日（UTC）", p.period_end],
        ["指標", p.metric + "（" + p.unit + "）"], ["比較基準", p.baseline],
        ["預計來源", p.source], ["查證期限", when(p.deadline)], ["登記時間", when(record.recorded_at)],
        ["資料可得性", pct(record.availability)], ["過往取得", p.attempted ? p.obtained + " / " + p.attempted + " 期" : null],
        ["歷史紀錄", p.history_source]]));
    thresholds(item, p);
    item.append(fields([["判讀假設", p.assumption], ["混淆因素", p.confounder], ["門檻依據", p.basis]]));
    if (!result) resolution(item, record);
    else {
      const r = result.observation;
      item.append(node("p", result.label + " · " + result.explanation, "notice"),
        fields([["實際觀測", r.status === "missing" ? "未取得" : r.value + " ± " + r.error + " " + p.unit],
          ["來源", r.source], [r.status === "missing" ? "未取得原因" : "原文", r.quote],
          ["公開時間", when(r.published_at)], [r.status === "missing" ? "查核時間" : "取得時間", when(r.obtained_at)], ["結案時間", when(result.recorded_at)]]),
        note("查證額度已用完。結果只能檢查上述假設下的相容性，無法單獨證明因果。"));
    }
    if (open) {
      item.open = true;
      item.querySelector("summary").focus();
    }
  }

  function resolution(item, record) {
    const p = record.plan;
    const form = box(item, null, "fieldset");
    form.append(node("h3", "填入一次查證結果"),
      note("請自行核對來源。資料逾期、觀測誤差跨越門檻或落在兩個門檻之間，均無法排除任一解釋。"));
    if (p.purpose === "live") form.append(note("正式登記只接受登記後公開的觀測。超過查證期限才提交，即使先前已取得資料，也會判為逾期。"));
    const kind = input(form, "contrast-status", "查證狀態", "observed", "", { observed: "取得觀測值", missing: "到期仍未取得" });
    const numbers = box(form, "forecast-grid");
    const value = input(numbers, "contrast-value", "觀測值（" + p.unit + "）", "", "number");
    const uncertainty = input(numbers, "contrast-error", "絕對誤差 ±", "0", "number");
    uncertainty.min = "0";
    const source = input(form, "contrast-observed-source", "原始公告或連結");
    const quote = input(form, "contrast-quote", "含觀測數字的原文或可追溯算式", "", "textarea");
    source.maxLength = 2000;
    quote.maxLength = 5000;
    const dates = box(form, "forecast-grid");
    const published = dateField(dates, "published-at", "公告公開");
    const obtained = dateField(dates, "obtained-at", "實際取得");
    const confirm = check(form, "resolve-confirm", "我已核對範圍、期間與單位。確認後即結案，未取得也計一次。");
    const feedback = status(form);
    kind.onchange = () => {
      numbers.hidden = kind.value === "missing";
      source.parentNode.firstChild.textContent = numbers.hidden ? "查核來源或連結" : "原始公告或連結";
      published.parentNode.firstChild.textContent = numbers.hidden ? "公告公開（選填，本機時間）" : "公告公開（本機時間）";
      obtained.parentNode.firstChild.textContent = numbers.hidden ? "查核時間（須達期限，本機時間）" : "實際取得（本機時間）";
      quote.parentNode.firstChild.textContent = numbers.hidden ? "未取得原因及查詢範圍" : "含觀測數字的原文或可追溯算式";
    };
    form.oninput = e => {
      feedback.replaceChildren();
      if (e.target !== confirm) confirm.checked = false;
    };
    button(form, "提交並結案", async () => {
      const missing = kind.value === "missing";
      try {
        if (!source.value.trim() || !quote.value.trim() || !obtained.value || (!missing && !published.value))
          throw Error(missing ? "請填齊查核來源、未取得原因與查核時間。" : "請填齊查核來源、原文、公開和取得時間。");
        if (!missing && (!value.value || !uncertainty.value || !uncertainty.checkValidity()))
          throw Error("請填入觀測值與非負的絕對誤差。");
        if (!confirm.checked) throw Error("請先核對口徑並勾選結案確認。");
        form.disabled = true;
        const result = await request(url + "/" + encodeURIComponent(record.key) + "/resolve", {
          status: kind.value, scope: p.scope, period: p.period, metric: p.metric, unit: p.unit,
          value: missing ? null : value.value, error: missing ? "0" : uncertainty.value,
          quote: quote.value.trim(), source: source.value.trim(),
          published_at: dateValue(published), obtained_at: dateValue(obtained),
        });
        showRecord(result, true);
      } catch (e) { error(feedback, e); }
      finally { form.disabled = false; }
    });
  }
}
