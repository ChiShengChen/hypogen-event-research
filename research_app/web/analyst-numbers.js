const $ = id => document.getElementById(id);
const archive = $("examples") ? JSON.parse($("examples").textContent) : null;
const labels = {lower:"低營收", base:"基準", upper:"高營收"};
const drivers = {revenue:"營收", gross_pct:"毛利率", cost_pct:"淨營業費用率", below_pct:"營業利益至淨利差額率", shares_and_rounding:"股數與四捨五入"};
const reasons = {no_shares:"缺可靠股數",nonpositive_trailing_eps:"近四季 EPS 非正",nonpositive_forecast_eps:"預估四季 EPS 非正",
  missing_month_end_price:"缺研究月底收盤價",short_history:"可比本益比不足"};
const fmt = (x,n=2) => x == null ? "—" : x.toLocaleString("zh-TW",{minimumFractionDigits:n,maximumFractionDigits:n});
const amount = x => fmt(x,0);
const signed = x => (x>0 ? "+" : "") + fmt(x);
const pct = x => fmt(x)+"%";
const hit = x => x == null ? "待查" : x ? "命中" : "未中";
let seq=0, current, custom=false;
function el(tag, content, cls) {
  const n=document.createElement(tag);
  if (cls) n.className=cls;
  if (content!=null) n.textContent=content;
  return n;
}
function group(tag,cls,...items) {
  const n=el(tag,null,cls);
  n.append(...items);
  return n;
}
const title = t => el("h2",t);
const p = (t,c) => el("p",t,c);
const small = t => p(t,"muted");
const metric = (label,v) => group("div","metric",el("small",label),el("strong",v));
const details = (label,...content) => group("details","",el("summary",label),...content);
function link(src,label) {
  const a=el("a",label+" ↗");
  a.href=src;
  a.target="_blank";
  a.rel="noopener noreferrer";
  return a;
}
function table(headers,rows,active=-1) {
  const tr=(arr,tag,cls)=>group("tr",cls,...arr.map(v=>el(tag,v)));
  return group("div","scroll",group("table","",group("thead","",tr(headers,"th")),
    group("tbody","",...rows.map((row,i)=>tr(row,"td",active===i?"emph":"")))));
}
function epsChart(rows) {
  const values=rows.map(q=>q.eps);
  const lo=Math.min(0,...values), hi=Math.max(0,...values), scale=100/(hi-lo||1);
  const chart=group("div","chart");
  for(const q of rows){
    const bar=el("div",null,"bar"+(q.eps<0?" neg":""));
    bar.style.height=Math.abs(q.eps)*scale+"%";
    bar.style.bottom=(Math.min(0,q.eps)-lo)*scale+"%";
    const slot=group("div","bar-slot",bar);
    slot.style.setProperty("--zero",-lo*scale+"%");
    chart.append(group("div","bar-col",el("b",fmt(q.eps)),slot,el("small",q.period)));
  }
  return chart;
}
function scenarioView(r) {
  const view=group("section","",title("四季損益假說"));
  const keys=Object.keys(labels),buttons=group("div",""),body=group("div","");
  buttons.id="paths";
  const overview=Object.values(r.scenarios);
  const choose=key=>{
    const s=r.scenarios[key],story=r.hypotheses.find(h=>h.case===key);
    for (const b of buttons.children) b.setAttribute("aria-pressed",String(b.dataset.key===key));
    const ref=s.price==null?"暫不估值，"+reasons[s.price_status]:"每股情境價值 "+fmt(s.price)+" 元";
    body.replaceChildren(el("h3",labels[key]+"　·　"+ref),p(story.mechanism+"。"+story.claim));
    if(s.eps!=null) body.append(epsChart(s.quarters));
    const rows=s.quarters.map(q=>[q.period,amount(q.revenue_m),pct(q.gross_pct),amount(q.gross_m),amount(q.operating_m),amount(q.net_m),fmt(q.eps)]);
    rows.push(["合計",amount(s.totals.revenue_m),pct(100*s.totals.gross_m/s.totals.revenue_m),amount(s.totals.gross_m),amount(s.totals.operating_m),amount(s.totals.net_m),fmt(s.eps)]);
    body.append(table(["期間","營收","毛利率","毛利","營業利益","淨利","EPS"],rows,4),
      small("首季營收參照 "+s.reference+"。後續三季按歷年相同起始季的營收比例中位數推估。金額以百萬元表示，EPS 為元／股。"));
    if(s.eps==null)body.append(p(r.checks.test,"note warn"));
    if(key==="base" && r.guide_gap_m)body.append(p("基準營收在公司指引"+(r.guide_gap_m>0?"上限之上":"下限之下")+"，相差 "+amount(Math.abs(r.guide_gap_m))+" 百萬元。保留差異，需核對出貨與匯率。","note warn"));
  };
  for(const k of keys){
    const b=el("button",labels[k]);
    b.dataset.key=k;
    b.onclick=()=>choose(k);
    buttons.append(b);
  }
  choose("base");
  view.append(buttons,body,el("h3","四季合計與十二個月情境價值"),
    table(["情境","營收","EPS","本益比","元／股"],overview.map((s,i)=>[labels[keys[i]],amount(s.totals.revenue_m),fmt(s.eps),s.pe==null?"—":fmt(s.pe)+"×",fmt(s.price)]),1),
    small("低、高營收情境同時調整毛利率、費用率及估值倍數。情境沒有配置機率，實績可能超出範圍。"));
  return view;
}
function counter(r) {
  const c=r.checks,b=r.scenarios.base,first=b.quarters[0],top=c.questions[0];
  const box=group("section","",title("什麼數字會推翻假說？"));
  if(!top){ box.append(p(c.test)); return box; }
  box.append(p("首查"+drivers[top.driver]+"。"+top.question,"note"),
    small("單獨改動各因素，按首季 EPS 變動幅度排序。幅度代表敏感度，實際查證價值仍取決於能取得的證據。"),
    table(["因素","假設區間","EPS 差距"],c.questions.map(q=>{
      const f=q.driver==="revenue"?amount:pct;
      return [drivers[q.driver],f(q.low)+" 至 "+f(q.high),fmt(q.eps_span,3)];
    }),0));
  const rival=r.hypotheses.find(h=>h.case==="same_sales");
  box.append(el("h3","營收相同，獲利能反向嗎？"),
    p("固定首季基準營收與其他比率，毛利率達 "+pct(c.gross_breakeven_pct)+" 時損益兩平，達 "+pct(c.gross_parity_pct)+" 時 EPS 與前季 "+fmt(c.previous_eps)+" 元相同。"));
  if (rival) box.append(p(rival.claim+"這是反例試算。","muted"));
  const slider=el("input"),output=el("output"),reset=el("button","還原");
  slider.type="range";slider.id="margin";slider.min=-10;
  slider.max=Math.min(10,Math.floor((100-first.gross_pct)*10)/10);
  slider.step=.1;slider.value=0;
  const caption=el("label");caption.htmlFor="margin";
  output.setAttribute("for","margin");
  function recalc(){
    const shift=Number(slider.value),change=shift*c.eps_per_pp,eps=b.eps+change;
    const price=eps>0 && r.market.multiples.base ? fmt(eps*r.market.multiples.base)+" 元" : "暫不估值";
    caption.textContent="首季毛利率 "+pct(first.gross_pct+shift)+"（"+signed(shift)+" 個百分點）";
    output.textContent="首季 EPS "+fmt(first.eps+change)+" 元　／　四季 EPS "+fmt(eps)+" 元　／　每股 "+price;
  }
  slider.oninput=recalc;reset.onclick=()=>{slider.value=0;recalc();};recalc();
  box.append(group("div","sensitivity",group("div","line",caption,reset),slider,output),
    small("滑桿只改首季毛利率，其他三季與基準倍數固定。試算不會覆蓋原估或匯出內容。"),
    details("從前季 EPS 到首季預估，差額怎麼來？",
      table(["項目","每股變化（元）"],Object.entries(c.bridge).map(([k,v])=>[drivers[k],signed(v)]).concat([["合計",signed(c.eps_delta)]])),
      small("依序替換股數、營收、毛利率、淨營業費用率及營業利益至淨利差額率。數值經四捨五入。")));
  return box;
}
function operatingView(r) {
  const op=r.operating_paths;
  const box=group("section","",title("同一張損益表，量價可以怎麼走？"));
  if(!op.paths.length) {
    box.append(p("缺少正的營業成本基期，暫停量價拆解。"));
    return box;
  }
  const names={unit_cost:"單位成本不變",volume:"出貨量不變",net_price:"淨售價不變"};
  const delta=x=>signed(100*(x-1))+"%";
  box.append(p("以下各案都能得到首季基準營收與毛利。把不同產品折算為相同單位，逐案固定一個因素，反推其餘兩項季變動。"),
    table(["假設","出貨量","淨售價","單位成本"],op.paths.map(v=>[names[v.fixed],delta(v.volume_ratio),delta(v.price_ratio),delta(v.cost_ratio)])),
    p("下一個問題　"+op.question,"note"),
    small("這是辨別假說的門檻。產品組合、匯率或認列方式改變時，實際數量未必等同模型的約當數量。"));
  const input=el("input"), output=el("output"),label=el("label");
  input.id="volume";input.type="range";input.min=-50;input.max=100;input.step=0.5;input.value=0;
  label.htmlFor=input.id;
  output.setAttribute("for",input.id);
  function move(){
    const growth=Number(input.value),ratio=1+growth/100;
    label.textContent="假設約當出貨量季變動 "+signed(growth)+"%";
    output.textContent="需要淨售價 "+delta(op.revenue_ratio/ratio)+"、單位成本 "+delta(op.cogs_ratio/ratio)+"。";
  }
  input.oninput=move;move();
  box.append(group("div","sensitivity",label,input,output));
  return box;
}
function sources(r) {
  const m=r.market, data=r.packet, e=r.sales.event;
  const box=group("section","",title("倍數與證據來源"));
  if(m.status==="available"){
    box.append(p("用 "+m.sample_size+" 筆月收盤價除以各月底已公告的近四季 EPS，取中位數 "+fmt(m.multiples.base)+" 倍。低、高情境分別取第 25、75 百分位。"),
      p("研究月底收盤價 "+fmt(m.close)+" 元，按基準倍數反推，四季 EPS 需達 "+fmt(m.implied_eps)+" 元。","note"));
  } else box.append(p("停止本益比估值。"+reasons[m.status]+"。","note warn"));
  if(data.market){
    const refs=group("div","refs",link(data.market.source,"月收盤價"));
    if(data.market.crosscheck) refs.append(link(data.market.crosscheck,"收盤價交叉核對"));
    box.append(details("逐月核對分母和倍數",table(["月份","股價","財報至","四季 EPS","倍數"],m.history.map(q=>[q.month,fmt(q.close),q.through||"—",fmt(q.ttm_eps),fmt(q.pe)])),refs,
      small("只讀月收盤價。可比本益比至少六個月，且涵蓋三個財報期。月底資料採當日結束時已公告的數字。")));
  }
  const basis={diluted:"稀釋 EPS",basic:"基本 EPS",reported:"公司公告 EPS"}[data.eps_basis];
  const shares=r.shares_m ? (r.share_method==="reported"?"沿用公告股數 ":"由近四季淨利及 EPS 反推有效股數中位數 ")+fmt(r.shares_m)+" 百萬股。" : "股數不足，暫停 EPS 試算。";
  const hist=group("div","refs",...data.quarters.map(q=>link(q.source,q.period+" · "+q.published)));
  const years=group("div","refs",...Object.entries(data.history_sources).map(([y,src])=>link(src,y+" 月營收")));
  const notes=details("公告、原始財報與計算口徑",link(e.source,e.published+"　"+e.locator),p(e.news),p(basis+"。"+shares),small(data.locator),
    table(["財季","營收","毛利","營業利益","淨利","EPS"],data.quarters.map(q=>[q.period,amount(q.revenue_m),amount(q.gross_m),amount(q.operating_m),amount(q.net_m),fmt(q.eps)])),
    hist,years);
  if(data.guide)notes.append(p("首季採用同場法說指引，"+data.guide.locator+"。毛利率區間為 "+data.guide.gross_pct.map(pct).join(" 至 ")+"。"));
  for(const obs of r.sales.observations)notes.append(link(obs.source,obs.month+" 已查月營收"));
  notes.append(small("無指引的毛利率與淨營業費用率取近四季分位數。從營業利益到淨利的差額含業外、稅負及歸屬調整，按近四季差額占營收比率中位數估計，未另預測一次性項目。"));
  box.append(notes);
  return box;
}
function revisionContrast(paths) {
  const a=paths.volume_only,b=paths.price_only;
  const tableRows=[a,b].map((q,i)=>[i?"只變動淨售價":"只變動出貨量",pct(q.gross_pct),amount(q.net_m),fmt(q.eps)]);
  const box=group("div","",el("h3","營收修正來自量，還是價？"),
    p("相對季初，首季營收估計修正 "+signed(paths.revision_m)+" 百萬元。兩個假設都得到 "+amount(a.revenue_m)+" 百萬元。"),
    table(["修正來源","毛利率","淨利","EPS"],tableRows),
    small("量變時維持原估毛利率，價變時維持原估總銷貨成本。其他比率及股數固定。這是事後設計的壓力測試，未調換基準情境。"));
  const t=paths.zero_profit_price_share_pct;
  if(t!=null){
    box.append(p("兩案的盈虧不同。若將營收修正額分配給量與價，淨售價貢獻占比"+(paths.profit_positive_above?"高於":"低於")+pct(t)+" 才會獲利。","note warn"));
    const input=el("input"),out=el("output"),label=el("label");
    input.type="range";input.min=0;input.max=100;input.step=.1;input.value=50;
    input.id="mix";label.htmlFor=input.id;out.setAttribute("for",input.id);
    function move(){
      const f=Number(input.value)/100;
      label.textContent="由價格解釋的營收修正額占比 "+pct(f*100);
      out.textContent="毛利率 "+pct(a.gross_pct+f*(b.gross_pct-a.gross_pct))+"　／　淨利 "+amount(a.net_m+f*(b.net_m-a.net_m))+" 百萬元";
      if(a.eps!=null)out.textContent+="　／　EPS "+fmt(a.eps+f*(b.eps-a.eps))+" 元";
    }
    input.oninput=move;move();
    box.append(group("div","sensitivity",label,input,out));
  }
  return box;
}
function revisedView(r) {
  const base=r.scenarios.base, steps=r.revision.steps, last=steps.at(-1),old=base.quarters[0];
  const box=group("section","revision",title("月營收公布後，獲利怎麼改？"),
    small("在 "+r.revision.as_of+" 依序讀取兩筆月營收。更新營收和獲利，原估的利潤率假設與十二個月估值保留供比較。"));
  const stages=[{first:old,four_eps:base.eps},...steps];
  box.append(table(["進度","首季營收","首季 EPS","四季 EPS"],stages.map(s=>[s.evidence?"加 "+s.evidence.month.slice(-2)+" 月":"季初原估",amount(s.first.revenue_m),fmt(s.first.eps),fmt(s.four_eps)]),2),
    group("div","refs",...steps.map(s=>link(s.evidence.source,s.evidence.month+"　"+amount(s.evidence.sales_m)))));
  if(last.first.eps!=null && old.eps!=null) {
    const negative=last.first.operating_pct+last.first.below_pct<0;
    box.append(p("首季 EPS 修正 "+signed(last.first.eps-old.eps)+" 元。"+(negative?"沿用的淨利率為負，營收增加會放大估計虧損。":"")+"毛利率達 "+pct(last.gross_breakeven_pct)+" 才能損益兩平。",negative?"note warn":"note"));
  }
  if(last.priority)box.append(p("更新後先查"+drivers[last.priority.driver]+"。"+last.priority.question));
  if(last.revision_paths)box.append(revisionContrast(last.revision_paths));
  if(r.review){
    const actual=r.review.actual.quarters[0], err=q=>pct(100*Math.abs(q.revenue_m/actual.revenue_m-1));
    box.append(p("對帳後，營收絕對百分比誤差由 "+err(old)+" 變為 "+err(last.first)+"，EPS 絕對誤差由 "+fmt(Math.abs(old.eps-actual.eps))+" 元變為 "+fmt(Math.abs(last.first.eps-actual.eps))+" 元。實際毛利率為 "+pct(100*actual.gross_m/actual.revenue_m)+"。","note"));
  }
  return box;
}
function review(r) {
  const v=r.review,truth=v.actual,first=truth.quarters[0],b=r.scenarios.base;
  const section=group("section","review",title("歷史對帳　／　"+truth.price.month+" 月底"),
    group("div","metrics",metric("首季實際 EPS",fmt(first.eps)),metric("四季實際 EPS 加總",fmt(v.actual_eps)),metric("期末收盤價",fmt(truth.price.close))),
    p("首季 EPS 變動方向"+hit(v.eps_hit)+"，盈虧符號"+hit(v.profit_sign_hit)+"。營收和毛利率兩項季變動方向"+hit(v.pair_hit)+"。"),
    table(["財季","EPS 原估","實績","估減實","毛利率差¹"],truth.quarters.map((q,i)=>[q.period,fmt(b.quarters[i].eps),fmt(q.eps),signed(v.errors[i].eps_delta),signed(v.errors[i].gross_pp)])),
    small("¹ 毛利率差以百分點計。差額為預估減實績。"),
    table(["絕對誤差","模型","持平基準"],[["首季 EPS",fmt(v.quarter_eps_ae),fmt(v.quarter_eps_flat_ae)],["四季 EPS",fmt(v.four_eps_ae),fmt(v.four_eps_flat_ae)],["每股價值",v.price_ape==null?"未估":pct(v.price_ape),v.flat_price_ape==null?"未比較":pct(v.flat_price_ape)]]));
  if(v.price_attribution) section.append(p("期末價較估值相差 "+signed(truth.price.close-b.price)+" 元。其中獲利差按原倍數換算 "+signed(v.price_attribution.earnings)+" 元，剩餘 "+signed(v.price_attribution.remaining)+" 元未由獲利差解釋。","note warn"));
  const refs=group("div","refs",...truth.quarters.map(q=>link(q.source,q.period+" · "+q.published)),link(truth.price.source,"期末股價"),link(truth.price.crosscheck,"行情核對"));
  section.append(details("各季實績與公司來源",table(["財季","營收","毛利","營業利益","淨利","EPS"],truth.quarters.map(q=>[q.period,amount(q.revenue_m),amount(q.gross_m),amount(q.operating_m),amount(q.net_m),fmt(q.eps)])),refs,
    small("基準分別沿用上季 EPS、近四季 EPS 加總及研究月底收盤價。價格不計股利。")));
  return section;
}
function show(r) {
  const b=r.scenarios.base,first=b.quarters[0],event=r.sales.event;
  const tag=custom?"自訂資料":"季初原估";
  const lead=group("section","hero",group("div","line",title(event.issuer+"　"+event.code),el("span",tag+"　·　"+r.packet.as_of,"tag")),
    p(r.sales.reasoning.chain,"chain"),
    group("div","metrics",metric(first.period+" EPS",fmt(first.eps)),metric("四季合計 EPS",fmt(b.eps)),metric(r.market.target_month+" 情境價值",b.price==null?"暫不估值":fmt(b.price))),
    p(r.hypotheses.find(h=>h.case==="base").claim),
    el("small","基準試算　／　新台幣元／股。"+(b.price==null?reasons[b.price_status]+"。":"估值採四季 EPS × "+fmt(b.pe)+" 倍。")));
  const panels=[lead];
  if(r.revision_paths)panels.push(group("section","revision",revisionContrast(r.revision_paths)));
  if(r.revision)panels.push(revisedView(r));
  if(r.review)panels.push(review(r));
  $("report").replaceChildren(...panels,scenarioView(r),operatingView(r),counter(r),sources(r));
}
async function get(url,init){
  const response=await fetch(url,init),body=await response.json();
  if(!response.ok)throw Error(Array.isArray(body.detail)?body.detail.map(e=>e.loc.join(".")+" "+e.msg).join(" / "):body.detail);
  return body;
}
async function load(stage) {
  const id=++seq,code=$("issuer").value;
  $("status").textContent="整理中…";$("invalid").textContent="";
  $("report").replaceChildren();$("download").disabled=true;
  for(const k of ["draft","update","review"])$(k).setAttribute("aria-pressed",String(stage===k));
  try{
    let data;
    if (archive){
      const {review,revision,...original}=archive[code];
      data=stage==="review"?archive[code]:stage==="update"?{...original,revision}:original;
    } else if(stage==="custom"){
      data=await get("/earnings/tw/analyst",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(JSON.parse($("input").value))});
    } else data=await get("/earnings/tw/analyst/"+code+"?stage="+stage);
    if(id!==seq)return;
    custom=stage==="custom";current=data;
    show(data);$("status").textContent="";$("download").disabled=false;
    if(custom){$("import").open=false;$("report").scrollIntoView();}
  }catch(e){
    if(id!==seq)return;
    $("status").textContent="無法生成。"+e.message;
    if(stage==="custom")$("invalid").textContent=e.message;
  }
}
const code=new URLSearchParams(location.search).get("code");
if(archive){$("import").hidden=true;$("home").textContent="Hypogen　／　離線版";$("home").removeAttribute("href");}
if(Array.from($("issuer").options).some(o=>o.value===code))$("issuer").value=code;
$("issuer").onchange=$("draft").onclick=()=>load("draft");
$("update").onclick=()=>load("update");
$("review").onclick=()=>load("review");
$("print").onclick=()=>window.print();
$("download").onclick=()=>{
  const url=URL.createObjectURL(new Blob([JSON.stringify(current,null,2)],{type:"application/json"}));
  const a=el("a");a.download="Hypogen-"+current.packet.code+"-"+current.packet.as_of+(current.review?"-review":"")+".json";
  a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
$("fill").onclick=async()=>{
  const code=$("issuer").value;
  try{
    const data=await get("/earnings/tw/analyst/"+code+"?stage=input");
    if($("issuer").value===code)$("input").value=JSON.stringify(data,null,2);
  } catch(e){$("invalid").textContent=e.message;}
};
$("run").onclick=()=>load("custom");
load("draft");
