"use strict";
const $ = id => document.getElementById(id);
const esc = x => String(x ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = (v,n=2) => v == null ? "—" : v.toLocaleString("zh-TW",{minimumFractionDigits:n,maximumFractionDigits:n});
const roles = {analyst:"分析師",reviewer:"覆核者",reader:"讀者"};
const flags = {no_shares:"股數不可用，禁止核准",break_even:"損益接近零",interval_crosses_zero:"EPS 區間跨零",no_calibration:"尚無足夠樣本估計區間",turn_disagreement:"轉折證據分歧或不足",regime_change:"月營收趨勢改變"};
const calls = {to_profit:"虧轉盈",to_loss:"盈轉虧",no_cross:"未翻轉",break_even:"損益兩平"};
const statuses = {pending:"待覆核",approved:"已核准",returned:"已退回",settled:"已對帳"};
const fields = {gross_pct:"毛利率",below_delta_m:"業外與稅後增額",volume_ratio:"出貨量",price_ratio:"實現單價",unit_cost_ratio:"單位成本",shares_m:"股數"};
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
function logout(){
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
  fail();parent=prior;requestId=crypto.randomUUID();
  $("request").textContent="送件編號 "+requestId.slice(0,8);
  $("compose-title").textContent=prior?"修訂退回案件":"建立季度預測";
  $("example").hidden=!!prior;$("payload").value=packet?pretty(packet):"";
  clearDraft();$("report").hidden=true;$("compose").hidden=false;focusPanel();
}
$("new").onclick=()=>compose(null);
$("cancel").onclick=()=>{$("compose").hidden=true;$("report").hidden=false;fail()};
$("example").onclick=()=>{$("payload").value=pretty(sample.submission);clearDraft()};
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
    <div class="qtable"><table><thead><tr><th>季別</th><th>輸入</th><th>差額</th><th>歸母淨利</th><th>股數</th><th>EPS</th></tr></thead><tbody>
    ${a.quarters.map(q=>`<tr><td>${esc(q.period)}</td><td>${q.kind==="ytd"?"累計":"單季"}</td><td>${fmt(q.gap_m,3)}</td><td>${fmt(q.net_m,3)}</td><td>${fmt(q.shares_m,3)}</td><td>${fmt(q.eps)}</td></tr>`).join("")}
    </tbody></table></div><code>${esc(a.sha256)}</code></details></div>`;
}
$("csv-template").onclick=()=>run(async()=>{
  const {csv_text}=await api("intake/template");
  const url=URL.createObjectURL(new Blob(["\ufeff",csv_text],{type:"text/csv;charset=utf-8"}));
  const a=document.createElement("a");a.href=url;a.download="Hypogen-Desk-V4.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),10000);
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
  const form=rec.origin==="example"?sample.settlement:{code:r.code,basis:r.eps_basis,unit:"TWD_m",locator:"",actual:{period:r.period,published:"",source:"",revenue_m:null,gross_m:null,operating_m:null,net_m:null,eps:null,shares_m:null}};
  return `<div class="card"><small>ACTUALS</small><h2>登錄實績</h2><p>這一步只可執行一次。請先核對公司、季別、EPS 口徑與公告日。${r.intake?"請在 net_m 填寫歸母淨利，並使用同口徑基本 EPS。":""}${rec.origin==="example"?"已填入合成數字。":""}</p>
    <textarea id="actual" rows="12" spellcheck="false">${esc(pretty(form))}</textarea>
    <label><input id="confirm" type="checkbox">已核對實績，確認鎖定</label><button id="settle">對帳並鎖定</button></div>`;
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
    ${intakeCard(r.intake)}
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
function clearDraft(){
  $("checks").replaceChildren();
  previewDigest="";$("send").disabled=true;$("draft").replaceChildren();$("draft").hidden=true;
  try{$("budget").value=String(JSON.parse($("payload").value).budget??2)}
  catch{$("budget").value="2"}
}
$("payload").oninput=clearDraft;
$("budget").onchange=()=>run(async()=>{
  const data=JSON.parse($("payload").value);
  data.budget=Number($("budget").value);
  $("payload").value=pretty(data);clearDraft()
});
$("preview").onclick=()=>run(async()=>{
  clearDraft();
  const before=$("payload").value;
  const {report:r,preview_digest:proof}=await api("preview",{...JSON.parse(before),request_id:requestId,parent});
  if(before!==$("payload").value)throw Error("輸入已變更，請重新試算。");
  previewDigest=proof;
  $("draft").innerHTML=`<small>草稿　·　未送審</small><h3>${esc(r.issuer)}　${r.period}</h3><p>營收 ${fmt(r.v3.revenue_m)} 百萬元，毛利率 ${fmt(r.v3.gross_pct)}%，EPS <b>${fmt(r.v3.eps,3)}</b> 元。</p>
    ${intakeCard(r.intake)}
    ${r.rechecks.map(q=>`<div class="step">${fields[q.field]}　EPS ${fmt(q.before_eps,3)} → ${fmt(q.after_eps,3)} 元</div>`).join("")}
    <div class="note">${r.triggers.map(t=>flags[t]).join("、")||"待覆核者查證"}。送審後原稿將鎖定。</div>`;
  $("draft").hidden=false;$("send").disabled=false;
  $("draft").scrollIntoView({block:"nearest"});
});
