import { rebuild } from "./receipt-rebuild.js?v=3";

// Hypothetical contract replies stay separate from the settled receipt log.
const states = {
  ask: "建議向合約方確認",
  singleton: "目前只剩一種算法，仍須核對實際條款",
  conflict: "沒有吻合的算法，請核對回覆、單位或漏掉的條款",
  indistinguishable: "這批試算無法再區分，請查條文或補充候選",
  budget: "剩餘額度不足，保留未決",
  low_value: "預期資訊不足以抵銷成本，暫停追問",
};
const bits = x => Number(x.toFixed(4)) + " bit";
const pct = x => x.toLocaleString("zh-TW", { style: "percent", maximumFractionDigits: 2 });

export function activeQuestions(parent, url, ui, context, busy, verifyOnly = false) {
  const { node, fields, fold, button, entry, note, status, box, error, request, check } = ui;
  const prior = context.proposal;
  const rules = (prior || context).rules;
  const panel = fold(parent, verifyOnly ? "主動追問 · 用反例覆核單據留下的算法" :
    prior ? "主動追問 · 只比較單據核對後留下的算法" : "主動追問 · 從全部算法開始");
  const form = box(panel, null, "fieldset");
  const prefix = prior ? "receipt-remaining-" : "receipt-active-";
  form.append(note("用假設明細測試條款，最多追問兩次。請先確認明細在合約內可行。系統不會代為聯絡、寫入憑證或變更原有排名。"),
    note("清單內的權重以金額精確且候選完整為前提。每列扣一點，未回覆也扣點。預設共三點，每點成本 0.05 bit。"));
  const stress = check(form, prefix + "stress", "實驗選項 · 檢查漏掉的條款");
  form.append(note("在列數與候選分組相同的問題中，優先測試清單外的解讀。若只剩一項，可用剩餘額度另問一題。全部不符時在本機重建試案。切換模式會清空本組問答。"));
  const jointPanel = box(form);
  jointPanel.hidden = true;
  const joint = check(jointPanel, prefix + "joint", "用一題三列檢查整期算法");
  jointPanel.append(note("適合比較逐筆計算與整期結算。若能一次區分所有現有算法，會一次用完三點，未取得回覆也扣點。總點數與每題上限都需設為三，條件不合時會沿用分步追問。若只剩一項，本機會檢查同額解讀，有歧義就自動重搜並設計反例。下一題須另加點數。"));
  const options = fold(form, "追問預算、回覆機率及候選權重");
  options.append(note("修改設定會清空這組追問。回覆機率指能取得精確金額的機率，假設每次獨立。"));
  const controls = {};
  function setting(name, title, value, min, max) {
    const el = entry(options, prefix + name, title, String(value), "number");
    Object.assign(el, { min, max, step: 1, required: true });
    controls[name] = el;
  }
  setting("budget", "總點數（1 至 6）", 3, 1, 6);
  setting("attempts", "最多追問次數（1 或 2）", 2, 1, 2);
  setting("max_rows", "每題最多明細列數（1 至 3）", 3, 1, 3);
  setting("answer_pct", "回覆機率（0 至 100%）", 100, 0, 100);
  setting("price_millibits", "每點成本（千分之一 bit，0 至 3000）", 50, 0, 3000);
  const weights = entry(options, prefix + "weights", "依原編號輸入權重，用逗號分隔。留白時各算法等可能");
  weights.placeholder = rules.map(() => 1).join(", ");
  function settings() {
    const cfg = {};
    for (const [name, el] of Object.entries(controls)) {
      if (!el.checkValidity()) {
        options.open = true;
        el.reportValidity();
        throw Error("請在設定範圍內填入整數。");
      }
      cfg[name] = el.valueAsNumber;
    }
    if (weights.value.trim()) {
      cfg.weights = weights.value.trim().split(/[，,]/).map(v => Number(v.trim()));
      if (cfg.weights.length !== rules.length || cfg.weights.some(w => !Number.isInteger(w) || w < 1 || w > 10000)) {
        throw Error("請依原提案填入 " + rules.length + " 個介於 1 至 10000 的整數。");
      }
    }
    return cfg;
  }
  const start = box(form);
  const output = status(form);
  const issues = status(form);
  function clear() {
    start.hidden = false;
    issues.replaceChildren();
    output.replaceChildren();
  }
  options.oninput = clear;
  joint.oninput = clear;
  stress.oninput = () => {
    jointPanel.hidden = !stress.checked;
    if (!stress.checked) joint.checked = false;
    clear();
  };
  button(start, verifyOnly ? "尋找可覆核的反例" : "設計第一個問題", () => send([]));
  async function send(replies, challenge = null) {
    try {
      const cfg = settings();
      busy(true);
      const endpoint = !stress.checked ? "/discriminate" : joint.checked ? "/probe" : "/stress";
      const session = { context, settings: cfg, replies, challenge };
      const data = await request(url + endpoint, session);
      clear();
      start.hidden = true;
      const meter = render(data, replies, session);
      if (stress.checked && data.status === "conflict") {
        if (data.joint) session.design = "joint";
        await rebuild(output, url, ui, session, busy, prefix + "rebuild-", meter);
      }
    } catch (e) { error(issues, e); }
    finally { busy(false); }
  }
  function showRecheck(session, initial, meter, title) {
    const card = box(output, "contrast-side");
    meter.after(card);
    async function update(force, extra, reading = null) {
      busy(true);
      issues.replaceChildren();
      try {
        const result = await request(url + "/recheck", {
          session, extra_points: extra, force_search: force, reading,
        });
        draw(result, force, reading);
      } catch (e) { error(issues, e); }
      finally { busy(false); }
    }
    function draw(r, force, reading) {
      const labels = {
        ambiguous: "清單內只剩一式，清單外仍有其他解釋",
        unverified: "目前只找到一式，尚未驗證",
        missing: "未取得反例回覆，保留未決",
        consistent: "原式符合追加回覆，仍須核對條款",
        contradicted: "追加回覆推翻原式，已重新搜尋",
      };
      title.textContent = labels[r.verdict];
      meter.textContent = "原題 3 點 · 追加已用 " + r.extra_spent + " 點 · 合計 " + r.spent +
        " 點 · 還可問 " + r.attempts_left + " 次";
      card.replaceChildren();
      const q = r.example;
      if (reading) {
        card.append(note(reading.source + " · " + (reading.amount == null ? "未取得金額" : r.observed.at(-1) + " 元")));
        if (r.surviving_alternatives != null) {
          card.append(note("原先的 " + r.alternatives + " 個清單外試案中，還有 " + r.surviving_alternatives + " 個符合兩次回覆。"));
        }
        if (r.verdict === "contradicted" && !r.proposals.length) {
          card.append(node("strong", "搜尋範圍內找不到符合所有金額的公式。請查條文、單位與回覆來源。"));
        }
        for (const [i, p] of r.proposals.entries()) {
          const label = r.verdict === "consistent" ? "原式" : i ? "另一種解釋" : "重搜首選 · 待核對";
          card.append(fields([[label, p.formula]]), node("p", p.explanation));
        }
        if (r.remaining_difference) {
          const diff = r.remaining_difference;
          const columns = (prior || context).fields;
          const rows = diff.rows.map(row => columns.map(f => f.label + " " + row[f.symbol] + " " + f.unit).join("、"));
          const more = fold(card, "兩式仍吻合，哪些明細能分辨？");
          more.append(note("以下是合成示例，沒有新增回覆或扣點。可用來核對合約，兩式目前都不能定案。"),
            fields([...rows.map((v, i) => ["明細 " + (i + 1), v]),
              ["首選試算", diff.amounts[0] + " 元"], ["另一式試算", diff.amounts[1] + " 元"]]));
        }
        if (r.refit_capped) card.append(note("重搜已達搜尋或保留上限。"));
        button(card, "修正追加回覆", () => update(force, q.cost));
      } else {
        card.append(node("strong", "第一次回覆 " + r.observed.at(-1) + " 元"),
          note(r.searched ? (force ? "手動擴搜" : "發現同額的其他解釋，已自動重搜") +
            "。保留 " + r.alternatives + " 種清單外解讀。" + (r.capped ? "已達搜尋或保留上限。" : "") :
            "局部檢查未發現能用新明細區分的同額解讀，已停止自動搜尋。"));
      }
      if (!q) {
        card.append(fields([[r.pick + " · 原式", r.formula]]), note(r.notice));
        if (!r.searched) button(card, "從欄位與原式擴大搜尋", () => update(true, 0));
        return;
      }
      const details = fold(card, reading ? "回看原式與反例" : "查看反例明細與兩種算法");
      details.append(node("p", q.question), note(r.notice),
        fields([[r.pick + " · 原式", r.formula], ["同額試案", q.alternative],
          ["原式試算", q.predictions.original + " 元"], ["試案試算", q.predictions.alternative + " 元"]]),
        note("可區分原式與 " + q.separates + " 個試案。估計淨資訊 " + bits(q.net_bits) +
          "。選題時原式佔一半權重，其餘依順位分配，權重只供選題。"));
      if (reading) return;
      if (r.next) {
        card.append(node("p", q.question), note("僅在有依據時填入。提交或未取得回覆都扣 " + q.cost + " 點。"));
        answer(card, r.next, [], true, reply => update(force, q.cost, reply));
        button(card, "取消追加覆核", () => update(force, 0));
      } else if (r.can_request) {
        card.append(note("本機試算不扣點。若要核對第二題，可另加額度，不會自動聯絡對方。"));
        button(card, "追加 " + q.cost + " 點覆核反例", () => update(force, q.cost));
      } else {
        card.append(note(r.attempts_left ? "預期資訊未超過成本，停止追問。" : "已無可用追問次數。"));
      }
    }
    draw(initial, false, null);
  }
  function answer(parent, query, replies, verify = false, onReply = null) {
    const name = prefix + (verify ? "check-" : "");
    const source = entry(parent, name + "source", "條款依據、回覆來源或未取得原因");
    source.maxLength = 100;
    const amount = entry(parent, name + "amount", "對方回覆的精確金額（元）");
    amount.inputMode = "decimal";
    const submit = missing => {
      const why = source.value.trim(), value = amount.value.trim();
      if (why.length < 2) return error(issues, Error("請填寫回覆來源或未取得原因。"));
      if (!missing && !value) return error(issues, Error("請填入精確金額，零元請填 0。"));
      if (missing && value) return error(issues, Error("請先清空金額再標示未取得。"));
      const reply = { key: query.key, amount: missing ? null : value, source: why };
      if (onReply) return onReply(reply);
      return verify ? send(replies, reply) : send([...replies, reply]);
    };
    button(parent, verify ? "依反例回覆覆核" : "依條款回覆更新候選", () => submit(false));
    button(parent, "未取得回覆 · 扣除本題點數", () => submit(true));
  }
  function showChallenge(audit, replies) {
    const matches = Object.entries(audit.matches);
    if (!matches.length) {
      output.append(note("有限搜尋中未發現另一個符合所有已知回覆的試案。仍可能漏掉真實條款。"));
      if (!audit.next && !audit.reply) return;
    }
    const boxForCheck = box(output, "contrast-side");
    if (matches.length) boxForCheck.append(node("strong", "原清單外還有 " + matches.length + " 種算法符合覆核前的金額"),
      note("已核對 " + audit.observations + " 筆金額。下列試案只用來找反例，請先確認條款是否允許。"),
      fields(matches.map(([k, v]) => [k + " · " + v.origin + " " + v.change, v.formula])));
    const reply = audit.reply;
    if (reply) {
      const labels = {
        contradiction: "反例推翻 " + audit.pick + "，原清單已無符合項目。請回到公告補提並查證。",
        consistent: "本次回覆符合 " + audit.pick + "，仍須核實合約。",
        missing: "未取得覆核金額，保留原清單的結果。",
      };
      boxForCheck.append(node("p", reply.question), node("strong", labels[reply.status]),
        note(reply.source + " · " + (reply.amount == null ? "未取得" : reply.amount + " 元") + " · " + reply.cost + " 點"));
      if (reply.amount != null) boxForCheck.append(note("也納入試算時，相符編號為 " + (reply.fits.join("、") || "無") + "。試案不會自動加入。"));
      button(boxForCheck, "修正反例回覆", () => send(replies));
    } else if (audit.next) {
      const q = audit.next;
      const extra = fold(boxForCheck, "選用 · 用剩餘點數覆核 " + audit.pick + "（" + q.cost + " 點）");
      extra.append(note(stress.checked
        ? "先試著區分尚未排除的解讀，再選變化較多的明細。即使暫時找不到其他解讀，也能用不同明細檢查原算法。這一步會扣點，不套用資訊成本門檻。"
        : "這是額外的反例檢查，優先讓現有算法與盡量多個試案得到不同金額。這一步不套用資訊成本門檻。"),
        node("p", q.question));
      const predictions = fold(extra, "回覆後再看 · 反例試算");
      predictions.append(fields(Object.entries(q.predictions).map(([k,v]) => [k, v + " 元"])));
      answer(extra, q, replies, true);
    } else {
      boxForCheck.append(note("目前設定、可用明細與剩餘額度下沒有可用反例。請直接核對合約。"));
    }
  }
  function render(data, replies, session) {
    const title = node("h3", states[data.status]);
    title.tabIndex = -1;
    const meter = note("已用 " + data.spent + " 點 · 剩 " + data.remaining + " 點 · 還可問 " + data.attempts_left + " 次");
    output.append(title, meter);
    if (data.joint === false) output.append(note("本次沒有符合預算、資訊價值與區分條件的三列題，已沿用分步追問。"));
    if (data.recheck) {
      showRecheck({ ...session, design: "joint" }, data.recheck, meter, title);
    } else if (data.joint && data.spent) output.append(note("三列已用完額度。即使只剩一式，也需核對合約原文。"));
    if (data.active.length === 1 && !data.recheck) {
      const k = data.active[0];
      output.append(fields([[k + " " + rules[Number(k.slice(1)) - 1].label, "僅清單內相符，尚待核對"]]));
    } else if (data.active.length > 1) {
      const weights = data.conditional_weights || data.probabilities;
      output.append(fields(data.active.map(k => [k + " " + rules[Number(k.slice(1)) - 1].label, pct(weights[k])])),
        note("比例只計原清單內的算法。剩餘不確定性為 " + bits(data.entropy_bits) + "。"));
    }
    if (data.trace.length) {
      const history = fold(output, "已問過的假設情境及回覆");
      for (const t of data.trace) {
        history.append(node("p", t.question), note(t.source + " · " + (t.amount == null ? "未取得" : t.amount + " 元") +
          " · " + t.cost + " 點 · 保留 " + (t.remaining.join("、") || "零項")));
      }
    }
    const next = data.next;
    if (next) {
      if (next.design?.mode === "joint") {
        const d = next.design;
        output.append(note("有 " + d.equivalent_questions + " 道三列題能區分全部現有算法。" +
          (d.alternatives ? "可用題庫能揭露 " + d.alternatives + " 種不同的清單外算法，本題可揭露其中 " + d.separates + " 種。"
            : "有限搜尋沒有找到可揭露的清單外算法。") + " 不代表清單已經完整。"));
      } else if (next.design) {
        const d = next.design;
        output.append(note("共 " + d.equivalent_questions + " 題的列數與候選分組相同。" +
          (d.changed ? "已改用另一組明細。" : "沿用原問題。") +
          (d.alternatives ? "本題能讓 " + d.alternatives + " 個清單外試案中的 " + d.separates + " 個算出清單內沒有的金額。" : "本次搜尋未找到相容的清單外試案。")));
      }
      output.append(node("p", next.question),
        fields([["本題成本", next.cost + " 點"], ["本題預期資訊", bits(next.immediate_bits)],
          ["含後續的預期資訊", bits(next.expected_bits)], ["預期總成本", Number(next.expected_cost.toFixed(3)) + " 點"],
          ["扣除成本後", bits(next.net_bits)]]));
      const branches = fold(output, "回覆後再看 · 試算金額與剩餘算法");
      branches.append(note("機率以取得回覆為條件。其他金額會觸發衝突，未取得則保留全部現有算法。"),
        fields(next.branches.map(b => [b.amount + " 元 · " + pct(b.probability), b.keep.join("、")])));
    }
    if (data.best_by_cost?.length) {
      const compare = fold(output, "不同列數下，哪一題最值得問？");
      compare.append(note("在有限的正整數明細裡搜尋。淨資訊包含後續可問的問題，停止的價值為零。"));
      for (const c of data.best_by_cost) {
        compare.append(node("strong", c.cost + " 列 · 淨資訊 " + bits(c.net_bits)), node("p", c.question));
      }
    }
    if (next) answer(output, next, replies);
    if (data.challenge && !data.recheck) showChallenge(data.challenge, replies);
    if (data.compatible_alternatives && (data.status === "conflict" || data.challenge?.reply?.status === "consistent")) {
      const remaining = Object.entries(data.compatible_alternatives);
      if (remaining.length) {
        const more = fold(output, "另有 " + remaining.length + " 個清單外試案仍相符 · 待查合約");
        more.append(note("請核對條款原文與適用範圍。符合金額的試案不會自動加入候選。"),
          fields(remaining.map(([k, x]) => [k + " · " + x.change, x.formula])));
      }
    }
    if (replies.length && !data.challenge?.reply) {
      button(output, "修正上一筆條款回覆", () => send(replies.slice(0, -1)));
    }
    button(output, "清空這組追問", clear);
    title.focus();
    return meter;
  }
}
