const el = id => document.getElementById(id)
const offline = JSON.parse(el('examples')?.textContent || 'null')
const api = '/earnings/tw/analyst-v2'
const firms = Array.from(el('issuer').options)
const names = Object.fromEntries(firms.map(o => [o.value, o.text.split(' ')[0]]))
const money = (x, digits = 2) => x == null ? '—' : x.toLocaleString('zh-TW', {
  maximumFractionDigits: digits, minimumFractionDigits: digits
})
const delta = x => x == null ? '—' : (x > 0 ? '+' : '') + money(x)
const pct = x => x == null ? '—' : money(x) + '%'
const change = x => delta(100 * (x - 1)) + '%'
const frac = (hits,n) => n ? `${hits} / ${n}` : '—'
const esc = x => String(x).replace(/[&<>"']/g, c => ({
  '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
}[c]))
const link = (url, text) => /^https:\/\//.test(url) ?
  `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)} ↗</a>` : esc(text)
const table = (head, rows) => `<div class="wrap"><table>
  <thead><tr>${head.map(t => `<th scope="col">${t}</th>`).join('')}</tr></thead>
  <tbody>${rows.map(r => `<tr>${r.map(t => `<td>${t}</td>`).join('')}</tr>`).join('')}</tbody>
</table></div>`
const turnName = k => ({to_loss:'轉虧',to_profit:'轉盈',break_even:'損益兩平',no_cross:'未翻轉'})[k] ?? '無法判斷'
const driverNames = {bits_asp:'南亞科 · 位元出貨與 ASP',wafer_proxy:'台積電 · 約當晶圓與每片營收',shipment_proxy:'聯電 · 晶圓與每片營收'}
const go = (code, period, label) => `<button data-code="${code}" data-period="${period}">${label} ↗</button>`
const versions = [['flat','上季'],['v1','V1'],['v2','V2']]
const effects = [
  ['營收','sales'],['毛利率','gross_rate'],['營業費用及其他','operating_expenses'],
  ['業外、稅及其他','below_operating'],['股數與四捨五入','denominator']
]
let page = 'overview', budget = 2, revealed = false, ticket = 0, exported, summaries, stability

function robustness(d) {
  const {leave_one_out,online} = stability[budget]
  const e=online.eps, g=online.gross_pct
  return `<section class="robust">
    <h2>平均誤差降低，轉折也會更準嗎？</h2>
    <p>額外實驗 · 對每家公司分別用過去已公布的誤差，更新「沿用上季、V1、V2」的權重。毛利率和 EPS 分開加權，不改動主模型。</p>
    ${table(['新增 57 案','V2','動態加權'],[
      ['毛利率誤差（百分點）',money(g.v2_mae),money(g.hedge_mae)],
      ['EPS 誤差（元）',money(e.v2_mae,3),money(e.hedge_mae,3)],
      ['盈虧翻轉命中',frac(d.v2.turn.tp,e.crossings),frac(e.hits,e.crossings)],
      ['誤報',d.v2.turn.fp,e.false_alarms]
    ])}
    <p class="info">權重可限制累計誤差比事後最佳固定方法多出多少。它不能保證轉折命中。這是看過回測後加入的診斷。</p>
    <details><summary>依序排除一家，看結論是否改變</summary>
      <p>每格為 V1 → V2 的平均絕對誤差。排除只影響統計，沒有重訓。</p>
      ${table(['排除','毛利率（百分點）','EPS（元）'],Object.entries(leave_one_out).map(([code,x])=>{
        const pair=k=>money(x[k].v1,3)+' → '+money(x[k].v2,3)
        return [names[code],pair('gm_mae_pp'),pair('eps_mae')]
      }))}
      <p>事後每家公司各挑一個固定方法的 EPS 誤差為 ${money(e.best_per_issuer_mae,3)} 元。加權法比它多 ${money(e.regret_per_quarter,3)} 元，這批輸入算出的理論上限為每案多 ${money(e.bound_per_quarter,3)} 元。上限只約束整批平均差額。</p>
    </details>
  </section>`
}

function bars(d, title, field, digits) {
  const max = Math.max(...versions.map(([k]) => d[k][field]), 1e-10)
  return `<div class="pair"><h3>${title}</h3>${versions.map(([key,label]) =>
    `<div class="bar ${key}"><span>${label}</span><i style="width:${100*d[key][field]/max}%"></i><b>${money(d[key][field],digits)}</b></div>`
  ).join('')}</div>`
}

function overview(data) {
  const group = el('group').value, rows = data[group], d = rows[budget]
  const a = d.v1, b = d.v2, t = b.turn
  const count = n => frac(n,d.n_eps)
  const factors = Object.entries(d.factors).map(([kind,item]) =>
    `<h3>${driverNames[kind]}</h3>${table(['假說','出貨','價格','雙中'],[
      ['全部看增',item.both_up],['V1 固定單位成本',item.v1_fixed_cost_per_unit],['V2 首選',item.v2]
    ].map(([k,s]) => [k,frac(s.volume,s.n),frac(s.price,s.n),frac(s.joint,s.n)]))}`).join('')
  const keys = Object.keys(names).filter(k => group==='additional' || (group==='without_2408' && k!=='2408')
    || (group==='new_issuer' && ['2337','2409'].includes(k)))
  return `<section class="hero">
    <h2>${esc(el('group').selectedOptions[0].text)}　·　當季月報 ${budget} 筆</h2>
    <p>兩版採用相同的營收與股數。以下為平均絕對誤差，越短越準。</p>
    <div class="barbox">${bars(d,'毛利率誤差（百分點）','gm_mae_pp',2)}${bars(d,'EPS 誤差（元／股）','eps_mae',3)}</div>
    <p>與 V1 相比，V2 的毛利率在 ${frac(d.gm_improved,d.n)} 案較準，EPS 在 ${count(d.eps_improved)} 案較準。兩版營收 MAPE 都是 ${pct(d.sales_mape)}。</p>
    <div class="note">${t.actual ? `實際翻轉 ${t.actual} 次。V2 抓到 ${t.tp} 次，漏掉 ${t.fn} 次，另外誤報 ${t.fp} 次。` : '這組沒有實際轉盈轉虧，無法衡量召回率。'}</div>
  </section>
  <section>
    <h2>獲利改善與盈虧翻轉</h2>
    ${table(['指標','V1','V2'],[
      ['EPS 季變動方向',count(a.eps_direction),count(b.eps_direction)],
      ['EPS 正負與零',count(a.eps_sign),count(b.eps_sign)],
      ['轉盈命中',frac(a.turn.to_profit,d.turns_by_type.to_profit),frac(t.to_profit,d.turns_by_type.to_profit)],
      ['轉虧命中',frac(a.turn.to_loss,d.turns_by_type.to_loss),frac(t.to_loss,d.turns_by_type.to_loss)],
      ['合計誤報',a.turn.fp,t.fp],
      ['營業利益翻轉',frac(a.op_turn.tp,a.op_turn.actual),frac(b.op_turn.tp,b.op_turn.actual)]
    ])}
    <p class="info">壓力測試有 ${d.review_flags} 案跨過損益兩平，當中 ${d.turns_flagged} 案真的翻轉。這是複查名單，未算入方向命中。</p>
    <div class="actions">${go('2408','2025Q3','開發案 · 南亞科 2025Q3')}${go('2409','2025Q4','友達 2025Q4')}${go('2408','2022Q4','南亞科 2022Q4')}</div>
  </section>
  ${group==='additional' ? robustness(d) : ''}
  ${keys.length ? `<section><h2>各公司表現</h2><p>數字由 V1 排到 V2，分別以百分點及元／股計。按公司可檢查該公司最近一季。</p>
    ${table(['公司','季數','毛利率誤差','EPS 誤差'],keys.map(c=>{
      const g=data[c][budget]
      const pair=f=>`${money(g.v1[f])} → ${money(g.v2[f])}`
      return [go(c,'2026Q3',names[c]),g.n,pair('gm_mae_pp'),pair('eps_mae')]
    }))}</section>`:''}
  <section><h2>量價方向可否同時猜中？</h2><p>V1 原本未指定首選，這裡固定取它的單位成本不變情境作對照。只有南亞科的 ASP 方向取自公告。每片營收含組合與匯率影響，和 ASP 分開算。</p>
    ${factors || '<p>這組沒有可配對的量價公告。</p>'}
    <small>共 ${d.n} 案，其中 ${d.n-Object.values(d.factors).reduce((n,x)=>n+x.observed,0)} 案沒有可比的雙因素標籤，未計入量價分母。</small>
  </section>
  <section><h2>增加月報後，誤差怎麼變？</h2>
    ${table(['當季月報','營收 MAPE','V2 毛利率誤差','V2 EPS 誤差'],rows.map((r,i)=>[
      i+' 筆',pct(r.sales_mape),money(r.v2.gm_mae_pp,2),money(r.v2.eps_mae,3)
    ]))}
    <p class="muted">營收越準，獲利誤差仍可能變大。起估日為首月月底和上季財報日兩者較晚者，查一筆與兩筆均以季末月 20 日為資料截止日。</p>
  </section>`
}

function reviewSection(r) {
  const s = r.review, q = s.actual, d = s.drivers
  const errors = s.eps_errors
  const bridge = errors.v2 ? `<h3>EPS 誤差從哪裡來？</h3>
    ${table(['差異（元／股）','V1','V2'],effects.map(([label,k]) => [
      label, delta(errors.v1[k]), delta(errors.v2[k])
    ]))}
    <p class="muted">正值代表高估。先按預估毛利率計算營收差異，再按實際營收計算毛利率差異。各項相加等於 EPS 誤差，顯示值有四捨五入。</p>` : ''
  const pair = z => z ? z.map(x=>['減','平','增'][x+1]).join(' ／ ') : '缺資料'
  const actual = `<h2>實績　·　${link(q.source, q.published+' 公司公告')}</h2>`
  return `<section class="review">${actual}
    ${table(['指標','實績','V1 誤差','V2 誤差'],[
      ['毛利率',pct(s.actual_gross_pct),delta(s.v1.gross_error_pp),delta(s.v2.gross_error_pp)],
      ['EPS',money(q.eps),delta(s.v1.eps_error),delta(s.v2.eps_error)],
    ])}
    <p>實際${turnName(s.turn)}，V1 預測${turnName(s.v1.turn)}，V2 預測${turnName(s.v2.turn)}。</p>
    <p>誤差為預測減實績，毛利率用百分點，EPS 用元／股。實際營收 ${money(q.revenue_m,0)} 百萬元，營業利益 ${money(q.operating_m,0)} 百萬元。</p>
    ${bridge}
    ${d ? `<h3>${driverNames[d.kind]}</h3><p>量與價的實際方向為 ${pair(d.actual)}，V2 為 ${pair(d.v2)}。${!d.v2?'未評分':pair(d.actual)===pair(d.v2)?'兩項都中':'未同時命中'}。</p>`:'<p>缺少兩項同口徑公告，量價未計分。</p>'}
  </section>`
}

function detail(r, custom = false) {
  const a=r.v1, b=r.v2, p=r.previous, d=r.drivers, t=r.turn, c=r.cost_model
  const low=t.stress[0].eps, high=t.stress[1].eps
  const pathNames={unit_cost:'固定單位成本',volume:'固定出貨',net_price:'固定單價'}
  const m=(name,value,sub)=>`<div class="metric"><span>${name}</span><strong>${value}</strong><small>${sub}</small></div>`
  const tag = custom ? '自訂試算' : (b.period==='2025Q3' && !['2337','2409'].includes(r.code) ? '原開發案' : '新增回放')
  const flag = t.sensitive ? '在壓力範圍內可能跨過零，應複查。' : '在這個壓力範圍內未跨過零。'
  return `<section class="hero">
    <div class="line"><h2>${esc(r.issuer)} ${r.code}　${b.period}</h2><small>${tag}　／　${r.as_of}</small></div>
    <div class="metrics">
      ${m('毛利率',pct(b.gross_pct),'V1　'+pct(a.gross_pct))}
      ${m('EPS（元）',money(b.eps),'V1　'+money(a.eps))}
      ${m('盈虧翻轉',turnName(t.crossing),'前季 EPS　'+money(p.eps))}
    </div>
    <p>${r.observations.map(o=>link(o.source,o.month+'　'+money(o.sales_m,0))).join('　') || '未使用當季月報'}　<small>新台幣百萬元</small></p>
    ${custom?'':`<button class="go" id="review">${r.review ? '隱藏實績':'揭示實績'}</button>`}
  </section>
  ${r.review?reviewSection(r):''}
  <section><h2>同一筆營收怎麼拆？</h2>
   ${!d.lead?'<p>缺少可用的正成本歷史，本季不拆量價。</p>':`
    <p>以營收及銷貨成本的變化推斷出貨量、淨單價與單位成本。模型偏好三者變化相對過去波動較小的組合。</p>
    ${table(['解釋','量','價','單位成本'],d.paths.map(o=>[
      pathNames[o.fixed] || 'V2 首選', change(o.volume_ratio),change(o.price_ratio),change(o.cost_ratio)
    ]))}
    <p class="info">${esc(d.question)} ${d.price_fragile||d.volume_fragile?'首選附近仍可改變部分方向。':''}各列都能重建同一組營收與成本，首選仍須驗證。</p>`}
  </section>
  <section><h2>毛利率要到多少才能獲利？</h2>
    <p>損益兩平為 <b>${pct(t.gross_zero_pct)}</b>，V2 與門檻相差 ${delta(t.headroom_pp)} 個百分點。${t.gross_eps_parity_pct==null?'缺少穩定股數，暫不估 EPS。':`若要與前季 EPS 持平，毛利率需達 ${pct(t.gross_eps_parity_pct)}。`}</p>
    ${r.shares_m ? `<label>試算毛利率變化（百分點）<input id="gross" type="range" min="-25" max="${Math.max(0,Math.min(25,100-b.gross_pct))}" step="0.1" value="0"></label><output for="gross" id="stress"></output>`:''}
    <p class="note ${t.sensitive?'warn':''}">用過去 ${t.residual_n} 次回推的淨利率誤差做壓測，固定其他項目，毛利率上下調 ${money(t.stress_pp)} 個百分點，EPS 為 ${money(low)} 至 ${money(high)}。${flag}這不是機率區間。</p>
  </section>
  <section><h2>從營收到每股盈餘</h2>
    ${table(['新台幣百萬元','前季','V1','V2'],[
      ['營收','revenue_m'],['毛利','gross_m'],['營業利益','operating_m'],['淨利','net_m'],['EPS（元）','eps']
    ].map(([title,k])=>[title,...[p,a,b].map(x=>money(x[k],k==='eps'?2:0))]))}
    <p>${c.method==='guidance'?'採用指引中點。':c.method==='incremental_cost'?`用前 ${c.transitions} 次季變化估計成本對營收的彈性 ${money(c.elasticity)}，再按成本率穩定程度調整。`:'成本資料不足，改採過去毛利率中位數。'}${r.share_method==='implied_median'?'股數由過去淨利及 EPS 反推。':''}</p>
    <p>${link(p.source,p.period+' 上季財報')}　<small>${esc(r.eps_basis)} · 量價季變動以同口徑等效單位表示。</small></p>
  </section>
  ${r.eps_bridge ? `<details><summary>EPS 相對上季改變的來源</summary>
    ${table(['項目','元／股'],[['營收','sales'],['銷貨成本','cogs'],['營業費用及其他','operating_expenses'],['業外、稅及其他','below_operating'],['股數與四捨五入','denominator']].map(([k,v])=>[k,delta(r.eps_bridge[v])]))}
  </details>`:''}`
}

async function request(path, opts) {
  const response = await fetch(api + path,opts)
  const data = await response.json()
  if (!response.ok) {
    const msg = Array.isArray(data.detail) ? data.detail.map(x => x.msg).join('、') : data.detail
    throw new Error(msg || '請檢查輸入資料')
  }
  return data
}

function periods(preferred) {
  const first = el('issuer').value==='2408' ? 2022*4+3 : 2024*4+2
  const options = []
  for (let i=2026*4+2; i>=first; i--) {
    const q=`${Math.floor(i/4)}Q${i%4+1}`
    options.push(new Option(q,q))
  }
  el('period').replaceChildren(...options)
  if (options.some(o=>o.value===preferred)) el('period').value=preferred
}

function renderCase(result, custom) {
  el('report').innerHTML=detail(result,custom)
  if (!el('gross')) return
  el('gross').oninput = () => {
    const change = Number(el('gross').value), b = result.v2
    const eps = b.eps + change * b.revenue_m / (100 * result.shares_m)
    el('stress').textContent = `${delta(change)} 個百分點　·　毛利率 ${pct(b.gross_pct+change)}，EPS ${money(eps)} 元`
  }
  el('gross').oninput()
}

async function load(post = false) {
  const id=++ticket, overviewMode=page==='overview'
  el('overview').setAttribute('aria-pressed',String(overviewMode))
  el('detail').setAttribute('aria-pressed',String(!overviewMode))
  el('samples').hidden=!overviewMode
  el('firms').hidden=el('dates').hidden=overviewMode
  el('import').hidden=overviewMode || !!offline
  el('invalid').textContent=''
  document.querySelectorAll('[data-n]').forEach(o=>o.setAttribute('aria-pressed',String(+o.dataset.n===budget)))
  el('download').disabled=true
  el('status').textContent='讀取中…'
  el('report').replaceChildren()
  try {
    if (overviewMode) {
      summaries ||= offline?.summary || await request('/backtest')
      stability ||= offline?.stability || await request('/stability')
      if (id!==ticket) return
      el('report').innerHTML=overview(summaries)
      exported={group:el('group').value,budget,summary:summaries[el('group').value][budget],
        stability:el('group').value==='additional' ? stability[budget] : undefined}
    } else {
      const code=el('issuer').value, period=el('period').value
      let data
      if (post) {
        data=await request('',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify(JSON.parse(el('input').value))})
      } else if (offline) {
        const {review,...draft}=offline.cases[`${code}-${period}-${budget}`]
        data=revealed ? {...draft,review} : draft
      } else {
        data=await request(`/${code}?period=${period}&budget=${budget}&stage=${revealed?'review':'draft'}`)
      }
      if(id!==ticket) return
      exported=data
      renderCase(data,post)
      if (post) el('import').open=false
    }
    el('download').disabled=false
    el('status').textContent=''
  } catch (e) {
    if (id!==ticket) return
    el('status').textContent=post ? '自訂資料未通過檢查。' : '無法載入資料。'+e.message
    if(post) el('invalid').textContent=e.message
  }
}

function reset() {
  revealed=false
  el('import').open=false
  load()
}

el('report').onclick=e=>{
  if (e.target.id==='review') {revealed=!revealed;load()}
  const target=e.target.closest('[data-code]')
  if (target) {
    el('issuer').value=target.dataset.code
    periods(target.dataset.period)
    page='detail'
    reset()
    window.scrollTo(0,0)
  }
}
for(const id of ['overview','detail']) el(id).onclick=()=>{page=id;reset()}
el('group').onchange=el('period').onchange=reset
el('issuer').onchange=()=>{periods(el('period').value);reset()}
el('steps').onclick=e=>{
  if(e.target.hasAttribute('data-n')){budget=+e.target.dataset.n;reset()}
}
el('print').onclick=()=>window.print()
el('download').onclick=()=>{
  const url=URL.createObjectURL(new Blob([JSON.stringify(exported,null,2)],{type:'application/json'}))
  const a=document.createElement('a')
  a.href=url
  a.download='Hypogen-V2-'+(exported.group || exported.code+'-'+exported.v2.period)+'.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(url),5000)
}
el('fill').onclick=async()=>{
  const id=ticket
  try {
    const data=await request(`/${el('issuer').value}?period=${el('period').value}&budget=${budget}&stage=input`)
    if(id===ticket) el('input').value=JSON.stringify(data,null,2)
  } catch(e) { if(id===ticket) el('invalid').textContent=e.message }
}
el('run').onclick=()=>load(true)
if (offline) {
  el('home').textContent='HYPOGEN　／　離線回放'
  el('home').removeAttribute('href')
}
periods('2025Q3')
load()
