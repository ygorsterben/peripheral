// Gerenciador de Periféricos — início (ajustes principais e cenas), busca e preferências.
// Usa de app.js: $, todos, milhar, irPara, mostrarTela, atualizarTela, iluminarTeclado, EFEITOS_PT;
// de mouse.js: API, usarNivel, abrirDpi; de teclado.js: FX, fxDe, STRIP, previa, doTeclado, mesmo, escolherEfeito, abrirApp, FX_APP.
"use strict";

let estadoAtual = { mouse: {}, teclado: {} };

// ---------- ajustes principais ----------
const RAPIDOS = [1, 2, 13];  // Cor fixa, Respirar, Onda: sempre no início, junto com o efeito atual
let chaveInicio = "";

function mostrarInicio(e) {
  estadoAtual = e;
  const m = e.mouse || {}, t = e.teclado || {};
  const n = [m, t].filter((x) => x.conectado).length;
  $("i-sub").textContent = n === 2 ? "Dois aparelhos conectados. Ajustes simples valem na hora."
    : n === 1 ? `${m.conectado ? "Mouse" : "Teclado"} conectado. O outro aparece sozinho quando for ligado.`
    : "Nenhum aparelho conectado. Ligue o mouse ou o teclado: o app acha sozinho.";
  const ativo = m.dpi ? m.dpi[m.ativo] : null;
  $("i-dpi").textContent = ativo ? milhar(ativo) : "—";
  $("i-dpi-txt").textContent = ativo ? `DPI, nível ${m.ativo + 1} de ${m.niveis}` : "";
  $("i-polling").textContent = m.polling ? `Taxa de resposta ${m.polling} Hz` : "";
  // só refaz os botões quando algo muda (o estado chega a cada 2 s; refazer no meio de um clique o perderia)
  const chave = JSON.stringify([m.dpi, m.cores, m.ativo, m.niveis, t.efeito, t.cor, t.colorido, t.efeito_app && t.efeito_app.nome]);
  if (chave !== chaveInicio) {
    chaveInicio = chave;
    desenharEscadaMini(m);
    desenharEfeitosRapidos(t);
  }
  desenharCenas();
}

function desenharEscadaMini(m) {
  if (!m.dpi) { $("i-escada").replaceChildren(); return; }
  const log = (d) => Math.max(0, Math.log(d / 400) / Math.log(18000 / 400));
  $("i-escada").replaceChildren(...m.dpi.map((d, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.style.height = `${Math.round(16 + 32 * log(d))}px`;
    b.style.background = `#${(m.cores && m.cores[i]) || "FFFFFF"}`;
    b.disabled = i >= m.niveis;
    b.setAttribute("aria-pressed", String(i === m.ativo));
    b.setAttribute("aria-label", `Usar ${milhar(d)} DPI, nível ${i + 1}`);
    b.title = `${milhar(d)} DPI`;
    b.addEventListener("click", () => usarNivel(i));
    return b;
  }));
}

function amostraEfeito(f, t) {
  if (["fixo", "respirar"].includes(f[6]) && t.efeitos && t.efeitos[f[0]] && t.efeitos[f[0]].cor && !t.efeitos[f[0]].colorido) {
    const c = `#${t.efeitos[f[0]].cor}`;
    return f[6] === "respirar" ? `radial-gradient(${c},#333)` : c;
  }
  return STRIP[f[6]];
}

function desenharEfeitosRapidos(t) {
  const lista = [...new Set([t.efeito, ...RAPIDOS])].map(fxDe).filter(Boolean).slice(0, 4);
  const fichas = lista.map((f) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "ef";
    b.setAttribute("aria-pressed", String(!t.efeito_app && f[0] === t.efeito));
    b.innerHTML = `<i style="background:${amostraEfeito(f, t)}"></i>${EFEITOS_PT[f[2]] || f[2]}`;
    b.addEventListener("click", () => {
      if (!previa || !(estadoAtual.teclado || {}).conectado) { chipInicio("Teclado desconectado: ligue o teclado para trocar a luz", "falha"); return; }
      escolherEfeito(f[0]);  // grava na hora, como na aba Luz
    });
    return b;
  });
  if (t.efeito_app) {
    const app = FX_APP.find((f) => f[0] === t.efeito_app.nome);
    if (app) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "ef"; b.setAttribute("aria-pressed", "true");
      b.innerHTML = `<i style="background:${app[3]}"></i>${app[1]}, com o app`;
      b.addEventListener("click", () => irPara("teclado/luz"));
      fichas.unshift(b);
    }
  }
  $("i-efeitos").replaceChildren(...fichas);
}

// ---------- cenas: o jeito do mouse e do teclado guardado com um nome ----------
const MAX_CENAS = 4;
let aplicandoCena = false, removida = null, chaveCenas = "";
const cenas = () => ((window.preferencias && window.preferencias.cenas) || []);

async function guardarCenas(lista) {
  window.preferencias = { ...(window.preferencias || {}), cenas: lista };
  chaveCenas = "";
  desenharCenas();
  try { await window.pywebview.api.salvar_preferencia("cenas", lista); }
  catch (err) { chipInicio(`Não salvou as cenas: ${err}`, "falha"); }
}

function cenaDoEstado(nome) {
  const m = estadoAtual.mouse || {}, t = estadoAtual.teclado || {};
  const c = { nome };
  if (m.dpi && m.ativo != null) c.mouse = { dpi: m.dpi[m.ativo], ativo: m.ativo, polling: m.polling };
  if (t.efeito_app) c.teclado = { app: t.efeito_app.nome, opcoes: { ...t.efeito_app.opcoes } };
  else if (t.efeito) c.teclado = doTeclado(t);
  return c;
}

function resumoMouse(c) {
  return c.mouse ? `Mouse ${milhar(c.mouse.dpi)} DPI, ${c.mouse.polling} Hz` : "Mouse fica como estiver";
}
function resumoTeclado(c) {
  if (!c.teclado) return "Teclado fica como estiver";
  if (c.teclado.app) { const a = FX_APP.find((f) => f[0] === c.teclado.app); return `Teclado ${a ? a[1] : c.teclado.app}, com o app`; }
  const f = fxDe(c.teclado.efeito);
  const nome = f ? EFEITOS_PT[f[2]] || f[2] : "efeito";
  return c.teclado.efeito === 21 ? `Teclado ${nome}` : `Teclado ${nome}, brilho ${c.teclado.brilho}`;
}

function cenaAtiva(c) {
  const m = estadoAtual.mouse || {}, t = estadoAtual.teclado || {};
  const okMouse = !c.mouse || (m.dpi && m.dpi[m.ativo] === c.mouse.dpi && m.polling === c.mouse.polling);
  const okTeclado = !c.teclado || (c.teclado.app ? !!t.efeito_app && t.efeito_app.nome === c.teclado.app
    : !t.efeito_app && t.efeito === c.teclado.efeito && (t.efeito === 21 || mesmo(doTeclado(t), c.teclado)));
  return !!(okMouse && okTeclado && (c.mouse || c.teclado));
}

function desenharCenas() {
  const lista = cenas();
  const ativas = lista.map(cenaAtiva);
  const chave = JSON.stringify([lista, ativas, aplicandoCena]);
  if (chave === chaveCenas) return;
  chaveCenas = chave;
  const itens = lista.map((c, i) => {
    const caixa = document.createElement("div");
    caixa.className = "cena" + (ativas[i] ? " ativa" : "");
    const b = document.createElement("button");
    b.type = "button"; b.className = "aplicar"; b.disabled = aplicandoCena;
    b.innerHTML = "<h3></h3><p></p><p></p>" + (ativas[i] ? '<span class="pe"><span class="ponto on"></span>Cena ativa</span>' : "");
    b.querySelector("h3").textContent = c.nome;
    b.querySelectorAll("p")[0].textContent = resumoTeclado(c);
    b.querySelectorAll("p")[1].textContent = resumoMouse(c);
    b.setAttribute("aria-label", `Aplicar a cena ${c.nome}: ${resumoTeclado(c)}; ${resumoMouse(c)}`);
    b.addEventListener("click", () => aplicarCena(c));
    const x = document.createElement("button");
    x.type = "button"; x.className = "remover"; x.textContent = "✕"; x.setAttribute("aria-label", `Remover a cena ${c.nome}`);
    x.addEventListener("click", () => removerCena(i));
    caixa.append(b, x);
    return caixa;
  });
  if (!lista.length) {
    const p = document.createElement("p");
    p.className = "cenas-vazio";
    p.textContent = "Nenhuma cena ainda. Uma cena guarda o jeito atual do mouse e do teclado (DPI, taxa, efeito de luz) para voltar a ele com um clique.";
    itens.push(p);
  } else {
    for (let i = lista.length; i < MAX_CENAS; i++) itens.push(document.createElement("span"));
  }
  const nova = document.createElement("button");
  nova.type = "button"; nova.className = "cena-nova"; nova.textContent = "+ Nova cena";
  nova.disabled = lista.length >= MAX_CENAS;
  if (nova.disabled) nova.title = `Até ${MAX_CENAS} cenas. Remova uma para criar outra.`;
  nova.addEventListener("click", abrirNovaCena);
  itens.push(nova);
  $("cenas").replaceChildren(...itens);
}

function chipInicio(texto, tipo) { const c = $("i-chip"); c.textContent = texto; c.className = "estado" + (tipo ? ` ${tipo}` : ""); }

async function aplicarCena(c) {
  if (aplicandoCena) return;
  aplicandoCena = true;
  chaveCenas = "";
  desenharCenas();
  chipInicio(`Aplicando a cena ${c.nome}…`, "trabalhando");
  const m = estadoAtual.mouse || {}, t = estadoAtual.teclado || {};
  const erros = [];
  const pedir = async (rotulo, chamada) => {
    let r;
    try { r = await chamada(); } catch (err) { r = { ok: false, erro: String(err) }; }
    if (!r || !r.ok) erros.push(`${rotulo}: ${(r && r.erro) || "erro desconhecido"}`);
  };
  if (c.mouse && m.conectado && m.dpi) {
    let i = m.dpi.indexOf(c.mouse.dpi);
    if (i < 0 || i >= m.niveis) i = c.mouse.ativo < m.niveis ? c.mouse.ativo : -1;  // a tabela mudou: usa o mesmo nível
    if (i >= 0 && i !== m.ativo) await pedir("mouse", () => API().mouse_dpi_ativo(i));
    if (c.mouse.polling && c.mouse.polling !== m.polling) await pedir("mouse", () => API().mouse_polling(c.mouse.polling));
  } else if (c.mouse) erros.push("mouse desconectado");
  if (c.teclado && t.conectado) {
    const k = c.teclado;
    if (k.app) await pedir("teclado", () => window.pywebview.api.efeito_app_ligar(k.app, { ...k.opcoes }));
    else if (k.efeito === 21) await pedir("teclado", () => window.pywebview.api.teclado_por_tecla(null));
    else await pedir("teclado", () => window.pywebview.api.teclado_luz(k.efeito, k.brilho, k.velocidade, k.colorido, k.cor));
  } else if (c.teclado) erros.push("teclado desconectado");
  aplicandoCena = false;
  desfazerMouse = null; $("m-desfazer").disabled = true;  // o Desfazer de antes da cena voltaria a outro estado
  desfazerLuz = null;
  chipInicio(erros.length ? `Cena ${c.nome} não aplicou tudo (${erros.join("; ")})` : `Cena ${c.nome} aplicada`, erros.length ? "falha" : "ok");
  await atualizarTela();
  chaveCenas = "";
  desenharCenas();
}

function removerCena(i) {
  const lista = [...cenas()];
  removida = { cena: lista[i], posicao: i };
  lista.splice(i, 1);
  guardarCenas(lista);
  chipInicio(`Cena ${removida.cena.nome} removida`);
  $("i-desfazer").hidden = false;
}
$("i-desfazer").addEventListener("click", () => {
  if (!removida) return;
  const lista = [...cenas()];
  lista.splice(Math.min(removida.posicao, lista.length), 0, removida.cena);
  chipInicio(`Cena ${removida.cena.nome} de volta`, "ok");
  removida = null;
  $("i-desfazer").hidden = true;
  guardarCenas(lista.slice(0, MAX_CENAS));
});

function abrirNovaCena() {
  if (cenas().length >= MAX_CENAS) return;
  const c = cenaDoEstado("");
  $("c-nome").value = "";
  $("c-resumo-m").textContent = resumoMouse(c);
  $("c-resumo-t").textContent = resumoTeclado(c);
  $("c-erro").textContent = "";
  $("dlg-cena").showModal();
  $("c-nome").focus();
}
function salvarNovaCena() {
  const nome = $("c-nome").value.trim();
  if (!nome) { $("c-erro").textContent = "Dê um nome para a cena."; return; }
  if (cenas().some((c) => c.nome.toLowerCase() === nome.toLowerCase())) { $("c-erro").textContent = "Já existe uma cena com esse nome."; return; }
  const c = cenaDoEstado(nome);
  if (!c.mouse && !c.teclado) { $("c-erro").textContent = "Nenhum aparelho lido ainda: espere o mouse ou o teclado aparecer."; return; }
  guardarCenas([...cenas(), c]);
  removida = null;
  $("i-desfazer").hidden = true;
  chipInicio(`Cena ${nome} salva`, "ok");
  $("dlg-cena").close();
}
$("c-salvar").addEventListener("click", salvarNovaCena);
$("c-nome").addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); salvarNovaCena(); } });

// ---------- busca: "O que você quer fazer?" ----------
// [título, explicação, aparelho, palavras que as pessoas usam, ação]
const ACOES = [
  ["Deixar o mouse mais rápido ou mais lento", "Muda a sensibilidade (DPI). Clique num nível ou edite os valores.", "Mouse",
    "dpi sensibilidade velocidade cursor ponteiro rapido lento devagar", () => irPara("mouse")],
  ["Editar os níveis de DPI e a cor do LED", "O valor de cada nível, quantos níveis o botão usa e a cor da luz de cada um.", "Mouse",
    "dpi niveis led cor luz", () => { irPara("mouse"); abrirDpi(); }],
  ["Mudar a taxa de resposta do mouse", "Quantas vezes por segundo o mouse fala com o PC. 1000 Hz é o mais rápido.", "Mouse",
    "polling hz taxa resposta rapido", () => irPara("mouse")],
  ["Mudar quando o mouse desliga sozinho", "Tempo parado até o mouse dormir, para poupar bateria.", "Mouse",
    "sono dormir desligar bateria tempo parado", () => irPara("mouse")],
  ["Trocar o que um botão do mouse faz", "Clique, tecla, atalho, multimídia, disparo rápido ou desativar.", "Mouse",
    "botao funcao remapear lateral voltar avancar trocar desativar", () => irPara("mouse")],
  ["Gravar uma macro num botão do mouse", "Uma sequência de teclas que o botão digita sozinho.", "Mouse",
    "macro sequencia teclas botao", () => irPara("mouse")],
  ["Mudar o efeito de luz do teclado", "Cor fixa, respirar, onda, arco-íris e outros. Muda na hora.", "Teclado",
    "luz efeito rgb led cor onda arco iris iluminacao", () => irPara("teclado/luz")],
  ["Mudar o brilho do teclado", "De 0 (apagado) a 9.", "Teclado", "brilho claro escuro apagar luz", () => irPara("teclado/luz")],
  ["Mudar a velocidade do efeito de luz", "De 0 a 4. Vale para onda, arco-íris e outros efeitos que andam.", "Teclado",
    "velocidade rapido devagar efeito animacao", () => irPara("teclado/luz")],
  ["Mudar a cor do teclado", "Uma cor para o efeito, ou cores aleatórias.", "Teclado", "cor colorido rgb luz", () => irPara("teclado/luz")],
  ["Luz que segue a música", "As teclas acendem com o som do PC. Precisa do app aberto (a bandeja conta).", "Teclado",
    "musica som audio ritmo app", () => { irPara("teclado/luz"); grupo = "meus"; abrirApp("musica"); }],
  ["Mapa de digitação", "As teclas mais usadas esquentam de cor: ao vivo, hoje ou desde sempre. Precisa do app aberto (a bandeja conta).", "Teclado",
    "mapa calor digitacao teclas usadas estatistica app", () => { irPara("teclado/luz"); grupo = "meus"; abrirApp("mapa"); }],
  ["Aviso no teclado", "Caps Lock, microfone em uso, bateria baixa e notificações acendem no teclado. Precisa do app aberto (a bandeja conta).",
    "Teclado", "aviso alerta caps lock num microfone bateria notificacao indicador app",
    () => { irPara("teclado/luz"); grupo = "meus"; abrirApp("aviso"); }],
  ["Pintar o teclado tecla por tecla", "Cada tecla com uma cor, gravado no teclado.", "Teclado",
    "pintar tecla cor por tecla wasd desenho", () => irPara("teclado/pintar")],
  ["Trocar o que uma tecla faz", "Outra tecla, atalho com Ctrl, Shift, Alt ou Win, multimídia ou desativar.", "Teclado",
    "tecla remapear trocar atalho desativar", () => irPara("teclado/teclas")],
  ["Criar uma macro no teclado", "Uma tecla digita uma sequência sozinha. Fica gravada no teclado.", "Teclado",
    "macro sequencia tecla", () => irPara("teclado/teclas")],
  ["Mudar quando o teclado apaga sozinho", "Tempo sem uso até apagar a luz e dormir (só sem fio).", "Teclado",
    "sono dormir apagar desligar bateria tempo", () => irPara("teclado/geral")],
  ["Uma tecla está digitando duas vezes", "Aumente a resposta das teclas (debounce) na aba Geral.", "Teclado",
    "debounce duas vezes repetindo repete dupla duplicada falhando", () => irPara("teclado/geral")],
  ["Travar a tecla Win", "A Win para de abrir o menu Iniciar no meio do jogo.", "Teclado",
    "win windows iniciar menu jogo travar bloquear trava", () => irPara("teclado/geral")],
  ["Mudar a barra de luz do teclado", "Modo, cor, brilho e velocidade da faixa de luz ao lado do Esc.", "Teclado",
    "barra luz led faixa esc cor brilho velocidade", () => irPara("teclado/geral")],
  ["A roda mudou o brilho em vez do volume", "Escolha o que girar a roda faz (volume ou brilho) na aba Geral.", "Teclado",
    "roda volume brilho girar knob som", () => irPara("teclado/geral")],
  ["As trocas de teclas não funcionam", "O teclado pode estar no modo Mac. Volte ao modo Windows na aba Geral.", "Teclado",
    "mac windows modo troca tecla macro nao funciona funcionando", () => irPara("teclado/geral")],
  ["Criar uma cena", "Guarde o jeito atual do mouse e do teclado e volte a ele com um clique.", "Início",
    "cena perfil jogo trabalho noite salvar guardar", () => { irPara("inicio"); abrirNovaCena(); }],
  ["Mudar a cor do mouse no desenho", "Só a aparência no app: preto, branco ou qualquer cor.", "App",
    "cor desenho mouse aparencia branco preto", () => $("dlg-prefs").showModal()],
];
const sem = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const VAZIAS = new Set(["o", "a", "os", "as", "de", "do", "da", "dos", "das", "e", "um", "uma", "para", "pra", "que", "no", "na", "com",
  "meu", "minha", "mais", "como", "quero", "eu", "em", "se", "por"]);

function procurar(texto) {
  const palavras = sem(texto).split(/[^a-z0-9]+/).filter((p) => p.length > 1 && !VAZIAS.has(p));
  if (!palavras.length) return [];
  return ACOES.map((a) => {
    const titulo = sem(a[0]), resto = sem(`${a[1]} ${a[2]} ${a[3]}`);
    const pontos = palavras.reduce((s, p) => s + (titulo.includes(p) ? 2 : resto.includes(p) ? 1 : 0), 0);
    return { a, pontos };
  }).filter((r) => r.pontos > 0).sort((x, y) => y.pontos - x.pontos)
    .filter((r, _, todos) => r.pontos * 2 > todos[0].pontos)  // só o que chega perto do melhor ("mouse" sozinho casa com tudo)
    .map((r) => r.a);
}

let achados = [], marcado = 0;
function mostrarBusca() {
  const q = $("busca").value.trim();
  if (!q) { mostrarTela(); return; }
  achados = procurar(q);
  marcado = Math.min(marcado, Math.max(0, achados.length - 1));
  todos(".tela").forEach((t) => t.classList.toggle("ativa", t.id === "busca-tela"));
  todos(".vaga[data-ir]").forEach((v) => v.removeAttribute("aria-current"));
  $("busca-titulo").textContent = achados.length === 1 ? `1 resultado para "${q}"` : `${achados.length} resultados para "${q}"`;
  $("busca-vazia").hidden = achados.length > 0;
  $("busca").setAttribute("aria-expanded", String(achados.length > 0));
  if (achados.length) $("busca").setAttribute("aria-activedescendant", `res-${marcado}`);
  else $("busca").removeAttribute("aria-activedescendant");
  $("resultados").replaceChildren(...achados.map((a, i) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "resultado"; b.setAttribute("role", "option"); b.id = `res-${i}`;
    b.setAttribute("aria-selected", String(i === marcado));
    b.innerHTML = "<span><b></b><small></small></span><span class=\"onde\"></span>";
    b.querySelector("b").textContent = a[0];
    b.querySelector("small").textContent = a[1];
    b.querySelector(".onde").textContent = a[2];
    b.addEventListener("click", () => executar(a));
    return b;
  }));
}
function executar(a) {
  $("busca").value = "";
  marcado = 0;
  a[4]();
  mostrarTela();
}
$("busca").addEventListener("input", () => { marcado = 0; mostrarBusca(); });
$("busca").addEventListener("keydown", (ev) => {
  if (ev.key === "Escape") { $("busca").value = ""; mostrarTela(); return; }
  if (!achados.length || !$("busca").value.trim()) return;
  if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
    ev.preventDefault();
    marcado = (marcado + (ev.key === "ArrowDown" ? 1 : achados.length - 1)) % achados.length;
    mostrarBusca();
  } else if (ev.key === "Enter") { ev.preventDefault(); executar(achados[marcado]); }
});
document.addEventListener("keydown", (ev) => {  // Ctrl + F leva à busca
  if (ev.ctrlKey && ev.key.toLowerCase() === "f" && !document.querySelector("dialog[open]")) { ev.preventDefault(); $("busca").focus(); }
});
window.addEventListener("hashchange", () => { if ($("busca").value) $("busca").value = ""; });

// ---------- preferências ----------
$("abrir-prefs").addEventListener("click", () => $("dlg-prefs").showModal());
