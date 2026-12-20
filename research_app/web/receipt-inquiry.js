import { activeQuestions } from "./receipt-discrimination.js?v=6";

import { fromBills, recover } from "./receipt-synthesis.js?v=1";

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
    note("首稿只送本版公告、公司及期間。補提時另送目標、欄位和候選算式。引導補提加送試算公式，混合補提的第二次呼叫加送合成明細對照。你貼入的單據和實付金額只在工作台計算，重新整理即清空。"));
  const form = box(panel, null, "fieldset");
  const feedback = status(panel);
  const proposalView = box(panel);
  const work = box(panel, null, "fieldset");
  work.hidden = true;
  let proposal, readings = [], pending = false;

  button(form, "從公告找出待查條款 · 一次呼叫", () => load("generate"));
  fromBills(form, url, ui, busy, readRows);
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
  const checks = status(start);
  button(start, "逐式檢查明細 · 不查結清金額", preflight);
  button(start, "選擇下一張結清單", () => submit([]));
  function reset() {
    start.hidden = false;
    complete.checked = false;
    readings = [];
    checks.replaceChildren();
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
    pending = value;
    for (const el of panel.querySelectorAll("fieldset")) el.disabled = value;
  }
  async function preflight() {
    if (pending || readings.length) return;
    busy(true);
    try {
      checks.replaceChildren();
      issues.replaceChildren();
      const data = await request(url + "/preflight", {
        proposal, batches: readRows(rows.value, proposal.fields),
      });
      const ids = Object.keys(data.invalid);
      if (!ids.length) {
        checks.append(note("各算法在這批明細上都能算出非負且可精確核對的金額。"));
        return;
      }
      checks.append(node("strong", "這些試算超出可核對範圍"), fields(ids.map(k => {
        const item = data.invalid[k];
        return [k + " " + proposal.rules[Number(k.slice(1)) - 1].label, "單據 " + item.ticket + " · " + item.reason];
      })), note("請先確認單位與給付方向。超出範圍的算法仍可能符合條款，不會自動排除或歸零。"));
      if (data.proposal) {
        const original = proposal;
        button(checks, "暫停 " + ids.join("、") + "，重新載入其餘算法", async () => {
          await load("manual", data.proposal);
          if (proposal !== original) {
            feedback.append(note("已暫停 " + ids.join("、") + "。其餘算法已重新編號，請確認查核範圍。"));
            button(feedback, "還原檢查前的提案", () => load("manual", original));
          }
        });
      } else checks.append(note("請編輯提案。需保留至少兩種算法，且每欄均須用到。"));
    } catch (e) { error(issues, e); }
    finally { busy(false); }
  }
  function witness(target, suggestion) {
    const pair = suggestion.witness.length === 2;
    const detail = fold(target, pair ? "為什麼需要兩批合看？" : "查看一批合成反例");
    if (pair) detail.append(note("兩批分別能找到同額的原算法，但沒有任何一個原算法能同時吻合。請分開計算，勿合併成一批。"));
    for (const [i, w] of suggestion.witness.entries()) {
      const list = row => Object.entries(row).map(([k, v]) => k + "=" + v).join(" · ");
      detail.append(fields([
        ["合成批次 " + (i + 1), w.rows.map(list).join("\n")],
        ["原算法（元）", list(w.before)], ["試案金額", w.after + " 元"],
        ["同額的原算法", w.same.join("、") || "無"],
      ]));
    }
  }
  async function discover(output) {
    if (pending) return;
    busy(true);
    try {
      output.replaceChildren(note("正在比較合成明細…"));
      const data = await request(url + "/discover", proposal);
      const limit = Math.min(2, 6 - proposal.rules.length);
      output.replaceChildren(note("檢查 " + data.tested + " 種變化，使用 " + data.batches +
        " 批合成明細。其中 " + data.unanimous + " 批的原算法全都同額。"), note(data.notice));
      if (!data.suggestions.length) {
        output.append(note("在這次搜尋範圍內，找不到能區分的新算法。"));
        return;
      }
      const choices = data.suggestions.map((s, i) => {
        const item = box(output, "contrast-side");
        item.append(node("strong", s.axis + " · " + s.origin + " " + s.change),
          fields([["試算公式", s.rule.formula]]), note("改變了 " + s.agreement_broken + " 批原本一致的金額。"));
        witness(item, s);
        return limit && check(item, "receipt-choice-" + i, "納入這個試案");
      });
      if (!limit) {
        output.append(note("已達六項上限，可先編輯提案再比較。"));
        return;
      }
      output.append(note("最多選 " + limit + " 項。加入後會保留明細，清空舊的查詢與回覆。"));
      const problem = status(output);
      button(output, "加入所選算法並重新核對", () => {
        const add = data.suggestions.filter((s, i) => choices[i].checked).map(s => s.rule);
        if (!add.length || add.length > limit) return error(problem, Error("請勾選 1 至 " + limit + " 項。"));
        return load("manual", { ...proposal, rules: [...proposal.rules, ...add] });
      });
    } catch (e) { error(output, e); }
    finally { busy(false); }
  }
  function showPasses(card, mode, steps) {
    const [first, second] = steps;
    const n = proposal.rules.length;
    const firstCode = first.added ? "K" + (n - Number(second.added)) : "未新增";
    const lastCode = second.added ? "K" + n : "未新增";
    const isHybrid = mode === "hybrid";
    const label = isHybrid ? "第二次 · 明細對照" : "第二次 · 自由補提";
    card.append(fields([["第一次 · 自由補提", firstCode], [label, lastCode]]));
    if (!isHybrid) return;
    if (!second.contrasts.length) {
      if (!second.skipped.length) card.append(note("在本次搜尋範圍內找不到同額對照，第二次仍可自由補提。"));
      return;
    }
    const show = fold(card, "查看第二次補提收到的合成明細");
    show.append(note("對照中的兩批明細不同，先前每種算法在左右兩邊算出的金額都一樣。新算法若能分開兩批，就證明它和所有先前算法都有差異。仍須查證條款。"));
    const format = rows => rows.map(row => row.map((v, i) => proposal.fields[i].symbol + "=" + v).join(" · ")).join("\n");
    second.contrasts.forEach((pair, i) => {
      const split = second.splits.find(s => s.pair === i + 1);
      const summary = split ? "左 " + split.left + " 元，右 " + split.right + " 元" : "未證明兩批金額有別";
      show.append(node("strong", (i + 1) + " · " + pair.column + " " + pair.change),
        fields([["左批", format(pair.left)], ["右批", format(pair.right)],
          ["兩批各自的預測（元）", pair.totals.map((v, j) => "K" + (j + 1) + "=" + v).join(" · ")],
          [lastCode, second.added ? summary : "第二次未加入新算法"]]));
    });
  }
  async function load(mode, prepared) {
    if (pending) return;
    busy(true);
    try {
      let p, steps, hint = "";
      if (mode === "generate") {
        if (edit.value.trim()) throw Error("已有提案。請先保存並清空編輯區，避免覆蓋。");
        feedback.replaceChildren(note("正在讀取公告…"));
        const data = await request(url + "/generate", {});
        if (!data.proposal) throw Error(data.gap);
        p = data.proposal;
      } else {
        try { p = prepared || JSON.parse(edit.value); }
        catch { throw Error("請貼入完整的提案 JSON，或由公告產生首稿。"); }
        if (["expand", "guided", "hybrid", "double"].includes(mode)) {
          if (p?.rules?.length > 4) throw Error("補提只接受二至四項首稿。");
          feedback.replaceChildren(note(["hybrid", "double"].includes(mode)
            ? "正在依序補提兩次，第一項會保留…" : "正在檢查共同忽略的條款…"));
          const data = await request(url + "/" + mode, p);
          p = data.proposal;
          steps = data.steps;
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
      if (steps) showPasses(card, mode, steps);
      const tools = box(card, null, "fieldset");
      tools.append(note(proposal.fields.map(f => f.symbol + " " + f.label + "（" + f.unit + "）").join(" · ")));
      button(tools, "檢查共同假設 · 不呼叫模型", () => discover(output));
      if (proposal.rules.length <= 4) {
        button(tools, "原版補提 · 另一次模型呼叫", () => load("expand"));
        tools.append(note("補提會重新載入提案，清空先前的查詢與回覆。"));
        const experiment = fold(tools, "實驗選項 · 用試算公式引導模型");
        experiment.append(note("模型會看到本機產生的試算公式。新題測試尚未顯示這樣能提高辨識率。"));
        button(experiment, "引導補提 · 另一次模型呼叫", () => load("guided"));
        const split = fold(tools, "實驗選項 · 分兩次補提");
        split.append(note("每次最多一項。第一次自由提出新條款，第二次保留前面的算法。混合模式另附合成明細，讓模型找出仍未涵蓋的差異。兩種模式都會增加輸入成本。"));
        button(split, "先自由再對照 · 兩次模型呼叫", () => load("hybrid"));
        button(split, "兩次自由補提 · 兩次模型呼叫", () => load("double"));
      }
      const output = status(tools);
      activeQuestions(card, url, ui, proposal, busy);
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
      const context = {
        proposal, batches: readRows(rows.value, proposal.fields), complete: true, readings: next,
        budget: Number(budget.value), cross_check: !guard.disabled && guard.checked,
      };
      const data = await request(url + "/plan", context);
      readings = next;
      start.hidden = true;
      issues.replaceChildren();
      render(data, context);
      if (data.status === "conflict") await recover(answerArea, url, ui, { context });
    } catch (e) {
      error(issues, e);
      if (!next.length && e.message.includes("各候選金額")) issues.append(note("請用「逐式檢查明細」找出需要核對的算法和單號。"));
    }
    finally { busy(false); }
  }
  function render(data, context) {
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
    const others = data.other_explanations || [];
    if (others.length) {
      const alert = box(card, "contrast-side");
      alert.append(node("strong", "清單外仍有其他算法符合已查金額"),
        note("試案只供核對條款，未改變排名或增加查詢。合成試算不算憑證。"));
      for (const s of others) {
        const detail = fold(alert, s.axis + " · " + s.origin + " " + s.change);
        detail.append(fields([["試算公式", s.rule.formula]]));
        detail.append(note(s.ticket ? "另查「" + s.ticket + "」可區分。" + s.incumbent + " 預測 " +
          s.disagreement[0] + " 元，試案預測 " + s.disagreement[1] + " 元。" : "剩下的明細無法區分。請核對條文或補充不同批次。"));
        witness(detail, s);
      }
    }
    if (data.clause_question) {
      const follow = data.clause_question;
      const boxForQuestion = box(card, "contrast-side");
      boxForQuestion.append(node("strong", "每張單都分不出算法 · 可向合約方追問"),
        node("p", follow.question),
        note("這是合成例子，未讀取額外單據。請先核實合約允許這組明細。回覆不會自動計入查證。"));
      const detail = fold(boxForQuestion, "查看試算 · " + follow.candidates + " 個算法有 " + follow.distinct + " 種金額");
      detail.append(fields(Object.entries(follow.predictions).map(([k, v]) => [k, v + " 元"])));
    }
    if (readings.length && data.active.length && (data.active.length > 1 || !data.next)) {
      activeQuestions(card, url, ui, context, busy, data.active.length === 1);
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
