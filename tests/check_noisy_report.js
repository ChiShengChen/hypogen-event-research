// Execute the standalone report's own renderer and compare every score to Python.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const vm = require("node:vm")
const root = "docs/experiments/noisy-disclosure/"
const report = fs.readFileSync(root + "report.html", "utf8")
const fields = {}
const field = id => fields[id] ??= {
    value: "", length: 0,
    add(option) { if (this.length++ === 0) this.value = option.value }
}
const ctx = vm.createContext({
    document: { getElementById: field },
    Option: function (label, value) { this.value = String(value) }
})
vm.runInContext(report.split("<script>")[1].split("</script>")[0], ctx)
const panel = vm.runInContext("panel", ctx)
const rates = vm.runInContext("rates", ctx)
const csv = fs.readFileSync(root + "noise.csv", "utf8").trim().split("\n")
assert.equal(panel.length, 48)
assert.equal(csv.length, 3457)
assert.equal(field("pair").length, 6)
assert.equal(field("side").length, 2)
for (const row of csv.slice(1)) {
    const [id, pair, side, eta, ...truth] = row.split(",")
    field("source").value = String(panel.findIndex(z => z.id === id))
    field("pair").value = pair
    field("pair").onchange()
    field("side").value = side
    field("rate").value = String(rates.indexOf(Number(eta)))
    field("rate").onchange()
    const scores = Array.from(field("scores").innerHTML.matchAll(/<td>([0-9]+)%<\/td>/g), m => Number(m[1]))
    assert.deepEqual(scores, truth.map(z => Math.round(100 * Number(z))), row)
    for (const id of ["given", "answer", "question", "proof", "more"]) {
        assert.doesNotMatch(field(id).textContent, /undefined|NaN/)
    }
}
console.log("Checked 3,456 views and 24,192 rendered scores")
