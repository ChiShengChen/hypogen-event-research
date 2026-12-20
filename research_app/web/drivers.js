const $ = id => document.getElementById(id);
const money = x => x.toLocaleString("zh-TW", {maximumFractionDigits: 2});
const pct = x => (x > 0 ? "+" : "") + x.toFixed(2) + "%";
const human = {"Average Purchase":"客單價","Customer Numbers":"客數","客単価":"客單價",
  "客数":"客數","average selling prices (ASP)":"平均售價","bit shipment":"位元出貨",
  "YIELD (NT$/RPK)":"客運單位收益","YIELD (NT$/FTK)":"貨運單位收益",
  "RPK":"延人公里","FTK":"延噸公里","ASK":"可用座位公里","AFTK":"可用噸公里",
  "PAX LOAD FACTOR":"載客率","CGO LOAD FACTOR":"載貨率"};
const label = k => Object.hasOwn(human,k) ? human[k] : k;
const base = "/earnings/drivers/";
let snapshot, options = [], observed = Object.create(null), seq = 0;
const directions = m => Object.entries(m).map(([k,v]) => label(k) + ["下降","持平","上升"][v+1]).join("、");
const values = m => Object.entries(m).map(([k,v]) => label(k) + " " + pct(v)).join("、");
function el(tag, text, css) {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (css) n.className = css;
  return n;
}
function group(tag,css,...kids) {
  const n = el(tag,null,css);
  n.append(...kids);
  return n;
}
function link(url,title) {
  const n = el("a", title + " ↗");
  n.href = url;
  n.target = "_blank";
  n.rel = "noopener noreferrer";
  return n;
}
const metric = (k,v) => group("div","metric",el("small",k),el("strong",v));
const formula = r => r.terms.map(label).join(r.operator==="sum" ? " ＋ " : " × ");
async function request(path,payload) {
  const res = await fetch(base+path, payload ? {
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)} : {});
  const data = await res.json();
  if (!res.ok) throw Error(Array.isArray(data.detail) ? data.detail.map(e=>e.msg).join(" / ") : data.detail);
  return data;
}
function renderRegister(data) {
  const r = data.registry, v = data.historical;
  $("intro").append(group("div","metrics",metric("封存日", r.as_of),metric("待驗收總額",r.cases.length+" 項"),metric("待驗收因素",data.review.pairs.scheduled+" 組")));
  const url = "https://github.com/ChiShengChen/hypogen-event-research/blob/"+data.commit+"/research/hypogen2/forward/register.json";
  const book = group("section","",group("div","line",el("h2","前瞻預測清單"),link(url,"查看原始提交")));
  book.append(el("p","四份 12 月同店或部門收入、四份第四季合併營收。金額以新台幣百萬元表示，月度比較年增率，季度比較季增率。","muted"));
  if (r.cases.every(c=>c.growth_pct>0)) book.append(el("p","八項總額都預測成長，方向成績將與全部看增完全相同。應優先核對估計金額、增幅與兩項因素。","note warn"));
  for (const c of r.cases) {
    const name = c.id==="eva1" ? "長榮客運" : c.id==="eva2" ? "長榮貨運" : c.issuer;
    const main = (c.unit==="TWD_m" ? money(c.value)+"　" : "")+pct(c.growth_pct);
    const row = group("details","",group("summary","",name+" · "+c.period,el("span",main,"amount")));
    row.append(el("p",c.scope+"，截至 "+c.last_input+"。核對期限 "+c.deadline+"。"));
    if (c.relationships) row.append(el("p",c.relationships.map(formula).join("　或　"),"chain"));
    if (c.test) row.append(el("p","預測因素為"+directions(c.expected)+"。另有 "+(c.test.scenarios.length-1)+" 種同額的方向組合。"));
    if (c.factor_pct) row.append(el("p",values(c.factor_pct)));
    if (c.months_m) row.append(el("p","10、11 月依序為 "+c.months_m.slice(0,2).map(money).join("、")+"，12 月估 "+money(c.months_m[2])+"。"));
    row.append(el("p",c.baselines_pct ? "對照　前一期延續 "+pct(c.baselines_pct.last)+"，直接取中位數 "+pct(c.baselines_pct.direct) :
      "對照　前季持平 "+money(c.baselines_m.flat)+"，前兩月平均延續 "+money(c.baselines_m.run_rate),"muted"));
    c.sources.forEach((src,i)=>row.append(link(src,"來源 "+(i+1))));
    book.append(row);
  }
  $("book").append(book);
  $("history").append(group("section","",el("h2","歷史回放 · 不列入前瞻成績"),
    el("p","日本同店和長榮兩部門共 "+v.n+" 個月份。這些資料已公開，亦用於開發。"),
    group("div","metrics",metric("重建主要關係",v.found+"/"+v.n),metric("總額方向",v.direction_hit+"/"+v.n),metric("兩項因素全對",v.pair_hit+"/"+v.n)),
    el("p","全部看增可答對 "+v.always_up_hits+" 案總額，兩個因素都猜升可答對 "+v.both_up_hits+" 案。實際總額下降的 "+v.by_actual_direction.down.n+" 案中，模型認出 "+v.by_actual_direction.down.hits+" 案。"),
    el("p","沿用上期方向可答對 "+v.previous_pair_hit+" 組因素。按因素估計的平均誤差為 "+v.mae_pp.forecast_pct.toFixed(2)+" 個百分點，直接取總額年比中位數為 "+v.mae_pp.direct_pct.toFixed(2)+" 個百分點。","note warn")));
}
function renderTest(run) {
  const out=$("ideas"), t=run.test;
  out.replaceChildren();
  $("probe").hidden=true;
  if (t.state==="insufficient") {
    out.append(el("p","找不到能通過檢查的關係。請核對單位或補上遺漏欄位。","note warn"));
    return;
  }
  if (run.fits) {
    out.append(el("h3","估計年增率 "+pct(run.forecast_pct)+(run.forecast_level!=null ? "　·　估計月額 "+money(run.forecast_level) : "")));
    for (const f of run.fits) out.append(el("p",formula(f)+"　·　最後三期最大誤差 "+f.check_max_pct.toFixed(3)+"%","chain"));
    out.append(el("p","首選取各因素最近三次年比的中位數。近似符合的關係保留待驗。","muted"));
  } else {
    out.append(el("h3","從原文讀到"+directions(Object.fromEntries(Object.entries(run.facts).map(([k,v])=>[k,v.direction])))),
      el("p","以下假設兩項因素相乘，優先列出接近上一期方向的解釋。原文沒有證明兩者相乘足以解釋全部營收。","muted"));
  }
  const keys=Object.keys(t.prior || t.scenarios[0].directions);
  if (t.state==="reopen") {
    out.append(el("p","輸入的數字與假定總額不相容。需要重新核對口徑與遺漏因素，剩餘差額相對已知結果為 "+pct(t.residual_pct)+"。","note warn"));
  } else {
    const row=(tag,cells)=>group("tr","",...cells.map(v=>el(tag,v)));
    const body=el("tbody");
    t.scenarios.forEach((w,i)=>body.append(row("td",[i===0 ? "暫選" : "反例 "+i,directions(w.directions),values(w.example_pct)])));
    out.append(el("h3","同一總額可對應 "+t.scenarios.length+" 種方向組合"),
      el("p","下列金額變動為條件試算。用來構造反例的比例不代表公司已公布的結果。","muted"),
      group("table","",group("thead","",row("th",["排序","解釋","一組可行變動"])),body));
    out.append(el("p",t.ask ? "優先查「"+label(t.ask)+"」的變動方向，可區分 "+t.separated_pairs[t.ask]+" 對情境。" :
      "目前只有條件下的解，仍須查核是否遺漏其他因素。","note"));
  }
  $("probe").hidden=false;
  $("factor").replaceChildren(...keys.map(k=>new Option(label(k),k)));
  if (t.ask) $("factor").value=t.ask;
  else $("factor").value=keys.find(k=>!Object.hasOwn(observed,k)) || keys[0];
  $("change").value="";
  $("conditions").textContent=Object.keys(observed).length ? "已固定 "+values(observed)+"。可改填同一因素。" : "尚未加入實測或假設值。";
}
async function run(reset=true) {
  const id=++seq;
  if (reset) observed=Object.create(null);
  $("error").textContent="";
  $("ideas").replaceChildren();
  $("probe").hidden=true;
  const isText=options[$("case").value].excerpt;
  try {
    if(isText && !$("total").value.trim()) throw Error("請填入欲解釋的營收變動。");
    const payload=isText ? {text:$("raw").value,total_pct:Number($("total").value)}
      : {table:$("raw").value,target:$("target").value,basis:$("basis").value,ahead:Number($("ahead").value)};
    const data=await request(isText?"excerpt":"table",{...payload,observed_pct:observed});
    if (id===seq) renderTest(data);
  } catch(e) { if (id===seq) $("error").textContent=e.message; }
}
function select() {
  const c=options[$("case").value];
  document.querySelectorAll(".numeric").forEach(el=>el.hidden=!!c.excerpt);
  $("total-label").hidden=!c.excerpt;
  $("raw").value=c.excerpt ? snapshot.excerpt.text : c.table;
  $("target").value=c.metric || "";
  $("basis").value=c.basis || "level";
  $("ahead").value=String(c.ahead||1);
  $("total").value=snapshot.registry.cases.find(v=>v.id==="2408").growth_pct;
  $("hint").textContent=c.excerpt?"貼上同一季的兩項已發生變化。可用中英文簡短子句。":
    "每列依序放名稱和連續月份。原始月額至少 15 個月，年增率或指數至少 9 個月。";
  run();
}
async function init() {
  try {
    snapshot=await request("register");
    options=[{name:"南亞科 · 量價原文",excerpt:true}];
    for(const t of snapshot.tables) for(const metric of t.targets) {
      const ahead=snapshot.registry.cases.find(c=>c.metric===metric).ahead;
      options.push({...t,metric,ahead,name:t.issuer+" · "+metric});
    }
    $("case").replaceChildren(...options.map((o,i)=>new Option(o.name,String(i))));
    renderRegister(snapshot);
    $("lab").hidden=false;
    $("print").onclick=()=>window.print();
    $("case").onchange=select;
    $("reset").onclick=select;
    $("run").onclick=$("clear").onclick=()=>run();
    for (const id of ["raw","target","total","basis","ahead"]) $(id).oninput=()=>{
      seq++; $("ideas").replaceChildren(); $("probe").hidden=true; $("error").textContent="";
    };
    $("probe").onsubmit=e=>{
      e.preventDefault();
      observed[$("factor").value]=Number($("change").value);
      run(false);
    };
    select();
  } catch(e) { $("status").textContent=e.message; }
}
init();
