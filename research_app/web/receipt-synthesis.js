// These local comparisons never create a paid query or call a model.
const labels = { local: "原重建", scope: "改變結算方式", grammar: "從欄位推導",
  clause: "組合計價條件", splice: "重組原式片段" };

function display(parent, ui, result) {
  const { node, fields, fold, note } = ui;
  parent.replaceChildren(node("strong", "自主假說生成 · 本機試算"),
    note("檢查 " + result.programs + " 個生成算式，含保留提案共找到 " +
      result.distinct + " 種試算結果。" + (result.capped ? "已達搜尋或保留上限。" : "")),
    note(result.notice));
  if (result.ranking) {
    const r = result.ranking;
    const audit = fold(parent, "查看首選依據與原版結果");
    audit.append(note("新搜尋增加 " + r.additional + " 種不同的試算結果。排序使用過去合成公告學到的權重，分數無法解讀為正確機率。"));
    if (r.reason) audit.append(note(r.reason));
    if (r.previous.length) {
      audit.append(fields(r.previous.map((f,i) => ["原版假說 " + (i+1), f])));
    } else audit.append(note("原版沒有找到符合金額的假說。"));
  }
  if (!result.proposals.length) {
    parent.append(node("p", "目前找不到相符假說。請核對欄位、金額及有無未列的計價條件。"));
    return;
  }
  for (const [i, item] of result.proposals.entries()) {
    parent.append(node("p", (i ? "第二選擇" : "首選假說") + " · " + labels[item.origin]),
      node("strong", item.explanation),
      fields([["試算公式", item.formula], ["各批試算（元）", item.amounts.join("、")]]));
  }
  if (result.example) {
    const x = result.example;
    const pair = fold(parent, "什麼情況能區分這兩個假說？");
    const rows = x.rows.map(row => Object.entries(row).map(([k, v]) => k + "=" + v).join("、"));
    pair.append(note("以下為合成明細，僅展示算式差異，沒有取得實際回覆或另扣點。"),
      fields([["假設明細", rows.join(" / ")], ["假說 1", x.amounts[0] + " 元"], ["假說 2", x.amounts[1] + " 元"]]));
  }
}

export async function recover(parent, url, ui, session) {
  const card = ui.box(parent, "contrast-side");
  card.append(ui.note("正在依已取得的金額推導相容假說…"));
  try {
    const result = await ui.request(url + "/synthesize?strategy=composition", { session });
    display(card, ui, result);
  } catch (e) { ui.error(card, e); }
}

export function fromBills(form, url, ui, busy, readRows) {
  const { fold, entry, button, note, status, request, error } = ui;
  const panel = fold(form, "自主假說生成 · 不需要原算式");
  panel.append(note("只用本版公告的欄位與已知結清金額推導。每批明細須完整、適用同一條款。資料只交給本機工作台，不會送往模型或寫入報告。"));
  const columns = entry(panel, "receipt-infer-columns", "公告欄名與單位 · 每行一欄，依序為 A 到 F", "", "textarea");
  columns.rows = 3;
  columns.placeholder = "調機補貼,元\n趕工補貼,元";
  const rows = entry(panel, "receipt-infer-rows", "逐列明細 · 匿名單號、A、B 等欄位數值", "", "textarea");
  rows.rows = 4;
  rows.placeholder = "R1,1,2\nR1,3,2";
  const amounts = entry(panel, "receipt-infer-amounts", "每批結清總額 · 匿名單號、金額（元）", "", "textarea");
  amounts.rows = 2;
  amounts.placeholder = "R1,3";
  panel.append(note("每行以逗號或定位鍵分隔。欄名須逐字出現在公告中。相同單號的列合併為一期，請勿使用千分位。"));
  const actions = ui.box(panel);
  const feedback = status(panel);
  for (const el of [columns, rows, amounts]) {
    el.spellcheck = false;
    el.oninput = () => feedback.replaceChildren();
  }
  function pairs(el, title) {
    return el.value.split(/\r?\n/).filter(s => s.trim()).map((line, i) => {
      const parts = line.split(/[，,\t]/).map(s => s.trim());
      if (parts.length !== 2 || parts.some(v => !v)) throw Error(title + "第 " + (i+1) + " 行需填兩項。");
      return parts;
    });
  }
  button(actions, "從明細推導假說", async () => {
    busy(true);
    try {
      const names = pairs(columns, "欄位");
      if (!names.length || names.length > 6) throw Error("請輸入一至六個欄位。");
      const fields = names.map(([label, unit], i) => ({ symbol: "ABCDEF"[i], label, unit }));
      const entries = pairs(amounts, "總額");
      const totals = new Map(entries);
      const bills = readRows(rows.value, fields);
      if (entries.length !== totals.size || totals.size !== bills.length || bills.some(b => !totals.has(b.id))) {
        throw Error("每個明細單號須恰好對應一筆結清總額。");
      }
      for (const b of bills) b.amount = totals.get(b.id);
      feedback.replaceChildren(note("正在比較逐列與整期算法…"));
      display(feedback, ui, await request(url + "/synthesize?strategy=composition", { fields, bills }));
    } catch (e) { error(feedback, e); }
    finally { busy(false); }
  });
  button(actions, "清空推導資料", () => {
    columns.value = rows.value = amounts.value = "";
    feedback.replaceChildren();
  });
}
