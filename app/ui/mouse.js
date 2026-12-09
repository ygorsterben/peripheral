// Gerenciador de Periféricos — tela do mouse (A+: desenho com os botões à esquerda, ficha de ajustes à direita).
// Usa $, todos, milhar, minutos, hora, conexao e bateria de app.js. Tudo grava no mouse na hora; Desfazer volta.
"use strict";

const API = () => window.pywebview.api;
let mouse = {};          // último estado recebido do Python
let botaoSel = 5;        // botão selecionado no mapa (numeração do software: 1..6)
let gravando = false;

const POLLINGS = [125, 250, 500, 1000];
const SONOS = [1, 2, 5, 6, 10, 15, 20, 30];
const PADRAO_DPI = [800, 1600, 2400, 3200, 4800, 12000];
const PADRAO_CORES = ["FF0000", "00FF00", "0000FF", "FF00FF", "FF8800", "00FFFF"];
// Botão N do software → posição na tabela do mouse (o 4 e o 5 são trocados; ver perifericos/mouse.py)
const INDICE = { 1: 0, 2: 1, 3: 2, 4: 4, 5: 3, 6: 5 };
const ONDE = { 1: "botão esquerdo", 2: "botão direito", 3: "clique da roda", 4: "lateral da frente", 5: "lateral de trás", 6: "embaixo do mouse" };

const NOMES = {
  clique: { esquerdo: "Clique esquerdo", direito: "Clique direito", meio: "Clique do meio", voltar: "Voltar", avancar: "Avançar" },
  midia: { volume_mais: "Volume +", volume_menos: "Volume −", mudo: "Mudo", player: "Abrir o player", tocar_pausar: "Tocar / pausar",
    anterior: "Faixa anterior", proxima: "Próxima faixa", parar: "Parar" },
  atalho: { brilho_mais: "Brilho da tela +", brilho_menos: "Brilho da tela −", calculadora: "Calculadora",
    meu_computador: "Meu computador", email: "E-mail", navegador: "Navegador" },
};

// ---------- teclas (KeyboardEvent.code → código HID) ----------
const HID = {};
"ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("").forEach((l, i) => { HID[`Key${l}`] = [0x04 + i, l]; });
"1234567890".split("").forEach((n, i) => { HID[`Digit${n}`] = [0x1E + i, n]; });
for (let i = 1; i <= 12; i++) HID[`F${i}`] = [0x39 + i, `F${i}`];
Object.assign(HID, {
  Enter: [0x28, "Enter"], Escape: [0x29, "Esc"], Backspace: [0x2A, "Backspace"], Tab: [0x2B, "Tab"], Space: [0x2C, "Espaço"],
  Minus: [0x2D, "-"], Equal: [0x2E, "="], BracketLeft: [0x2F, "["], BracketRight: [0x30, "]"], Backslash: [0x31, "\\"],
  Semicolon: [0x33, ";"], Quote: [0x34, "'"], Backquote: [0x35, "`"], Comma: [0x36, ","], Period: [0x37, "."], Slash: [0x38, "/"],
  CapsLock: [0x39, "Caps Lock"], PrintScreen: [0x46, "Print Screen"], ScrollLock: [0x47, "Scroll Lock"], Pause: [0x48, "Pause"],
  Insert: [0x49, "Insert"], Home: [0x4A, "Home"], PageUp: [0x4B, "Page Up"], Delete: [0x4C, "Delete"], End: [0x4D, "End"],
  PageDown: [0x4E, "Page Down"], ArrowRight: [0x4F, "→"], ArrowLeft: [0x50, "←"], ArrowDown: [0x51, "↓"], ArrowUp: [0x52, "↑"],
  NumpadDivide: [0x54, "Num /"], NumpadMultiply: [0x55, "Num *"], NumpadSubtract: [0x56, "Num −"], NumpadAdd: [0x57, "Num +"],
  NumpadEnter: [0x58, "Num Enter"], NumpadDecimal: [0x63, "Num ."], ContextMenu: [0x65, "Menu"],
});
for (let i = 1; i <= 9; i++) HID[`Numpad${i}`] = [0x58 + i, `Num ${i}`];
HID.Numpad0 = [0x62, "Num 0"];
const NOME_HID = Object.fromEntries(Object.values(HID).map(([c, n]) => [c, n]));
const MODS = [["Ctrl", 0x01], ["Shift", 0x02], ["Alt", 0x04], ["Win", 0x08]];

function nomeTecla(codigo, mods) {
  const partes = MODS.filter(([, bit]) => mods & bit).map(([n]) => n);
  partes.push(NOME_HID[codigo] || `tecla 0x${Number(codigo).toString(16)}`);
  return partes.join(" + ");
}

function descrever(f) {
  if (!f) return "—";
  if (NOMES[f.tipo]) return NOMES[f.tipo][f.valor] || "Outra função";
  if (f.tipo === "tecla") return nomeTecla(f.valor, f.modificadores);
  if (f.tipo === "disparo") return `Disparo rápido (${f.vezes ? `${f.vezes}×` : "enquanto segurar"})`;
  if (f.tipo === "macro") return `Macro${f.modo === "segurar" ? " (enquanto segurar)" : f.modo === "ate_apertar" ? " (até apertar de novo)" : f.vezes > 1 ? ` ×${f.vezes}` : ""}`;
  return { dpi: "Ciclo de DPI", desativar: "Desativado" }[f.tipo] || "Outra função";
}

// ---------- gravação comum ----------
function chip(texto, tipo) {
  const c = $("m-chip");
  c.textContent = texto;
  c.className = "estado" + (tipo ? ` ${tipo}` : "");
}

let desfazerMouse = null;  // chamada que volta a última mudança simples (nível, taxa, sono, níveis)
async function gravar(chamada, erroEm, desfazer = null) {
  if (gravando) {  // uma gravação por vez: avisa em vez de sumir com o pedido
    const msg = "Espere a gravação anterior terminar e tente de novo.";
    if (erroEm) erroEm.textContent = msg; else $("m-aviso2").textContent = msg;
    await atualizarTela();  // a tela volta a mostrar o que está gravado de verdade
    return false;
  }
  gravando = true;
  $("m-aviso2").textContent = "";
  chip("Gravando no mouse…", "trabalhando");
  let r;
  try { r = await chamada(); } catch (e) { r = { ok: false, erro: String(e) }; }
  gravando = false;
  if (r && r.ok) {
    chip("Gravado no mouse", "ok");
    desfazerMouse = desfazer;
    $("m-desfazer").disabled = !desfazerMouse;
    await atualizarTela();
    return true;
  }
  chip("Não gravou", "falha");
  const msg = r && r.erro ? r.erro : "erro desconhecido";
  if (erroEm) erroEm.textContent = `Não deu para gravar: ${msg}`;
  else $("m-aviso2").textContent = `Não deu para gravar: ${msg}`;
  return false;
}

// ---------- desenho do mouse (vista de cima; contorno tirado da imagem do software oficial) ----------
const CONTORNO = "M69.0 0.5 L22.5 10.0 L19.5 12.5 L17.5 15.0 L16.0 17.5 L14.5 20.0 L13.5 22.5 L12.5 25.0 L11.0 32.0 L10.5 34.5 L10.5 37.0 L10.0 39.5 L10.5 42.0 L10.5 44.5 L10.5 51.5 L11.0 54.0 L11.0 56.5 L11.5 59.0 L11.0 61.5 L11.0 64.0 L11.0 66.5 L11.0 69.0 L11.0 71.5 L11.5 74.0 L11.5 76.5 L11.5 79.0 L11.5 81.5 L11.5 84.0 L11.5 86.5 L11.5 92.0 L13.5 96.0 L13.5 98.5 L12.0 101.0 L12.0 103.5 L12.0 106.0 L12.5 110.0 L13.0 118.5 L13.0 121.0 L12.5 123.5 L12.5 126.0 L12.5 128.5 L12.0 131.0 L12.0 133.5 L11.5 136.0 L11.0 138.5 L11.0 141.0 L10.5 143.5 L10.0 146.0 L10.0 148.5 L9.5 151.0 L9.5 153.5 L9.0 156.0 L8.5 158.5 L8.5 161.0 L8.0 163.5 L8.0 166.0 L7.5 168.5 L7.5 171.0 L7.0 173.5 L7.0 176.0 L7.0 178.5 L7.5 181.0 L8.0 183.5 L8.0 186.0 L8.5 188.5 L9.0 191.0 L9.5 193.5 L10.5 196.0 L11.5 198.5 L12.5 201.0 L14.0 203.5 L15.5 206.0 L17.5 208.5 L18.5 210.0 L20.0 212.5 L22.0 214.5 L24.0 216.0 L26.0 218.0 L28.0 219.5 L30.0 221.0 L32.0 222.0 L34.0 223.5 L36.0 224.5 L38.0 225.5 L40.0 226.5 L42.0 227.5 L44.0 228.0 L46.0 229.0 L48.0 229.5 L50.0 230.0 L52.0 230.5 L54.0 231.0 L56.0 231.5 L58.0 231.5 L60.0 232.0 L62.0 232.5 L64.0 232.5 L66.0 233.0 L68.0 233.0 L70.0 232.5 L72.0 232.0 L74.0 231.5 L76.0 231.5 L78.0 231.0 L80.0 230.5 L82.0 230.0 L84.0 229.5 L86.0 228.5 L88.0 227.5 L90.0 227.0 L92.0 225.5 L94.0 224.5 L96.0 223.5 L98.0 222.0 L100.0 220.5 L102.0 219.0 L104.0 217.5 L106.0 215.5 L108.0 213.5 L110.0 211.5 L112.5 208.5 L114.5 206.0 L116.5 203.5 L118.0 201.0 L119.5 198.5 L121.0 196.0 L122.5 193.5 L123.5 191.0 L124.5 188.5 L125.5 186.0 L126.5 183.5 L127.5 181.0 L128.0 178.5 L129.0 176.0 L129.5 173.5 L130.0 171.0 L130.5 168.5 L131.0 166.0 L131.0 163.5 L131.5 161.0 L132.0 158.5 L132.0 156.0 L132.5 153.5 L132.5 151.0 L132.5 148.5 L133.0 146.0 L132.5 143.5 L132.5 141.0 L132.5 138.5 L132.0 136.0 L132.0 133.5 L131.5 131.0 L131.5 128.5 L131.5 126.0 L131.0 123.5 L131.0 121.0 L130.5 118.5 L129.5 110.0 L129.0 106.0 L128.5 103.5 L128.5 101.0 L128.0 98.5 L127.5 96.0 L127.5 92.0 L127.0 86.5 L127.0 84.0 L127.0 81.5 L127.0 79.0 L127.0 76.5 L127.0 74.0 L127.0 71.5 L127.0 69.0 L127.0 66.5 L127.0 64.0 L127.0 61.5 L127.0 59.0 L127.0 56.5 L127.0 54.0 L127.0 51.5 L127.0 44.5 L127.0 42.0 L126.5 39.5 L126.5 37.0 L126.0 34.5 L125.5 32.0 L123.5 25.0 L122.0 22.5 L120.5 20.0 L119.0 17.5 L116.5 15.0 L114.0 12.5 L110.0 10.0 Z";
function desenharMouseSvg(svg, grande) {
  const n = grande ? "g" : "p";
  svg.innerHTML = `<defs><radialGradient id="corpo-${n}" cx=".42" cy=".6" r=".75"><stop offset="0" style="stop-color:var(--mouse-claro)"/>` +
    `<stop offset=".55" style="stop-color:var(--mouse-meio)"/><stop offset="1" style="stop-color:var(--mouse-escuro)"/></radialGradient>` +
    `<clipPath id="casca-${n}"><path d="${CONTORNO}"/></clipPath></defs>` +
    `<path d="${CONTORNO}" fill="url(#corpo-${n})" stroke="#0E1215" stroke-width="1" stroke-linejoin="round"/>` +
    (grande ? `<g clip-path="url(#casca-${n})"><path class="zona" data-botao="1" d="M-2 -2 H68.5 V106.5 Q38 106 -2 98 Z"/>` +
      `<path class="zona" data-botao="2" d="M69.5 -2 H142 V98 Q100 106 69.5 106.5 Z"/></g>` : "") +
    `<g clip-path="url(#casca-${n})" fill="none" stroke="#0E1215" stroke-width="1.2" pointer-events="none"><path d="M69 -2 V106.5"/>` +
    `<path d="M-2 98 Q38 106 68.5 106.5 Q100 106 142 98"/></g>` +
    `<rect class="${grande ? "zona roda" : ""}" data-botao="3" x="59" y="19" width="19" height="41" rx="8" fill="#2A3135" stroke="#0E1215"/>` +
    `<path d="M62 25H75M62 29H75M62 33H75M62 37H75M62 41H75M62 45H75M62 49H75M62 53H75" stroke="#0E1215" pointer-events="none"/>` +
    `<rect class="zona-lado" data-botao="4" x="11" y="63" width="4" height="31" rx="2"/>` +
    `<rect class="zona-lado" data-botao="5" x="11" y="101" width="4" height="34" rx="2"/>` +
    `<circle class="led-mouse" cx="95.5" cy="111" r="5" fill="#7D888E" opacity=".9"/>`;
}
todos("[data-desenho-mouse]").forEach((svg) => desenharMouseSvg(svg, "grande" in svg.dataset));

// ---------- preencher a tela ----------
function mostrarMouse(m) {
  mouse = m;
  conexao("m", m);
  bateria("m", m.bateria);
  const ativo = m.dpi ? m.dpi[m.ativo] : null;
  $("m-dpi").textContent = ativo ? milhar(ativo) : "—";
  $("m-dpi-txt").textContent = ativo ? `DPI, nível ${m.ativo + 1} de ${m.niveis}` : "";
  $("m-sono-txt").textContent = m.sono_min ? `Desliga após ${Math.round(m.sono_min)} min parado` : "";
  $("m-mexa").hidden = !m.esperando_mouse;
  if (!gravando && !$("m-chip").textContent && m.lido_em) chip(`Lido às ${hora(m.lido_em)}`);
  const led = m.cores && m.ativo != null ? `#${m.cores[m.ativo]}` : "#7D888E";
  todos(".led-mouse").forEach((c) => c.setAttribute("fill", led));
  desenharEscada(m);
  desenharPolling(m);
  desenharSono(m);
  desenharMapa(m);
}

// altura do degrau pelo DPI (escala logarítmica de 400 a 18000; abaixo de 400 fica no mínimo)
const alturaDegrau = (d) => Math.round(60 + 62 * Math.max(0, Math.log(d / 400) / Math.log(18000 / 400)));

function desenharEscada(m) {
  const escada = $("escada");
  if (!m.dpi) return;
  escada.replaceChildren(...m.dpi.map((d, i) => {
    const b = document.createElement("button");
    const fora = i >= m.niveis;
    b.type = "button";
    b.className = "degrau" + (i === m.ativo ? " ativo" : "");
    b.disabled = fora;
    b.style.height = `${alturaDegrau(d)}px`;
    b.setAttribute("aria-pressed", String(i === m.ativo));
    b.setAttribute("aria-label", `Usar ${milhar(d)} DPI, nível ${i + 1}${fora ? " (fora dos níveis ativos)" : ""}`);
    b.innerHTML = `<span class="led" style="background:#${m.cores?.[i] || "FFFFFF"}"></span><b>${milhar(d)}</b><small>nível ${i + 1}</small>`;
    b.addEventListener("click", () => usarNivel(i));
    return b;
  }));
}

function usarNivel(i) {  // também usado pela escada do início
  if (!mouse.dpi || i === mouse.ativo || i >= mouse.niveis) return;
  const antes = mouse.ativo;
  gravar(() => API().mouse_dpi_ativo(i), null, () => API().mouse_dpi_ativo(antes));
}

function desenharPolling(m) {
  $("m-polling").replaceChildren(...POLLINGS.map((hz) => {
    const b = document.createElement("button");
    b.type = "button";
    b.setAttribute("role", "radio");
    b.setAttribute("aria-checked", String(hz === m.polling));
    b.textContent = `${hz} Hz`;
    b.addEventListener("click", () => {
      const antes = mouse.polling;
      if (hz !== antes) gravar(() => API().mouse_polling(hz), null, antes ? () => API().mouse_polling(antes) : null);
    });
    return b;
  }));
}

function desenharSono(m) {
  const sel = $("m-sono");
  if (!sel.options.length) {
    SONOS.forEach((n) => sel.add(new Option(n === 1 ? "1 minuto" : `${n} minutos`, n)));
    sel.addEventListener("change", () => {
      const antes = mouse.sono_min ? Math.round(mouse.sono_min) : null;
      gravar(() => API().mouse_sono(Number(sel.value)), null, antes ? () => API().mouse_sono(antes) : null);
    });
  }
  if (document.activeElement !== sel && m.sono_min) sel.value = String(Math.round(m.sono_min));
}

$("m-desfazer").addEventListener("click", () => {
  const d = desfazerMouse;
  if (d) gravar(d);
});

// ---------- botões: marcas no desenho e balão ----------
// posição das marcas sobre o desenho de 287×480 px (viewBox 140×235), como no esboço aprovado
const MARCAS = { 1: [71, 82], 2: [221, 82], 3: [139, 61], 4: [24, 159], 5: [24, 241], 6: [194, 227] };
const CAIXA = { x: 300, y: 170 };   // canto do desenho dentro da espuma
const BALAO_DIREITA = 276;          // borda direita do balão

function categoriaDe(f) {
  if (!f) return null;
  if (f.tipo === "dpi" || f.tipo === "clique") return "clique";
  return CATEGORIAS.some(([c]) => c === f.tipo) ? f.tipo : null;
}

function desenharMapa(m) {
  const marcas = $("m-marcas");
  if (!marcas.children.length) {
    marcas.replaceChildren(...[1, 2, 3, 4, 5, 6].map((n) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "marca-botao"; b.textContent = n; b.dataset.botao = n;
      b.style.left = `${MARCAS[n][0]}px`; b.style.top = `${MARCAS[n][1]}px`;
      b.addEventListener("click", () => selecionarBotao(n));
      return b;
    }));
  }
  const f = m.botoes ? m.botoes[INDICE[botaoSel]] : null;
  todos("#m-marcas .marca-botao").forEach((b) => {
    const n = Number(b.dataset.botao), fn = m.botoes ? m.botoes[INDICE[n]] : null;
    b.setAttribute("aria-pressed", String(n === botaoSel));
    b.setAttribute("aria-label", `Botão ${n}, ${ONDE[n]}: ${descrever(fn)}`);
  });
  todos("#mapa-botoes .zona, #mapa-botoes .zona-lado").forEach((z) => z.classList.toggle("sel", Number(z.dataset.botao) === botaoSel));
  // linha-guia só para os botões da lateral, que ficam de frente para o balão
  const guia = $("m-guia");
  guia.hidden = ![4, 5].includes(botaoSel);
  if (!guia.hidden) {
    const [mx, my] = MARCAS[botaoSel];
    guia.style.cssText = `left:${BALAO_DIREITA}px;top:${CAIXA.y + my - 1}px;width:${CAIXA.x + mx - 14 - BALAO_DIREITA}px`;
  }
  $("b-titulo").textContent = `Botão ${botaoSel}, ${ONDE[botaoSel]}`;
  const travado = botaoSel === 1;
  $("b-sub").textContent = travado ? "Travado: é o clique esquerdo, como no app oficial" : "O que ele faz";
  const atual = categoriaDe(f);
  $("b-opcoes").replaceChildren(...(travado ? [] : CATEGORIAS.map(([id, rotulo]) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "opcao-balao";
    b.innerHTML = `<i></i>${rotulo}`;
    if (id === atual) b.setAttribute("aria-current", "true");
    b.addEventListener("click", () => abrirFuncao(id));
    return b;
  })));
  $("b-agora").textContent = descrever(f);
  const bt = (m.conexao || "").startsWith("bluetooth");
  $("b-nota").textContent = bt ? "No Bluetooth os botões voltam ao padrão." : !f ? "" :
    f.tipo === "macro" ? "Sequência de teclas gravada no mouse: funciona sem o app." :
    f.tipo === "disparo" ? "Um toque dá vários cliques seguidos." : travado ? "" : "Clique numa opção para trocar.";
}

function selecionarBotao(n) {
  botaoSel = n;
  desenharMapa(mouse);
}
todos("#mapa-botoes .zona, #mapa-botoes .zona-lado").forEach((z) => z.addEventListener("click", () => selecionarBotao(Number(z.dataset.botao))));

// ---------- diálogo: editar DPI ----------
let edicao = null;
const passo = (v) => (v <= 10000 ? 50 : v <= 12000 ? 100 : 1000);
const arredondar = (v) => { v = Math.max(50, Math.min(18000, Math.round(Number(v) || 50))); const p = passo(v); return Math.round(v / p) * p; };

function abrirDpi() {
  if (!mouse.dpi) return;
  edicao = { dpi: [...mouse.dpi], cores: [...mouse.cores], niveis: mouse.niveis, ativo: mouse.ativo, ativoMudou: false };
  $("dpi-erro").textContent = "";
  desenharDpi();
  $("dlg-dpi").showModal();
}

function desenharDpi() {
  $("dpi-niveis").replaceChildren(...[1, 2, 3, 4, 5, 6].map((n) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = n; b.setAttribute("role", "radio");
    b.setAttribute("aria-checked", String(n === edicao.niveis));
    b.addEventListener("click", () => { edicao.niveis = n; edicao.ativo = Math.min(edicao.ativo, n - 1); edicao.ativoMudou = true; desenharDpi(); });
    return b;
  }));
  $("dpi-linhas").replaceChildren(...edicao.dpi.flatMap((d, i) => {
    const fora = i >= edicao.niveis;
    const nivel = document.createElement("b"); nivel.textContent = i + 1; nivel.className = fora ? "fora" : "";
    const num = document.createElement("input");
    Object.assign(num, { type: "number", min: 50, max: 18000, step: passo(d), value: d, disabled: fora });
    num.setAttribute("aria-label", `DPI do nível ${i + 1}`);
    num.addEventListener("change", () => { edicao.dpi[i] = arredondar(num.value); num.value = edicao.dpi[i]; num.step = passo(edicao.dpi[i]); });
    const cor = document.createElement("input");
    Object.assign(cor, { type: "color", value: `#${edicao.cores[i]}`, disabled: fora });
    cor.setAttribute("aria-label", `Cor do LED do nível ${i + 1}`);
    cor.addEventListener("input", () => { edicao.cores[i] = cor.value.slice(1).toUpperCase(); });
    const radio = document.createElement("input");
    Object.assign(radio, { type: "radio", name: "dpi-ativo", checked: i === edicao.ativo, disabled: fora });
    radio.setAttribute("aria-label", `Usar o nível ${i + 1} agora`);
    radio.addEventListener("change", () => { edicao.ativo = i; edicao.ativoMudou = true; });
    const r = document.createElement("label"); r.className = "radio-celula"; r.append(radio);  // a célula inteira marca
    return [nivel, num, cor, r];
  }));
}

$("m-editar-dpi").addEventListener("click", abrirDpi);
$("dlg-dpi").addEventListener("keydown", (ev) => { if (ev.key === "Enter" && ev.target.tagName === "INPUT") { ev.preventDefault(); ev.target.blur(); } });
$("dpi-padrao").addEventListener("click", () => {
  edicao = { dpi: [...PADRAO_DPI], cores: [...PADRAO_CORES], niveis: 6, ativo: 4, ativoMudou: true };
  desenharDpi();
});
$("dpi-gravar").addEventListener("click", async () => {
  $("dpi-erro").textContent = "";
  todos("#dpi-linhas input[type=number]").forEach((inp, i) => { edicao.dpi[i] = arredondar(inp.value); });
  const antes = { dpi: [...mouse.dpi], niveis: mouse.niveis, ativo: mouse.ativo, cores: [...mouse.cores] };
  const ok = await gravar(() => API().mouse_tabela(edicao.dpi, edicao.niveis, edicao.ativoMudou ? edicao.ativo : null, edicao.cores), $("dpi-erro"),
    () => API().mouse_tabela(antes.dpi, antes.niveis, antes.ativo, antes.cores));
  if (ok) $("dlg-dpi").close();
});

// ---------- diálogo: trocar função ----------
const CATEGORIAS = [
  ["clique", "Mouse", "Funções de clique e o ciclo de DPI."],
  ["tecla", "Tecla ou atalho", "O botão digita uma tecla, sozinha ou com Ctrl, Shift, Alt e Win."],
  ["midia", "Multimídia", "Controle de som e do player."],
  ["atalho", "Atalho do Windows", "Abre programas ou ajusta o brilho da tela."],
  ["disparo", "Disparo rápido", "Um toque no botão dá vários cliques seguidos."],
  ["macro", "Macro", "Uma sequência de teclas gravada no próprio mouse: roda sem o app aberto."],
  ["desativar", "Desativar", "O botão para de fazer qualquer coisa. Útil para um botão que você aperta sem querer."],
];
let escolha = null, categoria = "clique", tecla = { codigo: null, mods: 0 }, capturando = false;
let disparo = { valor: 50, vezes: 3 };
let macro = { eventos: [], modo: "vezes", vezes: 1 }, gravandoMacro = false;
const apertadasMouse = new Set();  // teclas com "aperta" nesta gravação (sem "solta" órfão; nada fica preso)

function abrirFuncao(categoriaInicial) {
  if (botaoSel === 1 || !mouse.botoes) return;
  const atual = mouse.botoes[INDICE[botaoSel]];
  escolha = { ...atual };
  categoria = ["clique", "dpi"].includes(atual.tipo) ? "clique" : CATEGORIAS.some(([c]) => c === atual.tipo) ? atual.tipo : "clique";
  tecla = atual.tipo === "tecla" ? { codigo: atual.valor, mods: atual.modificadores } : { codigo: null, mods: 0 };
  disparo = atual.tipo === "disparo" ? { valor: atual.intervalo, vezes: atual.vezes } : { valor: 50, vezes: 3 };
  // o mouse não devolve a macro: os eventos vêm da cópia do app
  const guardada = (mouse.macros || {})[INDICE[botaoSel]];
  macro = {
    eventos: atual.tipo === "macro" && guardada ? JSON.parse(JSON.stringify(guardada)) : [],
    modo: atual.tipo === "macro" ? atual.modo : "vezes", vezes: atual.tipo === "macro" && atual.vezes ? atual.vezes : 1,
  };
  if (atual.tipo === "disparo") escolha = { tipo: "disparo", ...disparo };
  if (atual.tipo === "macro") escolha = { tipo: "macro", ...macro };
  gravandoMacro = false; apertadasMouse.clear();
  $("fn-qual").textContent = `Botão ${botaoSel}, ${ONDE[botaoSel]}`;
  $("fn-agora").textContent = descrever(atual);
  $("fn-erro").textContent = "";
  desenharFuncao();
  $("dlg-funcao").showModal();
  if (categoriaInicial && categoriaInicial !== categoria) {  // mesma regra do clique na categoria
    const rotulo = CATEGORIAS.find(([c]) => c === categoriaInicial)[1];
    [...$("fn-categorias").children].find((b) => b.textContent === rotulo).click();
  }
}

function opcao(rotulo, f, desativada) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "opcao"; b.textContent = rotulo; b.disabled = !!desativada;
  const igual = escolha && f && escolha.tipo === f.tipo && escolha.valor === f.valor;
  b.setAttribute("aria-pressed", String(!!igual));
  if (f) b.addEventListener("click", () => { escolha = f; desenharFuncao(); });
  return b;
}

function desenharFuncao() {
  $("fn-categorias").replaceChildren(...CATEGORIAS.map(([id, rotulo]) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = rotulo;
    b.className = "categoria" + (id === categoria ? " atual" : "");
    b.setAttribute("aria-pressed", String(id === categoria));
    b.addEventListener("click", () => {
      categoria = id; capturando = false;
      // escolha de outra categoria não pode ficar valendo (Gravar mandaria uma função que a tela não mostra)
      const atual = mouse.botoes[INDICE[botaoSel]];
      const daCategoria = (f) => f && (f.tipo === id || (id === "clique" && f.tipo === "dpi"));
      escolha = daCategoria(escolha) ? escolha : daCategoria(atual) ? { ...atual } : null;
      if (id === "desativar") escolha = { tipo: "desativar" };
      if (id === "tecla" && tecla.codigo) escolha = { tipo: "tecla", valor: tecla.codigo, modificadores: tecla.mods };
      if (id === "disparo") escolha = { tipo: "disparo", ...disparo };
      if (id === "macro") escolha = { tipo: "macro", ...macro };
      if (id !== "macro") pararMacro();
      desenharFuncao();
    });
    return b;
  }));
  $("fn-dica").textContent = CATEGORIAS.find(([c]) => c === categoria)[2];
  const ops = $("fn-opcoes");
  ops.replaceChildren();
  $("fn-tecla").hidden = categoria !== "tecla";
  if (categoria === "clique") {
    Object.entries(NOMES.clique).forEach(([v, n]) => ops.append(opcao(n, { tipo: "clique", valor: v })));
    ops.append(opcao("Ciclo de DPI", { tipo: "dpi" }));
  } else if (categoria === "midia" || categoria === "atalho") {
    Object.entries(NOMES[categoria]).forEach(([v, n]) => ops.append(opcao(n, { tipo: categoria, valor: v })));
  } else if (categoria === "desativar") {
    ops.append(opcao("Desativar o botão", { tipo: "desativar" }));
  }
  $("fn-disparo").hidden = categoria !== "disparo";
  $("fd-intervalo").value = disparo.valor;
  $("fd-vezes").value = disparo.vezes;
  $("fn-macro").hidden = categoria !== "macro";
  if (categoria === "macro") desenharMacroMouse();
  $("fn-mods").replaceChildren(...MODS.map(([n, bit]) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = n; b.setAttribute("aria-pressed", String(!!(tecla.mods & bit)));
    b.addEventListener("click", () => { tecla.mods ^= bit; if (tecla.codigo) escolha = { tipo: "tecla", valor: tecla.codigo, modificadores: tecla.mods }; desenharFuncao(); });
    return b;
  }));
  $("fn-combo").textContent = tecla.codigo ? nomeTecla(tecla.codigo, tecla.mods) : "—";
  $("fn-capturar").textContent = capturando ? "Aperte a tecla agora…" : "Clique aqui e aperte a tecla";
  $("fn-capturar").classList.toggle("ouvindo", capturando);
  $("fn-gravar").disabled = !escolha || escolha.tipo === "outro" || (escolha.tipo === "macro" && (!macro.eventos.length || gravandoMacro));
}

// ---------- disparo rápido e macro ----------
function lerNumero(campo, min, max) {
  const v = Math.max(min, Math.min(max, parseInt(campo.value, 10) || min));
  campo.value = v;
  return v;
}
$("fd-intervalo").addEventListener("change", () => { disparo.valor = lerNumero($("fd-intervalo"), 5, 255); escolha = { tipo: "disparo", ...disparo }; desenharFuncao(); });
$("fd-vezes").addEventListener("change", () => { disparo.vezes = lerNumero($("fd-vezes"), 0, 255); escolha = { tipo: "disparo", ...disparo }; desenharFuncao(); });
$("fd-triplo").addEventListener("click", () => { disparo = { valor: 50, vezes: 3 }; escolha = { tipo: "disparo", ...disparo }; desenharFuncao(); });

const MAX_EVENTOS_MOUSE = 30;
function desenharMacroMouse() {
  $("fm-gravar").textContent = gravandoMacro ? "Aperte as teclas… (clique aqui para parar)" : "Clique aqui e aperte as teclas da macro";
  $("fm-gravar").classList.toggle("ouvindo", gravandoMacro);
  $("fm-eventos").replaceChildren(...macro.eventos.map((e, i) => {
    const li = document.createElement("li");
    li.append(`${nomeEvento(e[2])} ${e[0] ? "solta" : "aperta"}, espera `);
    const campo = document.createElement("input");
    campo.type = "number"; campo.min = 0; campo.max = 65535; campo.value = e[1];
    campo.setAttribute("aria-label", "Espera em milissegundos");
    campo.addEventListener("change", () => { e[1] = lerNumero(campo, 0, 65535); });
    li.append(campo, " ms ");
    const x = document.createElement("button");
    x.type = "button"; x.className = "fechar pequeno-x"; x.textContent = "✕"; x.setAttribute("aria-label", "Tirar este evento");
    x.addEventListener("click", () => { macro.eventos.splice(i, 1); desenharFuncao(); });
    li.append(x);
    return li;
  }));
  $("fm-info").textContent = macro.eventos.length
    ? `${macro.eventos.length} de ${MAX_EVENTOS_MOUSE} eventos. Esperas curtas (10 ms) evitam letras repetidas.`
    : "Nenhuma tecla ainda. Grava o apertar e o soltar na ordem real (Ctrl + C = Ctrl↓ C↓ C↑ Ctrl↑).";
  $("fm-modo").value = macro.modo;
  $("fm-vezes").value = macro.vezes;
  $("fm-rotulo-vezes").hidden = macro.modo !== "vezes";
}
function pararMacro() {  // tecla sem "solta" ficaria presa depois da macro
  for (const h of apertadasMouse) if (macro.eventos.length < MAX_EVENTOS_MOUSE) macro.eventos.push([true, 10, h]);
  apertadasMouse.clear();
  gravandoMacro = false;
}
$("fm-gravar").addEventListener("click", () => {
  if (gravandoMacro) pararMacro(); else { macro.eventos = []; apertadasMouse.clear(); gravandoMacro = true; }
  escolha = { tipo: "macro", ...macro };
  desenharFuncao();
});
$("fm-modo").addEventListener("change", () => { macro.modo = $("fm-modo").value; escolha = { tipo: "macro", ...macro }; desenharFuncao(); });
$("fm-vezes").addEventListener("change", () => { macro.vezes = lerNumero($("fm-vezes"), 1, 255); escolha = { tipo: "macro", ...macro }; desenharFuncao(); });
function teclaDaMacroMouse(ev, solta) {
  if (!gravandoMacro || ev.repeat || (ev.target && ev.target.tagName === "INPUT")) return;
  ev.preventDefault();
  ev.stopPropagation();
  const h = MOD_HID[ev.code] || (HID[ev.code] && HID[ev.code][0]);  // MOD_HID e nomeEvento vêm de teclas.js
  if (!h) { if (!solta) $("fn-erro").textContent = "Essa tecla ainda não é suportada."; return; }
  if (solta ? !apertadasMouse.delete(h) : apertadasMouse.has(h)) return;
  if (!solta && macro.eventos.length + apertadasMouse.size + 2 > MAX_EVENTOS_MOUSE) {
    $("fn-erro").textContent = `No máximo ${MAX_EVENTOS_MOUSE} eventos.`;
    return;
  }
  if (!solta) apertadasMouse.add(h);
  $("fn-erro").textContent = "";
  macro.eventos.push([solta, 10, h]);
  escolha = { tipo: "macro", ...macro };
  desenharFuncao();
}
$("dlg-funcao").addEventListener("keydown", (ev) => {  // Enter num campo numérico enviaria o form e fecharia o diálogo
  if (ev.key === "Enter" && ev.target.tagName === "INPUT") { ev.preventDefault(); ev.target.blur(); }
});
$("dlg-funcao").addEventListener("keydown", (ev) => teclaDaMacroMouse(ev, false), true);
$("dlg-funcao").addEventListener("keyup", (ev) => teclaDaMacroMouse(ev, true), true);

$("fn-capturar").addEventListener("click", () => { capturando = true; desenharFuncao(); });
$("dlg-funcao").addEventListener("keydown", (ev) => {
  if (!capturando || categoria !== "tecla") return;
  if (["ControlLeft", "ControlRight", "ShiftLeft", "ShiftRight", "AltLeft", "AltRight", "MetaLeft", "MetaRight"].includes(ev.code)) return;
  ev.preventDefault();
  const h = HID[ev.code];
  if (!h) { $("fn-erro").textContent = "Essa tecla ainda não é suportada."; return; }
  const mods = (ev.ctrlKey ? 1 : 0) | (ev.shiftKey ? 2 : 0) | (ev.altKey ? 4 : 0) | (ev.metaKey ? 8 : 0);
  tecla = { codigo: h[0], mods: mods || tecla.mods };
  escolha = { tipo: "tecla", valor: tecla.codigo, modificadores: tecla.mods };
  capturando = false;
  $("fn-erro").textContent = "";
  desenharFuncao();
});
$("dlg-funcao").addEventListener("close", () => { capturando = false; gravandoMacro = false; apertadasMouse.clear(); });
$("fn-padrao").addEventListener("click", async () => {
  const ok = await gravar(() => API().mouse_botao(INDICE[botaoSel], { tipo: "padrao" }), $("fn-erro"));
  if (ok) $("dlg-funcao").close();
});
$("fn-gravar").addEventListener("click", async () => {
  const i = INDICE[botaoSel];
  const ok = await gravar(() => (escolha.tipo === "macro"
    ? API().mouse_macro(i, macro.eventos, macro.modo, macro.vezes)
    : API().mouse_botao(i, escolha)), $("fn-erro"));
  if (ok) $("dlg-funcao").close();
});

// ---------- cor do desenho do mouse (salva no PC) ----------
function corMouse(hex) {
  const c = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16));
  const mix = (alvo, f) => `rgb(${c.map((v, i) => Math.round(v + (alvo[i] - v) * f)).join(" ")})`;
  const raiz = document.documentElement.style;
  raiz.setProperty("--mouse-claro", mix([255, 255, 255], 0.14));
  raiz.setProperty("--mouse-meio", `#${hex}`);
  raiz.setProperty("--mouse-escuro", mix([0, 0, 0], 0.45));
  $("cor-mouse").value = `#${hex}`;
  todos("[data-cor-mouse]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.corMouse === hex)));
}
function escolherCorMouse(hex) {
  corMouse(hex);
  window.pywebview.api.salvar_preferencia("cor_mouse", hex);
}
todos("[data-cor-mouse]").forEach((b) => b.addEventListener("click", () => escolherCorMouse(b.dataset.corMouse)));
$("cor-mouse").addEventListener("change", () => escolherCorMouse($("cor-mouse").value.slice(1).toUpperCase()));
