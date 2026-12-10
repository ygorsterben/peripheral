// Gerenciador de Periféricos — interface A+ (trilho de aparelhos, busca, telas). Sem bibliotecas externas.
// Fala com o Python por window.pywebview.api. Cada tela tem o seu arquivo: mouse.js, teclado.js (+ pintar.js,
// teclas.js) e inicio.js (início, cenas e busca).
"use strict";

const $ = (id) => document.getElementById(id);
const todos = (sel) => document.querySelectorAll(sel);
const NOMES_CONEXAO = { cabo: "Cabo", dongle: "Receptor 2,4 GHz", "bluetooth 5.0": "Bluetooth", "bluetooth 3.0": "Bluetooth" };
const EFEITOS_PT = {
  Fixed_on: "Cor fixa", Respire: "Respirar", Rainbow: "Arco-íris", Flash_away: "Clarão", Raindrops: "Gotas de chuva",
  Rainbow_wheel: "Roda de cores", Ripples_shining: "Ondulação", Stars_twinkle: "Estrelas", Shadow_disappear: "Sombra",
  Retro_snake: "Cobrinha", Neon_stream: "Fluxo neon", Reaction: "Reação", Sine_wave: "Onda", "Retinue scanning": "Varredura",
  "Rotating windmill": "Moinho", "Colorful waterfall": "Cascata", Blossoming: "Florescer", "Rotating storm": "Redemoinho",
  "Self-define": "Por tecla", OFF: "Desligada",
};
window.NOMES_CONEXAO = NOMES_CONEXAO;
const milhar = (n) => Number(n).toLocaleString("pt-BR");
const minutos = (m) => (m == null ? "—" : `${String(m).replace(".", ",")} min`);
const hora = (iso) => (iso ? iso.slice(11, 16) : "—");

// ---------- navegação ----------
// Endereço = "#tela" ou "#teclado/aba" (luz, pintar, teclas, geral). O trilho marca o aparelho aberto.
const ANTIGOS = { "luz-por-tecla": "teclado/pintar" };  // endereços da interface anterior
function mostrarTela() {
  let alvo = (location.hash || "#inicio").slice(1);
  alvo = ANTIGOS[alvo] || alvo;
  const [id, aba] = alvo.split("/");
  const tela = document.getElementById(id);
  const atual = tela && tela.classList.contains("tela") ? id : "inicio";
  todos(".tela").forEach((t) => t.classList.toggle("ativa", t.id === atual));
  todos(".vaga[data-ir]").forEach((v) => {
    if (v.dataset.ir === (atual === "busca-tela" ? "" : atual)) v.setAttribute("aria-current", "page");
    else v.removeAttribute("aria-current");
  });
  if (atual === "teclado" && aba) {
    const botao = document.querySelector(`#t-abas [data-aba="${aba}"]`);
    if (botao && botao.getAttribute("aria-selected") !== "true") botao.click();
  }
  window.dispatchEvent(new CustomEvent("tela", { detail: atual }));
}
function irPara(alvo) {
  if (location.hash === `#${alvo}`) mostrarTela();
  else location.hash = alvo;
}

// ---------- ajuste ao tamanho da janela ----------
// A interface é desenhada em 1180×820 (o tamanho da janela). Em outro tamanho, um zoom faz caber sem rolagem e a
// janela de dentro estica para ocupar o que sobra na outra direção.
const BASE_L = 1180, BASE_A = 820, ZOOM_MAX = 1.3;
function ajustarTela() {
  const z = Math.min(ZOOM_MAX, window.innerWidth / BASE_L, window.innerHeight / BASE_A);
  document.body.style.zoom = z;
  const j = $("janela");
  if (!j) return;
  j.style.width = `${Math.max(BASE_L, window.innerWidth / z)}px`;
  j.style.height = `${Math.max(BASE_A, window.innerHeight / z)}px`;
}
window.addEventListener("resize", ajustarTela);
window.addEventListener("hashchange", mostrarTela);
todos("[data-ir]").forEach((b) => b.addEventListener("click", () => irPara(b.dataset.ir)));

// ---------- desenho do teclado (miniatura, mesmo layout do protótipo) ----------
// rótulos curtos das teclas (desenho clicável)
const ROTULOS = { esc: "Esc", back: "⌫", del: "Del", scroll: "Scr", calc: "Calc", numlock: "Num", tab: "Tab", caps: "Caps",
  enter: "Enter", shift: "Shift", rshift: "Shift", ctrl: "Ctrl", win: "Win", alt: "Alt", ralt: "Alt", fn: "Fn",
  space: "", home: "Home", pgup: "PgUp", pgdn: "PgDn", up: "↑", down: "↓", left: "←", right: "→",
  "num/": "/", "num*": "*", "num-": "−", "num+": "+", "num.": ".", numenter: "Ent",
  num0: "0", num1: "1", num2: "2", num3: "3", num4: "4", num5: "5", num6: "6", num7: "7", num8: "8", num9: "9" };

function desenharTeclado(alvo, P, clicavel = false, rodaClicavel = false) {
  const GAP = 2, PAD = 10, NAV = 15.25, NUM = 16.5, W = 20.5;
  const Y = [0, 1.3, 2.3, 3.3, 4.3, 5.3];
  // layout real do F99 Pro; o nome de cada tecla serve para a prévia dos efeitos (colunas, fileiras, anéis...)
  const L = [];
  const put = (n, x, r, w = 1, h = 1) => L.push({ n, x, r, w, h });
  put("esc", 0, 0);
  ["f1", "f2", "f3", "f4"].forEach((k, i) => put(k, 2 + i, 0));
  ["f5", "f6", "f7", "f8"].forEach((k, i) => put(k, 6.5 + i, 0));
  ["f9", "f10", "f11", "f12"].forEach((k, i) => put(k, 11 + i, 0));
  put("del", NAV, 0); put("scroll", NUM, 0); put("calc", NUM + 1, 0);
  ["`", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "="].forEach((k, i) => put(k, i, 1));
  put("back", 13, 1, 2); put("home", NAV, 1); ["numlock", "num/", "num*", "num-"].forEach((k, i) => put(k, NUM + i, 1));
  put("tab", 0, 2, 1.5); ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p", "[", "]"].forEach((k, i) => put(k, 1.5 + i, 2));
  put("\\", 13.5, 2, 1.5); put("pgup", NAV, 2); ["num7", "num8", "num9"].forEach((k, i) => put(k, NUM + i, 2)); put("num+", NUM + 3, 2, 1, 2);
  put("caps", 0, 3, 1.75); ["a", "s", "d", "f", "g", "h", "j", "k", "l", ";", "'"].forEach((k, i) => put(k, 1.75 + i, 3));
  put("enter", 12.75, 3, 2.25); put("pgdn", NAV, 3); ["num4", "num5", "num6"].forEach((k, i) => put(k, NUM + i, 3));
  put("shift", 0, 4, 2.25); ["z", "x", "c", "v", "b", "n", "m", ",", ".", "/"].forEach((k, i) => put(k, 2.25 + i, 4));
  put("rshift", 12.25, 4, 1.75); put("up", 14.25, 4); ["num1", "num2", "num3"].forEach((k, i) => put(k, NUM + i, 4)); put("numenter", NUM + 3, 4, 1, 2);
  put("ctrl", 0, 5, 1.25); put("win", 1.25, 5, 1.25); put("alt", 2.5, 5, 1.25); put("space", 3.75, 5, 6.25); put("ralt", 10, 5); put("fn", 11, 5, 1.25);
  put("left", 13.25, 5); put("down", 14.25, 5); put("right", NAV, 5); put("num0", NUM, 5, 2); put("num.", NUM + 2, 5);
  const caps = ["#D9DAD3", "#C4C7C2", "#A2A7A5", "#7A8180", "#5A6162", "#454A4D"];
  alvo.style.cssText = `position:relative;width:${PAD * 2 + Math.round(W * P) - GAP}px;height:${PAD * 2 + Math.round(6.3 * P) - GAP}px;` +
    "border-radius:10px;background:linear-gradient(180deg,#24272B,#15171A);box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 10px 24px rgba(31,35,40,.28)";
  alvo.replaceChildren(...L.map((k) => {
    const s = document.createElement(clicavel ? "button" : "span");
    s.className = "tecla";
    if (clicavel) {
      s.type = "button";
      s.textContent = ROTULOS[k.n] ?? k.n.toUpperCase();
      s.setAttribute("aria-label", `Tecla ${k.n === "space" ? "Espaço" : ROTULOS[k.n] || k.n}`);
    }
    s.dataset.x = (k.x + k.w / 2) / W;
    s.dataset.nome = k.n;
    s.dataset.l = k.x; s.dataset.t = Y[k.r]; s.dataset.w = k.w; s.dataset.h = k.h; s.dataset.r = k.r;
    s.dataset.y = (Y[k.r] + k.h / 2) / 6.3;
    s.style.cssText = `position:absolute;left:${PAD + Math.round(k.x * P)}px;top:${PAD + Math.round(Y[k.r] * P)}px;` +
      `width:${Math.round(k.w * P) - GAP}px;height:${Math.round(k.h * P) - GAP}px;border-radius:3px;background:${caps[k.r]};` +
      "box-shadow:inset 0 -2px 0 rgba(0,0,0,.2)" +
      (clicavel ? `;border:0;padding:3px 5px;cursor:pointer;display:flex;align-items:flex-end;justify-content:${k.w > 1.4 ? "flex-start" : "center"};` +
        `font:600 ${Math.round(P / 4)}px/1 var(--fonte);text-transform:uppercase;color:${k.r < 3 ? "#4A4F54" : "#E6E8E6"}` : "");
    return s;
  }));
  const roda = document.createElement(rodaClicavel ? "button" : "span");
  const kd = Math.round(1.3 * P);
  roda.style.cssText = `position:absolute;left:${PAD + Math.round((NUM + 2.4) * P)}px;top:${PAD - 4}px;width:${kd}px;height:${kd}px;` +
    "border-radius:50%;background:conic-gradient(from 200deg,#F2F3F1,#9DA1A3,#E8E9E6,#8C9093,#F2F3F1);box-shadow:0 2px 5px rgba(0,0,0,.5)";
  if (rodaClicavel) {  // aba Teclas: o apertar da roda é a entrada 108 da tabela (girar não é trocável)
    roda.type = "button";
    roda.className = "tecla roda";
    roda.dataset.nome = "roda";
    roda.setAttribute("aria-label", "Apertar a roda de volume");
    roda.style.cssText += ";border:0;padding:0;cursor:pointer";
  }
  alvo.append(roda);
}

function iluminarTeclado(t) {
  // miniatura do início: a cor do efeito atual; efeitos com várias cores (ou "colorido") viram um arco-íris
  const ligado = t.conectado !== false && t.efeito_nome && t.efeito_nome !== "OFF";
  const multi = t.colorido || ["Rainbow", "Rainbow_wheel", "Rotating windmill", "Colorful waterfall", "Blossoming"].includes(t.efeito_nome);
  const porTecla = t.efeito_nome === "Self-define" ? (t.por_tecla || {}) : null;
  todos("#mini-teclado .tecla").forEach((s) => {
    let c = null;
    if (ligado) c = porTecla ? (porTecla[s.dataset.nome] ? `#${porTecla[s.dataset.nome]}` : null)
      : multi ? `hsl(${Math.round(s.dataset.x * 300)} 90% 58%)` : `#${t.cor || "9B4DFF"}`;
    s.style.setProperty("--c", c || "transparent");
    s.style.setProperty("--a", c ? String(0.4 + (t.brilho ?? 9) * 0.0667) : "0");
  });
}

// ---------- preencher com o estado ----------
function bateria(prefixo, valor) {
  const txt = valor == null ? "" : `Bateria ${valor} %${valor <= 20 ? ", carregue logo" : ""}`;
  todos(`.x-${prefixo}-bat`).forEach((e) => { e.textContent = txt; });
}

function conexao(prefixo, e) {
  const txt = e.conectado ? (NOMES_CONEXAO[e.conexao] || e.conexao) : (e.da_copia ? "Desconectado (último estado lido)" : "Desconectado");
  todos(`.x-${prefixo}-ponto`).forEach((el) => el.classList.toggle("on", !!e.conectado));
  todos(`.x-${prefixo}-con`).forEach((el) => { el.textContent = txt; });
  $(`${prefixo}-aviso2`).textContent = e.aviso || "";
}

async function atualizarTela() {
  try {
    const e = await window.pywebview.api.estado();
    mostrarMouse(e.mouse || {});
    mostrarTeclado(e.teclado || {});
    mostrarInicio(e);
  } catch (err) {
    console.error(err);
  }
}

// ---------- início ----------
// O aviso "pywebview.ready" pode chegar antes deste script; por isso confere se a ponte já existe.
let iniciado = false;
function quandoPronto() {
  if (iniciado || !(window.pywebview && window.pywebview.api && window.pywebview.api.estado)) return;
  iniciado = true;
  // se a 1ª chamada à ponte falhar, libera para o intervalo de 200 ms tentar de novo
  iniciar().catch((err) => { iniciado = false; console.error(err); });
}
window.addEventListener("pywebview.ready", quandoPronto);
const espera = setInterval(() => { quandoPronto(); if (iniciado) clearInterval(espera); }, 200);

async function iniciar() {
  const v = await window.pywebview.api.versao();
  const pref = await window.pywebview.api.preferencias();
  corMouse(pref.cor_mouse || "202327");
  $("versao").textContent = `Versão beta ${v.versao}`;
  window.preferencias = pref;
  await atualizarTela();
  // aberto direto numa aba (Teclas, Luz por tecla): abre de novo, agora com o estado lido
  const aba = (location.hash.split("/")[1] || "");
  const botao = aba && document.querySelector(`#t-abas [data-aba="${aba}"]`);
  if (botao) botao.click();
  setInterval(atualizarTela, 2000);
}
desenharTeclado($("mini-teclado"), 19);
todos("#mini-teclado .tecla").forEach((s) => s.classList.add("luz"));
ajustarTela();
// depois que todos os scripts ligaram seus botões (as abas do teclado vêm em teclado.js)
window.addEventListener("DOMContentLoaded", mostrarTela);
