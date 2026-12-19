// A worksheet never populates an observation or edits the registered question.
export function worksheet(parent, pool, url, { request, node, fields, fold, button, error, note, box, status, entry, check }) {
  const spec = pool.settlement;
  const monthly = ["monthly", "interval", "peak", "energy"].includes(spec.rule);
  const retail = ["brand", "store"].includes(spec.rule);
  const series = spec.rule === "interval" ? ["load", "supply"] : ["usage", "rates"];
  const form = fold(parent, "用兩期明細試算 · " + spec.title);
  form.append(node("p", spec.row),
    note("明細只送到本工作台試算，不交給模型、不寫入查證。重新整理會清空輸入。請使用匿名代號。"));
  if (spec.rule === "interval") form.append(note("每 " + spec.terms.minutes +
    " 分鐘一筆，整個月由早到晚排列，以空格或換行分隔。僅支援每日固定時段數。"));
  if (spec.rule === "energy") form.append(note("度數和費率按相同時段順序輸入，以空格或換行分隔。"));
  if (spec.rule === "peak") form.append(note("每月從電表取得最高的 " + spec.terms.minutes + " 分鐘平均功率。"));
  if (retail) form.append(note("本期試行組退貨期限為 " + spec.terms.return_days + " 天。請分別核對各期及各組實際期限。"));
  if (spec.rule === "individual") form.append(note("按實際收件日算起，超過 " + spec.terms.days + " 天才算逾期。"));
  const controls = box(form, null, "fieldset");
  const grid = box(controls, "unified-grid");
  const result = status(form);
  let serial = 0;
  function column(side, title) {
    const pane = box(grid, "unified-card");
    const rows = new Map();
    pane.append(node("strong", title));
    const list = box(pane);
    function add() {
      const row = box(list, "unified-settings");
      const key = ++serial;
      const inputs = {};
      const columns = { id: monthly ? "計費月（YYYY-MM）" : retail ? "櫃位代號" : "明細代號", ...spec.fields };
      for (const [name, label] of Object.entries(columns)) {
        const choices = name === "group" ? { "": "請選擇", trial: "試行", control: "照舊" } :
          ["closed", "settled", "released"].includes(name) ? { "": "請確認", yes: "是", no: "否" } : null;
        const type = series.includes(name) ? "textarea" : "text";
        const input = entry(row, "settlement-" + side + "-" + key + "-" + name, label, "", type, choices);
        input.required = true;
        if (type === "textarea") input.rows = 3;
        if (!choices && type === "text" && !["id", "receipt"].includes(name)) input.inputMode = "decimal";
        inputs[name] = input;
      }
      rows.set(key, inputs);
      const remove = node("button", "移除此列", "button");
      remove.type = "button";
      remove.onclick = () => {
        rows.delete(key);
        row.remove();
        controls.dispatchEvent(new Event("input"));
      };
      row.append(remove);
      return inputs.id;
    }
    add();
    if (retail) add();
    const more = node("button", "新增一列", "button");
    more.type = "button";
    more.onclick = () => {
      add().focus();
      controls.dispatchEvent(new Event("input"));
    };
    pane.append(more);
    return () => {
      if (!rows.size) throw Error(title + "至少需要一列。");
      return Array.from(rows.values(), inputs => Object.fromEntries(
        Object.entries(inputs).map(([k, el]) => [k, el.value.trim()])));
    };
  }
  const current = column("current", "本期"), baseline = column("baseline", "基準期");
  const complete = check(controls, "settlement-complete", "已核對兩期完整且可比，零值與未發生項目均已列入");
  controls.oninput = e => {
    if (e.target !== complete) complete.checked = false;
    result.replaceChildren();
  };
  button(controls, "計算本期與基準差額", async () => {
    try {
      const missing = controls.querySelector(":invalid");
      if (missing) { missing.reportValidity(); return; }
      if (!complete.checked) throw Error("請先核對兩期資料完整且可比。");
      const payload = { formula_id: pool.formula_id, current: current(), baseline: baseline(), complete: true };
      controls.disabled = true;
      result.replaceChildren(note("正在核對明細…"));
      const data = await request(url + "/settlement/compute", payload);
      const sign = { upper: "正差額", lower: "負差額", tie: "差額為零，未分出方向" }[data.direction];
      const unit = data.unit === "百分點" ? "%" : " " + data.unit;
      const title = retail ? "兩組每櫃差額" : "計算值";
      result.replaceChildren(node("h3", sign + " · " + data.delta + " " + data.unit),
        fields([["本期" + title, data.current.value + unit], ["基準期" + title, data.baseline.value + unit]]));
      const comparison = data.comparison;
      const effects = { opposite: "方向相反", missed: "簡化算法漏掉變化", vanished: "按條款重算後差額為零",
        same_sign: "方向相同，仍須核對口徑" };
      const diagnostic = box(result, "contrast-side");
      diagnostic.append(node("strong", effects[comparison.effect]),
        fields([["簡化算法", comparison.label], ["簡化後差額", comparison.delta + " " + comparison.unit],
          ["按條款計算", data.delta + " " + data.unit]]),
        note("使用相同明細，只比較方向。兩種算法的差額不能直接相減。"));
      const detail = fold(result, "查看分項與分母");
      for (const [label, x] of [["本期", data.current], ["基準期", data.baseline]]) {
        detail.append(node("strong", label), fields(Object.entries(x.parts)));
      }
      result.append(note(data.notice));
    } catch (e) { error(result, e); }
    finally { controls.disabled = false; }
  });
}
