// All formulas, quotes, values and diagnostics are rendered as text.
const kinds = { row: "逐列輸入", shared: "兩期共用", literal: "原文常數" };
const outcomes = {
  missed: "對照相同，主指標不同",
  opposite: "兩項變化方向相反",
  vanished: "對照改變，主指標不變",
  magnitude: "同單位、同方向，變化幅度不同",
  unresolved: "有限搜尋尚未找到差異",
};

export function compilerControls(control, section, { fold, note, entry, generate }) {
  const panel = fold(control, "從事件建立算式 · 檢查單位與反例");
  panel.append(note("由模型提出一個主指標和一個簡化對照，再於本機檢查引句、單位、分母及彙總順序。只傳事件、公司和期間。"),
    note("反例使用合成明細，只檢查算式在指定限制下是否出現差異。請核對尚未寫入的業務條件。"));
  generate(panel, "請模型提出算式 · 一次呼叫", "/compiler", () => ({}));
  const manual = fold(panel, "貼入或編修提案 · 不呼叫模型");
  manual.append(note("貼入完整的 program JSON。可從已編譯的提案載入副本，修訂後另存，不會覆蓋原紀錄。"));
  const edit = entry(manual, "program", "提案 JSON", "", "textarea");
  edit.rows = 12;
  edit.spellcheck = false;
  const help = fold(manual, "可用的欄位與運算");
  help.append(note("variables 以 A 到 F 表示數值。row 逐列填寫，shared 在兩期固定，literal 由原文引句取值。constraints 支援 le（不大於）與 requires（左值為正時右值也要為正）。"),
    note("SUM 合計、MEAN 平均、PEAK 峰值、POS 取正部、MIN 與 MAX 取兩值中較小或較大者。GT(A,B,C) 在 A 大於 B 時取 C，否則取零。GE 包含相等。"),
    note("先彙總再相除，例如 SUM(A)*D/SUM(C)。比值以小數表示。不能直接輸入數字常數。"));
  generate(manual, "編譯手動提案", "/compiler/manual", () => {
    try {
      const p = JSON.parse(edit.value);
      if (p && typeof p === "object" && !Array.isArray(p)) return p;
    } catch { /* show a short, local error */ }
    throw Error("請貼入完整的單一提案 JSON 物件。");
  });
  return p => {
    section.open = panel.open = manual.open = true;
    if (!edit.value.trim() || edit.value === edit.defaultValue) {
      edit.defaultValue = edit.value = JSON.stringify(p, null, 2);
    } else {
      // Do not overwrite an unsaved draft.
      edit.setCustomValidity("已有編輯中的內容。請先另存或清空後再載入。");
      edit.oninput = () => edit.setCustomValidity("");
      edit.reportValidity();
    }
    edit.focus();
  };
}

export function showCompiler(item, pool, editProgram, { node, fields, note, fold, box }) {
  const c = pool.compiler;
  item.append(note(pool.suggestion.reason));
  if (!c) return;
  const p = c.program, test = c.stress;
  const main = box(item, "contrast-side");
  main.append(node("strong", p.title), fields([
    ["每列單位", p.grain], ["主算式", p.formula + "（" + p.unit + "）"],
    ["對照算法", p.proxy + "（" + c.proxy_unit + "）"], ["對照含義", p.proxy_label], ["可能的誤判", p.risk],
  ]));
  const definitions = fold(item, "欄位、原文與限制");
  definitions.open = true;
  definitions.append(fields(p.variables.map(v => {
    const q = c.evidence.find(e => e.symbol === v.symbol);
    const value = q.value == null ? "" : " = " + q.value;
    return [v.symbol + " · " + v.label, kinds[v.kind] + value + "（" + v.unit + "） · 「" + q.quote + "」"];
  })));
  for (const proof of c.period_evidence || []) {
    definitions.append(note((proof.field === "window" ? "結算期間" : "比較基準") + " · " +
      proof.before + " → " + proof.after + "，依據「" + proof.quote + "」。請確認公司採用日曆季。"));
  }
  for (const constraint of p.constraints) {
    const a = constraint.left, b = constraint.right;
    definitions.append(note(constraint.op === "le" ? a + " ≤ " + b : a + " 為正時，" + b + " 也須為正。"));
  }
  const example = fold(item, "合成檢查 · " + outcomes[test.status]);
  example.open = true;
  example.append(note("測試了 " + test.tested + " 組可計算的合成明細。沒有找到差異時，仍不能推論兩式等價。"));
  if (test.exchanged) {
    const label = p.variables.find(v => v.symbol === test.exchanged).label;
    example.append(note("各欄合計相同。只交換兩列的「" + label + "」，對照值不變，主算式的結果卻改變了。"));
  }
  if (test.current) {
    const values = rows => rows.map(row => Object.entries(row).map(([k, v]) => k + "=" + v).join(" · ")).join("\n");
    example.append(fields([
      ["基準明細", values(test.baseline.rows)], ["本期明細", values(test.current.rows)],
      ["主算式", test.baseline.primary + " → " + test.current.primary + " " + p.unit],
      ["對照算法", test.baseline.proxy + " → " + test.current.proxy + " " + c.proxy_unit],
    ]), note("這些是算術反例。請在下方試算核對，勿當作已發生的業績。"));
  }
  const edit = node("button", "載入副本編修", "button");
  edit.type = "button";
  edit.onclick = () => editProgram(p);
  item.append(edit);
}
