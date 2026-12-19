import { recover } from "./receipt-synthesis.js?v=1";

// Revised hypotheses stay separate from the frozen proposal and paid receipts.
export async function rebuild(parent, url, ui, original, busy, prefix, meter) {
  const { node, fields, fold, button, entry, note, box, error, request, check } = ui;
  const panel = box(parent, "contrast-side");
  const content = box(panel);
  const messages = box(panel);
  const path = url + "/rebuild";

  async function run(fn) {
    busy(true);
    messages.replaceChildren();
    try { await fn(); }
    catch (e) { error(messages, e); }
    finally { busy(false); }
  }
  function independent(session, open) {
    const more = fold(content, "自由補提 · 核對另外的解釋");
    more.open = open;
    more.append(note("最多兩個整期金額算式，每行一式。試算會核對全部已取得的金額，不會修改原清單。"));
    const draft = entry(more, prefix + "draft", "自行輸入算式", "", "textarea");
    draft.rows = 2;
    const actions = box(more);
    const results = box(more);
    draft.oninput = () => results.replaceChildren();
    function show(r) {
      results.replaceChildren(note("可核對金額（元） " + r.observed.join("、")));
      if (!r.candidates.length) results.append(note("本次沒有補提算式。"));
      for (const c of r.candidates) {
        results.append(node("strong", c.formula), note(c.reason +
          (c.amounts ? " 試算（元） " + c.amounts.join("、") : "")));
      }
    }
    button(actions, "本機重算補提", () => run(async () => {
      const formulas = draft.value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      if (!formulas.length || formulas.length > 2) throw Error("請輸入一至兩個算式。");
      show(await request(path + "/check", {session, formulas}));
    }));
    if (session.context.proposal) {
      actions.append(note("本次含歷史單據，僅可在本機核對。"));
      return;
    }
    const consent = check(actions, prefix + "share", "同意將公告、欄位、原算式、假設明細與回覆金額交給設定的模型。回覆來源不會傳送。");
    button(actions, "請模型自由補提一次", () => run(async () => {
      if (!consent.checked) throw Error("請先確認同意分享本次假設情境。");
      consent.checked = false;
      show(await request(path + "/generate", {session, share_hypothetical_answers:true}));
    }));
  }
  async function refresh(followup = null) {
    const session = {...original, followup};
    const result = await request(path, session);
    meter.textContent = "已用 " + result.spent + " 點 · 剩 " + result.remaining + " 點 · 還可問 " + result.attempts_left + " 次";
    content.replaceChildren(node("h3", "重建可能的結算條款"), note(result.notice),
      note("本機檢查 " + result.examined + " 個算式，找到 " + result.distinct + " 種符合回覆的試算結果。最多列出兩種。"));
    if (result.state === "no_fit") content.append(node("strong", "未找到符合金額的算式，請再核對合約或自由補提。"));
    for (const [id,c] of Object.entries(result.suggestions)) {
      content.append(fields([[id + " · 由 " + c.origin + " 改寫", c.change], ["試算公式", c.formula]]));
    }
    if (result.next) {
      const q = result.next;
      const verify = fold(content, "區分兩個新試案 · 用 " + q.cost + " 點");
      verify.append(node("p", q.question),note("這是選用的核對，不套用原選題的資訊成本門檻。"));
      const reveal = fold(verify, "回覆後再看 · 重建試算");
      reveal.append(fields(Object.entries(q.predictions).map(([k,v]) => [k, v + " 元"])));
      const source = entry(verify, prefix + "source", "回覆依據或未取得原因");
      const amount = entry(verify, prefix + "amount", "結清金額（元）");
      amount.inputMode = "decimal";
      source.maxLength = 100;
      const submit = missing => run(async () => {
        const why = source.value.trim(), value = amount.value.trim();
        if (why.length < 2) throw Error("請填寫回覆依據或未取得原因。");
        if (missing && value) throw Error("請先清空金額。");
        if (!missing && !value) throw Error("請輸入金額，零元請填 0。");
        await refresh({key:q.key, source:why, amount:missing ? null : value});
      });
      button(verify, "核對新試案", () => submit(false));
      button(verify, "未取得新回覆 · 扣除點數", () => submit(true));
    }
    if (result.reply) {
      const r = result.reply;
      content.append(node("p", r.question), note(r.source + " · " + (r.amount == null ? "未取得" : r.amount + " 元")),
        node("strong", r.amount == null ? "未取得新金額，保留全部試案。" :
          r.fits.length ? "仍相符的試案 " + r.fits.join("、") + "，請查合約原文。" : "兩個試案都不符，請回到原文查證。"));
      button(content, "修正新試案回覆", () => run(() => refresh()));
    }
    const fits = result.reply ? result.reply.fits.length : Object.keys(result.suggestions).length;
    if (fits < 2) await recover(content, url, ui, session);
    independent(session, ["no_fit","rejected"].includes(result.state));
  }
  content.append(note("正在本機搜尋符合已知金額的條款…"));
  await run(async () => {
    try { await refresh(); }
    catch (e) { content.replaceChildren(note("重建未完成，原本的核對結果仍保留。")); throw e; }
  });
}
