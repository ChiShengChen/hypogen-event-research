// Compare the offline explorer to its source tables, without network access.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const vm = require("node:vm")
const root="docs/experiments/multi-driver-queries/"
const html=fs.readFileSync(root+"report.html","utf8")
const elements={}
const el=id=>elements[id]??={value:"0"}
for (const [k,v] of Object.entries({k:3,r:1,e:10,shared:0,n:100,b:0,many:3}))el(k).value=v
const ctx=vm.createContext({document:{getElementById:el}})
vm.runInContext(html.split("<script>")[1].split("</script>")[0],ctx)
const rows=fs.readFileSync(root+"summary.csv","utf8").trim().split("\n").slice(1)
for (const line of rows) {
 const [k,r,e,shared,m,mask,hit,q,a,,,,,bound]=line.split(",")
 for(const [key,v] of Object.entries({k,r,e:Math.round(100*e),shared}))el(key).value=v
 const z=ctx.update().find(x=>x[4]===m)
 assert.equal(z[5],Number(hit))
 assert.equal(z[6],Number(q))
 assert.equal(z[7],Number(a))
 assert.equal(z[8],Number(bound))
 assert.equal(z[9],Number(mask))
 assert.doesNotMatch(el("rows").innerHTML,/undefined|NaN/)
 assert.equal(el("e").disabled,shared==="1")
}
let count=0
for(let n of [10,31,64,100,500])for(let k=2;k<=12;k++)for(let b=0;b<n;b++){
 for (const [id,v] of Object.entries({n,many:k,b}))el(id).value=v
 const [fixed,low,high]=ctx.theory()
 assert.equal(fixed,(n-b)*(k-1)+(b?1:0))
 assert.equal(low,Math.ceil(Math.log2(n-b+(b?2:1))))
 assert.ok(low<=high)
 if(k===2)assert.equal(low,high)
 count++
}
console.log("Checked "+rows.length+" replay rows and "+count+" noiseless settings")
