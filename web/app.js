/* GenoMapa — interface (assistente em etapas + mapa MapLibre). Sem etapa de compilação. */
"use strict";
const VERSAO_INTERFACE = "0.2.0";

// ------------------------------------------------------------------ utilidades
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (v) => (v ?? 0).toLocaleString("pt-BR");

async function api(metodo, url, corpo) {
  const op = { method: metodo, headers: {} };
  if (corpo !== undefined) { op.headers["Content-Type"] = "application/json"; op.body = JSON.stringify(corpo); }
  const r = await fetch(url, op);
  if (!r.ok) {
    let msg = r.statusText;
    try { const j = await r.json(); msg = j.detail || msg; } catch (_) { /* resposta sem JSON */ }
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  const tipo = r.headers.get("content-type") || "";
  return tipo.includes("json") ? r.json() : r;
}
async function enviarArquivos(url, arquivos) {
  const fd = new FormData();
  for (const f of arquivos) fd.append("arquivos", f);
  const r = await fetch(url, { method: "POST", body: fd });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.json();
}
let _tAviso;
function aviso(msg, erro = false) {
  const a = $("#aviso");
  a.textContent = msg; a.className = "aviso" + (erro ? " erro" : ""); a.hidden = false;
  clearTimeout(_tAviso); _tAviso = setTimeout(() => (a.hidden = true), erro ? 7000 : 3500);
}
async function ocupado(elemento, fn) {
  elemento?.classList.add("carregando");
  try { return await fn(); }
  catch (e) { aviso(e.message, true); console.error(e); }
  finally { elemento?.classList.remove("carregando"); }
}
function iconeGenoPro(assinatura, borda) {
  const q = (assinatura || "").split(",");
  const b = borda && borda.startsWith("#") ? borda : "#333";
  return `<span class="icone-genopro" style="border-color:${esc(b)}">${q.map((c) => `<span style="background:${esc(c)}"></span>`).join("")}</span>`;
}
function selo(estado) {
  const k = estado === "confirmada" ? "confirmada" : estado === "sugerida" ? "sugerida" : "sem";
  return `<span class="selo ${k}">${esc(estado || "sem coordenada")}</span>`;
}
function amostraCamada(c) {
  const t = c.tipo_principal;
  return t === "linha" ? `<span class="amostra linha" style="border-color:#555"></span>`
    : t === "ponto" ? `<span class="amostra ponto" style="background:#d62728"></span>`
    : `<span class="amostra" style="background:#c9b26b;opacity:.8;border:1px solid #8a7a3a"></span>`;
}
function zonaEnvio(texto, aceita, aoEnviar) {
  const d = document.createElement("label");
  d.className = "envio";
  d.innerHTML = `${esc(texto)}<input type="file" multiple accept="${esc(aceita)}">`;
  const inp = d.querySelector("input");
  inp.addEventListener("change", () => inp.files.length && aoEnviar([...inp.files]));
  d.addEventListener("dragover", (e) => { e.preventDefault(); d.classList.add("sobre"); });
  d.addEventListener("dragleave", () => d.classList.remove("sobre"));
  d.addEventListener("drop", (e) => { e.preventDefault(); d.classList.remove("sobre"); aoEnviar([...e.dataTransfer.files]); });
  return d;
}

// ------------------------------------------------------------------ estado
const E = { pid: null, projeto: null, config: null, camadas: [], lugares: [], etapa: "projeto", modo: null, escolha: null };
const U = (s) => `/api/projetos/${E.pid}${s}`;

// ------------------------------------------------------------------ mapa
const ESRI = (s) => [`https://server.arcgisonline.com/ArcGIS/rest/services/${s}/MapServer/tile/{z}/{y}/{x}`];
const FUNDOS_NOMES = { simples: "Simples (países, estados e municípios)", osm: "OpenStreetMap", cinza: "Cinza claro (Esri)",
  topo: "Topográfico (Esri)", satelite: "Satélite (Esri)" };
const BASES = {
  osm: { tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], attribution: "© OpenStreetMap" },
  cinza: { tiles: ESRI("Canvas/World_Light_Gray_Base"), attribution: "Tiles © Esri" },
  topo: { tiles: ESRI("World_Topo_Map"), attribution: "Tiles © Esri" },
  satelite: { tiles: ESRI("World_Imagery"), attribution: "Tiles © Esri" },
};
let mapa;
let mapaPronto = false;   // isStyleLoaded() fica falso enquanto alguma camada carrega; este marcador não
let globo = false;
const PROPORCAO = { valor: 1.344 };

function iniciarMapa() {
  mapa = new maplibregl.Map({
    container: "mapa",
    style: { version: 8, sources: {}, layers: [{ id: "fundo", type: "background", paint: { "background-color": "#dcebf2" } }] },
    center: [-51.5, -27.5], zoom: 5.2, attributionControl: { compact: true },
  });
  mapa.addControl(new maplibregl.NavigationControl({ visualizePitch: false }), "top-right");
  mapa.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-right");
  mapa.on("load", () => {
    mapaPronto = true;
    for (const id of ["paises", "lim-uf", "lim-mun", "fluxos", "lugares", "frame"]) mapa.addSource(id, { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    mapa.addLayer({ id: "paises", type: "fill", source: "paises",
      paint: { "fill-color": ["case", ["get", "brasil"], "#fbfbf8", "#ececec"], "fill-outline-color": "#9a9a9a" } });
    mapa.addLayer({ id: "lim-mun", type: "line", source: "lim-mun", paint: { "line-color": "#a8a8a8", "line-width": 0.6 } });
    mapa.addLayer({ id: "lim-uf", type: "line", source: "lim-uf", paint: { "line-color": "#5f5f5f", "line-width": 1.4 } });
    trocarBase($("#base-mapa").value);
    mapa.addLayer({ id: "frame-fill", type: "fill", source: "frame", paint: { "fill-color": "#c62828", "fill-opacity": 0.05 } });
    mapa.addLayer({ id: "frame-linha", type: "line", source: "frame", paint: { "line-color": "#c62828", "line-width": 2, "line-dasharray": [3, 2] } });
    mapa.addLayer({ id: "fluxos", type: "line", source: "fluxos", layout: { "line-cap": "round" },
      paint: { "line-color": ["get", "cor"], "line-opacity": 0.7,
        "line-width": ["interpolate", ["linear"], ["get", "pessoas"], 1, 1.2, 10, 4, 50, 8] } });
    mapa.addLayer({ id: "lugares", type: "circle", source: "lugares",
      paint: { "circle-color": ["get", "cor"], "circle-radius": ["interpolate", ["linear"], ["sqrt", ["get", "pessoas"]], 1, 5, 25, 16],
        "circle-stroke-width": 1.6,
        "circle-stroke-color": ["case", ["==", ["get", "estado"], "confirmada"], "#ffffff", "#9a6b00"], "circle-opacity": 0.92 } });
    ligarEventosMapa();
    if (E.pid) atualizarMapa(true);
  });
  $("#base-mapa").addEventListener("change", async (e) => {
    trocarBase(e.target.value);
    if (E.pid) {
      await api("PATCH", U("/composicao"), { fundo: e.target.value }).catch((er) => aviso(er.message, true));
      aviso("Fundo trocado — vale também para a prévia e a exportação.");
    }
  });
  $("#btn-globo").addEventListener("click", () => {
    globo = !globo;
    mapa.setProjection({ type: globo ? "globe" : "mercator" });
    $("#btn-globo").textContent = globo ? "Plano" : "Globo";
  });
}
function trocarBase(nome) {
  if (!mapaPronto) return;
  if (mapa.getLayer("base")) mapa.removeLayer("base");
  if (mapa.getSource("base")) mapa.removeSource("base");
  const b = BASES[nome];
  if (!b) return;                       // "simples": só contornos de países, estados e municípios
  mapa.addSource("base", { type: "raster", tiles: b.tiles, tileSize: 256, attribution: b.attribution, maxzoom: nome === "cinza" ? 16 : 19 });
  mapa.addLayer({ id: "base", type: "raster", source: "base" }, "lim-mun");
  const escuro = nome === "satelite";
  mapa.setPaintProperty("lim-uf", "line-color", escuro ? "#ffffff" : "#5f5f5f");
  mapa.setPaintProperty("lim-mun", "line-color", escuro ? "#e6e6e6" : "#a8a8a8");
}
async function carregarLimites() {
  if (!mapaPronto || !E.pid) return;
  const l = await api("GET", U("/limites")).catch((e) => { aviso(e.message, true); return {}; });
  const vazio = { type: "FeatureCollection", features: [] };
  mapa.getSource("paises").setData(l.paises || vazio);
  mapa.getSource("lim-uf").setData(l.estados || vazio);
  mapa.getSource("lim-mun").setData(l.municipios || vazio);
  if (l.avisos?.length) aviso(l.avisos.join(" | "), true);
}
function camadasNoMapa() { return mapa.getStyle().layers.filter((l) => l.id.startsWith("c-")).map((l) => l.id); }

async function atualizarCamadasMapa() {
  if (!mapaPronto) return;
  for (const id of camadasNoMapa()) mapa.removeLayer(id);
  for (const s of Object.keys(mapa.getStyle().sources)) if (s.startsWith("c-")) mapa.removeSource(s);
  const abaixo = "frame-fill";
  for (const c of [...E.camadas].sort((a, b) => a.ordem - b.ordem)) {
    const src = `c-${c.id}`;
    mapa.addSource(src, { type: "geojson", data: U(`/camadas/${c.id}/geojson`) });
    const vis = c.visivel ? "visible" : "none";
    mapa.addLayer({ id: `${src}-area`, type: "fill", source: src, filter: ["==", ["get", "tipo"], "area"], layout: { visibility: vis },
      paint: { "fill-color": ["get", "cor_area"], "fill-opacity": ["to-number", ["get", "alfa_area"], 0.3] } }, abaixo);
    mapa.addLayer({ id: `${src}-contorno`, type: "line", source: src, filter: ["==", ["get", "tipo"], "area"], layout: { visibility: vis },
      paint: { "line-color": ["get", "cor_linha"], "line-width": 0.8 } }, abaixo);
    mapa.addLayer({ id: `${src}-linha`, type: "line", source: src, filter: ["==", ["get", "tipo"], "linha"], layout: { visibility: vis },
      paint: { "line-color": ["get", "cor_linha"], "line-width": ["max", ["*", ["to-number", ["get", "largura"], 1], 0.6], 0.8] } }, abaixo);
    mapa.addLayer({ id: `${src}-ponto`, type: "circle", source: src, filter: ["==", ["get", "tipo"], "ponto"], layout: { visibility: vis },
      paint: { "circle-color": ["get", "cor_ponto"], "circle-radius": 4, "circle-stroke-width": 0.7, "circle-stroke-color": "#333" } }, abaixo);
  }
}
function visibilidadeCamada(c) {
  for (const s of ["area", "contorno", "linha", "ponto"]) {
    const id = `c-${c.id}-${s}`;
    if (mapa.getLayer(id)) mapa.setLayoutProperty(id, "visibility", c.visivel ? "visible" : "none");
  }
}
async function atualizarLugaresMapa() {
  if (!mapaPronto || !E.pid) return null;
  const d = await api("GET", U("/mapa"));
  mapa.getSource("lugares").setData(d.lugares);
  mapa.getSource("fluxos").setData(d.fluxos);
  return d;
}
function desenharFrame(ext) {
  const f = ext ? [{ type: "Feature", geometry: { type: "Polygon", coordinates: [[[ext[0], ext[1]], [ext[2], ext[1]], [ext[2], ext[3]], [ext[0], ext[3]], [ext[0], ext[1]]]] } }] : [];
  mapa.getSource("frame")?.setData({ type: "FeatureCollection", features: f });
}
async function atualizarMapa(enquadrar = false) {
  E.camadas = await api("GET", U("/camadas"));
  carregarLimites();
  await atualizarCamadasMapa();
  const d = await atualizarLugaresMapa();
  desenharFrame(E.projeto?.frame);
  if (enquadrar) enquadrarDados(d);
}
function enquadrarDados(d) {
  const ext = E.projeto?.frame;
  if (ext) return mapa.fitBounds([[ext[0], ext[1]], [ext[2], ext[3]]], { padding: 40, duration: 0 });
  const pts = (d?.lugares?.features || []).map((f) => f.geometry.coordinates);
  if (pts.length) {
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    mapa.fitBounds([[Math.min(...xs), Math.min(...ys)], [Math.max(...xs), Math.max(...ys)]], { padding: 60, maxZoom: 10, duration: 0 });
  }
}
function tabelaAtributos(p) {
  const rot = { nome: "Nome", f_tipo: "Tipo", f_periodo: "Período", f_proprietario: "Proprietário/família",
    f_genealogia: "Genealogia", f_fonte: "Fonte", f_obs: "Observações" };
  return "<table>" + Object.entries(rot).filter(([k]) => p[k]).map(([k, r]) => `<tr><td><b>${r}</b></td><td>${esc(p[k])}</td></tr>`).join("") + "</table>";
}
function ligarEventosMapa() {
  const pop = new maplibregl.Popup({ closeButton: true, maxWidth: "320px" });
  mapa.on("click", (e) => {
    if (E.modo === "frame") return;
    const camadas = ["lugares", "fluxos", ...camadasNoMapa()].filter((id) => mapa.getLayer(id));
    const f = mapa.queryRenderedFeatures(e.point, { layers: camadas })[0];
    if (!f) return;
    const p = f.properties;
    if (E.modo === "escolher" && f.layer.id.startsWith("c-")) {
      E.escolha = { id: Number(p.id), nome: p.nome || `feição ${p.id}` };
      E.modo = null; mapa.getCanvasContainer().classList.remove("desenhando");
      document.dispatchEvent(new CustomEvent("feicao-escolhida"));
      return;
    }
    let html;
    if (f.layer.id === "lugares") {
      const det = JSON.parse(p.detalhe || "[]");
      html = `<b>${esc(p.nome)}</b> — ${num(p.pessoas)} pessoa(s) ${selo(p.estado)}<br>` +
        det.map((x) => `<span class="amostra ponto" style="background:${esc(x.cor)}"></span> ${esc(x.genealogia)}: ${num(x.pessoas)}`).join("<br>");
    } else if (f.layer.id === "fluxos") {
      html = `<b>${esc(p.origem)} → ${esc(p.destino)}</b><br>${num(p.pessoas)} pessoa(s) — ${esc(p.genealogia)}`;
    } else {
      const c = E.camadas.find((x) => `c-${x.id}` === f.source);
      html = `<small>${esc(c?.nome_legenda || "")}</small>${tabelaAtributos(p)}`;
    }
    pop.setLngLat(e.lngLat).setHTML(html).addTo(mapa);
  });
  for (const id of ["lugares", "fluxos"]) {
    mapa.on("mouseenter", id, () => (mapa.getCanvas().style.cursor = "pointer"));
    mapa.on("mouseleave", id, () => (mapa.getCanvas().style.cursor = ""));
  }
  // desenho do enquadramento (proporção travada na da área do mapa na folha)
  let ini = null;
  const ret = (a, b) => {
    const kx = Math.cos(((a.lat + b.lat) / 2) * Math.PI / 180);
    let dx = Math.abs(b.lng - a.lng), dy = Math.abs(b.lat - a.lat);
    if (dx * kx / Math.max(dy, 1e-9) > PROPORCAO.valor) dy = dx * kx / PROPORCAO.valor; else dx = dy * PROPORCAO.valor / kx;
    const sx = b.lng >= a.lng ? 1 : -1, sy = b.lat >= a.lat ? 1 : -1;
    const x2 = a.lng + sx * dx, y2 = a.lat + sy * dy;
    return [Math.min(a.lng, x2), Math.min(a.lat, y2), Math.max(a.lng, x2), Math.max(a.lat, y2)];
  };
  mapa.on("mousedown", (e) => { if (E.modo !== "frame") return; e.preventDefault(); ini = e.lngLat; });
  mapa.on("mousemove", (e) => { if (E.modo === "frame" && ini) desenharFrame(ret(ini, e.lngLat)); });
  mapa.on("mouseup", async (e) => {
    if (E.modo !== "frame" || !ini) return;
    const ext = ret(ini, e.lngLat); ini = null;
    pararDesenho();
    if (ext[2] - ext[0] < 0.01) { desenharFrame(E.projeto.frame); return; }
    await salvarFrame(ext);
  });
}
function iniciarDesenho() {
  E.modo = "frame"; mapa.dragPan.disable(); mapa.getCanvasContainer().classList.add("desenhando");
  aviso("Clique e arraste no mapa para desenhar o enquadramento.");
}
function pararDesenho() { E.modo = null; mapa.dragPan.enable(); mapa.getCanvasContainer().classList.remove("desenhando"); }
async function salvarFrame(ext) {
  const r = await api("PUT", U("/frame"), { extensao: ext });
  E.projeto.frame = r.frame; desenharFrame(r.frame);
  document.dispatchEvent(new CustomEvent("frame-alterado"));
  carregarLimites();
}

// ------------------------------------------------------------------ etapas
const ETAPAS = [
  ["projeto", "Projeto"], ["genealogia", "Genealogia"], ["geo", "Dados geográficos"], ["classificacao", "Classificação"],
  ["associacoes", "Associações"], ["simbologia", "Simbologia"], ["enquadramento", "Mapa e frame"],
  ["composicao", "Composição"], ["exportacao", "Exportação"],
];
function desenharEtapas() {
  const atual = ETAPAS.findIndex(([id]) => id === E.etapa);
  $("#etapas").innerHTML = ETAPAS.map(([id, nome], i) =>
    `<button data-e="${id}" title="${nome}" class="${i === atual ? "atual" : i < atual && E.pid ? "feita" : ""}"${!E.pid && id !== "projeto" ? "disabled" : ""}><span class="n">${i + 1}</span><span class="nome">${nome}</span></button>`).join("");
  $$("#etapas button").forEach((b) => b.addEventListener("click", () => irPara(b.dataset.e)));
  $("#projeto-atual").textContent = E.projeto ? E.projeto.nome : "";
}
function rodape(proxima) {
  const i = ETAPAS.findIndex(([id]) => id === E.etapa);
  const d = document.createElement("div");
  d.className = "linha-botoes rodape";
  if (i > 0) { const b = document.createElement("button"); b.className = "sec"; b.textContent = "← Voltar"; b.onclick = () => irPara(ETAPAS[i - 1][0]); d.append(b); }
  if (i < ETAPAS.length - 1) { const b = document.createElement("button"); b.className = "pri"; b.textContent = proxima || `Avançar: ${ETAPAS[i + 1][1]} →`; b.onclick = () => irPara(ETAPAS[i + 1][0]); d.append(b); }
  return d;
}
async function irPara(etapa) {
  if (E.modo === "frame") pararDesenho();
  E.etapa = etapa; desenharEtapas();
  $("#previa").hidden = etapa !== "composicao" ? true : $("#previa").hidden;
  const p = $("#painel"); p.innerHTML = ""; p.scrollTop = 0;
  await ocupado(p, () => TELAS[etapa](p));
}

const TELAS = {};

// 1. Projeto ---------------------------------------------------------
TELAS.projeto = async (p) => {
  const lista = await api("GET", "/api/projetos");
  p.innerHTML = `<h1>Projetos</h1><p class="dica">Cada projeto guarda genealogias, camadas, associações e o layout do mapa num único arquivo GeoPackage.</p>
    <h2>Novo projeto</h2>
    <label class="campo">Nome do projeto<input id="np-nome" placeholder="Ex.: Genealogias da aldeia — 2026"></label>
    <div class="duas"><label class="campo">Autor(a)<input id="np-autor" placeholder="Nome para 'Elaboração'"></label>
    <label class="campo">Região<input id="np-regiao" placeholder="Ex.: Norte do RS"></label></div>
    <label class="campo">Período<input id="np-periodo" placeholder="Ex.: séc. XIX–XXI"></label>
    <div class="linha-botoes"><button class="pri" id="np-criar">Criar projeto</button></div>
    <h2>Abrir projeto</h2><div id="lista-proj"></div>`;
  $("#lista-proj", p).innerHTML = lista.length ? lista.map((x) => `<div class="cartao clicavel" data-id="${esc(x.id)}">
      <div class="titulo">${esc(x.nome)} ${x.id === E.pid ? '<span class="selo confirmada">aberto</span>' : ""}</div>
      <div class="dica">${esc(x.autor || "")} ${x.alterado ? "· alterado em " + esc(x.alterado.replace("T", " ")) : ""}</div></div>`).join("")
    : `<div class="vazio">Nenhum projeto ainda.</div>`;
  $$("#lista-proj .cartao", p).forEach((c) => c.addEventListener("click", () => abrirProjeto(c.dataset.id, "genealogia")));
  $("#np-criar", p).onclick = async () => {
    const corpo = { nome: $("#np-nome").value, autor: $("#np-autor").value, regiao: $("#np-regiao").value, periodo: $("#np-periodo").value };
    const r = await api("POST", "/api/projetos", corpo).catch((e) => aviso(e.message, true));
    if (r) abrirProjeto(r.id, "genealogia");
  };
};
async function abrirProjeto(pid, etapa) {
  E.pid = pid;
  try { localStorage.setItem("genomapa-projeto", pid); } catch (_) { /* navegador sem armazenamento */ }
  E.projeto = await api("GET", U(""));
  $("#base-mapa").value = E.projeto.composicao?.fundo || "simples";
  trocarBase($("#base-mapa").value);
  if (mapaPronto) await atualizarMapa(true).catch((e) => aviso(e.message, true));
  irPara(etapa);
}

// 2. Genealogia ------------------------------------------------------
TELAS.genealogia = async (p) => {
  p.innerHTML = `<h1>Genealogia</h1><p class="dica">Envie a árvore exportada do GenoPro (.xml) ou o arquivo .gno. Pode enviar mais de uma: cada arquivo vira uma genealogia, com sua cor no mapa.</p>`;
  p.append(zonaEnvio("Arraste aqui os arquivos do GenoPro ou clique para escolher", ".xml,.gno", async (fs) => {
    await ocupado(p, async () => {
      const r = await enviarArquivos(U("/genealogias"), fs);
      const erros = r.filter((x) => x.erro);
      if (erros.length) aviso(erros.map((x) => `${x.arquivo}: ${x.erro}`).join(" | "), true);
      else aviso(r.map((x) => `${x.arquivo}: ${num(x.pessoas)} pessoas, ${x.cores} cores de lugar`).join(" | "));
      E.projeto = await api("GET", U(""));
    });
    await atualizarLugaresMapa();
    irPara("genealogia");
  }));
  const gs = await api("GET", U("/genealogia"));
  const caixa = document.createElement("div");
  caixa.innerHTML = gs.length ? "<h2>Genealogias no projeto</h2>" : `<div class="vazio">Nenhuma genealogia enviada ainda.</div>`;
  for (const g of gs) {
    const ger = Object.entries(g.geracoes);
    const max = Math.max(1, ...ger.map(([, v]) => v));
    const c = document.createElement("div");
    c.className = "cartao";
    c.innerHTML = `<div class="titulo"><input type="color" value="${esc(g.cor)}" title="Cor da genealogia no mapa"> <span>${esc(g.nome)}</span></div>
      <div class="numeros"><span><b>${num(g.pessoas)}</b> pessoas</span><span><b>${num(g.familias)}</b> famílias</span>
      <span><b>${ger.length}</b> gerações</span><span><b>${num(g.com_lugar)}</b> com lugar</span></div>
      <div class="barra-ger" title="Pessoas por geração">${ger.map(([k, v]) => `<div style="height:${(100 * v) / max}%" title="Geração ${k}: ${v} pessoas"></div>`).join("")}</div>
      <div class="barra-ger-rot">${ger.map(([k]) => `<span>${k}ª</span>`).join("")}</div>
      <label class="campo">Nome na legenda<input class="g-nome" value="${esc(g.nome)}"></label>
      <label class="campo">Fonte<input class="g-fonte" value="${esc(g.fonte)}"></label>
      <div class="linha-botoes"><button class="peq g-salvar">Salvar</button><button class="peq perigo g-remover">Remover genealogia</button></div>`;
    const salvar = async () => { await api("PATCH", U(`/genealogias/${g.id}`), { nome: $(".g-nome", c).value, fonte: $(".g-fonte", c).value, cor: $("input[type=color]", c).value }); aviso("Genealogia salva."); atualizarLugaresMapa(); };
    $(".g-salvar", c).onclick = salvar;
    $("input[type=color]", c).onchange = salvar;
    $(".g-remover", c).onclick = async () => { if (confirm(`Remover a genealogia "${g.nome}" do projeto?`)) { await api("DELETE", U(`/genealogias/${g.id}`)); E.projeto = await api("GET", U("")); atualizarLugaresMapa(); irPara("genealogia"); } };
    caixa.append(c);
  }
  p.append(caixa);
  if (gs.length) {
    const b = document.createElement("div");
    b.innerHTML = `<h2>Pessoas</h2><input id="busca-pessoa" placeholder="Buscar pelo nome…" style="width:100%;padding:7px 9px;border:1px solid var(--linha);border-radius:6px">
      <div class="rolagem" style="margin-top:8px"><table class="tab"><thead><tr><th>Nome</th><th>Ger.</th><th>Cor</th><th>Lugar</th></tr></thead><tbody id="tab-pessoas"></tbody></table></div>`;
    p.append(b);
    const carregar = async () => {
      const ps = await api("GET", U(`/pessoas?q=${encodeURIComponent($("#busca-pessoa").value)}&limite=200`));
      $("#tab-pessoas").innerHTML = ps.map((x) => `<tr><td>${esc(x.nome)}</td><td>${x.geracao ?? ""}</td><td>${x.assinatura ? iconeGenoPro(x.assinatura) : ""}</td><td>${esc(x.lugar_nome || "—")}</td></tr>`).join("");
    };
    let t; $("#busca-pessoa").addEventListener("input", () => { clearTimeout(t); t = setTimeout(carregar, 250); });
    carregar();
  }
  p.append(rodape());
};

// 3. Dados geográficos ---------------------------------------------
TELAS.geo = async (p) => {
  p.innerHTML = `<h1>Dados geográficos</h1><p class="dica">Envie quantos arquivos quiser: KMZ/KML do Google Earth (com a simbologia original), shapefile em .zip, GeoJSON ou GeoPackage. Pontos, linhas e polígonos são reconhecidos automaticamente.</p>`;
  p.append(zonaEnvio("Arraste aqui os arquivos geográficos ou clique para escolher", ".kmz,.kml,.zip,.geojson,.json,.gpkg", async (fs) => {
    await ocupado(p, async () => {
      const r = await enviarArquivos(U("/camadas"), fs);
      const erros = r.filter((x) => x.erro);
      if (erros.length) aviso(erros.map((x) => `${x.arquivo}: ${x.erro}`).join(" | "), true);
      else aviso(r.map((x) => `${x.arquivo}: ${x.camadas.length} camada(s), ${num(x.feicoes)} feições`).join(" | "));
      await atualizarMapa();
    });
    irPara("geo");
  }));
  E.camadas = await api("GET", U("/camadas"));
  const lista = document.createElement("div");
  if (!E.camadas.length) lista.innerHTML = `<div class="vazio">Nenhuma camada enviada ainda.</div>`;
  else {
    lista.innerHTML = `<h2>Camadas (${E.camadas.length})</h2><p class="dica">A caixinha liga ou desliga a camada no mapa e na composição final.</p>`;
    let grupo = null;
    for (const c of E.camadas) {
      const g = c.grupo || c.arquivo;
      if (g !== grupo) { grupo = g; lista.insertAdjacentHTML("beforeend", `<div class="grupo-camadas">${esc(g)}</div>`); }
      const d = document.createElement("div");
      d.className = "item-camada";
      d.innerHTML = `<input type="checkbox" ${c.visivel ? "checked" : ""}> ${amostraCamada(c)}
        <div class="nome">${esc(c.nome_legenda)}<small>${esc(c.tipos)} · ${esc(c.categoria)}</small></div>
        <button class="peq" title="Aproximar">ver</button><button class="peq perigo" title="Remover camada">×</button>`;
      $("input", d).onchange = async (e) => { c.visivel = e.target.checked; visibilidadeCamada(c); await api("PATCH", U(`/camadas/${c.id}`), { visivel: c.visivel }); };
      $$("button", d)[0].onclick = async () => { const fs = await api("GET", U(`/camadas/${c.id}/feicoes`)); zoomCaixas(fs.map((f) => f.caixa)); };
      $$("button", d)[1].onclick = async () => { if (confirm(`Remover a camada "${c.nome_legenda}"?`)) { await api("DELETE", U(`/camadas/${c.id}`)); await atualizarMapa(); irPara("geo"); } };
      lista.append(d);
    }
  }
  p.append(lista, rodape());
};
function zoomCaixas(cx) {
  if (!cx.length) return;
  const b = [Math.min(...cx.map((c) => c[0])), Math.min(...cx.map((c) => c[1])), Math.max(...cx.map((c) => c[2])), Math.max(...cx.map((c) => c[3]))];
  mapa.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 50, maxZoom: 13 });
}

// 4. Classificação ---------------------------------------------------
TELAS.classificacao = async (p) => {
  E.camadas = await api("GET", U("/camadas"));
  if (!E.camadas.length) { p.innerHTML = `<h1>Classificação</h1><div class="vazio">Envie camadas na etapa anterior.</div>`; p.append(rodape()); return; }
  const gens = E.projeto.genealogias || [];
  const cats = E.config.categorias;
  const todas = [...new Set([...cats.ponto, ...cats.linha, ...cats.area])];
  p.innerHTML = `<h1>Classificação</h1><p class="dica">Diga o que cada camada representa. O nome na legenda pode ser diferente do nome do arquivo; a categoria orienta a simbologia; a fonte entra automaticamente nas fontes do mapa.</p>
    <label class="campo">Camada<select id="cl-camada">${E.camadas.map((c) => `<option value="${esc(c.id)}">${esc(c.nome_legenda)} (${esc(c.tipos)})</option>`).join("")}</select></label>
    <div id="cl-ficha"></div>`;
  const ficha = $("#cl-ficha", p);
  const mostrar = async () => {
    const c = E.camadas.find((x) => x.id === $("#cl-camada").value);
    const opc = [...(cats[c.tipo_principal] || []), ...todas.filter((x) => !(cats[c.tipo_principal] || []).includes(x))];
    ficha.innerHTML = `<div class="cartao"><div class="duas">
      <label class="campo">Nome na legenda<input id="cl-nome" value="${esc(c.nome_legenda)}"></label>
      <label class="campo">Categoria<select id="cl-cat">${opc.map((o) => `<option ${o === c.categoria ? "selected" : ""}>${esc(o)}</option>`).join("")}</select></label></div>
      <label class="campo">Fonte desta camada<input id="cl-fonte" value="${esc(c.fonte || "")}" placeholder="Ex.: FUNAI, 2025; Arquivo histórico X"></label>
      <div class="dica">Nome original: ${esc(c.nome_original)} · arquivo ${esc(c.arquivo)}</div>
      <div class="linha-botoes"><button class="pri" id="cl-salvar">Salvar camada</button></div></div>
      <h2>Feições</h2><p class="dica">Preencha os atributos de cada feição (nome da terra, tipo, período, proprietário/família, genealogia relacionada, fonte). Clique no nome para ver no mapa. As alterações são salvas ao sair do campo.</p>
      <div class="rolagem"><table class="tab larga"><thead><tr><th>Nome</th><th>Tipo</th><th>Período</th><th>Proprietário / família</th><th>Genealogia</th><th>Fonte</th><th>Obs.</th></tr></thead><tbody id="cl-feic"></tbody></table></div>`;
    $("#cl-salvar").onclick = async () => {
      await api("PATCH", U(`/camadas/${c.id}`), { nome_legenda: $("#cl-nome").value, categoria: $("#cl-cat").value, fonte: $("#cl-fonte").value });
      E.camadas = await api("GET", U("/camadas")); aviso("Camada salva.");
      const s = $("#cl-camada"); s.options[s.selectedIndex].textContent = `${$("#cl-nome").value} (${c.tipos})`;
    };
    const fs = await api("GET", U(`/camadas/${c.id}/feicoes`));
    const lim = fs.slice(0, 400);
    $("#cl-feic").innerHTML = lim.map((f) => `<tr data-id="${f.id}">
      <td><input data-k="nome" value="${esc(f.nome)}" title="${esc(f.tipo)}"></td>
      <td><input data-k="f_tipo" value="${esc(f.f_tipo)}"></td><td><input data-k="f_periodo" value="${esc(f.f_periodo)}"></td>
      <td><input data-k="f_proprietario" value="${esc(f.f_proprietario)}"></td>
      <td><select data-k="f_genealogia"><option value=""></option>${gens.map((g) => `<option value="${esc(g.id)}" ${g.id === f.f_genealogia ? "selected" : ""}>${esc(g.nome)}</option>`).join("")}</select></td>
      <td><input data-k="f_fonte" value="${esc(f.f_fonte)}"></td><td><input data-k="f_obs" value="${esc(f.f_obs)}"></td></tr>`).join("")
      + (fs.length > lim.length ? `<tr><td colspan="7" class="dica">Mostrando 400 de ${num(fs.length)} feições.</td></tr>` : "");
    $$("#cl-feic tr[data-id]").forEach((tr) => {
      const f = fs.find((x) => String(x.id) === tr.dataset.id);
      tr.querySelector("[data-k=nome]").addEventListener("focus", () => { $$("#cl-feic tr").forEach((x) => x.classList.remove("sel")); tr.classList.add("sel"); zoomCaixas([f.caixa]); });
      $$("[data-k]", tr).forEach((inp) => inp.addEventListener("change", async () => {
        await api("PATCH", U(`/feicoes/${f.id}`), { [inp.dataset.k]: inp.value }).catch((e) => aviso(e.message, true));
      }));
    });
  };
  $("#cl-camada").onchange = mostrar;
  await mostrar();
  p.append(rodape());
};

// 5. Associações ------------------------------------------------------
TELAS.associacoes = async (p) => {
  p.innerHTML = `<h1>Associações</h1><p class="dica">Nada entra no mapa por suposição: confira onde fica cada lugar e quais pessoas estão em cada lugar. O que veio automaticamente aparece como <span class="selo sugerida">sugerida</span>; o que você conferiu, como <span class="selo confirmada">confirmada</span>.</p>
    <div class="abas"><button data-a="lugares" class="atual">Lugares</button><button data-a="cores">Cores → lugares</button><button data-a="pessoas">Pessoas</button><button data-a="feicoes">Genealogia → feição</button></div><div id="aba"></div>`;
  const abas = { lugares: abaLugares, cores: abaCores, pessoas: abaPessoas, feicoes: abaFeicoes };
  const abrir = async (a) => { $$(".abas button", p).forEach((b) => b.classList.toggle("atual", b.dataset.a === a)); const d = $("#aba", p); d.innerHTML = ""; await ocupado(d, () => abas[a](d)); };
  $$(".abas button", p).forEach((b) => (b.onclick = () => abrir(b.dataset.a)));
  await abrir("lugares");
  p.append(rodape());
};
async function abaLugares(d) {
  E.lugares = await api("GET", U("/lugares"));
  const conf = E.lugares.filter((l) => l.estado === "confirmada").length;
  d.innerHTML = `<div class="linha-botoes"><button class="pri" id="lg-buscar">Procurar coordenadas</button>
      <label class="check"><input type="checkbox" id="lg-internet" checked> usar internet (FUNAI, IBGE, OpenStreetMap)</label></div>
    <div class="linha-botoes"><button class="sec" id="lg-conf-arq">Confirmar as que vieram dos meus arquivos</button><button class="sec" id="lg-conf-todas">Confirmar todas as sugeridas</button></div>
    <p class="dica">${conf} de ${E.lugares.length} lugares confirmados. Sugestões vêm dos seus arquivos, da FUNAI, do IBGE e do OpenStreetMap. Para corrigir, escolha outra sugestão ou digite "latitude, longitude".</p>
    <div id="lg-lista"></div>
    <div class="linha-botoes"><input id="lg-novo" placeholder="Nome de um lugar que falta" style="flex:1;padding:6px 8px;border:1px solid var(--linha);border-radius:6px"><button class="peq" id="lg-add">Adicionar lugar</button></div>`;
  $("#lg-buscar").onclick = () => ocupado(d, async () => {
    aviso("Procurando… (a busca na internet pode levar alguns segundos por lugar)");
    const r = await api("POST", U("/lugares/buscar"), { internet: $("#lg-internet").checked, raio_km: 700 });
    aviso(`${r.sugeridos} de ${r.total} lugares com sugestão.`); await atualizarLugaresMapa(); abaLugares(d);
  });
  $("#lg-conf-arq").onclick = async () => { const r = await api("POST", U("/lugares/confirmar?so_arquivos=true")); aviso(`${r.confirmados} confirmados.`); await atualizarLugaresMapa(); abaLugares(d); };
  $("#lg-conf-todas").onclick = async () => { const r = await api("POST", U("/lugares/confirmar?so_arquivos=false")); aviso(`${r.confirmados} confirmados.`); await atualizarLugaresMapa(); abaLugares(d); };
  $("#lg-add").onclick = async () => { const n = $("#lg-novo").value.trim(); if (!n) return; await api("POST", U("/lugares"), { nome: n }); abaLugares(d); };
  const lista = $("#lg-lista");
  for (const l of E.lugares) {
    const div = document.createElement("div");
    div.className = "lugar-linha";
    const cands = l.candidatos || [];
    const atual = l.lat != null ? `${l.lat.toFixed(5)}, ${l.lon.toFixed(5)}` : "";
    const idx = cands.findIndex((c) => Math.abs(c.lat - l.lat) < 1e-6 && Math.abs(c.lon - l.lon) < 1e-6);
    div.innerHTML = `<div class="cab"><b>${esc(l.nome)}</b><span class="dica">${num(l.pessoas)} pessoas</span>${selo(l.estado)}</div>
      <div class="ctl"><select>${cands.map((c, i) => `<option value="${i}" ${i === idx ? "selected" : ""}>${esc(c.rotulo)} (${Math.round(c.dist)} km)</option>`).join("")}
        <option value="-1" ${idx < 0 ? "selected" : ""}>✎ digitada / outra</option></select>
        <input value="${esc(atual)}" placeholder="lat, lon"><button class="peq">${l.estado === "confirmada" ? "Salvar" : "Confirmar"}</button></div>
      <div class="dica" style="font-size:12px">${esc(l.fonte || "")}</div>`;
    const [sel, inp, bt] = [$("select", div), $("input", div), $("button", div)];
    sel.onchange = () => { const c = cands[+sel.value]; if (c) { inp.value = `${c.lat.toFixed(5)}, ${c.lon.toFixed(5)}`; mapa.flyTo({ center: [c.lon, c.lat], zoom: 9 }); } };
    $(".cab b", div).style.cursor = "pointer";
    $(".cab b", div).onclick = () => l.lat != null && mapa.flyTo({ center: [l.lon, l.lat], zoom: 9 });
    bt.onclick = async () => {
      const m = inp.value.match(/-?\d+(?:[.,]\d+)?/g);
      if (!m || m.length < 2) return aviso("Digite latitude e longitude, por exemplo: -27.76, -53.01", true);
      const [lat, lon] = m.map((x) => parseFloat(x.replace(",", ".")));
      const c = cands[+sel.value];
      const igual = c && Math.abs(c.lat - lat) < 1e-5 && Math.abs(c.lon - lon) < 1e-5;
      await api("PATCH", U(`/lugares/${l.id}`), { lat, lon, fonte: igual ? c.fonte : "digitado", feicao: igual ? c.feicao : null, confirmar: true });
      aviso(`${l.nome}: confirmado.`); await atualizarLugaresMapa();
      l.estado = "confirmada"; $(".selo", div).outerHTML = selo("confirmada"); bt.textContent = "Salvar";
    };
    lista.append(div);
  }
  if (!E.lugares.length) lista.innerHTML = `<div class="vazio">Nenhum lugar ainda: envie uma genealogia.</div>`;
}
async function abaCores(d) {
  const [cores, lugares] = await Promise.all([api("GET", U("/cores")), api("GET", U("/lugares"))]);
  const gens = Object.fromEntries((E.projeto.genealogias || []).map((g) => [g.id, g]));
  d.innerHTML = `<p class="dica">Cada cor da legenda do GenoPro indica um lugar. Confira se cada cor está ligada ao lugar certo; confirmar uma cor confirma o lugar de todas as pessoas com essa cor.</p>
    <div class="linha-botoes"><button class="sec" id="cr-todas">Confirmar todas</button></div><div id="cr-lista"></div>`;
  $("#cr-todas").onclick = async () => { const r = await api("POST", U("/cores/confirmar")); aviso(`${num(r.confirmados)} vínculos confirmados.`); await atualizarLugaresMapa(); abaCores(d); };
  const opcoes = (atual) => `<option value="">— não é lugar —</option>` + lugares.map((l) => `<option value="${esc(l.id)}" ${l.id === atual ? "selected" : ""}>${esc(l.nome)}</option>`).join("") + `<option value="+">+ novo lugar…</option>`;
  for (const c of cores) {
    const div = document.createElement("div");
    div.className = "cor-linha";
    const estado = c.pessoas && c.confirmadas === c.pessoas ? "confirmada" : c.lugar ? "sugerida" : "sem";
    div.innerHTML = `${iconeGenoPro(c.assinatura, c.borda)}<div class="info"><b>${esc(c.nome_legenda)}</b>
      <small><span class="amostra ponto" style="background:${esc(gens[c.genealogia]?.cor || "#999")};border:0" title="${esc(gens[c.genealogia]?.nome || "")}"></span> ${num(c.pessoas)} pessoas</small></div>
      <select>${opcoes(c.lugar)}</select>${estado === "sem" ? '<span class="selo sem">não é lugar</span>' : selo(estado)}<button class="peq">OK</button>`;
    const sel = $("select", div);
    $("button", div).onclick = async () => {
      let lugar = sel.value || null;
      if (lugar === "+") { const n = prompt("Nome do novo lugar:"); if (!n) return; lugar = (await api("POST", U("/lugares"), { nome: n })).id; }
      await api("PUT", U("/cores"), { genealogia: c.genealogia, assinatura: c.assinatura, lugar, confirmar: true });
      aviso(`${c.nome_legenda}: confirmado.`); await atualizarLugaresMapa(); abaCores(d);
    };
    $("#cr-lista").append(div);
  }
}
async function abaPessoas(d) {
  const lugares = await api("GET", U("/lugares"));
  d.innerHTML = `<p class="dica">Corrija o lugar de uma pessoa específica (o vínculo manual substitui o da cor).</p>
    <input id="ps-busca" placeholder="Buscar pessoa pelo nome…" style="width:100%;padding:7px 9px;border:1px solid var(--linha);border-radius:6px">
    <div class="rolagem" style="margin-top:8px"><table class="tab"><thead><tr><th>Pessoa</th><th>Lugar</th><th></th></tr></thead><tbody id="ps-tab"></tbody></table></div>`;
  const opc = (a) => `<option value="">—</option>` + lugares.map((l) => `<option value="${esc(l.id)}" ${l.id === a ? "selected" : ""}>${esc(l.nome)}</option>`).join("");
  const carregar = async () => {
    const ps = await api("GET", U(`/pessoas?q=${encodeURIComponent($("#ps-busca").value)}&limite=150`));
    $("#ps-tab").innerHTML = ps.map((x) => `<tr data-id="${esc(x.id)}"><td>${esc(x.nome)}<br><small class="dica">${esc(x.origem || "")}</small></td><td><select>${opc(x.lugar)}</select></td><td>${x.estado ? selo(x.estado) : ""}</td></tr>`).join("");
    $$("#ps-tab tr").forEach((tr) => ($("select", tr).onchange = async (e) => {
      await api("PUT", U(`/pessoas/${encodeURIComponent(tr.dataset.id)}/lugar`), { papel: "referencia", lugar: e.target.value || null });
      tr.cells[2].innerHTML = selo("confirmada"); atualizarLugaresMapa();
    }));
  };
  let t; $("#ps-busca").addEventListener("input", () => { clearTimeout(t); t = setTimeout(carregar, 250); });
  carregar();
}
async function abaFeicoes(d) {
  const as = await api("GET", U("/associacoes"));
  const gens = E.projeto.genealogias || [];
  d.innerHTML = `<p class="dica">Ligue uma genealogia (ou família/pessoa) a uma feição das camadas: "Genealogia A viveu na Terra Y", "Família B proprietária da Fazenda Z".</p>
    <div class="cartao"><label class="campo">Genealogia<select id="as-ent">${gens.map((g) => `<option value="${esc(g.id)}">${esc(g.nome)}</option>`).join("")}</select></label>
    <label class="campo">Família ou pessoa (opcional — deixe vazio para a genealogia inteira)<input id="as-nome" placeholder="Ex.: Família Kanhró"></label>
    <div class="duas"><label class="campo">Relação<select id="as-rel"><option>viveu em</option><option>proprietária de</option><option>nasceu em</option><option>sepultada em</option><option>origem</option><option>outro</option></select></label>
    <label class="campo">Período<input id="as-per" placeholder="Ex.: 1850–1920"></label></div>
    <label class="campo">Fonte<input id="as-fonte"></label>
    <div class="linha-botoes"><button class="sec" id="as-escolher">Escolher feição no mapa</button><span id="as-feicao" class="dica">nenhuma feição escolhida</span></div>
    <div class="linha-botoes"><button class="pri" id="as-salvar" disabled>Salvar associação</button></div></div>
    <h3>Associações (${as.length})</h3>
    <table class="tab"><tbody>${as.map((a) => `<tr><td>${esc(gens.find((g) => g.id === a.entidade)?.nome || a.entidade)}</td><td>${esc(a.relacao)}</td><td>${esc(a.feicao_nome || "feição " + a.feicao)}</td><td>${esc(a.periodo || "")}</td><td><button class="peq perigo" data-id="${a.id}">×</button></td></tr>`).join("") || '<tr><td class="vazio">Nenhuma ainda.</td></tr>'}</tbody></table>`;
  E.escolha = null;
  $("#as-escolher").onclick = () => { E.modo = "escolher"; mapa.getCanvasContainer().classList.add("desenhando"); aviso("Clique numa feição de uma camada no mapa."); };
  const aoEscolher = () => { $("#as-feicao").textContent = `feição: ${E.escolha.nome}`; $("#as-salvar").disabled = false; };
  document.addEventListener("feicao-escolhida", aoEscolher, { once: true });
  $("#as-salvar").onclick = async () => {
    const nome = $("#as-nome").value.trim();
    await api("POST", U("/associacoes"), { entidade_tipo: nome ? "familia" : "genealogia", entidade: nome || $("#as-ent").value,
      feicao: E.escolha.id, relacao: $("#as-rel").value, periodo: $("#as-per").value, fonte: $("#as-fonte").value });
    aviso("Associação salva."); abaFeicoes(d);
  };
  $$("button[data-id]", d).forEach((b) => (b.onclick = async () => { await api("DELETE", U(`/associacoes/${b.dataset.id}`)); abaFeicoes(d); }));
}

// 6. Simbologia -------------------------------------------------------
TELAS.simbologia = async (p) => {
  const comp = await api("GET", U("/composicao"));
  E.camadas = await api("GET", U("/camadas"));
  E.projeto = await api("GET", U(""));
  const m = comp.mostrar;
  p.innerHTML = `<h1>Simbologia</h1><p class="dica">A cor representa a genealogia — não o lugar. Uma mesma genealogia aparece em vários lugares, e várias genealogias podem dividir o mesmo lugar.</p>
    <h2>Cores das genealogias</h2><div id="sb-gens"></div>
    <h2>O que aparece no mapa</h2>
    <label class="check"><input type="checkbox" data-m="pontos" ${m.pontos ? "checked" : ""}> Lugares das pessoas (pontos na cor da genealogia)</label>
    <label class="check"><input type="checkbox" data-m="fluxos" ${m.fluxos ? "checked" : ""}> Fluxos entre gerações (pais → filhos)</label>
    <label class="check"><input type="checkbox" data-m="calor" ${m.calor ? "checked" : ""}> Concentração de pessoas (mapa de calor)</label>
    <label class="check"><input type="checkbox" data-m="nomes" ${m.nomes ? "checked" : ""}> Nomes dos lugares</label>
    <label class="check"><input type="checkbox" data-m="municipios" ${m.municipios ? "checked" : ""}> Limites municipais (IBGE)</label>
    <label class="check"><input type="checkbox" data-m="so_confirmadas" ${m.so_confirmadas ? "checked" : ""}> Usar só associações confirmadas</label>
    <h2>Camadas</h2><p class="dica">Cada camada começa com a simbologia do próprio arquivo. Você pode trocar as cores aqui (vale para todas as feições da camada) ou voltar ao estilo do arquivo.</p><div id="sb-cam"></div>`;
  const pal = E.config.paleta;
  const gdiv = $("#sb-gens", p);
  for (const g of E.projeto.genealogias || []) {
    const r = document.createElement("div");
    r.className = "item-camada";
    r.innerHTML = `<input type="color" value="${esc(g.cor)}"><div class="nome">${esc(g.nome)}</div>
      <span>${pal.map((c) => `<button class="peq" data-c="${c}" title="${c}" style="background:${c};width:18px;height:18px;padding:0;border-color:#fff"></button>`).join("")}</span>`;
    const salvar = async (cor) => { $("input", r).value = cor; await api("PATCH", U(`/genealogias/${g.id}`), { cor }); g.cor = cor; atualizarLugaresMapa(); };
    $("input", r).onchange = (e) => salvar(e.target.value);
    $$("button[data-c]", r).forEach((b) => (b.onclick = () => salvar(b.dataset.c)));
    gdiv.append(r);
  }
  if (!(E.projeto.genealogias || []).length) gdiv.innerHTML = `<div class="vazio">Nenhuma genealogia.</div>`;
  $$("input[data-m]", p).forEach((c) => (c.onchange = async () => {
    await api("PATCH", U("/composicao"), { mostrar: { [c.dataset.m]: c.checked } });
    if (c.dataset.m === "municipios") carregarLimites(); else atualizarLugaresMapa();
  }));
  const cdiv = $("#sb-cam", p);
  for (const c of E.camadas) {
    const est = c.estilo ? JSON.parse(c.estilo) : {};
    const r = document.createElement("div");
    r.className = "cartao";
    const t = c.tipo_principal;
    r.innerHTML = `<div class="titulo">${amostraCamada(c)} ${esc(c.nome_legenda)} <small class="dica">${esc(c.categoria)}</small></div>
      <div class="linha-botoes">
        ${t !== "linha" ? `<label class="check">${t === "ponto" ? "Ponto" : "Preenchimento"} <input type="color" data-k="${t === "ponto" ? "cor_ponto" : "cor_area"}" value="${esc(est[t === "ponto" ? "cor_ponto" : "cor_area"] || (t === "ponto" ? "#d62728" : "#c9b26b"))}"></label>` : ""}
        ${t !== "ponto" ? `<label class="check">Linha <input type="color" data-k="cor_linha" value="${esc(est.cor_linha || "#555555")}"></label>
        <label class="check">Espessura <input type="number" data-k="largura" min="0.5" max="10" step="0.5" value="${est.largura ?? 1.5}" style="width:60px"></label>` : ""}
        ${t === "area" ? `<label class="check">Opacidade <input type="range" data-k="alfa_area" min="0" max="1" step="0.05" value="${est.alfa_area ?? 0.35}"></label>` : ""}
      </div>
      <div class="linha-botoes"><button class="peq" data-a="aplicar">Aplicar estas cores</button><button class="peq" data-a="arquivo">Estilo do arquivo</button>
      <span class="dica">${c.estilo ? "personalizado" : "estilo do arquivo"}</span></div>`;
    $("[data-a=aplicar]", r).onclick = async () => {
      const novo = {};
      $$("[data-k]", r).forEach((i) => (novo[i.dataset.k] = i.type === "color" ? i.value : parseFloat(i.value)));
      await api("PATCH", U(`/camadas/${c.id}`), { estilo: novo }); aviso("Estilo aplicado."); await atualizarMapa(); irPara("simbologia");
    };
    $("[data-a=arquivo]", r).onclick = async () => { await api("PATCH", U(`/camadas/${c.id}`), { estilo: {} }); await atualizarMapa(); irPara("simbologia"); };
    cdiv.append(r);
  }
  if (!E.camadas.length) cdiv.innerHTML = `<div class="vazio">Nenhuma camada.</div>`;
  p.append(rodape());
};

// 7. Mapa e enquadramento ---------------------------------------------
TELAS.enquadramento = async (p) => {
  const comp = await api("GET", U("/composicao"));
  PROPORCAO.valor = comp.proporcao;
  E.camadas = await api("GET", U("/camadas"));
  const fr = E.projeto.frame;
  p.innerHTML = `<h1>Mapa e enquadramento</h1><p class="dica">Navegue pelo mapa (zoom, arrastar, clique para ver atributos). Depois desenhe o retângulo com a área que vai para o mapa final. A proporção do retângulo é a da área do mapa na folha A4, então o que você enquadra é exatamente o que sai.</p>
    <div class="linha-botoes"><button class="pri" id="fr-desenhar">Desenhar enquadramento</button><button class="sec" id="fr-auto">Usar área dos lugares</button><button class="sec" id="fr-ver">Ir até o frame</button></div>
    <p id="fr-info" class="dica"></p>
    <h2>Camadas visíveis</h2><div id="fr-cam"></div>`;
  const info = () => {
    const f = E.projeto.frame;
    $("#fr-info").textContent = f ? `Frame: ${f[0].toFixed(3)}, ${f[1].toFixed(3)} → ${f[2].toFixed(3)}, ${f[3].toFixed(3)} (oeste, sul → leste, norte)` : "Sem frame: o mapa final usa a área de todos os lugares.";
  };
  info();
  document.addEventListener("frame-alterado", info);
  $("#fr-desenhar").onclick = iniciarDesenho;
  $("#fr-auto").onclick = async () => { const r = await api("PUT", U("/frame"), { extensao: null }); E.projeto.frame = r.frame; desenharFrame(null); info(); };
  $("#fr-ver").onclick = () => fr && mapa.fitBounds([[E.projeto.frame[0], E.projeto.frame[1]], [E.projeto.frame[2], E.projeto.frame[3]]], { padding: 40 });
  const cd = $("#fr-cam");
  for (const c of [...E.camadas].sort((a, b) => a.ordem - b.ordem)) {
    const d = document.createElement("label");
    d.className = "check";
    d.innerHTML = `<input type="checkbox" ${c.visivel ? "checked" : ""}> ${amostraCamada(c)} ${esc(c.nome_legenda)}`;
    $("input", d).onchange = async (e) => { c.visivel = e.target.checked; visibilidadeCamada(c); await api("PATCH", U(`/camadas/${c.id}`), { visivel: c.visivel }); };
    cd.append(d);
  }
  p.append(rodape());
};

// 8. Composição ----------------------------------------------------------
TELAS.composicao = async (p) => {
  const c = await api("GET", U("/composicao"));
  p.innerHTML = `<h1>Composição</h1><p class="dica">Textos do mapa final. Título vazio = título sugerido. As fontes das camadas e das genealogias entram sozinhas; aqui você acrescenta outras.</p>
    <label class="campo">Título<input data-c="titulo" value="${esc(c.titulo)}" placeholder="${esc(c.titulo_sugerido)}"></label>
    <label class="campo">Subtítulo<input data-c="subtitulo" value="${esc(c.subtitulo)}"></label>
    <div class="duas"><label class="campo">Região<input data-c="regiao" value="${esc(c.regiao)}"></label>
    <label class="campo">Período<input data-c="periodo" value="${esc(c.periodo)}"></label>
    <label class="campo">Autor(a) — "Elaboração"<input data-c="autor" value="${esc(c.autor)}"></label>
    <label class="campo">Ano<input data-c="ano" type="number" value="${esc(c.ano)}"></label></div>
    <label class="campo">Colaboração<input data-c="colaboracao" value="${esc(c.colaboracao)}"></label>
    <label class="campo">Fundo do mapa<select data-c="fundo">${Object.entries(FUNDOS_NOMES).map(([k, n]) => `<option value="${k}" ${k === (c.fundo || "simples") ? "selected" : ""}>${n}</option>`).join("")}</select></label>
    <label class="campo">Outras fontes (uma por linha)<textarea data-c="fontes_extra">${esc(c.fontes_extra)}</textarea></label>
    <label class="campo">Observações<textarea data-c="observacoes">${esc(c.observacoes)}</textarea></label>
    <div class="linha-botoes"><button class="pri" id="cp-previa">Salvar e ver prévia</button></div>
    <p class="dica">Layout: título, legenda, localização e créditos à direita; norte no canto superior esquerdo; escala no canto inferior esquerdo. Mover elementos livremente chega numa próxima versão.</p>`;
  $("#cp-previa").onclick = async () => {
    const corpo = {};
    $$("[data-c]", p).forEach((i) => (corpo[i.dataset.c] = i.dataset.c === "ano" ? parseInt(i.value || "0", 10) : i.value));
    await api("PATCH", U("/composicao"), corpo);
    $("#base-mapa").value = corpo.fundo; trocarBase(corpo.fundo);
    mostrarPrevia();
  };
  p.append(rodape());
  mostrarPrevia();
};
async function mostrarPrevia() {
  $("#previa").hidden = false;
  const st = $("#previa-status"), img = $("#previa-img");
  st.textContent = "Desenhando a prévia… (com mapa de fundo, a primeira vez pode levar alguns segundos)";
  img.classList.add("carregando");
  try {
    const r = await fetch(U(`/previa?t=${Date.now()}`));
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
    const avisos = decodeURIComponent(r.headers.get("X-Avisos") || "");
    if (img.dataset.url) URL.revokeObjectURL(img.dataset.url);
    img.dataset.url = URL.createObjectURL(await r.blob());
    img.src = img.dataset.url;
    st.textContent = "Prévia da folha (A4 paisagem) — é exatamente o que será exportado";
    if (avisos) aviso(avisos, true);
  } catch (e) { st.textContent = "Não foi possível desenhar a prévia: " + e.message; }
  finally { img.classList.remove("carregando"); }
}

// 9. Exportação ------------------------------------------------------------
TELAS.exportacao = async (p) => {
  p.innerHTML = `<h1>Exportação</h1><p class="dica">O mapa sai em alta qualidade (PNG a 300 dpi, PDF vetorial para relatórios e trabalhos acadêmicos, SVG para editar em Inkscape ou Illustrator). Os dados processados saem em GeoPackage (abre no QGIS) e CSV.</p>
    <label class="check"><input type="checkbox" data-f="png" checked> PNG (300 dpi)</label>
    <label class="check"><input type="checkbox" data-f="pdf" checked> PDF</label>
    <label class="check"><input type="checkbox" data-f="svg" checked> SVG</label>
    <label class="check"><input type="checkbox" id="ex-dados" checked> Dados processados (GeoPackage + CSV)</label>
    <div class="linha-botoes"><button class="pri" id="ex-ir">Exportar (.zip)</button></div><p id="ex-status" class="dica"></p>`;
  $("#ex-ir").onclick = () => ocupado(p, async () => {
    $("#ex-status").textContent = "Gerando arquivos…";
    const formatos = $$("[data-f]", p).filter((i) => i.checked).map((i) => i.dataset.f);
    const r = await api("POST", U("/exportar"), { formatos, dados: $("#ex-dados").checked });
    const blob = await r.blob();
    const nome = (r.headers.get("content-disposition") || "").match(/filename="?([^"]+)"?/)?.[1] || "genomapa.zip";
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = nome; a.click();
    $("#ex-status").textContent = `Pronto: ${nome}. Uma cópia também fica na pasta "saidas" do projeto.`;
  });
  p.append(rodape());
};

// ------------------------------------------------------------------ ajuda e atualização
async function checarAtualizacao() {
  let r;
  try { r = await api("GET", "/api/atualizacao"); } catch (_) { return; }
  const L = r.links || {};
  if (L.guia) {
    $("#links-ajuda").innerHTML = "";
    for (const [rot, url, dica] of [["Ajuda", L.guia, "Guia de uso do GenoMapa (abre no navegador)"],
                                    ["Sugerir", L.ideias, "Ideias, dúvidas e relatos de erro: fale com a comunidade"]]) {
      const a = document.createElement("a");
      a.href = url; a.target = "_blank"; a.rel = "noopener"; a.textContent = rot; a.title = dica;
      $("#links-ajuda").append(a);
    }
  }
  if (!r.disponivel) return;
  let dispensada = null;
  try { dispensada = localStorage.getItem("genomapa-dispensada"); } catch (_) { /* sem armazenamento */ }
  if (dispensada === r.versao_nova) return;
  const f = $("#atualizacao");
  f.innerHTML = "";
  const t = document.createElement("span");
  t.innerHTML = `<b>Versão ${r.versao_nova} disponível.</b> Você usa a ${r.versao_atual}. Seus projetos são mantidos ao atualizar.`;
  const a = document.createElement("a");
  a.href = r.url; a.target = "_blank"; a.rel = "noopener"; a.className = "pri"; a.textContent = "Ver novidades e baixar";
  const x = document.createElement("button");
  x.className = "sec"; x.textContent = "Agora não";
  x.onclick = () => { f.hidden = true; try { localStorage.setItem("genomapa-dispensada", r.versao_nova); } catch (_) { /* ok */ } };
  f.append(t, a, x);
  f.hidden = false;
}

// ------------------------------------------------------------------ início
$("#btn-fechar-previa").onclick = () => ($("#previa").hidden = true);
(async () => {
  E.config = await api("GET", "/api/config");
  if (E.config.versao !== VERSAO_INTERFACE) aviso(`A interface (${VERSAO_INTERFACE}) é de outra versão que o programa (${E.config.versao}). Recarregue a página com Ctrl+F5.`, true);
  iniciarMapa();
  checarAtualizacao();
  let ultimo = null;
  try { ultimo = localStorage.getItem("genomapa-projeto"); } catch (_) { /* sem armazenamento */ }
  if (ultimo) {
    try { await abrirProjeto(ultimo, "genealogia"); return; } catch (_) { E.pid = null; E.projeto = null; }
  }
  irPara("projeto");
})();
