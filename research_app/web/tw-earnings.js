const $ = id => document.getElementById(id);
const format = new Intl.NumberFormat("zh-TW", {maximumFractionDigits: 2});
const money = x => format.format(x);
const pct = x => (x > 0 ? "+" : "") + x.toFixed(2) + "%";
const change = (v, base) => 100 * (v / base - 1);
const labels = ["初稿", "查一筆", "加查後"];
let sequence = 0;

function node(tag, content, cls) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (content != null) el.textContent = content;
  return el;
}
function group(tag, cls, ...children) {
  const el = node(tag, null, cls);
  el.append(...children);
  return el;
}
function link(url, title) {
  const a = node("a", title);
  a.href = url;
  a.rel = "noopener noreferrer";
  a.target = "_blank";
  return a;
}
function metric(label, value) {
  return group("div", "metric", node("small", label), node("strong", value));
}
function table(head, rows) {
  const row = (cells, tag) => group("tr", "", ...cells.map(x => node(tag, x)));
  return group("table", "", group("thead", "", row(head, "th")),
    group("tbody", "", ...rows.map(cells => row(cells, "td"))));
}
function show(r, stage) {
  $("analyst").href = "/workbench/analyst-numbers?code=" + $("issuer").value;
  $("analyst").textContent = "同公司季初回放 · 分析師數字假說 ↗";
  $("analyst").hidden = stage === "custom";
  const out = $("report");
  const e = r.event, h = r.reasoning, b = r.previous_m;
  const n = r.observations.length;
  const title = (stage === "custom" ? "自訂試算　" : "") + (e ? e.issuer + " " + e.code : "月資料") + "　" + r.target;
  const hero = group("section", "hero",
    group("div", "line", node("h2", title), node("small", "查證截止 " + r.cutoff + "　·　已查 " + n + " 筆")),
    group("div", "metrics", metric("前季合計", money(b)), metric("本季暫估", money(r.lead.total_m)),
      metric("預估季變動", pct(r.lead.qoq_pct))));
  if (e) {
    hero.append(node("p", e.news), link(e.source, e.published + "　" + e.locator + " ↗"));
    if (r.guide_m) {
      const fx = e.guide.fx ? "，美元兌台幣按公司假設 " + e.guide.fx + " 換算" : "";
      const conflict = r.lead.total_m < r.guide_m[0] || r.lead.total_m > r.guide_m[1];
      hero.append(node("p", "公司指引 " + r.guide_m.map(money).join(" 至 ") + fx + "。" +
        (conflict ? "暫估落在指引外，需再核對。" : "暫估落在指引內。"), conflict ? "note warn" : "muted"));
    } else if (e.guide) {
      const same = e.guide.sign === r.lead.direction;
      hero.append(node("p", "公司預期台幣營收季" + (e.guide.sign > 0 ? "增" : "減") +
        (same ? "，與暫估方向一致。" : "，與暫估方向不同。"), same ? "muted" : "note warn"));
    } else hero.append(node("p", "未輸入同口徑的單季營收指引。", "muted"));
  }
  if (r.history_sources) {
    const refs = group("div", "line", node("small", "月營收來源　·　歷史整表含後續數字"));
    for (const [year, src] of Object.entries(r.history_sources)) refs.append(link(src, year));
    hero.append(group("details", "", node("summary", "核對前季與歷史資料來源"), refs));
  }
  out.replaceChildren(hero);
  const stories = group("section", "", node("h2", "什麼結果會推翻首選？"));
  if (h) {
    const idea = (s, label, text) => group("div", "note", node("h3", label + (r.lead.direction === s ? " · 暫列首選" : "")), node("p", text));
    stories.append(node("p", h.chain, "chain"),group("div", "grid",
      idea(1, "營收季增", h.up), idea(-1, "營收季減", h.down)),node("p", h.test));
  }
  const cases = [[ "首選", r.lead ], ["反向軌跡", r.rival], ["壓力測試", r.counterexample]]
    .filter(([,v]) => v).map(([k,v]) => [k,v.reference,money(v.total_m),pct(v.qoq_pct)]);
  stories.append(table(["情境","參照","本季營收","季變動"], cases),
    node("p", r.counterexample ?
      "剩下 " + (3-n) + " 個未查月份若平均超過 " + money(r.breakeven_per_month_m) + "，本季就成長。壓力測試把未查月均值放到門檻另一側 1%，保留已知金額。" :
      "已知月份總額已達前季，正營收假設下無法翻轉方向。",
      "muted"));
  if (!r.rival) stories.append(node("p", "歷史候選沒有反向軌跡，營收仍不足以判定唯一原因。", "note warn"));
  const details = group("details", "", node("summary", "查看首選的逐月金額"),
    table(["季內月份","營收","資料類型"], r.lead.months_m.map((x,i) => [
      "第 " + (i+1) + " 月",money(x), r.observations.some(o => Number(o.month.slice(5)) === (Number(r.target.at(-1))-1)*3+i+1) ? "實測" : "推估"])));
  stories.append(details);
  out.append(stories);
  const evidence = group("section", "", node("h2", "查證與重排"),
    node("p", (r.policy === "latest" ? "先查第二月" : "依預估誤差降幅選月") +
      "。初稿參照 " + r.prior.reference + "，目前共有 " + r.candidate_count + " 條歷史或重算軌跡。"));
  for (const obs of r.observations)
    evidence.append(group("p", "", link(obs.source, obs.month + " 月營收 ↗"), "　" + money(obs.sales_m)));
  if (r.outside.length) evidence.append(node("p", "實測超過歷史候選範圍，已依 " + r.outside.join("、") + " 的觀察重新縮放並保留舊軌跡。", "note warn"));
  if (r.revisions?.length > 1) evidence.append(table(["階段","參照","營收預估","季變動"],
    r.revisions.map((v,i) => [labels[i],v.reference,money(v.total_m),pct(v.qoq_pct)])));
  if (Object.keys(r.gains_m).length) evidence.append(table(["可查月份","預估可減少的絕對誤差"],
    Object.entries(r.gains_m).map(([m,g]) => [m, money(g)])));
  const reasons = {budget:"已用完兩筆額度。", no_opposition:"剩餘軌跡沒有反向情境，停止加查。",
    low_gain:"預估降幅未達門檻，停止加查。"};
  evidence.append(node("p", r.next_month ? "下一筆查 " + r.next_month + " 的月營收。" : reasons[r.stop], "note"),
    node("p", "加查需要正反方向並存，且預估誤差降幅至少為前季的 1%（" + money(b/100) + "）。預估降幅來自候選分布，實際也可能變差。", "muted"));
  if (stage !== "custom" && !r.review) {
    const next = stage === "draft" ? "one" : stage === "one" && r.next_month ? "auto" : "review";
    const button = node("button", next === "review" ? "核對次季財報" : "查證 " + r.next_month, "go");
    button.onclick = () => load(next);
    evidence.append(button);
  }
  out.append(evidence);
  if (r.review) {
    const v = r.review;
    const checks = r.revisions.map((s,i) => [labels[i],money(s.total_m),v.errors_pct[i].toFixed(2) + "%"]);
    for (const [label,key] of [["固定首月","first"],["固定次月","second"],["兩筆全查","both"]])
      checks.push([label, money(v.fixed_m[key]), Math.abs(change(v.fixed_m[key],v.actual_m)).toFixed(2) + "%"]);
    const review = group("section", "review", node("h2","次季公告對帳"),
      group("div","metrics",metric("正式公布營收",money(v.actual_m)),metric("實際季變動",pct(change(v.actual_m,b))),
        metric("最終方向",v.direction_hit ? "命中" : "未命中")),
      node("p", v.comment),link(v.source,v.published + "　" + v.locator + " ↗"),
      table(["估法","營收預估","絕對百分比誤差"],checks));
    hero.after(review);
  }
}
async function request(url, init) {
  const res = await fetch(url, init);
  const data = await res.json();
  if (!res.ok) throw Error(Array.isArray(data.detail) ? data.detail.map(x => x.loc.join(".") + "　" + x.msg).join(" / ") : data.detail);
  return data;
}
const url = stage => "/earnings/tw/example/" + $("issuer").value + "?stage=" + stage + "&policy=" + $("policy").value;
async function load(stage, custom) {
  const id = ++sequence;
  $("status").textContent = "計算中…";
  $("invalid").textContent = "";
  $("report").replaceChildren();
  for (const button of document.querySelectorAll("[data-stage]"))
    button.setAttribute("aria-pressed", String(stage === button.dataset.stage));
  try {
    const data = stage === "custom" ? await request("/earnings/tw/forecast?policy=" + $("policy").value,
      {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(JSON.parse(custom))}) : await request(url(stage));
    if (id !== sequence) return;
    show(data, stage);
    $("status").textContent = "";
    if (stage === "custom") $("import").open = false;
    if (id > 1) document.querySelector(".controls").scrollIntoView();
  } catch (e) {
    if (id !== sequence) return;
    $("status").textContent = "無法試算。" + e.message;
    if (stage === "custom") $("invalid").textContent = e.message;
  }
}
for (const button of document.querySelectorAll("[data-stage]")) button.onclick = () => load(button.dataset.stage);
for (const name of ["issuer", "policy"]) $(name).onchange = () => load("draft");
$("print").onclick = () => window.print();
$("load").onclick = async () => {
  try {
    $("input").value = JSON.stringify(await request(url("input")),null,2);
    $("invalid").textContent = "";
  } catch (e) { $("invalid").textContent = e.message; }
};
$("run").onclick = () => load("custom", $("input").value);
load("draft");
