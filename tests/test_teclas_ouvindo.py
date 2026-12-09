"""Regressão: "Clique aqui e aperte a tecla" não pode ficar ligado depois de trocar de tipo nem engolir teclas
digitadas no diálogo de macro. Executa teclas.js de verdade no node, com DOM falso (sem hardware).
Rodar: py tests/test_teclas_ouvindo.py  (ou py -m pytest tests)"""
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
JS = r"""
const fs = require("fs"), vm = require("vm");
const ouvintes = {}, els = {};
const el = (id) => els[id] || (els[id] = { id, dataset: {}, classList: { toggle() {} }, hidden: false, value: "", open: false,
  textContent: "", setAttribute() {}, replaceChildren() {}, querySelector: () => el("q"), append() {}, close() {}, showModal() { this.open = true; },
  addEventListener(t, f) { (ouvintes[id + ":" + t] = ouvintes[id + ":" + t] || []).push(f); } });
const tipos = ["padrao", "macro"].map((t) => { const b = el("tipo-" + t); b.dataset.tipo = t; return b; });
const ctx = { $: el, todos: (q) => (q === "#k-tipos [data-tipo]" ? tipos : []), desenharTeclado() {}, ROTULOS: {}, NOMES: { midia: {}, atalho: {} },
  HID: { KeyC: [6] }, MODS: [], nomeTecla: () => "x", teclado: null, chipT() {}, atualizarTela() {}, JSON, Object, Number, Math, String, Set, Option: function () {},
  window: { pywebview: {} },
  document: { createElement: () => el("novo"), addEventListener: (t, f) => (ouvintes["doc:" + t] = ouvintes["doc:" + t] || []).push(f) } };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\n;this.T = { sel: (n) => selecionarTecla(n), t: () => trocas, set: (m) => { macros = m; }, ouv: () => ouvindoTecla };", ctx);
const T = ctx.T, tecla = () => { let prev = false; ouvintes["doc:keydown"].forEach((f) => f({ code: "KeyC", preventDefault() { prev = true; } })); return prev; };
let erros = 0; const ok = (c, m) => { if (!c) { console.log("FALHOU: " + m); erros++; } };
// 1) trocar de tipo (com macros salvas, sem abrir diálogo) desliga a escuta
T.set([{ nome: "a", eventos: [] }]); T.sel("a"); el("k-capturar"); ouvintes["k-capturar:click"][0]();
ok(T.ouv(), "clique liga a escuta");
ouvintes["tipo-macro:click"][0]();
ok(!T.ouv(), "trocar de tipo deve zerar ouvindoTecla");
ok(!tecla() && T.t().a.tipo === "macro", "tecla não pode trocar a macro escolhida");
// 2) diálogo de macro aberto: tecla digitada não é engolida
T.sel("a"); ouvintes["k-capturar:click"][0](); el("dlg-macro").open = true;
ok(!tecla(), "keydown com diálogo aberto não pode dar preventDefault");
process.exit(erros ? 1 : 0);
"""


def test_ouvindo_tecla():
    r = subprocess.run(["node", "-e", JS, str(RAIZ / "app" / "ui" / "teclas.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


if __name__ == "__main__":
    test_ouvindo_tecla()
    print("ok")
