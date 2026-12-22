import { createHypothesisCanvas } from "./hypothesis-canvas.js?v=20261124-2";
import { inputComposer, inputDetail, inputLabels, inputPayload } from "./hypothesis-inputs.js";
import { createHypothesisAutomation } from "./hypothesis-automation.js";

const expandedByRevision = new Map();
const selectionByRevision = new Map();
const pendingByRevision = new Map();
const canvases = new WeakMap();
const draftsByRevision = new Map();
const modes = { followup: "延伸追問", fanout: "展開多立場", custom: "自訂立場" };
const directions = { up: "增加", down: "減少", flat: "持平", unknown: "待查" };
const suggestionActions = { ask: "可立即查證", wait: "等待公開資料", stop: "保留未決" };

export function disposeHypothesisTree(body) {
  canvases.get(body)?.destroy();
  canvases.delete(body);
}

export async function renderHypothesisTree(body, options) {
  const { report, request, node } = options;
  const key = `${report.report_id}/${report.revision}`;
  const url = `/reports/${encodeURIComponent(report.report_id)}/revisions/${report.revision}/hypothesis-tree`;
  const panel = node("section", null, "hypothesis-tree");
  const status = node("p", "正在讀取假說樹…", "form-note");
  status.setAttribute("role", "status");
  panel.append(status);
  body.append(panel);

  try {
    await pendingByRevision.get(key)?.catch(() => {});
    const { nodes } = await request(url);
    if (panel.isConnected) mountHypothesisTree(body, panel, options, nodes, key, url);
  } catch (error) {
    if (!panel.isConnected) return;
    disposeHypothesisTree(body);
    const retry = node("button", "重新載入", "button quiet");
    retry.type = "button";
    retry.addEventListener("click", () => {
      panel.remove();
      renderHypothesisTree(body, options);
    });
    status.textContent = `假說樹載入失敗。 ${error.message || error}`;
    status.classList.add("error-text");
    panel.replaceChildren(status, retry);
  }
}

function mountHypothesisTree(body, panel, { request, node, fields, evidenceLinks, enabled }, nodes, key, url) {
  const grid = node("div", null, "hypothesis-tree-grid");
  const detail = node("section", null, "hypothesis-detail");
  detail.setAttribute("aria-label", "所選節點");
  const expanded = expandedByRevision.get(key) ||
    new Set(nodes.filter(item => ["root", "stance", "fanout", "custom"].includes(item.kind)).map(item => item.id));
  expandedByRevision.set(key, expanded);
  const drafts = draftsByRevision.get(key) || new Map();
  draftsByRevision.set(key, drafts);
  const latestWithInputs = nodes.slice().reverse().find(item => item.inputs?.length);
  let selected = selectionByRevision.get(key) || latestWithInputs?.id || "root";
  if (!selectionByRevision.has(key) && latestWithInputs) {
    const byId = new Map(nodes.map(item => [item.id, item]));
    for (let item = latestWithInputs; item; item = byId.get(item.parent_id)) expanded.add(item.id);
  }

  function visibleNodes() {
    const bubbles = [];
    for (const parent of nodes) {
      for (const input of [...(parent.inputs || []), ...(drafts.get(parent.id)?.inputs || [])]) {
        bubbles.push({ id: input.id, parent_id: parent.id, kind: "input", title: input.title, input });
      }
    }
    return [...nodes, ...bubbles];
  }

  function select(id, focusForm = false) {
    selected = id;
    selectionByRevision.set(key, id);
    redraw(id);
    if (focusForm) detail.querySelector("textarea")?.focus();
  }

  const graph = createHypothesisCanvas({
    key, node, enabled, select,
    toggle(id) {
      if (expanded.has(id)) {
        expanded.delete(id);
        const byId = new Map(visibleNodes().map(item => [item.id, item]));
        for (let parent = byId.get(selected); parent; parent = byId.get(parent.parent_id)) {
          if (parent.parent_id !== id) continue;
          selected = id;
          selectionByRevision.set(key, id);
          break;
        }
      } else {
        expanded.add(id);
      }
      redraw(`toggle:${id}`);
    },
  });
  canvases.set(body, graph);
  const automation = enabled ? createHypothesisAutomation({
    request, node, fields, url, currentNode: () => nodes.find(item => item.id === selected),
    select(id) {
      const byId = new Map(nodes.map(item => [item.id, item]));
      for (let item = byId.get(id); item; item = byId.get(item.parent_id)) expanded.add(item.id);
      select(id);
      detail.querySelector("h2")?.focus({ preventScroll: true });
      detail.scrollIntoView({ block: "start" });
    },
    async syncTree(run) {
      const known = new Set(nodes.map(item => item.id));
      const groups = [run.fanout_id, ...run.branches.flatMap(branch => branch.steps.map(step => step.group_id))]
        .filter(id => id && !known.has(id));
      if (!groups.length) return;
      const { nodes: saved } = await request(url);
      if (!panel.isConnected) return;
      mergeNodes(saved);
      const byId = new Map(nodes.map(item => [item.id, item]));
      for (const id of groups) {
        for (let item = byId.get(id); item; item = byId.get(item.parent_id)) expanded.add(item.id);
      }
      redraw();
    },
  }) : null;
  grid.append(graph.element, detail);
  panel.replaceChildren(grid);
  if (automation) panel.prepend(automation.element);

  function mergeNodes(incoming) {
    const known = new Set(nodes.map(item => item.id));
    nodes.push(...incoming.filter(item => !known.has(item.id)));
  }

  function redraw(focusId = null) {
    const allNodes = visibleNodes();
    const byId = new Map(allNodes.map(item => [item.id, item]));
    if (!byId.has(selected)) selected = "root";
    graph.update(allNodes, expanded, selected, focusId);
    renderDetail(byId.get(selected), allNodes.filter(item => item.parent_id === selected), byId);
    automation?.updateControls();
  }

  function revealInput(id) {
    const byId = new Map(visibleNodes().map(item => [item.id, item]));
    for (let item = byId.get(id); item; item = byId.get(item.parent_id)) expanded.add(item.id);
    select(id);
  }

  function branchCitations(ids, byId) {
    const extra = ids.filter(id => byId.get(id)?.kind === "input");
    const references = node("div");
    references.append(evidenceLinks(ids.filter(id => !extra.includes(id))));
    for (const id of extra) {
      const link = node("button", byId.get(id).title, "button quiet");
      link.type = "button";
      link.addEventListener("click", () => revealInput(id));
      references.append(link);
    }
    return references;
  }

  function renderDetail(item, children, byId) {
    const title = node("h2", item.title);
    title.tabIndex = -1;
    detail.replaceChildren(title);
    if (item.input) {
      const back = node("button", "回到分支", "button quiet");
      back.type = "button";
      back.addEventListener("click", () => select(item.parent_id));
      detail.append(inputDetail(node, item.input), back);
      return;
    }
    if (item.stance && item.title !== item.stance) detail.append(node("p", item.stance, "small hypothesis-stance"));
    if (item.question && item.question !== item.title) detail.append(node("p", item.question, "hypothesis-question"));
    if (item.case) {
      const c = item.case;
      detail.append(fields([
        ["驅動因素", c.driver], ["成立條件", c.conditions.join("、")], ["傳導機制", c.mechanism],
        ["財務影響", `${c.financial_metric}${directions[c.direction]}。${c.scale_basis_or_gap}`],
        ["比較基準", c.baseline], ["公開查核", `${c.public_source} · ${c.observation_period} · ${c.public_metric}`],
        ["可驗證預測", c.prediction], ["推翻條件", c.falsifier], ["覆核日", c.review_by],
      ]), branchCitations(c.evidence_ids, byId));
    }
    if ((!item.case && children.length) || children.some(child => child.kind === "input")) {
      const list = node("ul", null, "hypothesis-child-links");
      for (const child of children.filter(child => !item.case || child.kind === "input")) {
        const label = child.input ? `${inputLabels[child.input.kind]} · ${child.title}` :
          item.kind === "fanout" ? `${child.stance} · ${child.title}` : child.title;
        const action = node("button", label, "button quiet");
        action.type = "button";
        action.addEventListener("click", () => {
          expanded.add(item.id);
          select(child.id);
        });
        const li = node("li");
        li.append(action);
        list.append(li);
      }
      detail.append(list);
    }
    for (const gap of item.gaps || []) detail.append(node("p", gap, "notice"));
    if (!enabled) {
      detail.append(node("p", "使用 Codex CLI 或模型 API 模式即可產生新分支。", "notice"));
      return;
    }

    const draft = drafts.get(item.id) || { inputs: [], question: "", stance: "",
      mode: item.kind === "root" ? "fanout" : "followup" };
    drafts.set(item.id, draft);
    const form = node("form", null, "hypothesis-form");
    const modeLabel = node("label", "分支方式");
    const mode = node("select");
    modeLabel.htmlFor = "hypothesis-mode";
    mode.id = "hypothesis-mode";
    for (const [value, label] of Object.entries(modes)) {
      const option = node("option", label);
      option.value = value;
      mode.append(option);
    }
    mode.value = draft.mode;
    const custom = node("div");
    const stanceLabel = node("label", "立場名稱");
    const stance = node("input");
    stance.id = "hypothesis-stance";
    stanceLabel.htmlFor = stance.id;
    stance.maxLength = 80;
    stance.placeholder = "例如：客戶延後驗收";
    stance.value = draft.stance;
    custom.append(stanceLabel, stance);
    const questionLabel = node("label", "你想檢驗什麼？");
    const question = node("textarea");
    question.id = "hypothesis-question";
    questionLabel.htmlFor = question.id;
    question.rows = 3;
    question.maxLength = 2400;
    question.value = draft.question;
    question.required = !draft.inputs.length;
    const submit = node("button", "生成分支", "button primary");
    submit.type = "submit";
    const feedback = node("p", "", "form-note");
    feedback.setAttribute("role", "status");
    function showMode() {
      custom.hidden = mode.value !== "custom";
      stance.required = !custom.hidden;
      question.placeholder = mode.value === "custom" ? "輸入你的假設，並寫出希望驗證的條件。" :
        "例如：若驗收延後一季，哪些公開指標能區分出貨延後與需求下修？";
    }
    const busy = pendingByRevision.has(key);
    submit.disabled = busy;
    feedback.textContent = busy ? "正在產生此版本的分支…" : "";
    showMode();
    mode.addEventListener("change", () => { draft.mode = mode.value; showMode(); });
    stance.addEventListener("input", () => { draft.stance = stance.value; });
    question.addEventListener("input", () => { draft.question = question.value; });
    const bubbles = inputComposer(node, draft.inputs, () => {
      expanded.add(item.id);
      question.required = !draft.inputs.length;
      const newest = draft.inputs[draft.inputs.length - 1]?.id;
      graph.update(visibleNodes(), expanded, selected, newest || null);
    });
    const suggest = node("button", "建議下一問", "button quiet");
    suggest.type = "button";
    suggest.title = "依所選分支已儲存的證據建議追問";
    const suggested = node("div", null, "hypothesis-suggestion");
    const suggestionStatus = node("p", "", "form-note");
    suggestionStatus.setAttribute("role", "status");
    function showSuggestion() {
      suggest.disabled = Boolean(draft.suggesting) || pendingByRevision.has(key);
      suggestionStatus.textContent = draft.suggesting ? "正在比較下一步的公開查核點…" : draft.suggestionError || "";
      suggestionStatus.classList.toggle("error-text", Boolean(draft.suggestionError));
      suggested.replaceChildren();
      const result = draft.suggestion;
      if (!result) return;
      suggested.append(node("h3", suggestionActions[result.action]), node("p", result.rationale));
      if (result.question) suggested.append(node("p", result.question, "hypothesis-question"));
      const details = [["待解問題", result.parent_question]];
      if (result.check) details.push(["公開查核", `${result.check.source} · ${result.check.period} · ${result.check.metric}`]);
      suggested.append(fields(details));
      if (result.expectations.length) {
        const explanations = node("ul");
        for (const item of result.expectations) {
          const li = node("li");
          li.append(node("strong", item.explanation), node("p", `預期觀察：${item.expected}`),
            node("p", `如何更新：${item.update}`));
          explanations.append(li);
        }
        suggested.append(explanations);
      }
      if (result.evidence_ids.length) suggested.append(branchCitations(result.evidence_ids, byId));
      if (result.action === "ask") {
        const use = node("button", "帶入追問", "button quiet");
        use.type = "button";
        use.addEventListener("click", () => {
          draft.mode = mode.value = "followup";
          draft.question = question.value = result.question;
          showMode();
          question.focus();
        });
        suggested.append(use);
      }
    }
    suggest.addEventListener("click", async () => {
      if (draft.suggesting || pendingByRevision.has(key)) return;
      draft.suggestionError = "";
      draft.suggestion = null;
      draft.suggesting = true;
      showSuggestion();
      try {
        const result = await request(`${url}/suggestion`, { parent_id: item.id });
        draft.suggestion = result.suggestion;
      } catch (error) {
        draft.suggestionError = error.message;
      } finally {
        draft.suggesting = false;
      }
      if (form.isConnected) showSuggestion();
      else if (panel.isConnected && selected === item.id) redraw();
    });
    showSuggestion();
    form.append(suggest, suggestionStatus, suggested, modeLabel, mode, custom, questionLabel, question, bubbles, submit, feedback);
    detail.append(form);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (pendingByRevision.has(key)) return;
      if ((!question.value.trim() && !draft.inputs.length) || (!custom.hidden && !stance.value.trim())) {
        feedback.textContent = "請加入問題或資料泡泡。自訂立場需填名稱。";
        feedback.classList.add("error-text");
        return;
      }
      const controls = [...form.elements].filter(control => !control.disabled);
      controls.forEach(control => { control.disabled = true; });
      feedback.classList.remove("error-text");
      feedback.textContent = draft.inputs.some(input => input.kind === "news") ?
        "正在讀取新聞連結並產生分支…" : "正在結合本版證據與輸入產生分支…";
      const pending = request(url, {
        parent_id: item.id, mode: mode.value, question: question.value.trim(),
        inputs: inputPayload(draft.inputs),
        ...(mode.value === "custom" ? { stance: stance.value.trim() } : {}),
      });
      pendingByRevision.set(key, pending);
      let result;
      try {
        result = await pending;
      } catch (error) {
        feedback.textContent = error.message;
        feedback.classList.add("error-text");
      } finally {
        pendingByRevision.delete(key);
        controls.forEach(control => { control.disabled = false; });
        if (form.isConnected) showSuggestion();
      }
      if (result) {
        drafts.delete(item.id);
        mergeNodes(result.nodes);
        for (let ancestor = item; ancestor; ancestor = byId.get(ancestor.parent_id)) expanded.add(ancestor.id);
        expanded.add(result.selected_id);
        selected = result.selected_id;
        selectionByRevision.set(key, selected);
      }
      if (panel.isConnected && (result || !form.isConnected)) redraw(result ? selected : null);
    });
  }
  redraw();
  automation?.refresh();
}
