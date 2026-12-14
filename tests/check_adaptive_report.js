// Check the embedded, offline renderer against all Python scores and all demo inputs.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const vm = require("node:vm")
const root = "docs/experiments/adaptive-disclosure/"
const page = fs.readFileSync(root+"report.html","utf8")
const fields = {diff:{value:"1", options:[{},{},{}]}}
const get = k => fields[k] ??= {value:"", options:[],add(o){this.options.push(o)}}
const ctx=vm.createContext({document:{getElementById:get},Option:function(t,v){this.value=String(v)}})
vm.runInContext(page.split("<script>")[1].split("</script>")[0],ctx)
let n=0, m=0
const panel=vm.runInContext("panel",ctx)
const [header,...data]=fs.readFileSync(root+"cases.csv","utf8").trim().split("\n")
const cols=header.split(",")
for(const line of data){
 const vals=line.split(",")
 const r=Object.fromEntries(cols.map((k,i)=>[k,vals[i]]))
 get("source").value=String(panel.findIndex(v=>v.id===r.id))
 get("pair").value=r.A+r.D
 for(const {value:k} of get("policy").options){
   get("policy").value=k
   const z=ctx.render()
   for(const [i,j] of ["hit","questions","net"].entries()){
     assert.ok(Math.abs(z[i]-Number(r[k+"_"+j]))<1e-8, r.id+" "+k+" "+j)
   }
   if(k==="reject")assert.ok(Math.abs(z[3]+Number(r.reject_coverage)-1)<1e-8)
   assert.doesNotMatch(get("paths").innerHTML,/undefined|NaN/)
   n++
 }
}
for(let b=0;b<=13;b++)for(let a=0;a<=100;a++)for(let delta=-1;delta<=1;delta++){
 if(a+delta<0||a+delta>100)continue
 get("b").value=String(b)
 get("a").value=String(a)
 get("diff").value=String(delta)
 const [who,depth,y]=ctx.trace()
 assert.equal(({A:a,D:y,K:b})[who],Math.max(b,a,y))
 assert.ok(depth<=7)
 m++
}
assert.equal(n,6336)
assert.equal(m,4214)
console.log("Verified "+n+" policy displays and "+m+" noiseless paths")
