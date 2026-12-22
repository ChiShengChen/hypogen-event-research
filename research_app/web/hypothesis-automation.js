// Matches MAX_ROUNDS in hypothesis_automation.py.
const MAX_ROUNDS = 3;
const runLabels = {
  running: "自動追問執行中", completed: "自動追問已完成",
  partial: "自動追問已結束，有分支失敗", failed: "自動追問失敗", interrupted: "自動追問中斷",
};
const branchLabels = {
  active: "進行中", limit: "達到設定輪數", wait: "等待披露", stop: "保留未決",
  no_hypothesis: "缺少可採用的假說", error: "分支失敗",
};
const stepLabels = {
  ...branchLabels, suggesting: "正在出題", answering: "正在生成假說", generated: "已生成後續假說",
};

export function createHypothesisAutomation({ request, node, fields, url, currentNode, select, syncTree }) {
  const endpoint = `${url}/automation`;
  const element = node("section", null, "hypothesis-automation");
  const configuration = node("details");
  configuration.append(node("summary", "自動展開多立場與追問"));
  const form = node("form", null, "automation-form");
  const parent = node("p", "", "form-note");
  const options = node("div", null, "automation-options");
  const roundLabel = node("label", "每個劇本追問輪數");
  const rounds = node("input");
  rounds.type = "number";
  rounds.min = "0";
  rounds.max = String(MAX_ROUNDS);
  rounds.step = "1";
  rounds.required = true;
  rounds.value = "1";
  roundLabel.append(rounds);
  const focusLabel = node("label", "研究重點（選填）");
  const focus = node("input");
  focus.maxLength = 2400;
  focus.placeholder = "沿用所選節點的研究目標";
  focusLabel.append(focus);
  options.append(roundLabel, focusLabel);
  const budget = node("p", "", "form-note");
  const submit = node("button", "開始自動研究", "button primary");
  submit.type = "submit";
  form.append(parent, options, budget, submit);
  configuration.append(form);
  const status = node("p", "", "form-note automation-status");
  status.setAttribute("role", "status");
  const problem = node("p", "", "form-note error-text automation-status");
  problem.setAttribute("role", "status");
  const history = node("details", null, "automation-history");
  history.hidden = true;
  const log = node("div");
  history.append(node("summary", "逐輪執行紀錄"), log);
  element.append(configuration, status, problem, history);

  let active = null;
  let starting = false;
  let currentRequest = null;
  let roundsEdited = false;
  let sequence = 0;
  let timer;

  function updateControls() {
    const selected = currentNode();
    parent.textContent = selected ? `起始節點　${selected.title}` : "請選擇假說樹的研究節點。";
    const number = rounds.valueAsNumber;
    const valid = Number.isSafeInteger(number) && number >= 0 && number <= MAX_ROUNDS;
    budget.textContent = valid ? `設為 0 輪會只展開劇本。至多 ${(1n + 8n * BigInt(number)).toString()} 次模型呼叫。` : `請輸入 0 到 ${MAX_ROUNDS} 的整數。`;
    submit.disabled = !selected || !valid || starting || active?.status === "running";
  }

  function nodeLink(label, id) {
    const button = node("button", label, "button quiet");
    button.type = "button";
    button.addEventListener("click", () => select(id));
    return button;
  }

  function roundRecord(step) {
    const entry = node("div", null, "automation-step");
    entry.append(node("strong", `第 ${step.round} 輪 · ${stepLabels[step.status]}`));
    const proposal = step.suggestion;
    if (proposal) {
      if (proposal.question) entry.append(node("p", proposal.question, "hypothesis-question"));
      entry.append(node("p", proposal.rationale, "form-note"));
      const detail = [["待解問題", proposal.parent_question]];
      if (proposal.check) {
        const { source, period, metric } = proposal.check;
        detail.push(["公開查核", `${source} · ${period} · ${metric}`]);
      }
      entry.append(fields(detail));
      if (proposal.expectations.length) {
        const list = node("ul");
        for (const observation of proposal.expectations) {
          const item = node("li");
          item.append(node("strong", observation.explanation), node("p", `預期觀察　${observation.expected}`),
            node("p", `如何更新　${observation.update}`));
          list.append(item);
        }
        entry.append(list);
      }
      if (step.citations?.length) entry.append(fields([["引文", step.citations.map(row => row.id).join("、")]]));
    }
    for (const gap of step.gaps || []) entry.append(node("p", gap, "form-note"));
    if (step.error) entry.append(node("p", step.error, "form-note error-text"));
    if (step.group_id) entry.append(nodeLink("查看這輪的假說", step.group_id));
    return entry;
  }

  function showRecord(record) {
    const expanded = new Set(Array.from(log.querySelectorAll("details[open]"), item => item.dataset.scenario));
    history.hidden = !record;
    log.replaceChildren();
    if (!record) {
      status.textContent = "";
      return;
    }
    const progress = `${record.branches.length} 個劇本 · 每個最多 ${record.settings.rounds} 輪`;
    status.textContent = record.status === "running" && !record.fanout_id ? "正在展開多立場劇本…" :
      `${runLabels[record.status]} · ${progress}`;
    if (record.error) log.append(node("p", record.error, "form-note error-text"));
    if (record.fanout_id) log.append(nodeLink("查看多立場劇本", record.fanout_id));
    for (const gap of record.gaps) log.append(node("p", gap, "form-note"));
    for (const branch of record.branches) {
      const scenario = node("details", null, "automation-scenario");
      scenario.dataset.scenario = branch.seed_id;
      scenario.open = expanded.has(branch.seed_id);
      scenario.append(node("summary", `${branch.stance} · ${branch.title} · ${branch.steps.length} 輪 · ${branchLabels[branch.status]}`));
      scenario.append(nodeLink("查看目前假說", branch.node_id));
      for (const step of branch.steps) scenario.append(roundRecord(step));
      log.append(scenario);
    }
  }

  function schedule(delay) {
    clearTimeout(timer);
    if (element.isConnected) timer = setTimeout(refresh, delay);
  }

  async function refresh() {
    if (!element.isConnected || starting) return;
    const attempt = ++sequence;
    try {
      const { automation } = await request(endpoint);
      if (attempt !== sequence || !element.isConnected) return;
      if (automation) await syncTree(automation);
      if (attempt !== sequence || !element.isConnected) return;
      if (!active && automation && !roundsEdited) rounds.value = Math.min(automation.settings.rounds, MAX_ROUNDS);
      if (active?.updated_at !== automation?.updated_at || active?.status !== automation?.status) showRecord(automation);
      active = automation;
      if (active?.run_id === currentRequest?.id) currentRequest = null;
      problem.textContent = "";
      updateControls();
      if (active?.status === "running") schedule(2000);
    } catch (error) {
      if (attempt !== sequence || !element.isConnected) return;
      problem.textContent = `讀取自動追問紀錄失敗。 ${error.message}`;
      schedule(5000);
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const selected = currentNode();
    const number = rounds.valueAsNumber;
    if (!selected || submit.disabled || !Number.isSafeInteger(number) || number < 0) return;
    const settings = { parent_id: selected.id, rounds: number, question: focus.value.trim() };
    const key = JSON.stringify(settings);
    if (currentRequest?.key !== key) {
      const bytes = crypto.getRandomValues(new Uint8Array(16));
      currentRequest = { key, id: Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("") };
    }
    ++sequence;
    starting = true;
    clearTimeout(timer);
    updateControls();
    status.textContent = "正在啟動自動研究…";
    problem.textContent = "";
    let failed = false;
    try {
      const { automation } = await request(endpoint, { ...settings, request_id: currentRequest.id });
      active = automation;
      currentRequest = null;
      showRecord(automation);
      history.open = true;
    } catch (error) {
      failed = true;
      showRecord(active);
      problem.textContent = error.message;
    } finally {
      starting = false;
      updateControls();
      schedule(failed ? 3000 : 0);
    }
  });
  rounds.addEventListener("input", () => {
    roundsEdited = true;
    updateControls();
  });
  return { element, updateControls, refresh };
}
