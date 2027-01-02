"use strict";
const $ = id => document.getElementById(id);
const esc = x => String(x ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = (v,n=2) => v == null ? "—" : v.toLocaleString("zh-TW",{minimumFractionDigits:n,maximumFractionDigits:n});
const roles = {analyst:"分析師",reviewer:"覆核者",reader:"讀者"};
const flags = {no_shares:"股數不可用，禁止核准",break_even:"損益接近零",interval_crosses_zero:"EPS 區間跨零",no_calibration:"尚無足夠樣本估計區間",turn_disagreement:"轉折證據分歧或不足",regime_change:"月營收趨勢改變"};
const calls = {to_profit:"虧轉盈",to_loss:"盈轉虧",no_cross:"未翻轉",break_even:"損益兩平"};
const statuses = {pending:"待覆核",approved:"已核准",returned:"已退回",settled:"已對帳"};
const fields = {market_breadth:"市場廣度",event_shock:"外部事件",consensus:"分析師共識",pricing:"估值來源",gross_pct:"毛利率",below_delta_m:"業外與稅後增額",volume_ratio:"出貨量",price_ratio:"實現單價",unit_cost_ratio:"單位成本",shares_m:"股數"};
const regimes = {steady:"平穩",acceleration:"年增加速",slowdown:"年增減速",insufficient:"歷史不足"};
const basis = {basic:"基本",diluted:"稀釋",reported:"公告口徑"};
const pill = s => `<span class="pill ${["pending","returned"].includes(s)?"warn":""}">${statuses[s]}</span>`;
const pretty = data => JSON.stringify(data,null,2);
let previewDigest="", key="", user=null, sample=null, current=null, offset=0, parent=null, requestId="", busy=false;
function fail(text=""){
  $("message").textContent=text;$("message").hidden=!text;
  if(text) $("message").scrollIntoView({block:"nearest"});
}
async function run(fn){
  if(busy)return;
  busy=true; fail();
  try{await fn()}catch(e){fail(e instanceof SyntaxError ? "JSON 格式有誤，請核對引號、括號與逗號。" : e.message || "無法連線，請確認本機服務。")}
  finally{busy=false}
}
async function api(path,body,proof){
  const headers={Authorization:"Bearer "+key};
  if(proof)headers["X-Preview-Digest"]=proof;
  if(body) headers["Content-Type"]="application/json";
  const res=await fetch("/api/"+path,{method:body?"POST":"GET",headers,body:body?JSON.stringify(body):undefined,cache:"no-store",redirect:"error",credentials:"omit"});
  const obj=await res.json();
  if(!res.ok){if(res.status===401) logout();throw Error(obj.detail||"請重試。")}
  return obj;
}
function download(data,name){
  const url=URL.createObjectURL(new Blob([pretty(data)],{type:"application/json"}));
  const a=document.createElement("a");a.download=name+".json";a.href=url;a.click();
  setTimeout(()=>URL.revokeObjectURL(url),10000);
}
function cleanReaction(){
  $("reaction-result").replaceChildren();
  $("reaction-save").disabled=true;
  $("reaction-save").onclick=null;
}
$("gap-file").onchange=()=>run(async()=>{
  const file=$("gap-file").files[0];
  if(!file||file.size>262144)throw Error("請選擇 256 KiB 以內的股鏡輸入");
  const data=JSON.parse(await file.text());
  if(!key)return;
  $("gap-body").value=pretty(data.request||data);
  $("gap-out").textContent="";
});
$("gap-body").oninput=()=>{$("gap-out").textContent=""};
$("gap-run").onclick=()=>run(async()=>{
  const raw=$("gap-body").value;
  const input=JSON.parse(raw);
  if(Array.isArray(input.filings) && Array.isArray(input.scenarios)){
    const info=await api("hypogen/v12/scenarios",input);
    if(!key||raw!==$("gap-body").value)return;
    $("gap-out").textContent=["V12　下季營收期望 "+fmt(info.mean)+"，相對指引 "+fmt(info.gap)+"，高於指引機率 "+fmt(info.above*100,1)+"%。",...info.paths.map(x=>fmt(x.probability*100,1)+"%　"+fmt(x.sales)+"　"+x.reason)].join("\n");
    return;
  }
  if(Array.isArray(input.scenarios) && Array.isArray(input.history)){
    const info=await api("hypogen/v11/scenarios",input);
    if(!key||raw!==$("gap-body").value)return;
    const view=$("gap-out");
    view.textContent="V11　下季營收期望 "+fmt(info.mean)+"，高於指引機率 "+fmt(info.above*100,0)+"%。本季營收為 100。";
    for(const [p,a,b,route,reason] of info.scenarios){
      const item=document.createElement("details"), title=document.createElement("summary");
      title.textContent=p+"%　"+route+"　營收 "+fmt(a+b)+"　核心 "+fmt(a)+"、其他 "+fmt(b);
      const body=document.createElement("p");
      body.textContent=reason;
      item.append(title,body);
      view.append(item);
    }
    return;
  }
  if(Array.isArray(input.firms) && input.as_of){
    const info=await api("hypogen/v10/outlook",input);
    if(!key||raw!==$("gap-body").value)return;
    const view=$("gap-out"), money=n=>fmt(n/100)+" 億元";
    view.textContent=info.target+" · "+info.question+"　"+(info.measure||"");
    for(const c of info.cards){
      const item=document.createElement("details"), title=document.createElement("summary");
      title.textContent=c.name+"　原估 "+money(c.history.baseline)+(c.point_m!=null?
        " → "+money(c.point_m):c.status==="watch"?"　間接受惠待驗證":"　資料不足以量化");
      item.append(title);
      const line=text=>{if(text){const p=document.createElement("p");p.textContent=text;item.append(p)}};
      line(c.link);
      line(c.basis);
      if(c.point_m!=null)line("因子變化 "+fmt(c.driver_pct)+"%　事件影響 "+money(c.increment_m)+"。");
      if(c.status==="watch")line("營收增加 1% 所需淨增額 "+money(c.hurdle_m)+"，實際受惠程度待驗證。");
      if(c.expectation){
        const e=c.expectation;
        line("同季外部預估 "+money(e.published_m)+"，原先就差 "+money(e.preexisting_m)+
          (e.gap_m==null?"":"，事件後差 "+money(e.gap_m))+"。尚不清楚外部預估已反映多少。");
      }
      if(c.market)line("截至 "+c.market.close+"，假設股價營收比固定，近二十日及五日相對股價反推 "+
        money(c.market.implied_m)+"、"+money(c.market.alternate_m)+"。僅供敏感度分析。");
      line(c.rival);
      line(c.check);
      view.append(item);
    }
    return;
  }
  if(input.factor && Array.isArray(input.candidates) && input.observed){
    const info=await api("hypogen/v9/event",input);
    if(!key||raw!==$("gap-body").value)return;
    const view=$("gap-out");
    view.textContent=info.question+" · "+info.as_of+" 截止。"+info.convention;
    if(!info.cards.length)view.textContent+=" "+info.text;
    for(const c of info.cards){
      const item=document.createElement("details"),title=document.createElement("summary");
      const body=document.createElement("p"),lines=c.thesis.split("\n");
      title.textContent=lines.slice(0,2).join("　");
      body.textContent=lines.slice(2).join(" ");
      item.append(title,body);
      for(const r of c.transmission||[]){
        const row=document.createElement("div");
        row.textContent="影響 "+r.affected_pct+"%　"+c.metric+" "+[...new Set(r.range_m.map(x=>fmt(x/100)))].join(" 至 ")+" 億元";
        item.append(row);
      }
      const sources=document.createElement("p");
      sources.textContent="查證來源　"+[...new Set(Object.values(c.evidence).flat().map(r=>new URL(r.url).hostname))].join("、");
      item.append(sources);
      view.append(item);
    }
    return;
  }
  if(input.panel && input.driver){
    const info=await api("hypogen/v8/event",input);
    if(!key||raw!==$("gap-body").value)return;
    const view=$("gap-out");
    view.textContent=info.question+" · 截至 "+info.as_of+"，比較 "+info.target+" 同季兩種情境。僅供研究。";
    for(const c of info.cards){
      const item=document.createElement("details"), title=document.createElement("summary");
      title.textContent=c.thesis;
      const detail=document.createElement("p");
      const unit=c.primary==="margin"?"%":c.primary==="revenue"?" 百萬元":c.details.unit;
      detail.textContent=info.last_reported+" 已公告 "+c.details.account+" "+fmt(c.actual[c.primary])+unit+"。其他可能原因包括 "+c.rival+" 查證方式為 "+c.check;
      item.append(title,detail);view.append(item);
    }
    for(const m of info.missing){
      const p=document.createElement("p");
      p.textContent=(m.actor||"待補資料")+" · "+m.reason;
      view.append(p);
    }
    return;
  }
  if(input.question && Array.isArray(input.universe)){
    const info=await api("hypogen/v7/open",input);
    if(!key||raw!==$("gap-body").value)return;
    const view=$("gap-out");
    view.textContent=info.question+" · "+info.candidates[0].as_of+" 截止，以下為情境試算，非查證結論";
    for(const c of info.candidates){
      const item=document.createElement("details"), title=document.createElement("summary");
      title.textContent=c.name+" · "+c.target+" · 營收 "+fmt(c.point[0])+" 百萬 · EPS "+fmt(c.point[3])+" 元";
      const detail=document.createElement("span");
      detail.textContent="毛利率 "+fmt(c.point[1])+"%，營業利益 "+fmt(c.point[2])+" 百萬。已公告 "+c.months_seen+" 個月，尚需 "+fmt(c.remaining_m)+" 百萬。"+
        (c.alternate_last_month_m==null?"":"依過去 "+c.completion_n+" 季末月比例推估 "+fmt(c.alternate_last_month_m)+" 百萬。")+
        (c.checks[0]?.check||"")+" "+(c.worlds?.counterexample?.test||"");
      item.append(title,detail);view.append(item);
    }
    return;
  }
  if(input.current && input.market){
    const v=await api("hypogen/v6/news",input);
    if(!key||raw!==$("gap-body").value)return;
    const t=v.payload, h=t.估值倍數變化與所需獲利變化百分比;
    const words=[input.current.code+" → "+v.peer+"（待驗證）",t.假設路徑,t.注意,
      "前案 "+(v.memory.join("、")||"尚無"),
      "相對本益比 −5%、持平、+5% 時，所需獲利變化依序為 "+
        ["-5","0","5"].map(k=>fmt(h[k])+"%").join("、"),
      "固定相對倍數所需 EPS "+(t.固定相對倍數所需EPS==null?"缺少適用共識":fmt(t.固定相對倍數所需EPS,3)+" 元")];
    $("gap-out").textContent=words.join("。");
    return;
  }
  if(input.context){
    const v=await api("hypogen/v5/news-gap",input);
    if(!key||raw!==$("gap-body").value)return;
    const side=n=>n===1?"跑贏":n===-1?"落後":"觀望";
    const reason={agree:"兩者一致",cold:"歷史不足",keep:"不足以改判",veto:"撤銷方向",flip:"翻轉方向",add:"新增方向"};
    $("gap-out").textContent=input.context.news.code+" · V5 "+side(v.direction)+"（"+reason[v.action]+"）。原生 "+side(v.raw)+"，規則 "+side(v.rule)+"。可比歷史 "+v.n+" 筆，收縮分數分別為 "+fmt(v.raw_score*100,3)+"% 和 "+fmt(v.rule_score*100,3)+"%。";
    return;
  }
  const v4=input.news?await api("hypogen/v4/news-gap",input):null;
  const m=v4?v4.v3:await api("hypogen/v3/news-gap",input), d=m.diagnostic, r=d.baseline;
  if(!key||raw!==$("gap-body").value)return;
  const context=v4?"V4 "+v4.label+" · "+({1:"跑贏",0:"觀望","-1":"落後"})[v4.direction]+
    " ｜ 事件反應 "+fmt(v4.z)+" 倍日波動，法人淨買占比 "+(input.flow==null?"缺資料":fmt(100*input.flow)+"%")+
    "，同業本益比溢價 "+(v4.premium==null?"缺資料":fmt(100*v4.premium)+"%")+"。"+v4.check+"　":"";
  $("gap-out").textContent=context+r.code+" · "+r.fy+" 年 EPS 調整 "+fmt(100*r.revision)+
    "%，事前相對走勢 "+fmt(100*r.runup)+"%，事件反應 "+fmt(100*r.reaction)+
    "%，剩餘差距 "+fmt(100*r.gap)+"%（對數）。"+
    " V3 暫判「"+m.label+"」，"+m.action+"，"+m.outlook+"。"+m.reason+"。"+m.check+
    " V1 對照："+r.hypothesis+
    " 修正與事件反應"+d.label+"。若全由相對本益比變化解釋，需變動 "+fmt(100*d.relative_pe_change)+"%。"+d.question;
});
function resetReaction(){
  $("gap").open=false;$("gap-body").value=$("gap-file").value=$("gap-out").textContent="";
  $("reaction").open=false;$("reaction-input").value="";cleanReaction();
}
$("reaction-demo").onclick=()=>{
  cleanReaction();$("reaction-input").value=pretty(sample.reaction);
};
$("reaction-input").oninput=cleanReaction;
$("reaction-run").onclick=()=>run(async()=>{
  cleanReaction();
  const before=$("reaction-input").value,body=JSON.parse(before);
  const report=await api("hypogen/v1/reaction",body);
  if(!key||before!==$("reaction-input").value)return;
  const side=report.direction===1?"跑贏":report.direction===-1?"落後":"不判方向";
  $("reaction-result").textContent=report.code+" "+report.period+"　"+
    (report.precision==="date"?"僅日期，敏感度測試":"已知公告時間")+"　"+
    "相對加權指數預測為「"+side+"」。EPS 變動項 "+fmt(report.eps_signal,4)+
    "，公告前相對對數報酬 "+fmt(report.relative_runup,4)+"，方向分數 "+fmt(report.score,4)+"。分數不代表報酬率。";
  $("reaction-save").disabled=false;
  $("reaction-save").onclick=()=>download(body,"Hypogen-Reaction-"+report.code+"-"+report.period);
});
function logout(){
  resetReaction();
  clearDraft();key="";user=sample=current=parent=null;offset=0;requestId="";
  for(const id of ["token","payload","import","csv"]) $(id).value="";
  for(const id of ["list","report","identity","domains","workspace","request"]) $(id).replaceChildren();
  $("account").hidden=$("desk").hidden=$("compose").hidden=true;
  $("welcome").hidden=false;fail();$("token").focus();
}
$("exit").onclick=()=>location.reload();
window.addEventListener("pagehide",logout);
$("login").onsubmit=event=>{
  event.preventDefault();
  run(async()=>{
    key=$("token").value.trim();$("token").value="";
    user=await api("me");sample=await api("sample");
    $("identity").textContent=roles[user.role]+" · "+user.name;
    $("workspace").textContent=user.workspace+"　/　"+roles[user.role];
    $("heading").textContent=({analyst:"我的預測",reviewer:"覆核與對帳",reader:"已核准研究"})[user.role];
    $("new").hidden=user.role!=="analyst";$("domains").textContent=user.domains.join("、");
    $("account").hidden=$("desk").hidden=false;$("welcome").hidden=true;
    await list();
  })
};
function mark(){
  document.querySelectorAll(".ticket").forEach(btn=>btn.setAttribute("aria-current",String(current?.id===btn.dataset.ticket)));
}
async function list(select){
  const rows=await api(`records?offset=${offset}&limit=21`);
  $("count").textContent=rows.length?`${offset+1}–${offset+Math.min(rows.length,20)}`:"0 件";
  $("pages").hidden=offset===0&&rows.length<=20;
  $("prev").disabled=offset===0;$("next").disabled=rows.length<=20;
  $("list").innerHTML=rows.slice(0,20).map(r=>`<button class="ticket" data-ticket="${r.id}">${esc(r.code)}　${esc(r.issuer)}
    <span class="row"><span>${r.period} · ${r.origin==="example"?"示範":esc(r.as_of)}</span>${pill(r.state)}</span></button>`).join("")||'<span class="muted">暫無案件</span>';
  $("compose").hidden=true;$("report").hidden=false;
  if(rows.length) await openRecord(select||rows[0].id);
  else{
    current=null;
    $("report").innerHTML=`<section class="card empty"><small>RESEARCH QUEUE</small><h2>${user.role==="analyst"?"建立第一筆預測":"尚無可檢視的預測"}</h2><p>${({analyst:"先用合成案例測試毛利率、量價和轉折判斷。",reviewer:"分析師送件後，即可逐筆核對資料。",reader:"只有通過覆核的案件會顯示在這裡。"})[user.role]}</p>${user.role==="analyst"?'<button id="start">用合成範例開始</button>':""}</section>`;
    if($("start"))$("start").onclick=()=>compose(sample.submission);
  }
}
$("prev").onclick=()=>run(async()=>{offset=Math.max(offset-20,0);await list()});
$("next").onclick=()=>run(async()=>{offset+=20;await list()});
$("refresh").onclick=()=>run(()=>list(current?.id));
$("list").onclick=e=>{const b=e.target.closest(".ticket");if(b)run(()=>openRecord(b.dataset.ticket,true))};
function focusPanel(){
  if(window.innerWidth<741)$("content").scrollIntoView({block:"start"});
}
async function openRecord(id,focus=false){
  const record=await api("records/"+id);
  current=record;mark();$("compose").hidden=true;$("report").hidden=false;
  render(record);if(focus)focusPanel();
}
function compose(packet,prior=null){
  resetReaction();$("reaction").hidden=!!prior;
  $("audit-demo").hidden=!!prior;
  fail();parent=prior;requestId=crypto.randomUUID();
  $("request").textContent="送件編號 "+requestId.slice(0,8);
  $("compose-title").textContent=prior?"修訂退回案件":"建立季度預測";
  $("integrated").hidden=$("strategy").hidden=$("valuation").hidden=$("example").hidden=!!prior;$("payload").value=packet?pretty(packet):"";
  clearDraft();$("report").hidden=true;$("compose").hidden=false;focusPanel();
}
$("new").onclick=()=>compose(null);
$("cancel").onclick=()=>{$("compose").hidden=true;$("report").hidden=false;fail()};
$("example").onclick=()=>{$("payload").value=pretty(sample.submission);clearDraft()};
$("integrated").onclick=()=>{$("payload").value=pretty(sample.integrated.submission);clearDraft()};
$("strategy").onclick=()=>{$("payload").value=pretty(sample.strategy.submission);clearDraft()};
$("valuation").onclick=()=>{
  const demo=structuredClone(sample.submission);
  const packet=demo.data.packet;
  packet.as_of="2025-09-30";
  for(const q of packet.quarters){
    q.gross_m+=56;q.operating_m+=56;q.net_m+=56;q.eps=q.net_m/q.shares_m;
  }
  demo.catalog.find(x=>x.field==="gross_pct").value=20.5;
  demo.pricing={code:packet.code,as_of:packet.as_of,close:19.4,comparable:true,
    history_pe:{"2025-01":14,"2025-02":14.5,"2025-04":13,"2025-05":15,"2025-07":17,"2025-09":14},
    peers:{"1001":12,"1002":18,"1003":15,"1004":13,"1005":16},
    source:"https://example.org/fiction/prices",locator:"合成範例，月末本益比與同業清單"};
  $("payload").value=pretty(demo);clearDraft();
};
$("template").onclick=()=>download(sample.submission,"hypogen-synthetic");
$("import").onchange=()=>run(async()=>{
  const file=$("import").files[0];if(!file)return;
  $("import").value="";if(file.size>262144)throw Error("匯入的檔案須小於 256 KiB。");
  $("payload").value=pretty(JSON.parse(await file.text()));clearDraft();
});
$("send").onclick=()=>run(async()=>{
  const obj=JSON.parse($("payload").value);
  const r=await api("records",{...obj,request_id:requestId,parent},previewDigest);
  offset=0;$("payload").value="";await list(r.id);focusPanel()
});
const shareName=s=>({reported:"已提供加權平均股數",implied_median:"歷史反推股數，須另查",unstable_or_missing:"分母不足，暫停核准"})[s]||"待核對";
function intakeCard(a){
  if(!a)return "";
  return `<div class="step"><b>已核對 ${a.quarters.length} 季損益</b>　歷史 ${a.months} 個月，當季 ${a.observed} 個月<br>${shareName(a.method)}
    <details><summary>逐季核對表與來源摘要</summary>
    <p>金額為百萬元，股數為百萬股。差額為單季營收減三個月合計。請另核對原公告。</p>
    <div class="qtable"><table><thead><tr><th>季別</th><th>輸入</th><th>月報合計</th><th>季度營收</th><th>差額</th><th>容差</th><th>歸母淨利</th><th>股數</th><th>EPS</th></tr></thead><tbody>
    ${a.quarters.map(q=>`<tr><td>${esc(q.period)}</td><td>${q.kind==="ytd"?"累計":"單季"}</td><td>${fmt(q.monthly_total_m,3)}</td><td>${fmt(q.revenue_m,3)}</td><td>${fmt(q.gap_m,3)}</td><td>${fmt(q.limit_m,3)}</td><td>${fmt(q.net_m,3)}</td><td>${fmt(q.shares_m,3)}</td><td>${fmt(q.eps)}</td></tr>`).join("")}
    </tbody></table></div><code>${esc(a.sha256)}</code></details></div>`;
}
$("csv-template").onclick=()=>run(async()=>{
  const {csv_text}=await api("intake/template");
  const url=URL.createObjectURL(new Blob(["\ufeff",csv_text],{type:"text/csv;charset=utf-8"}));
  const a=document.createElement("a");a.href=url;a.download="Hypogen-Desk-V8.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),10000);
});
$("csv").onchange=()=>run(async()=>{
  const file=$("csv").files[0];if(!file)return;
  $("csv").value="";clearDraft();
  if(file.size>65536)throw Error("CSV 限 64 KiB 以內。");
  const before=$("payload").value, active=requestId;
  const csv_text=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());
  const obj=await api("intake",{csv_text});
  if(active!==requestId||!user||before!==$("payload").value)throw Error("草稿已變更，請再匯入一次。");
  const {intake_csv,...rest}=obj.submission;
  $("payload").value=pretty({...rest,intake_csv});clearDraft();
  $("checks").innerHTML=intakeCard(obj.audit);
});
function driverRow(v,title){
  const change=x=>x==null?"—":((x>1?"+":"")+fmt((x-1)*100)+"%");
  return `<tr><td>${title}</td><td>${change(v.volume_ratio)}</td><td>${change(v.price_ratio)}</td><td>${change(v.cost_ratio)}</td></tr>`;
}
function evidence(record){
  const r=record.report, used=new Set(r.rechecks.map(s=>s.field));
  return record.sources.map(s=>{
    const state=used.has(s.item)?"補查採用":r.unused.includes(s.item)?"未採用":"";
    return `<div class="source"><b>${esc(fields[s.item]||s.item)}</b>　${esc(s.as_of||"歷史資料")} ${s.obtained?"取得 "+esc(s.obtained):""} ${state}<br>${esc(s.locator)}<br>${record.origin==="example"?esc(s.url):`<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.url)}</a>`}</div>`;
  }).join("");
}
function controls(rec){
  const r=rec.report, review=user.role==="reviewer";
  if(rec.state==="returned"&&user.role==="analyst")return '<div class="card"><button id="revise">保留原稿並修訂</button></div>';
  if(!review)return "";
  if(rec.state==="pending")return `<div class="card"><small>REVIEW</small><h2>覆核結論</h2>
    <p>核准後，工作區讀者即可看到這一版。請先比對原始來源。</p>
    <label><input type="checkbox" id="checked">已核實資料來源、口徑和可見日期</label>
    ${r.triggers.map(k=>`<label><input type="checkbox" name="ack" value="${k}">已確認　${flags[k]}</label>`).join("")}
    <label for="note">覆核意見（至少六個字，退回也需填寫）</label>
    <textarea id="note" maxlength="1000" rows="3"></textarea>
    <div class="actions"><button id="approve" ${r.decision==="blocked"?"disabled":""}>核准此版本</button><button class="ghost" id="return">退回補件</button></div></div>`;
  if(rec.state!=="approved")return "";
  const form=rec.origin==="example"?(r.period===sample.strategy.settlement.actual.period?(rec.submission?.research_options?.chain?sample.integrated.settlement:sample.strategy.settlement):sample.settlement):{code:r.code,basis:r.eps_basis,unit:"TWD_m",locator:"",actual:{period:r.period,published:"",source:"",revenue_m:null,gross_m:null,operating_m:null,net_m:null,eps:null,shares_m:null}};
  return `<div class="card"><small>ACTUALS</small><h2>登錄實績</h2><p>這一步只可執行一次。請先核對公司、季別、EPS 口徑與公告日。${r.intake?"請在 net_m 填寫歸母淨利，並使用同口徑基本 EPS。":""}${rec.origin==="example"?"已填入合成數字。":""}</p>
    <textarea id="actual" rows="12" spellcheck="false">${esc(pretty(form))}</textarea>
    <label><input id="confirm" type="checkbox">已核對實績，確認鎖定</label><button id="settle">對帳並鎖定</button></div>`;
}
function hypothesesCard(r){
  if(!r.hypotheses?.length)return "";
  const scenario={lower:"保守",base:"基準",upper:"樂觀",same_sales:"同營收反例"};
  return '<details><summary>V1 財務假說與查證條件</summary><p>以下以原始財報推演，追加查證後的單季預測另列。</p>'+
    r.hypotheses.map(h=>`<div class="step"><b>${esc(scenario[h.case]||h.case)}</b>　${esc(h.mechanism)}
      <p>${esc(h.claim)}</p><p>${esc(h.check)}</p></div>`).join("")+'</details>';
}
function horizonCard(r){
  const h=r.horizon_v9;
  if(!h)return "";
  const header='<section class="step horizon"><small>V9　/　四季 EPS 與十二個月估值 · 僅供研究</small>';
  if(h.status==="no_shares")return header+"<p>缺可核實的股數，四季試算暫停。</p></section>";
  const m=h.valuation, labels={no_market:"未附月底估值資料，僅試算 EPS。",basis:"每股口徑尚未核對。",loss:"近四季 EPS 非正，停用本益比。",forecast_loss:"未來四季 EPS 試算非正，停用該情境估值。",short_history:"需至少六個月、跨三季的正本益比。",short_peers:"同業正本益比不足五家。"};
  const line=(name,i)=>'<tr><td>'+esc(name)+'</td>'+["trailing","v6","persist","reverse"].map(k=>'<td>'+fmt(i==null?h.totals[k]:h.paths[k][i],3)+'</td>').join("")+'</tr>';
  const check=h.threshold==null?"兩種假說預測相同，下一季 EPS 無法區分。":
    '若 '+esc(h.periods[1])+' 單季 EPS '+(h.persist_if==="above"?"高於":"低於")+' <b>'+fmt(h.threshold,4)+'</b> 元，延續假說會較接近實績。反向則較支持消退。';
  return header+`
    <h3>這一季的獲利變化會維持多久？</h3>
    <p>首季沿用 V6 試算。消退情境的後三季沿用去年同期，延續情境則把首季年增減額逐季減半。反轉情境以相反方向試算。</p>
    <div class="seasons"><table><thead><tr><th>元／股</th><th>去年</th><th>消退</th><th>延續</th><th>反轉</th></tr></thead>
    <tbody>${h.periods.map(line).join("")}${line("合計",null)}</tbody></table></div>
    <p class="sub">${check}</p>
    ${m.status==="available"?`<h3>${esc(m.due)} 月底情境價　${fmt(m.prices.both)} 元</h3>
    <p>期初 ${fmt(m.close)} 元。以歷史 ${fmt(m.history)}、同業 ${fmt(m.peer)} 及現行 ${fmt(m.spot)} 倍的中位數 ${fmt(m.combined)} 倍試算，維持期初價格需四季 EPS ${fmt(m.implied_eps,3)} 元。</p>
    <details><summary>拆開 EPS 和估值倍數的影響</summary><p>原估 × 歷史倍數　${fmt(m.prices.v4_history)} 元<br>只換 EPS　${fmt(m.prices.eps_only)} 元<br>只換倍數　${fmt(m.prices.pe_only)} 元<br>兩者都換　${fmt(m.prices.both)} 元</p>
    <p>${m.band?"價格壓力範圍 "+fmt(m.band[0])+" 至 "+fmt(m.band[1])+" 元。":"含非正 EPS 情境，停算價格範圍。"} 使用 ${m.months} 個歷史月份和 ${m.peers} 家同業。</p></details>`:`<p>${labels[m.status]||"缺少估值資料。"}</p>`}
    <p class="muted">僅為情境比較，無涵蓋率保證。正式覆核與對帳仍採單季原估。</p></section>`;
}
function repricingCard(r){
  const a=r.repricing_v16,b=r.multiple_v17;
  if(!a||!b)return "";
  const title='<h3>V16–V17　十二個月股價試算</h3>';
  const reasons={before_fit:"基準日早於 2024 年 6 月。",short_prior:"基準月以前需至少五個月的正本益比。",
    no_shares:"缺可用股數。",loss:"過去四季合計 EPS 非正。",forecast_loss:"預估四季合計 EPS 非正。",
    basis:"每股口徑不可比。",no_market:"未提供月底估值資料。"};
  if(a.status!=="research")return title+'<p>'+esc(reasons[a.status]||"缺可比資料。")+"</p>";
  return title+'<p>'+esc(a.due)+' 到期。V16 直接估計 '+fmt(a.price)+' 元（'+fmt(a.change*100)+'%）。</p>'+
    '<p>V17 以 EPS '+fmt(b.estimated_eps,3)+' 元乘以動態本益比 '+fmt(b.dynamic_pe)+' 倍，得到 '+fmt(b.price)+' 元（'+fmt(b.change*100)+'%）。期初本益比為 '+fmt(b.spot_pe)+' 倍。</p>'+
    '<p class="muted">僅調整 EPS 為 '+fmt(b.eps_only)+' 元，僅調整倍數為 '+fmt(b.pe_only)+' 元。歷史回放未超越原方向判斷，維持研究用途。</p>';
}
function distributionCard(r){
  const a=r.regime_v19,b=r.joint_v20,g=r.selective_v21;
  if(!a||!b||!g)return "";
  const title='<h3>V19　市場狀態</h3>';
  if(!a.snapshot)return title+'<p>未附當月市場快照。可在 research_options.market 加入廣度與波動資料，或載入整合範例。</p>';
  const m=a.snapshot,states={advance:"普漲",decline:"普跌",mixed:"分歧",stress:"高波動",reversal:"反轉"};
  const market=title+'<p>'+esc(m.month)+'　'+esc(states[a.state])+'　'+fmt(m.n,0)+' 檔。前後兩段三個月的上漲比例為 '+
    fmt(m.prior_breadth*100,1)+'% → '+fmt(m.breadth*100,1)+'%，波動倍數 '+fmt(m.turbulence)+'。</p>';
  if(b.status!=="research")return market+'<p>需具備 V16 估值條件才能試算 V20、V21。</p>';
  const reason={stress:"市場波動過高",unstable:"逐月排除後方向不穩定",low_confidence:"方向機率未達 60%"};
  const verdict=g.status==="selected"?(g.direction===1?"偏漲":"偏跌"):"暫不判斷，"+(reason[g.status]||"資料不足");
  return market+'<h3>V20　獲利與本益比聯合估計</h3><p>'+esc(b.due)+' 價格中位數 '+fmt(b.price)+' 元，模型中央 80% 區間為 '+
    fmt(b.interval80[0])+' 至 '+fmt(b.interval80[1])+' 元。模型上漲機率 '+fmt(100*b.p_up,1)+'%。</p>'+
    '<h3>V21　選擇性預測</h3><p><b>'+esc(verdict)+'</b>。輪流排除八個訓練起算月，上漲機率為 '+
    fmt(100*g.fold_range[0],1)+'% 至 '+fmt(100*g.fold_range[1],1)+'%。</p>'+
    '<p class="muted">機率未校準。歷史 540 筆的區間涵蓋率為 70.4%，篩選後命中率未勝過同批全猜跌。僅供研究。</p>';
}
function excessCard(r){
  const x=r.excess_v22;
  if(!x)return "";
  const title='<h3>V22　十二個月超額報酬</h3>';
  if(x.status!=="research")return title+'<p>缺可比估值，請核對 V16 的試算條件。</p>';
  const pp=v=>(v>0?"+":"")+fmt(100*v,2)+" 個百分點";
  return title+'<p>'+esc(x.due)+' 到期。相對上市股中位數 <b>'+pp(x.vs_market)+'</b>，相對同業中位數 <b>'+pp(x.vs_peers)+'</b>。</p>'+
    '<p>兩者相差 '+pp(x.implied_sector_spread)+'，代表推估的產業相對市場差距。兩個基準都排除本公司。</p>'+
    '<p>移除預估 EPS 後重估，相對同業為 '+pp(x.peer_without_eps)+'。納入預估 EPS 後改變 '+pp(x.eps_delta)+'。</p>'+
    '<p class="muted">正值代表預估跑贏基準，仍可能下跌。490 筆歷史試算未穩定優於零超額。僅供研究。</p>';
}
function advancedCard(r){
  const g=r.stopping_v13,t=r.transmission_v14,e=r.expectation_v15;
  if(!g||!t||!e)return "";
  const d=g.decision;
  const gate=g.policy==="v13"?(d?
    '第二項候選為'+esc(d.name)+'。依 '+fmt(d.issuers,0)+' 家公司估算，扣一個標準誤後的改善為 '+fmt(d.lower,4)+' 元。'+
    (g.status==="insufficient_gain"?"未達公司數或成本門檻，已停止。":"達到門檻，進行第二次查核。"):"本案未進入第二次查證。"):
    "本次沿用 V12。可在草稿上方切換至 V13，檢查第二次查證的必要性。";
  const paths=t.paths.map(x=>'<details class="propagation"><summary>'+x.actors.map(esc).join(' → ')+
    '　'+(x.status==="outside_quarter"?"跨季暫停":x.status==="unknown_exposure"?"曝險待查":"營收變動 "+fmt(x.revenue_delta_m,2)+" 百萬元")+'</summary>'+
    x.hops.map(h=>'<p><b>'+esc(h.product)+'</b>　'+fmt(h.lag_days,0)+' 天，'+esc(h.arrival)+'。'+esc(h.check)+'</p><p class="muted">'+esc(h.locator)+'　'+esc(h.source)+'</p>').join("")+
    (x.eps_delta==null?"":'<p>假設增量淨利率 '+fmt(t.incremental_net_pct)+'%，單季 EPS 變動 '+fmt(x.eps_delta,4)+' 元。</p>')+
    (x.favors_shock?'<p>若季營收'+(x.favors_shock==="above"?"高於":"低於")+fmt(x.revenue_midpoint_m)+' 百萬元，這條路徑比原估更接近實績。</p>':"")+'</details>').join("");
  const a=e.rolling,f=e.fiscal;
  const market=a?.implied?
    '<p>歷史與同業倍數對應的四季 EPS 為 '+fmt(a.low,3)+' 至 '+fmt(a.high,3)+' 元。模型為 '+fmt(a.model_eps,3)+' 元，'+
    (a.direction===1?"全部情境較高。":a.direction===-1?"全部情境較低。":"情境有重疊或有非正 EPS，暫不判方向。")+'</p>':
    '<p>缺足夠的可比月底估值資料，無法反推市場門檻。</p>';
  return '<section class="step horizon"><h3>V13　是否繼續查證</h3><p>'+gate+'</p>'+
    '<h3>V14　跨公司傳導</h3>'+(paths?'<p>'+esc(t.event.description)+'，變動 '+fmt(t.event.change_pct)+'%。各路徑獨立試算，不能相加。</p>'+paths:
    '<p>'+(t.status==="no_event"?"未附帶來源的外部事件。":"找不到兩段內可達本公司的路徑。")+'</p>')+
    '<h3>V15　市場預期差</h3>'+market+(f?'<p>'+esc(e.year)+' 年 EPS 試算 '+fmt(f.model_eps,3)+' 元，含已公告 '+fmt(f.reported_eps,3)+' 元。'+
    (e.quote?esc(e.quote.analysts)+' 位分析師共識 '+fmt(f.consensus_eps,3)+' 元，差額 '+fmt(f.gap_eps,3)+' 元。':'沒有同年度、同口徑的共識。')+'</p>':'')+
    '<p class="muted">價格反推是假設情境。獲利差距無法直接推論股價方向。</p>'+repricingCard(r)+distributionCard(r)+excessCard(r)+'</section>';
}
function researchCard(r){
  const g=r.graph_v11,v=r.guard_v10,q=r.acquisition_v12;
  if(!g||!v||!q)return "";
  const labels={disagree:"壓力範圍包含期初價，方向不明。",nonpositive_scenario:"存在非正 EPS 情境。",no_market:"未附月底估值資料。",no_shares:"缺可核實股數。"};
  const guard=v.status==="scenario"?
    "各情境方向一致。距期初最近的情境價為 "+fmt(v.target)+" 元，保留原價差的 "+fmt(v.weight*100,1)+"%。":
    "暫不給方向。"+(labels[v.status]||"估值條件不足，詳見 V9。");
  const reasons={insufficient_gain:"V13 提早停止",two_checks:"V13 完成兩次查證",missing:"未取得同口徑財報",complete:"三項已查完",budget:"已達次數上限",low_value:"下一項預期改善不足以抵銷成本"};
  const skipped={months:"缺少當季前兩個月營收",zero:"上季 EPS 為零",before_holdout:"僅適用 2026Q2 起的案件",extra_evidence:"有額外證據或稀釋 EPS",guidance:"另有指引或成本證據",missing_shares:"缺可核實股數"};
  const stop=q.status==="skip"?(skipped[q.reason]||"不在模型適用範圍"):reasons[q.status];
  const nodes={volume:"銷量",price:"單價",unit_cost:"單位成本",revenue:"營收",gross_pct:"毛利率",cost_pct:"營業費用率",below_pct:"稅後淨調整率",operating:"營業利益",net:"淨利",eps:"EPS"};
  const chain=id=>{
    const edge=g.edges.find(([a])=>a===id);
    if(!edge)return '<b>'+esc(nodes[id])+'</b>';
    return '<b>'+esc(nodes[id])+'</b><span>'+(edge[2]==="-"?"−":"+")+' →</span>'+chain(edge[1]);
  };
  const cases=g.cases.map(c=>'<details><summary>'+esc(c.name)+'　EPS 變動 '+fmt(c.swing,3)+' 元</summary>'+
    '<div class="drivers">'+chain(c.node)+'</div><p>'+esc(c.question)+' '+esc(c.mechanism)+'</p><p>由 '+fmt(c.base_pct)+'% 改用去年同期 '+fmt(c.prior_pct)+'%，EPS 為 '+fmt(c.alternative_eps,3)+' 元。損平線 '+fmt(c.breakeven_pct)+'%。</p>'+
    (c.favors_prior==="tie"?"兩個假設相同。":"若實績"+(c.favors_prior==="above"?"高於":"低於")+fmt(c.threshold_pct,3)+"%，去年同期較接近實績。")+'</details>').join("");
  const trace=q.steps.map((s,i)=>'<p><b>'+(i+1)+'　'+esc(q.target)+' '+esc(s.name)+'</b>　'+(s.answer_pct==null?"缺資料":fmt(s.answer_pct)+'%')+
    '　EPS '+fmt(s.before_eps,3)+' → '+fmt(s.after_eps,3)+' 元</p>'+
    '<details><summary>這次為何先查這項</summary>'+s.options.map(o=>esc(o.name)+'　預期淨改善 '+fmt(o.net_gain,5)+' 元').join('<br>')+'</details>').join("");
  return '<section class="step horizon"><small>Core '+esc(r.core_version||"1.2")+'　/　研究試算，不改正式預測</small>'+
    '<h3>V10　估值方向</h3><p>'+guard+'</p>'+
    '<h3>V11　影響獲利的假說</h3>'+
    (cases?'<p>以最近四季推估單季 EPS '+fmt(g.eps,3)+' 元。固定營收與股數，每次只改一項比率。展開各項可查看影響路徑，正負號表示同向或反向。</p>'+cases+'<p class="muted">'+esc(g.comparison_period)+' 對照財報　'+esc(g.published_at)+'　'+esc(g.source)+'</p>':'缺股數，暫停試算。')+
    '<h3>V12　逐項查證</h3><p>剩餘額度中使用 '+fmt(q.used,0)+' / '+fmt(q.budget,0)+' 次，每次成本折合 EPS '+fmt(q.cost,4)+' 元。'+esc(stop)+'。</p>'+
    trace+(q.source?'<p class="muted">資料發布於 '+esc(q.published_at)+'　'+esc(q.source)+'</p>':'')+'</section>';
}
function inquiryCard(r){
 const v=r.inquiry_v8;if(!v)return "";
 const title='<div class="step shadow"><small>V8　/　下一筆證據 · 僅供研究</small>';
 if(v.gross==null)return title+'<p>'+esc(v.reason)+'</p></div>';
 const pick=["skip","deferred"].includes(v.status)?esc(v.reason):'優先查 '+esc(v.target)+' '+esc(v.name)+'。'+(v.status==="missing"?'歷史欄位不足，保留原試算。':'來源 '+esc(v.source)+' · '+esc(v.published)+'。歷史值 '+fmt(v.answer,2)+'%，單項試算 EPS '+fmt(v.eps,3)+' 元。');
 return title+'<p><b>'+pick+'</b></p><p>毛利率損平線 '+fmt(v.breakeven,2)+'%，每增加 1 個百分點，EPS 增加 '+fmt(v.unit,3)+' 元。其餘假設固定。</p>'+
 '<p>① 產品組合改善或單位成本下降。若毛利率達 '+fmt(v.high,2)+'%，EPS 為 '+fmt(v.eps_high,3)+' 元。對照同產品實現單價及單位成本，確認價差是否擴大。</p>'+
 '<p>② 降價或存貨跌價侵蝕毛利。若毛利率為 '+fmt(v.low,2)+'%，EPS 為 '+fmt(v.eps_low,3)+' 元。核對 '+esc(v.previous)+' 期末存貨、跌價損失與本季交付或取消訂單。合約負債無法代替在手訂單。</p>'+
 '<p>兩端取上季、去年同期與 V6 試算的極值。僅採用 '+esc(v.cutoff)+' 前可取得的同口徑資料，缺證據等下一次公告再核對。</p>'+
 (v.options?'<details><summary>查核價值與可得率</summary>'+v.options.map(o=>esc(o.name)+'　歷史取得 '+o.answered+'/'+o.n+'　預期誤差減少 '+fmt(o.gain,5)+' 元').join('<br>')+'</details>':'')+'</div>';
}
function turnCard(r){
  const t=r.turn_v7;if(!t)return "";
  const skip={months:"需要當季前兩月營收",zero:"上季 EPS 為零",before_holdout:"模型僅用於 2026Q2 起的案件",extra_evidence:"額外證據或稀釋 EPS 超出模型範圍",guidance:"另有指引或成本證據",missing_shares:"股數不足"};
  const labels={profit:"轉盈方向",persistence:"過去三季盈虧",last_size:"上季 EPS 幅度",eps_trend:"上季變動",margin4:"原估損平距離",margin6:"試算損平距離",relative_eps:"相對 EPS",prior_op:"上季營益率",cost_change:"成本率變化",cost_range:"成本率波幅",below_change:"淨調整變化",nonop:"淨調整偏離",sales:"營收季變動",yoy:"月營收年變動",signal:"營運篩查",abstain:"篩查棄判"};
  return '<div class="step shadow"><small>V7　/　研究用排序 · 未通過升級門檻</small><p>'+(t.status==="research"?
  '<b>'+(t.direction==="to_loss"?"轉虧":"轉盈")+'分數 '+fmt(100*t.score,1)+'/100</b>　V6 毛利率高於損平線的幅度（負值代表低於） '+fmt(t.gap_pp,2)+' 個百分點</p><p>主要模型項目（對數勝算） '+t.terms.map(([k,v])=>labels[k]+(v>0?" +":" ")+fmt(v,2)).join("、")+'。分數僅供排序，未校準為發生機率。':skip[t.status]||"暫停計算")+'</p></div>';
}
function shadowCard(r,a){
  const s=r.v6_shadow;
  if(!s)return "";
  const reason={missing_shares:"缺可靠股數，暫停 EPS 比較。",months:"僅在當季前兩個月營收齊備時試算。",guidance:"已有獨立毛利率或成本證據，保留原判斷。"};
  return `<div class="step shadow"><small>V6　/　毛利率試算 · 不影響核准與對帳</small>
    ${s.reason?`<p>${reason[s.reason]}</p>`:`<p><b>EPS　${fmt(r.v3.eps,3)} → ${fmt(s.eps,3)} 元</b>　差額 ${s.delta>0?"+":""}${fmt(s.delta,3)} 元</p>
    <p>原估毛利率 ${fmt(r.v3.gross_pct)}%，上季 ${fmt(s.previous_pct)}%，去年同季 ${fmt(s.seasonal_pct)}%。三者取中位數為 ${fmt(s.gross_pct)}%。${s.applied?"營收、費用率、淨調整率及股數固定。":"原估已在範圍內。"}${a?" 實績對照的絕對誤差為 "+fmt(Math.abs(s.eps-a.eps),3)+" 元。":""}</p>`}
  </div>`;
}
function render(rec){
  const r=rec.report,d=r.drivers,interval=r.interval,v=r.v3,a=rec.actual;
  const risk=r.triggers.map(t=>flags[t]).join("、");
  const stat=(label,k,n,unit="")=>`<div class="stat">${label}<strong>${fmt(v[k],n)}${unit}</strong>V2　${fmt(r.v2[k],n)}${unit}</div>`;
  const below=rec.actions?.[0]?.note;
  const coverage=interval.status==="empirical"?`${fmt(interval.lower)} 至 ${fmt(interval.upper)} 元，n = ${interval.n}，目標涵蓋 90%`:`未提供，${interval.status==="no_shares"?"缺可靠股數":"可用歷史 "+interval.n+" 筆"}`;
  $("report").innerHTML=`<section class="card">
    <div class="row"><small>${rec.origin==="example"?"合成示範 · ":""}${r.period}　/　${esc(r.as_of)} 截止　/　${r.budget} 個月營收</small>${pill(rec.state)}</div>
    <div class="row"><h2>${esc(r.code)}　${esc(r.issuer)}</h2><div class="actions"><button id="print" class="ghost">列印</button><button id="download" class="ghost">下載紀錄</button></div></div>
    <div class="muted">${esc(r.sector)}　·　金額為新台幣百萬元　·　${basis[r.eps_basis]} EPS 為元</div>
    <div class="stats">${stat("EPS","eps",3)}${stat("毛利率","gross_pct",2,"%")}${stat("營收","revenue_m",1)}${stat("營業利益","operating_m",1)}</div>
    ${intakeCard(r.intake)}${hypothesesCard(r)}
    ${shadowCard(r,a)}${turnCard(r)}${inquiryCard(r)}${horizonCard(r)}${researchCard(r)}${advancedCard(r)}
    ${risk?`<div class="note"><b>${r.decision==="blocked"?"暫停核准":"覆核重點"}</b><p>${risk}</p></div>`:""}
    ${below?`<p>覆核意見　${esc(below)}</p>`:""}
    ${rec.submission?.parent?`<p>修訂自 <button class="ghost" id="parent">${esc(rec.submission.parent.slice(0,8))} 原稿</button></p>`:""}
    ${a?`<h3>實績與誤差</h3><table><tr><th>指標</th><th>V3</th><th>實績</th><th>預測 − 實績</th></tr>${[["營收",v.revenue_m,a.revenue_m],["毛利率 %",v.gross_pct,100*a.gross_m/a.revenue_m],["營業利益",v.operating_m,a.operating_m],["EPS",v.eps,a.eps]].map(([k,p,t])=>`<tr><td>${k}</td><td>${fmt(p,3)}</td><td>${fmt(t,3)}</td><td>${fmt(p-t,3)}</td></tr>`).join("")}</table>
    <div class="source">公告日 ${esc(a.published)}　${esc(rec.actual_locator)}<br>${rec.origin==="example"?esc(a.source):`<a href="${esc(a.source)}" target="_blank" rel="noopener noreferrer">${esc(a.source)}</a>`}</div>`:""}
  </section>
  <section class="card"><small>01　/　EARNINGS</small><h3>會跨過損益兩平嗎？</h3>
    <div class="split"><div class="sub">點估 <b>${calls[r.point_turn.crossing]||"暫不判斷"}</b>上季 EPS ${fmt(r.previous.eps)} 元，本季 ${fmt(v.eps)} 元</div>
    <div class="sub">獨立營運篩查 <b>${calls[r.screen.call]||"證據不足"}</b>僅提示覆核，不覆寫點估</div></div>
    <p>在目前的費用與業外假設下，毛利率達 <b>${fmt(r.point_turn.gross_zero_pct)}%</b> 時損益兩平。月營收趨勢為${regimes[r.regime.status]}。</p>
    <div class="muted">EPS 經驗區間　${coverage}<br>前季資料與同業校準　同公司 ${r.weights.issuer_n} 筆，同業 ${r.weights.peer_n} 筆，全體 ${r.weights.global_n} 筆</div>
    <details><summary>檢視損益推導</summary>
    <p>營收 ${fmt(v.revenue_m)} × 毛利率 ${fmt(v.gross_pct)}% ＝ 毛利 ${fmt(v.gross_m)}。扣除費用 ${fmt(v.gross_m-v.operating_m)}，加回業外與稅後影響 ${fmt(v.net_m-v.operating_m)}，淨利為 ${fmt(v.net_m)}。</p>
    <p>採用股數 ${fmt(r.shares_m)} 百萬股（${esc(r.share_method)}）。顯示值經四捨五入。</p></details>
  </section>
  <section class="card"><small>02　/　DRIVERS</small><h3>量價與單位成本</h3>
    <p>${d.status==="unresolved"?"目前證據無法唯一拆解。先保留同一營收下的其他解釋。":"以下推算取決於所附證據及口徑一致的假設。"}</p>
    ${d.lead?`<table><tr><th>相對上季</th><th>量</th><th>單價</th><th>單位成本</th></tr>${driverRow(d.lead,"首選")}${d.alternatives.map((v,i)=>driverRow(v,"替代 "+(i+1))).join("")}</table>`:""}
    <div class="muted">${esc(d.question)}</div>
  </section>
  <section class="card"><small>03　/　EVIDENCE</small><h3>自動複查　${r.rechecks.length} 筆</h3>
    ${r.rechecks.map((q,i)=>`<div class="step"><b>${i+1}　${fields[q.field]}</b>　EPS ${fmt(q.before_eps,3)} → ${fmt(q.after_eps,3)} 元<br>${esc(q.check)}<br><span class="muted">${esc(q.source)}</span></div>`).join("")}
    ${r.checks.length?`<p><b>仍待查證</b></p>${r.checks.map(q=>`<p>${esc(q.check)}</p>`).join("")}`:""}
    <details><summary>資料來源與日期（${rec.sources.length}）</summary>${evidence(rec)}</details>
    <details><summary>版本與稽核歷程</summary><p>模型 ${esc(r.model)}　個案 ${esc(rec.id)}</p><p>輸入摘要<br><code>${esc(rec.input_digest)}</code></p>
    ${rec.audit.map(x=>`<div class="step">${x.seq}　${statuses[x.kind]}　${esc(x.actor)}<br>${esc(x.stamp)}<br><code>${esc(x.seal)}</code></div>`).join("")}</details>
    ${rec.submission?`<details><summary>原始送審資料</summary><code>${esc(pretty(rec.submission))}</code></details>`:""}
  </section><div class="controls">${controls(rec)}</div>`;
  $("print").onclick=()=>window.print();
  $("download").onclick=()=>download(rec,`Hypogen-${rec.code}-${rec.period}-${rec.id.slice(0,8)}`);
  if($("parent"))$("parent").onclick=()=>run(()=>openRecord(rec.submission.parent,true));
  if($("revise"))$("revise").onclick=()=>{
    const input={...rec.submission};delete input.request_id;delete input.parent;compose(input,rec.id)
  };
  for(const action of ["approve","return"]) if($(action))$(action).onclick=()=>run(async()=>{
    const note=$("note").value.trim();
    if(note.length<6) throw Error("請填寫至少六個字的覆核意見。");
    const acknowledged=Array.from(document.querySelectorAll("input[name=ack]:checked"),x=>x.value);
    await api("records/"+rec.id+"/decision",{seal:rec.seal,action,note,checked:$("checked").checked,acknowledged});
    await list(rec.id);$("content").scrollIntoView();
  });
  if($("settle"))$("settle").onclick=()=>run(async()=>{
    if(!$("confirm").checked)throw Error("請先核對實績並勾選確認。");
    await api("records/"+rec.id+"/settlement",{...JSON.parse($("actual").value),seal:rec.seal});
    await list(rec.id);$("content").scrollIntoView();
  })
}
function clearDraft(preserveAudit=false){
  if(preserveAudit===true)$("audit-result").replaceChildren();
  else clearAudit();
  $("checks").replaceChildren();
  previewDigest="";$("send").disabled=true;$("draft").replaceChildren();$("draft").hidden=true;
  try{const data=JSON.parse($("payload").value);$("budget").value=String(data.budget??2);$("policy").value=data.research_options?.stopping??"v12"}
  catch{$("budget").value="2";$("policy").value="v12"}
}
$("payload").oninput=clearDraft;
$("policy").onchange=()=>run(async()=>{
  const data=JSON.parse($("payload").value);
  data.research_options={...data.research_options,stopping:$("policy").value};
  $("payload").value=pretty(data);clearDraft(true)
});
$("budget").onchange=()=>run(async()=>{
  const data=JSON.parse($("payload").value);
  data.budget=Number($("budget").value);
  $("payload").value=pretty(data);clearDraft(true)
});
$("preview").onclick=()=>run(async()=>{
  clearDraft(true);
  const before=$("payload").value;
  const {report:r,preview_digest:proof}=await api("preview",{...JSON.parse(before),request_id:requestId,parent});
  if(before!==$("payload").value)throw Error("輸入已變更，請重新試算。");
  previewDigest=proof;
  $("draft").innerHTML=`<small>草稿　·　未送審　·　${esc(r.core_schema)}</small><h3>${esc(r.issuer)}　${r.period}</h3><p>營收 ${fmt(r.v3.revenue_m)} 百萬元，毛利率 ${fmt(r.v3.gross_pct)}%，EPS <b>${fmt(r.v3.eps,3)}</b> 元。</p>
    ${intakeCard(r.intake)}${hypothesesCard(r)}
    ${shadowCard(r,null)}${turnCard(r)}${inquiryCard(r)}${horizonCard(r)}${researchCard(r)}${advancedCard(r)}
    ${r.rechecks.map(q=>`<div class="step">${fields[q.field]}　EPS ${fmt(q.before_eps,3)} → ${fmt(q.after_eps,3)} 元</div>`).join("")}
    <div class="note">${r.triggers.map(t=>flags[t]).join("、")||"待覆核者查證"}。送審後原稿將鎖定。</div>
    <button type="button" class="ghost" id="export-core">匯出股鏡試算資料</button>
    <p class="muted">含財報、來源與待查證據，不含工作區校準紀錄。只在受信任的主機重算。</p>`;
  $("export-core").onclick=()=>{
    const {data:{packet,sector,evidence=[]},catalog=[],budget=2,pricing,query_cost,research_options}=JSON.parse(before);
    download({packet,sector,evidence,catalog,budget,pricing,query_cost,research_options},`Hypogen-Core-${r.code}-${r.period}`);
  };
  $("draft").hidden=false;$("send").disabled=false;
  $("draft").scrollIntoView({block:"nearest"});
});

function clearAudit(){
  $("audit-file").value="";$("audit-data").value="";$("audit-text").value="";
  $("audit-item").replaceChildren();$("audit-meta").textContent="";
  $("audit-paste").open=false;
  $("audit-result").replaceChildren();
}
function auditItems(){
  const obj=JSON.parse($("payload").value);
  return [...(obj.data?.evidence||[]),...(obj.catalog||[])];
}
function auditSelection(){
  const item=auditItems()[Number($("audit-item").value)];
  $("audit-text").value="";
  $("audit-meta").textContent=item?
    item.source+" · "+item.locator+" · "+item.published+" 發布，"+item.obtained+" 取得":
    "草稿沒有補充證據。可匯入文件並從中搜尋。";
}
$("audit-paste").ontoggle=()=>{
  if(!$("audit-paste").open)return;
  try{
    $("audit-item").replaceChildren(...auditItems().map((item,i)=>new Option(fields[item.field]||item.field,i)));
    auditSelection();
  }catch{$("audit-meta").textContent="請先載入草稿或輸入有效資料。"}
};
$("audit-item").onchange=auditSelection;
$("audit-add").onclick=()=>run(async()=>{
  const item=auditItems()[Number($("audit-item").value)];
  const text=$("audit-text").value;
  if(!item||!text.trim())throw Error("請選取欄位並貼入原文。");
  const {source,locator,published,obtained}=item;
  const bundle=JSON.parse($("audit-data").value||"{}");
  bundle.documents??=[];
  if(!bundle.documents.some(d=>d.source===source&&d.text===text)){
    bundle.documents.push({source,locator,published,obtained,text});
  }
  $("audit-data").value=pretty(bundle);
  $("audit-text").value="";
  $("audit-result").replaceChildren();
  $("audit-meta").textContent="已加入 "+bundle.documents.length+" 份原文。";
});
$("audit-demo").onclick=()=>{
  if(parent)return;
  const base=structuredClone(sample.submission);
  const [gross,below,volume]=base.catalog;
  base.catalog=[gross];
  $("payload").value=pretty(base);clearDraft();
  const doc=({source,locator,published,obtained},text)=>({source,locator,published,obtained,text});
  $("audit-data").value=pretty({
    documents:[doc(gross,"東嶼晶材 2025Q3 預期毛利率 14.9%。")],
    archive:[doc(below,"東嶼晶材 2025Q3 業外稅後增額為新台幣12百萬元。"),
             doc(volume,"東嶼晶材 2025Q2 同口徑出貨量季比1.03倍。")],
    policy:{max_queries:2,max_documents:3,max_units:5}
  });
};
$("audit-data").oninput=()=>$("audit-result").replaceChildren();
$("audit-file").onchange=()=>run(async()=>{
  const f=$("audit-file").files[0];if(!f)return;
  $("audit-file").value="";$("audit-result").replaceChildren();
  if(f.size>262144)throw Error("文件超過 256 KiB。");
  $("audit-data").value=pretty(JSON.parse(await f.text()));
});
const reasons={
  wrong_period:"來源季度與目標季不符",wrong_metric:"營益率無法替代毛利率",wrong_unit:"變動百分點無法用作毛利率",ambiguous_values:"同段多個數值，請核對歸屬",
  missing_original:"未附原文",unknown_date:"發布或取得日期不明",outside_cutoff:"日期不合",
  date_mismatch:"日期與候選不符",changed_snapshot:"文件版本不符",not_original:"非原始揭露",
  unbound:"請核對公司、季別、指標與單位",quote_mismatch:"引文不符",value_mismatch:"數字不符",
  conflict:"多份文件互相矛盾",conflicting_rows:"同份文件數字衝突",negative_or_correction:"否定或更正，需人工覆核",
  inconsistent:"財務口徑矛盾",same_value:"數值重複",existing_guidance:"已有指引",range:"超出欄位範圍",
  precision:"精度不足",no_locator:"缺少定位"
};
const auditStops={core_limit:"試算次數用完",query_limit:"補查次數用完",document_limit:"文件額度用完",
  cost_limit:"成本額度不足",incomplete:"文件超出額度，暫不採用",unresolved:"仍有待核項目",no_gap:"本輪已無待查問題",
  low_value:"低於影響門檻",blocked:"缺少必要資料",missing:"無符合來源",matched:"已比對",review:"待核對"};
$("audit-run").onclick=()=>run(async()=>{
  const before=$("payload").value, text=$("audit-data").value;
  if(!before.trim()||!text.trim())throw Error("請先載入草稿並加入原文，或載入查核範例。");
  const {data:{packet,sector,evidence=[]},catalog=[],budget=2,pricing,query_cost,research_options}=JSON.parse(before);
  const request={packet,sector,evidence,catalog,budget,pricing,query_cost,research_options};
  const box=$("audit-result");
  box.replaceChildren();
  const r=await api("hypogen/v1/analyst/evidence",{...JSON.parse(text),request});
  if(text!==$("audit-data").value||before!==$("payload").value||!user)return;
  box.innerHTML=`<div class="step"><small>本機試算　/　未送審</small>
    <h3>補查前後 EPS　${fmt(r.initial_eps,4)} → ${fmt(r.final_eps,4)} 元</h3>
    <p>補查 ${r.usage.queries} 次，讀取 ${r.usage.documents} 份，使用 ${r.usage.units} / ${r.policy.max_units} 成本單位。${esc(auditStops[r.stop]||r.stop)}。</p>
    ${r.searches.map(s=>`<p><b>${esc(fields[s.field])}</b> · ${esc(auditStops[s.status]||s.status)}<br>${esc(s.check)}<br>EPS ${fmt(s.before_eps,4)} → ${fmt(s.after_eps,4)}</p>`).join("")}
    ${r.ledger.map(x=>`<div class="source"><b>${esc(fields[x.field])}</b>　<span class="pill ${x.used?"":"warn"}">${x.used?"試算採用":esc(reasons[x.reason]||"未採用")}</span>
      <p>${esc(x.quote||x.locator||"請補原文")}</p>${esc(x.source)} ${x.line?"· 第 "+x.line+" 行":""}</div>`).join("")}
    ${r.remaining.length?`<details><summary>仍待釐清的問題（${r.remaining.length}）</summary>${r.remaining.map(q=>`<p><b>${esc(fields[q.field])}</b>　${esc(q.check)}</p>`).join("")}</details>`:""}
    <p class="muted">試算不含工作區校準。下載的查核紀錄含引用原文，請保留在私人端。</p>
    <div class="actions"><button id="audit-export">下載查核紀錄</button><button id="audit-core" class="ghost">匯出已核對的試算輸入</button></div></div>`;
  $("audit-export").onclick=()=>download(r,"Hypogen-Evidence-"+packet.code);
  $("audit-core").onclick=()=>download(r.request,"Hypogen-Core-Checked-"+packet.code);
  box.scrollIntoView({block:"nearest"});
});
