const stance = { bull: "多方", base: "基準", bear: "空方", wait: "觀望" };
const labels = { support: "支持", contradict: "反駁", unknown: "資料不足" };
const reasons = {
  no_candidates: "沒有可查核的假說。請先補充有效引文並生成假說。",
  budget: "剩餘預算不足以查核下一題。",
  exhausted: "所有啟用的問題都已查核。",
  no_positive_value: "在設定的規劃步數內，沒有問題的預期收益高於成本。",
};
const num = v => Number(v.toFixed(5)).toString();
const pct = v => (100 * v).toFixed(1) + "%";

function network(data, alias, node) {
  const area = node("div", null, "joint-map");
  const ids = data.plan.instruments.map(q => q.id);
  const svg = (name, attrs) => {
    const el = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    return el;
  };
  const plot = svg("svg", { viewBox: "0 0 420 420", role: "img", "aria-label": "假說依賴與目前機率。線條說明列於圖下。" });
  const pos = new Map(ids.map((id, i) => {
    const angle = 2 * Math.PI * i / ids.length - Math.PI / 2;
    const radius = ids.length === 1 ? 0 : 162;
    return [id, [210 + radius * Math.cos(angle), 210 + radius * Math.sin(angle)]];
  }));
  function edge(a, b, color, dashed) {
    const [x, y] = pos.get(a), [u, v] = pos.get(b);
    const dist = Math.hypot(u - x, v - y);
    const dx = (u - x) / dist, dy = (v - y) / dist;
    const ex = u - 34 * dx, ey = v - 34 * dy;
    plot.append(svg("line", { x1: x + 33 * dx, y1: y + 33 * dy, x2: ex, y2: ey, stroke: color,
      "stroke-width": dashed ? 1.2 : 2.8, "stroke-dasharray": dashed ? "4 5" : "none" }));
    if (!dashed) {
      const points = [[ex, ey], [ex-11*dx+5*dy,ey-11*dy-5*dx],[ex-11*dx-5*dy,ey-11*dy+5*dx]];
      plot.append(svg("polygon", { points: points.map(xy => xy.join(",")).join(" "), fill: color }));
    }
  }
  for (const e of data.overlaps) if (e.overlap >= .5) edge(e.left,e.right,"#adc2bb",true);
  for (const e of data.plan.edges) edge(e.parent,e.child,e.odds_ratio > 1 ? "#14654c" : e.odds_ratio < 1 ? "#af4921" : "#697773",false);
  for (const [id,[x,y]] of pos) {
    const chosen = data.stop.selected_ids.includes(id);
    const g = svg("g",{transform: `translate(${x} ${y})`});
    const circle = svg("circle",{r:32,fill:chosen ? "#164f3c" : "white",stroke:id===data.next_id ? "#d19227" : "#87a69a",
      "stroke-width":id===data.next_id ? 4 : 1});
    const title = svg("title", {});
    title.textContent=alias(id,true);
    g.append(title,circle);
    for (const [yOffset, text] of [[-4,alias(id)], [14,pct(data.posterior[id])]]) {
      const t = svg("text", { x:0,y:yOffset,"text-anchor":"middle","font-size":13,"font-weight":650,fill:chosen?"white":"#173c30" });
      t.textContent=text;
      g.append(t);
    }
    plot.append(g);
  }
  area.append(plot);
  return area;
}

export function renderJoint(body, {report, node, request, fields, loadReport}) {
  const base = `/reports/${encodeURIComponent(report.report_id)}/revisions/${report.revision}/joint`;
  const panel = node("section",null,"joint");
  const status = node("p","正在計算聯合決策…","form-note");
  status.setAttribute("role","status");
  const view = node("div");
  panel.append(status,view);
  body.append(panel);
  let busy = false;

  function button(label, fn, style="quiet") {
    const b = node("button",label,"button "+style);
    b.type="button";
    b.addEventListener("click",fn);
    return b;
  }
  function details(title, open=false) {
    const box = node("details",null,"item");
    box.append(node("summary",title));
    box.open=open;
    return box;
  }
  function option(value,label) {
    const o = node("option",label);
    o.value=value;
    return o;
  }
  async function load(suffix="", payload) {
    if (busy) return;
    busy=true;
    view.inert=true;
    status.classList.remove("error-text");
    status.textContent="計算中…";
    try {
      const data=await request(base+suffix,payload);
      if (panel.isConnected) {
        if (suffix === "/regenerate") return await loadReport(data.report_id, data.revision);
        draw(data);
        status.textContent=payload ? "已另存決策 v"+data.version+"，原始報告不變。" : "";
      }
    } catch (error) {
      status.classList.add("error-text");
      status.textContent=error.message;
      status.append(button("重新載入",()=>load()));
      status.scrollIntoView({block:"nearest"});
    } finally {
      busy=false;
      view.inert=false;
    }
  }

  function draw(data) {
    const index = new Map(data.cards.map((c,i)=>[c.id,{...c,label:"H"+(i+1)}]));
    const alias = (id,long=false)=>{
      const c=index.get(id);
      return long ? `${c.label} · ${stance[c.stance] || c.stance} · ${c.title || c.prediction.slice(0,44)}` : c.label;
    };
    const names = ids => ids.length ? ids.map(id=>alias(id)).join("、") : "保留判斷";
    const older = data.version < (data.history.at(-1)?.version || 0);
    const bar = node("div",null,"joint-bar");
    bar.append(node("h2","聯合假說決策"),node("span",data.version ? `方案 ${data.session} · v${data.version}` : "預設試算","badge"));
    if (data.history.length) {
      const versions=node("select");
      versions.setAttribute("aria-label","回看歷次決策");
      for (const h of data.history.slice().reverse()) versions.append(option(h.version,`v${h.version} · 方案 ${h.session} · ${new Date(h.recorded_at).toLocaleString()}`));
      versions.value=data.version;
      versions.addEventListener("change",()=>load("?version="+versions.value));
      bar.append(versions);
    }
    bar.append(button("下載決策 JSON",()=>{
      const link=node("a");
      link.download=`joint-${report.report_id}-r${report.revision}-v${data.version}.json`;
      link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
      link.click();
      setTimeout(()=>URL.revokeObjectURL(link.href),1000);
    }));
    view.replaceChildren(bar,node("p","機率來自你設定的先驗、依賴與觀察。多個劇本可以同時成立。預設值只供試算，未用市場資料校準。","form-note"));
    if (!data.cards.length) {
      view.append(node("p",reasons.no_candidates,"notice"));
      return;
    }
    if (older) view.append(node("p","歷史決策僅供查閱。要繼續查核，請切回最新版本。","notice"));
    const grid=node("div",null,"joint-grid");
    const left=node("section",null,"item"), right=node("section",null,"item");
    grid.append(left,right);
    const summary=node("div",null,"joint-stats");
    for (const [key,val] of [["現在選擇",names(data.stop.selected_ids)],["現在停止的效用",num(data.stop.utility)],
        ["已花／預算",num(data.spent)+" / "+num(data.plan.budget)],["已比較組合",data.evaluated_sets]]) {
      const cell=node("div");
      cell.append(node("span",key,"small"),node("h3",val));
      summary.append(cell);
    }
    view.append(summary,grid);
    left.append(node("h3","依賴網路"),network(data,alias,node),
      node("p","深綠節點為目前選擇，金框是下一題。綠箭頭提高勝算，橘箭頭降低勝算。灰虛線代表引文重疊至少一半，不傳遞機率。","small"));
    if (!data.plan.edges.length) left.append(node("p","目前各假說先驗獨立。可在下方「設定」新增有向依賴。","form-note"));
    for (const e of data.plan.edges) left.append(node("p",`${alias(e.parent)} → ${alias(e.child)}　勝算 × ${e.odds_ratio}`,"small"));

    const q=data.questions.find(row=>row.id===data.next_id);
    let recordButton;
    if (!q) {
      right.append(node("h3","停止追問"),node("p",reasons[data.reason],"notice"));
      if (data.can_regenerate && !older) {
        right.append(node("p","所有合格候選已記錄反證。沿用原始證據，保留舊版，另建新稿。","small"),
          button("重新生成假說（呼叫模型一次）",()=>load("/regenerate",{token:data.token})));
      }
    } else {
      const c=index.get(q.id);
      right.append(node("span","下一個查核點 · "+alias(q.id),"section-kicker"),node("h3",c.prediction),
        fields([["反駁條件",c.invalidation],["查核方式",c.public_check || c.condition],
          ["查核成本",num(q.cost)],["單步淨值",num(q.one_step_net)],
          ...(data.plan.depth===2 ? [["兩步淨值",num(q.net)]] : [])]));
      if (q.changed_ids?.length) {
        right.append(node("p","支持和反駁會改變以下假說的入選結果　"+names(q.changed_ids),"small"));
      }
      for (const branch of q.outcomes) {
        const next=branch.next_id ? "，再查 "+alias(branch.next_id) : "";
        right.append(node("p",`${labels[branch.outcome]} · ${pct(branch.probability)}　→　${names(branch.selected_ids)}${next}`,"small"));
      }
      if (!older) {
        const form=node("form",null,"joint-form");
        const outcome=node("select"), source=node("input"), note=node("textarea");
        outcome.append(option("","選擇查核結果"));
        for (const branch of q.outcomes) outcome.append(option(branch.outcome,labels[branch.outcome]));
        outcome.required=source.required=note.required=true;
        source.maxLength=500;
        note.maxLength=1500;
        source.placeholder="唯一的觀察識別碼或文件段落";
        note.placeholder="記錄查核依據。模擬時請加註「假設」。";
        for (const [title,input] of [["查核結果",outcome],["來源",source],["摘要",note]]) {
          const label=node("label",title); label.append(input); form.append(label);
        }
        recordButton=node("button","記錄結果並重新選擇","button primary");
        recordButton.type="submit";
        form.append(node("p","只記入本方案。資料不足仍扣成本，機率不變。","small"),recordButton);
        form.addEventListener("submit",e=>{
          e.preventDefault();
          if (!recordButton.disabled) load("/observe",{token:data.token,observation:{id:q.id,outcome:outcome.value,source:source.value,note:note.value}});
        });
        right.append(form);
      }
    }
    const ledger=details("全部假說與機率變化",true);
    for (const [id,c] of index) {
      const included=id in data.posterior;
      const delta=included ? pct(data.prior[id])+" → "+pct(data.posterior[id]) : "本方案未啟用";
      const row=details(alias(id,true)+"　"+delta+(data.stop.selected_ids.includes(id) ? "　✓ 已選" : ""));
      row.append(fields([["條件",c.condition],["機制",c.mechanism],["預測",c.prediction],["反駁",c.invalidation],["來源",c.evidence_ids.join("、")],
        ["延伸自",index.has(c.ancestor)?alias(c.ancestor):null],["欄位完整度",pct(c.quality)]]));
      ledger.append(row);
    }
    const comparison=details("所有候選問題的預期淨值");
    for (const row of data.questions) comparison.append(node("p",`${alias(row.id,true)}　·　${row.affordable ? num(row.net) : "超過預算"}`));
    view.append(ledger,comparison);
    if (data.inactive.length) view.append(node("p",`另有 ${data.inactive.length} 張未啟用，可在設定中換選。`,"notice"));
    if (!older) {
      const editor=details("設定先驗、查核成本與依賴網路");
      const form=node("form",null,"joint-form");
      const dirty=node("p","","form-note");
      function changed() {
        dirty.textContent="設定尚未套用。請另存新方案或重載原方案。";
        if (recordButton) recordButton.disabled=true;
      }
      form.addEventListener("input",changed);
      const number=(title,val,min=0,max=100,step="any")=>{
        const input=node("input"); input.type="number";input.value=val;input.min=min;input.max=max;input.step=step;input.required=true;
        const label=node("label",title); label.append(input);
        return {input,label};
      };
      const settings=node("div",null,"joint-params");
      const controls={};
      for(const [key,label,min,max,step] of [["size","選擇上限",1,3,1],["depth","規劃步數",1,2,1],["budget","總預算"],["false_cost","誤選代價"],
          ["read_cost","閱讀成本"],["coverage","至少命中一張"],["diversity","立場覆蓋"],["redundancy","引文重疊懲罰"]]){
        const n=number(label,data.plan[key],min,max,step);
        controls[key]=n.input;settings.append(n.label);
      }
      form.append(node("p","預算與成本共用效用單位。每次最多往前規劃兩步，收到回答再重新評估。","form-note"),settings,
          node("h3","啟用假說與觀察模型"),node("p","最多啟用 12 張。基準機率指所有上游假說都不成立時的機率。可靠度指有結論時判讀正確的機率。","small"));
      const instruments=[];
      for(const id of index.keys()){
        const old=data.plan.instruments.find(x=>x.id===id);
        const detail=details(alias(id,true));
        const enabled=node("input");enabled.type="checkbox";enabled.checked=Boolean(old);
        const label=node("label"," 啟用");label.prepend(enabled);
        const row=node("div",null,"joint-params");const values={};
        for(const [k,title,fallback,min,max] of [["prior","基準機率",.5,.001,.999],["reliability","可靠度",.8,.5,.999],
          ["availability","有結論機率",.9,0,1],["cost","查核成本",.04,0,100]]) {
          const n=number(title,old?.[k]??fallback,min,max);values[k]=n.input;row.append(n.label);
        }
        detail.append(label,row);form.append(detail);instruments.push({id,enabled,values});
      }
      const links=node("div");
      function addEdge(entry) {
        const row=node("div",null,"joint-edge");
        const endpoints=[];
        for(const [k,title] of [["parent","上游假說"],["child","下游假說"]]){
          const select=node("select");
          for (const id of index.keys()) select.append(option(id,alias(id,true)));
          select.value=entry?.[k]??data.plan.instruments[k==="parent"?0:1]?.id??"";
          select.required=true;
          const label=node("label",title);label.append(select);row.append(label);endpoints.push(select);
        }
        const n=number("勝算倍率",entry?.odds_ratio??2,.01,100);
        row.append(n.label,button("移除",()=>{row.remove();changed();}));
        row.readEdge=()=>({parent:endpoints[0].value,child:endpoints[1].value,odds_ratio:n.input.valueAsNumber});
        links.append(row);
      }
      data.plan.edges.forEach(addEdge);
      const save=node("button","另存新方案並計算","button primary");save.type="submit";
      form.append(node("h3","有向依賴"),node("p","上游成立時，下游的條件勝算乘以設定值。大於 1 表示支持，介於 0 與 1 表示抑制。避免循環。","small"),
        links,button("＋ 新增依賴",()=>{addEdge();changed();}),node("p","新方案從設定的基準機率開始，不繼承舊觀察。舊方案仍可由版本選單查閱。","form-note"),
        dirty,save,button("重載原方案",()=>load()));
      form.addEventListener("submit",e=>{
        e.preventDefault();
        const numbers=obj=>Object.fromEntries(Object.entries(obj).map(([k,input])=>[k,input.valueAsNumber]));
        const active=instruments.filter(x=>x.enabled).map(x=>({id:x.id,...numbers(x.values)}));
        if (!active.length || active.length>data.max_active) { dirty.textContent="請選擇 1 至 12 張假說。";return; }
        load("/plan",{token:data.token,plan:{...numbers(controls),instruments:active,edges:[...links.children].map(row=>row.readEdge())}});
      });
      editor.append(form);
      view.append(editor);
    }
    const trail=details("查核歷程 · "+data.trace.length,Boolean(data.trace.length));
    for (const step of data.trace) {
      const o=step.observation;
      trail.append(node("h3",alias(o.id)+" · "+labels[o.outcome]+" · 成本 "+num(step.cost)),
        node("p",o.source+"　"+o.note),node("p",names(step.before_set.selected_ids)+" → "+names(step.after_set.selected_ids),"small"));
      for(const id in step.before) if(Math.abs(step.before[id]-step.after[id])>1e-8)
        trail.append(node("p",alias(id)+"　"+pct(step.before[id])+" → "+pct(step.after[id]),"small"));
    }
    view.append(trail);
  }
  load();
}
