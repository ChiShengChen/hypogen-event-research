// A frozen note and its subsequent releases have separate URLs and cutoffs.
export function renderCoverage(parent, { entry, url, block, fold, select, input, hint, button, request, perform }) {
  const memo = entry.memo;
  const periods = memo.scenarios.filter(x => x.scenario === "基準");
  if (!periods.length) return;
  const path = url + "/coverage";
  const demo = memo.issuer === "ASML" && Date.parse(memo.as_of) === Date.parse("2024-10-15T23:59:59Z");
  const pane = fold(parent, "跨季追蹤 · 檢驗原估與修正");
  pane.classList.add("cv-pane");
  const bar = block(pane, "fieldset", "an-box");
  const line = block(bar, "div", "an-row");
  const mode = select(line, "追蹤模式", {live:"實際追蹤", historical_replay:"歷史回放", ...(demo ? {example:"ASML 雙季示範"} : {})});
  const stage = select(line, "回放時點", {
    "2024-10-15T23:59:59Z":"原稿 · 2024 Q3",
    "2025-01-29T23:59:59Z":"首次更新 · 2024 Q4",
    "2025-04-16T23:59:59Z":"再次核對 · 2025 Q1"
  });
  const cutoff = input(line, "截至日期（UTC，可留空）", "date");
  button(line, "更新追蹤", load);
  const help = hint(bar, "");
  const actions = block(bar, "div", "cv-actions");
  const controls = block(pane, "div");
  const result = block(pane, "div");
  let initialized = false;

  function describe() {
    const example = mode.value === "example";
    stage.parentElement.hidden = !example;
    cutoff.parentElement.hidden = example;
    help.textContent = {
      example:"依公告日末分步揭露，示範與正式紀錄分開。可切換時點核對每次修正時看得到的資料。",
      historical_replay:"以公告與取得時間重建歷史。事後匯入的公告只算回放。匯入前可登記一批數字條件。",
      live:"計入原稿建立後公布且已匯入的財報。匯入新公告時自動重算，同一公司與口徑的稿件共用後續公告。"
    }[mode.value];
  }

  function link(target, text, href, file) {
    const a = block(target, "a", "button quiet", text);
    a.href = href;
    if (file) a.download = file;
    else { a.target = "_blank"; a.rel = "noopener noreferrer"; }
  }

  function configure(data) {
    controls.replaceChildren();
    if (mode.value === "example") return;
    const history = fold(controls,"同公司歷次研報");
    history.ontoggle = () => {
      if (!history.open || history.dataset.ready) return;
      perform(async () => {
        const query = new URLSearchParams({mode:data.mode,as_of:data.cutoff});
        const { notes, total } = await request(path+"/history?"+query);
        history.dataset.ready="1";
        hint(history,"符合本次口徑與時間的稿件共 "+total+" 份，最多列出最近 50 份。");
        for (const item of notes) {
          const label = item.start.slice(0,10)+" · 第 "+item.revision+" 版 · "+item.headline+" · "+item.memo_id.slice(0,7);
          if (item.memo_id === entry.memo_id) block(history,"p","","目前稿件　"+label);
          else {
            const href = "/reports/"+encodeURIComponent(item.report_id)+"/revisions/"+item.revision+
              "/analyst-notes/"+encodeURIComponent(item.memo_id)+"/coverage/exports/html?"+query;
            const a = block(history,"a","cv-previous",label);
            a.href = href;
            a.target = "_blank";
            a.rel = "noopener noreferrer";
          }
        }
      });
    };
    if (cutoff.value) return;
    if (data.mode === "live" && periods.every(x => x.period < data.start.slice(0,10))) {
      hint(controls,"建立原稿時，這些財季都已結束。只能核對建稿後發布的公告。要重看較早的實績，請切到歷史回放或示範。");
    }
    const openPeriods = periods.filter(x => data.mode !== "live" || x.period > data.cutoff.slice(0,10));
    if (openPeriods.length && !data.registered && !data.summary.reported) {
      const plan = fold(controls, "登記假說的查核條件");
      hint(plan, "每份稿件每種模式可登記一批條件，登記後不可覆寫。此處登記一項，多項可透過 API 一次提交。");
      const grid = block(plan, "fieldset", "an-box cv-grid");
      const angle = select(grid, "對應假說", Object.fromEntries(memo.angles.map((x,i) => [i+1,(i+1)+" · "+x.title])));
      const period = select(grid, "查核季度", Object.fromEntries(openPeriods.map(x => [x.period,x.period])));
      const metric = select(grid, "檢查指標", {revenue:"營收",gross_margin_pct:"毛利率（%）",gross_profit:"毛利",net_income:"淨利",
        net_bookings:"淨新增訂單",operating_income:"營業利益",diluted_eps:"稀釋 EPS"});
      const op = select(grid, "比較方向", {gt:"大於",lt:"小於"});
      const threshold = input(grid, "數值門檻", "text");
      const effect = select(grid, "達標時的意義", {challenge:"反證訊號",support:"支持訊號"});
      hint(plan, "金額請用 "+memo.scenarios[0].currency+" 原幣單位。毛利率 50% 請填 50。命中單一條件仍須覆核完整假說。");
      button(plan, "保存查核條件", async () => {
        if (!/^-?\d+(\.\d+)?$/.test(threshold.value.trim())) throw Error("請填寫完整數值，不含逗點與單位。");
        await request(path+"/checks",{mode:mode.value,signals:[{angle:Number(angle.value),period_end:period.value,
          metric:metric.value,op:op.value,threshold:threshold.value.trim(),implication:effect.value}]});
        await load();
      });
    }
    const form = fold(controls, "匯入下一份財報");
    hint(form, "請從原始公告轉錄合併單季數字，填入公告網址和表格位置。每季只接受一份紀錄，保存後不能覆寫。請先核對單位、時間和公司名稱。");
    const fields = block(form, "fieldset", "an-box");
    const file = input(fields, "讀取單季 JSON 檔", "file");
    file.accept = ".json,application/json";
    const label = block(fields,"label","","公告資料");
    const source = block(label,"textarea","cv-json");
    source.spellcheck = false;
    source.value = JSON.stringify({issuer:memo.issuer,period_end:data.periods.find(x=>x.status!=="reported")?.period_end || periods[0].period,
      duration:"quarter",scope:"consolidated",currency:data.currency,basis:data.basis,scale:"millions",
      source_url:"",locator:"",published_at:"",obtained_at:"",actual:{revenue:"",gross_margin_pct:""}},null,2);
    file.onchange = () => perform(async () => {
      if (!file.files.length) return;
      if (file.files[0].size > 65536) throw Error("請選擇單季資料檔，限 64 KB。");
      source.value = await file.files[0].text();
    });
    hint(fields,"millions 代表百萬原幣，units 代表原幣。時間請填完整 ISO 8601，含時區。可另附 guidance，包含 period_end、revenue 與 gross_margin_pct 的上下界。");
    button(fields, "確認匯入並重算", async () => {
      let release;
      try { release=JSON.parse(source.value); } catch { throw Error("請檢查公告 JSON 格式。"); }
      await request(path+"/releases",{mode:mode.value,release});
      await load();
    });
  }

  async function load() {
    initialized = true;
    describe();
    result.replaceChildren();
    controls.replaceChildren();
    actions.replaceChildren();
    const params = new URLSearchParams({mode:mode.value});
    if (mode.value==="example") params.set("as_of",stage.value);
    else if (cutoff.value && cutoff.value !== new Date().toISOString().slice(0,10)) params.set("as_of",cutoff.value+"T23:59:59Z");
    const data = await request(path+"?"+params);
    if (!pane.isConnected) return;
    params.set("as_of",data.cutoff);
    const href = path+"/exports/html?"+params;
    const name="Hypogen-Coverage-"+data.snapshot_id.slice(0,12);
    link(actions,"開啟追蹤報告",href);
    link(actions,"下載追蹤 HTML",href,name+".html");
    link(actions,"下載追蹤資料",path+"?"+params,name+".json");
    configure(data);
    const frame=block(result,"iframe","an-paper cv-paper");
    frame.title="跨季追蹤報告";
    frame.setAttribute("sandbox","allow-same-origin allow-popups allow-popups-to-escape-sandbox");
    frame.onload=()=>{
      const main=frame.contentDocument?.querySelector("main");
      if (main) new ResizeObserver(()=>{frame.style.height=Math.ceil(main.getBoundingClientRect().height+3)+"px";}).observe(main);
    };
    frame.src=href;
  }
  mode.onchange = () => {cutoff.value=""; perform(load);};
  stage.onchange = () => perform(load);
  cutoff.onchange = () => perform(load);
  pane.ontoggle = () => { if (pane.open && !initialized) perform(load); };
  describe();
}
