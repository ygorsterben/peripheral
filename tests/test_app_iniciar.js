// Regressão: se a 1ª chamada da ponte falhar, iniciar() deve ser tentado de novo (app/ui/app.js).
const vm = require("vm"), fs = require("fs"), path = require("path");
const stub = () => new Proxy(function () {}, { get: (_, k) => (k === Symbol.toPrimitive ? () => "" : k === "length" ? 0 : stub()), apply: () => stub(), set: () => true });
let chamadas = 0, atualizacoes = 0;
const api = new Proxy({}, { get: (_, k) => async () => {
  if (k === "versao" && ++chamadas === 1) throw new Error("ponte instável");
  if (k === "estado") atualizacoes++;
  return k === "versao" ? { versao: "x" } : {};
} });
const ctx = { corMouse() {}, CustomEvent: class { constructor(t, o) { this.type = t; this.detail = o && o.detail; } }, MutationObserver: class { observe() {} }, ResizeObserver: class { observe() {} }, console: { error() {} }, document: stub(), location: { hash: "" }, localStorage: stub(),
  window: { pywebview: { api }, addEventListener() {}, dispatchEvent() {}, innerWidth: 1000, innerHeight: 700 },
  setInterval: (f, ms) => { if (ms === 200) ctx.tick = f; return 1; }, clearInterval() {}, setTimeout() {}, requestAnimationFrame() {} };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "app", "ui", "app.js"), "utf8"), ctx);
(async () => {
  ctx.tick(); await new Promise((r) => setImmediate(r));
  ctx.tick(); await new Promise((r) => setImmediate(r));
  await new Promise((r) => setTimeout(r, 50));
  if (chamadas < 2 || atualizacoes < 1) { console.error("FALHOU: sem nova tentativa", chamadas, atualizacoes); process.exit(1); }
  console.log("ok");
})();
