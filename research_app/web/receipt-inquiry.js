// The model can propose clauses. Only the stateless planner sees receipt inputs.
const states = {
  ask: "請查一張結清單",
  verify: "僅剩一項，請用不同明細再核對",
  conflict: "沒有候選符合，請檢查條款、金額或單位",
  singleton: "清單內僅一項相符，仍可能缺少其他算法",
  cross_checked: "同一候選符合兩張不同明細的單據",
  unconfirmed: "清單內僅一項相符，未能另行覆核",
  budget: "已達查詢上限，保留未決",
  indistinguishable: "現有單據無法再區分，請查合約或補不同明細",
};

const sample = {
  target: "加工支援金", question: "兩種補貼是否可以同時領取？",
  source: "同一合約的逐張工單及簽認結清單",
  fields: [{ symbol: "A", label: "調機補貼", unit: "元" }, { symbol: "B", label: "趕工補貼", unit: "元" }],
  rules: [{ label: "兩種合計", formula: "SUM(A+B)" }, { label: "擇高給付", formula: "SUM(MAX(A,B))" }],
};

function readRows(value, columns) {
  const batches = new Map();
  for (const [i, line] of value.split(/\r?\n/).entries()) {
    if (!line.trim()) continue;
    const [id, ...cells] = line.trim().split(/[，,\t]/).map(x => x.trim());
    if (!id || cells.length !== columns.length || cells.some(x => !x)) {
      throw Error("第 " + (i + 1) + " 列請填一個單號與 " + columns.length + " 個數值。");
    }
    if (!batches.has(id)) batches.set(id, []);
    batches.get(id).push(Object.fromEntries(columns.map((c, j) => [c.symbol, cells[j]])));
  }
  if (!batches.size) throw Error("先貼入完整的結算明細。");
  return Array.from(batches, ([id, rows]) => ({ id, rows }));
}

export function receiptInquiry(parent, url, ui) {
  const { node, fields, fold, button, entry, note, status, box, error, check, request } = ui;
  const panel = fold(parent, "條款沒寫清楚 · 該查哪一張結清單？");
  panel.append(note("先提出可能的計法，再從已結清且適用相同條款的歷史批次中，自動挑選最能排除歧義的單據。可先單獨取得查證問題。"),
    note("首稿只送本版公告、公司及期間。選用補提時另送目標、欄位和候選算式。明細及回覆只送到工作台計算，重新整理即清空。"));
  const form = box(panel, null, "fieldset");
  const feedback = status(panel);
  const proposalView = box(panel);
  const work = box(panel, null, "fieldset");
  work.hidden = true;
  let proposal, readings = [], pending = false;

  button(form, "從公告找出待查條款 · 一次呼叫", () => load("generate"));
  const manual = fold(form, "檢視或編輯提案 JSON · 可手動建立");
  manual.append(note("欄名須逐字取自公告，一列一筆，使用 A 至 F。各算法都須產生同一筆總金額（元）。支援加、減、乘、SUM、PEAK、POS、MIN、MAX、GT、GE。"));
  const edit = entry(manual, "receipt-program", "條款提案", "", "textarea");
  edit.rows = 10;
  edit.placeholder = JSON.stringify(sample, null, 2);
  edit.spellcheck = false;
  button(manual, "檢查並載入提案", () => load("manual"));
  button(manual, "找出漏掉的算法 · 另一次呼叫", () => load("expand"));
  const head = box(work);
  const rows = entry(work, "receipt-rows", "結算明細 · 每列以逗號或定位鍵分隔", "", "textarea");
  rows.rows = 6;
  rows.spellcheck = false;
  const budget = entry(work, "receipt-budget", "最多查詢", "2", "", { 1: "一張", 2: "兩張" });
  const guard = check(work, "receipt-guard", "首張只剩一種算法時，再查不同明細覆核");
  const complete = check(work, "receipt-complete", "各批均已結清、適用同一條款，明細完整且金額精確");
  const answerArea = status(panel);
  const issues = status(panel);
  const start = box(work);
  button(start, "選擇下一張結清單", () => submit([]));
  function reset() {
    start.hidden = false;
    complete.checked = false;
    readings = [];
    answerArea.replaceChildren();
    issues.replaceChildren();
  }
  for (const input of [rows, budget, guard]) input.oninput = () => {
    guard.disabled = budget.value === "1";
    reset();
  };
  complete.oninput = () => { if (!complete.checked) reset(); };
  edit.oninput = () => {
    proposal = null;
    work.hidden = true;
    proposalView.replaceChildren();
    feedback.replaceChildren();
    reset();
  };
  function busy(value) {
    pending = form.disabled = work.disabled = value;
    for (const el of answerArea.querySelectorAll("fieldset")) el.disabled = value;
  }
  async function load(mode) {
    if (pending) return;
    busy(true);
    try {
      let p, hint = "";
      if (mode === "generate") {
        if (edit.value.trim()) throw Error("已有提案。請先保存並清空編輯區，避免覆蓋。");
        feedback.replaceChildren(note("正在讀取公告…"));
        const data = await request(url + "/generate", {});
        if (!data.proposal) throw Error(data.gap);
        p = data.proposal;
      } else {
        try { p = JSON.parse(edit.value); }
        catch { throw Error("請貼入完整的提案 JSON，或由公告產生首稿。"); }
        if (mode === "expand") {
          if (p?.rules?.length > 4) throw Error("補提只接受二至四項首稿。");
          feedback.replaceChildren(note("正在檢查共同忽略的條款…"));
          const data = await request(url + "/expand", p);
          p = data.proposal;
          hint = "新增 " + data.added + " 項。 " + data.skipped.join(" ");
        }
      }
      const review = await request(url + "/preview", p);
      proposal = review.proposal;
      edit.value = JSON.stringify(proposal, null, 2);
      manual.open = false;
      reset();
      feedback.replaceChildren();
      if (hint) feedback.append(note(hint));
      proposalView.replaceChildren();
      const card = box(proposalView, "contrast-side");
      card.append(node("strong", proposal.target), node("p", review.clarification),
        note("查核來源 · " + proposal.source), fields(proposal.rules.map((r, i) => ["K" + (i + 1) + " · " + r.label, r.formula])));
      const order = ["匿名單號", ...proposal.fields.map(f => f.symbol + " " + f.label + "（" + f.unit + "）")];
      head.replaceChildren(node("h3", "貼入已知明細，先不填總額"), node("p", order.join(" → ")),
        note("相同單號的多列會合併計算。最多十二批，每批一百列。請勿使用千分位或四捨五入。若改過欄位，請重新核對每列順序。"));
      rows.placeholder = ["R1", ...proposal.fields.map((_, i) => String(i + 1))].join(", ");
      work.hidden = false;
    } catch (e) { error(feedback, e); }
    finally { busy(false); }
  }
  async function submit(next) {
    if (pending) return;
    busy(true);
    try {
      if (!complete.checked) throw Error("請先確認明細和條款。");
      const data = await request(url + "/plan", {
        proposal, batches: readRows(rows.value, proposal.fields), complete: true, readings: next,
        budget: Number(budget.value), cross_check: !guard.disabled && guard.checked,
      });
      readings = next;
      start.hidden = true;
      issues.replaceChildren();
      render(data);
    } catch (e) { error(issues, e); }
    finally { busy(false); }
  }
  function render(data) {
    answerArea.replaceChildren();
    const card = box(answerArea, "unified-card");
    const title = node("h3", states[data.status]);
    title.tabIndex = -1;
    const names = codes => codes.map(k => k + " " + proposal.rules[Number(k.slice(1)) - 1].label).join("\n") || "無";
    card.append(title, fields([["仍相符", names(data.active)], ["已排除", names(data.eliminated)]]));
    for (const t of data.trace) {
      card.append(note(t.ticket + " · " + (t.amount == null ? "未取得" : t.amount + " 元") + " · " + t.source +
        " · 保留 " + (t.remaining.join("、") || "零項")));
    }
    for (const gap of data.boundary_questions || []) {
      const boundary = box(card, "contrast-side");
      boundary.append(node("strong", "已查的金額仍無法驗證門檻是否含等號"), node("p", gap.question));
      if (gap.available_ticket) boundary.append(note("可另核對「" + gap.available_ticket + "」。這項提示不會自動增加查詢次數。"));
      if (gap.synthetic) {
        const x = gap.synthetic;
        const detail = fold(boundary, "查看合成反例 · 不計入查證");
        detail.append(fields([
          ["單列試算", Object.entries(x.row).map(([k,v]) => k + "=" + v).join(" · ")],
          [gap.rule + " 算法", x.original + " 元"], ["只切換等號歸屬", x.alternative + " 元"],
        ]), note("合成輸入僅用來比較算式。請確認現實中可能出現這組明細。"));
      }
    }
    const query = data.next;
    const action = box(card, null, "fieldset");
    if (query) {
      action.append(node("strong", query.question));
      if (data.status === "ask") action.append(note("假設清單完整且各案等可能，這張單有 " +
        query.unique_now + "/" + query.worlds + " 種情形能唯一判別，剩餘額度內最多 " +
        query.unique_by_limit + "/" + query.worlds + " 種。"));
      else action.append(note("這一步只核對第一張剩下的算法。未涵蓋的規則也可能符合兩張單據。"));
      const show = fold(action, "查看各候選試算 · 非憑證金額");
      show.append(fields(Object.entries(query.predictions).map(([k, v]) => [k, v + " 元"])));
      const source = entry(action, "receipt-source", "憑證代號及來源，或未取得的原因");
      const amount = entry(action, "receipt-amount", "憑證上的精確結清總額（元）");
      amount.inputMode = "decimal";
      const respond = missing => {
        if (source.value.trim().length < 2) return error(issues, Error("請填寫憑證來源或未取得原因。"));
        if (!missing && !amount.value.trim()) return error(issues, Error("請填寫結清總額，零元請填 0。"));
        if (missing && amount.value.trim()) return error(issues, Error("已填金額，請先清空再標示未取得。"));
        return submit([...readings, { key: query.key, source: source.value.trim(), amount: missing ? null : amount.value.trim() }]);
      };
      button(action, "依結清金額重排", () => respond(false));
      button(action, "查不到 · 仍計一次", () => respond(true));
    }
    if (readings.length) button(action, "修正上一筆回覆", () => submit(readings.slice(0, -1)));
    card.append(note(data.notice));
    title.focus();
  }
}
