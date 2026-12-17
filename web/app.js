/* GenoMapa — interface (assistente em etapas + mapa MapLibre). Sem etapa de compilação. */
"use strict";
const VERSAO_INTERFACE = "0.4.4";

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
// acao (opcional): { rotulo: "Desfazer", fn } — um botão dentro do aviso, que fica mais tempo na tela
function aviso(msg, erro = false, acao = null) {
  const a = $("#aviso");
  a.textContent = msg; a.className = "aviso" + (erro ? " erro" : ""); a.hidden = false;
  if (acao) {
    const b = document.createElement("button");
    b.type = "button"; b.className = "aviso-acao"; b.textContent = acao.rotulo;
    b.onclick = async () => { a.hidden = true; await Promise.resolve(acao.fn()).catch((e) => aviso(e.message, true)); };
    a.append(b);
  }
  clearTimeout(_tAviso); _tAviso = setTimeout(() => (a.hidden = true), acao ? 9000 : erro ? 7000 : 3500);
}
function km(a, b) {
  const r = Math.PI / 180, dLat = (b[0] - a[0]) * r, dLon = (b[1] - a[1]) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[0] * r) * Math.cos(b[0] * r) * Math.sin(dLon / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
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
// tipo "local": a coordenada do lugar; tipo "vinculo": quem mora no lugar (cor do GenoPro ou pessoa)
const SELOS = {
  local: { confirmada: "localização confirmada", sugerida: "localização sugerida", sem: "sem coordenada" },
  vinculo: { confirmada: "vínculo confirmado", sugerida: "vínculo sugerido", sem: "não é lugar" },
};
function selo(estado, tipo) {
  const k = estado === "confirmada" ? "confirmada" : estado === "sugerida" ? "sugerida" : "sem";
  return `<span class="selo ${k}">${esc(tipo ? SELOS[tipo][k] : estado || "sem coordenada")}</span>`;
}
function amostraCamada(c) {
  const t = c.tipo_principal;
  return t === "linha" ? `<span class="amostra linha" style="border-color:#555"></span>`
    : t === "ponto" ? `<span class="amostra ponto" style="background:#d62728"></span>`
    : `<span class="amostra" style="background:#c9b26b;opacity:.8;border:1px solid #8a7a3a"></span>`;
}
// "6 ponto, 1 area" (como vem do arquivo) → "6 pontos, 1 área"
const NOMES_TIPOS = { ponto: ["ponto", "pontos"], linha: ["linha", "linhas"], area: ["área", "áreas"], "área": ["área", "áreas"] };
const textoTipos = (t) => String(t || "").replace(/(\d+) (ponto|linha|area|área)\b/g, (_, n, tp) => plural(+n, ...NOMES_TIPOS[tp]));
function zonaEnvio(texto, aceita, aoEnviar) {
  const d = document.createElement("label");
  d.className = "envio";
  d.innerHTML = `${esc(texto)}<input type="file" multiple accept="${esc(aceita)}">`;
  const inp = d.querySelector("input");
  const enviar = async (fs) => {
    if (!fs.length) return;
    const nomes = fs.length === 1 ? fs[0].name : `${fs.length} arquivos`;
    d.classList.add("lendo"); d.firstChild.textContent = `Lendo ${nomes}…`;
    try { await aoEnviar(fs); } finally { d.classList.remove("lendo"); d.firstChild.textContent = texto; inp.value = ""; }
  };
  inp.addEventListener("change", () => enviar([...inp.files]));
  d.addEventListener("dragover", (e) => { e.preventDefault(); d.classList.add("sobre"); });
  d.addEventListener("dragleave", () => d.classList.remove("sobre"));
  d.addEventListener("drop", (e) => { e.preventDefault(); d.classList.remove("sobre"); enviar([...e.dataTransfer.files]); });
  return d;
}

// ------------------------------------------------------------------ estado
const E = { pid: null, projeto: null, config: null, camadas: [], lugares: [], etapa: "projeto", modo: null, escolha: null };
const U = (s) => `/api/projetos/${E.pid}${s}`;

// ------------------------------------------------------------------ mapa
const ESRI = (s) => [`https://server.arcgisonline.com/ArcGIS/rest/services/${s}/MapServer/tile/{z}/{y}/{x}`];
const FUNDOS_NOMES = { simples: "Simples (países, estados e municípios)", relevo: "Águas e relevo (sem rótulos)", osm: "OpenStreetMap (com rótulos)", cinza: "Cinza claro (Esri)",
  topo: "Topográfico (Esri)", satelite: "Satélite (Esri)" };
const BASES = {
  osm: { tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], attribution: "© OpenStreetMap" },
  relevo: { tiles: ESRI("Ocean/World_Ocean_Base"), attribution: "Tiles © Esri, Garmin, GEBCO, NOAA NGDC", maxzoom: 10 },
  cinza: { tiles: ESRI("Canvas/World_Light_Gray_Base"), attribution: "Tiles © Esri" },
  topo: { tiles: ESRI("World_Topo_Map"), attribution: "Tiles © Esri" },
  satelite: { tiles: ESRI("World_Imagery"), attribution: "Tiles © Esri" },
};
let mapa;
let mapaPronto = false;   // isStyleLoaded() fica falso enquanto alguma camada carrega; este marcador não
let globo = false;
const PROPORCAO = { valor: 1.344 };

// ícones dos pontos das camadas: os mesmos do mapa final (códigos do matplotlib)
const MARCADORES = [["o", "Círculo"], ["s", "Quadrado"], ["^", "Triângulo"], ["D", "Losango"], ["*", "Estrela"], ["P", "Cruz"], ["p", "Pentágono"]];
const TAMANHOS_PONTO = [[0.6, "Pequeno"], [1, "Médio"], [1.5, "Grande"], [2.2, "Muito grande"]];
function poligonoRegular(n, r, giro, c) {
  return Array.from({ length: n }, (_, i) => { const a = giro + (i * 2 * Math.PI) / n; return [c + r * Math.cos(a), c + r * Math.sin(a)]; });
}
function desenharMarcador(m) {
  const t = 64, c = t / 2, ctx = Object.assign(document.createElement("canvas"), { width: t, height: t }).getContext("2d");
  const forma = (pts) => { ctx.beginPath(); pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.closePath(); ctx.fill(); };
  ctx.fillStyle = "#fff";
  if (m === "s") ctx.fillRect(c - 19, c - 19, 38, 38);
  else if (m === "^") forma(poligonoRegular(3, 25, -Math.PI / 2, c).map(([x, y]) => [x, y + 5]));
  else if (m === "D") forma(poligonoRegular(4, 25, -Math.PI / 2, c));
  else if (m === "p") forma(poligonoRegular(5, 24, -Math.PI / 2, c));
  else if (m === "*") forma(Array.from({ length: 10 }, (_, i) => { const a = -Math.PI / 2 + (i * Math.PI) / 5, r = i % 2 ? 11 : 27; return [c + r * Math.cos(a), c + r * Math.sin(a)]; }));
  else if (m === "P") { ctx.fillRect(c - 8, c - 23, 16, 46); ctx.fillRect(c - 23, c - 8, 46, 16); }
  else { ctx.beginPath(); ctx.arc(c, c, 21, 0, 2 * Math.PI); ctx.fill(); }
  return ctx.getImageData(0, 0, t, t);
}

function iniciarMapa() {
  mapa = new maplibregl.Map({
    container: "mapa",
    style: { version: 8, sources: {}, layers: [{ id: "fundo", type: "background", paint: { "background-color": "#b9d9ec" } }] },
    center: [-51.5, -27.5], zoom: 5.2, attributionControl: { compact: true },
  });
  mapa.on("styleimagemissing", (e) => { if (e.id.startsWith("mk-") && !mapa.hasImage(e.id)) mapa.addImage(e.id, desenharMarcador(e.id.slice(3)), { sdf: true }); });
  mapa.addControl(new maplibregl.NavigationControl({ visualizePitch: false }), "top-right");
  mapa.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-right");
  mapa.on("load", () => {
    mapaPronto = true;
    for (const id of ["paises", "lim-uf", "lim-mun", "fluxos", "lugares", "frame", "realce"]) mapa.addSource(id, { type: "geojson", data: { type: "FeatureCollection", features: [] } });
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
        // confirmado: ponto cheio com borda branca; sugerido: ponto claro com borda grossa (não depende só da cor)
        "circle-stroke-width": ["case", ["==", ["get", "estado"], "confirmada"], 1.6, 2.6],
        "circle-stroke-color": ["case", ["==", ["get", "estado"], "confirmada"], "#ffffff", ["get", "cor"]],
        "circle-opacity": ["case", ["==", ["get", "estado"], "confirmada"], 0.92, 0.3] } });
    // realce: a feição sob o cursor ao escolher, ou o ponto digitado antes de confirmar
    mapa.addLayer({ id: "realce-linha", type: "line", source: "realce", filter: ["!=", ["geometry-type"], "Point"],
      paint: { "line-color": "#c43d1d", "line-width": 3.5 } });
    mapa.addLayer({ id: "realce-ponto", type: "circle", source: "realce", filter: ["==", ["geometry-type"], "Point"],
      paint: { "circle-radius": 9, "circle-color": "rgba(196,61,29,.16)", "circle-stroke-color": "#c43d1d", "circle-stroke-width": 3 } });
    ligarEventosMapa();
    // zoom, arrasto ou giro feitos pela pessoa: daí em diante o app não reenquadra o mapa sozinho
    mapa.on("movestart", (e) => { if (e.originalEvent) E.mapaMexido = true; });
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
  mapa.addSource("base", { type: "raster", tiles: b.tiles, tileSize: 256, attribution: b.attribution, maxzoom: b.maxzoom || (nome === "cinza" ? 16 : 19) });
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
    mapa.addLayer({ id: `${src}-ponto`, type: "symbol", source: src, filter: ["==", ["get", "tipo"], "ponto"],
      layout: { visibility: vis, "icon-image": ["concat", "mk-", ["coalesce", ["get", "marcador"], "o"]],
        "icon-size": ["*", 0.22, ["max", 0.5, ["to-number", ["get", "escala"], 1]]], "icon-allow-overlap": true, "icon-ignore-placement": true },
      paint: { "icon-color": ["get", "cor_ponto"], "icon-halo-color": "#333", "icon-halo-width": 0.7 } }, abaixo);
  }
}
function visibilidadeCamada(c) {
  for (const r of rotulosPontos) if (r.cid === c.id) r.m.getElement().hidden = !c.visivel;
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
  E.espessuraFluxos = d.espessura; ajustarEspessuraFluxos();
  return d;
}
// espessura dos fluxos escolhida na Simbologia: multiplica a largura proporcional às pessoas (igual ao mapa final)
const ESPESSURA_FLUXOS = { fina: 0.5, normal: 1, grossa: 1.5 };
function ajustarEspessuraFluxos() {
  if (!mapaPronto || !mapa.getLayer("fluxos")) return;
  const f = ESPESSURA_FLUXOS[E.espessuraFluxos] || 1;
  // "fator": espessura escolhida para a década do fluxo (1 quando os fluxos não são coloridos por década)
  mapa.setPaintProperty("fluxos", "line-width", ["*", ["coalesce", ["get", "fator"], 1],
    ["interpolate", ["linear"], ["get", "pessoas"], 1, 1.2 * f, 10, 4 * f, 50, 8 * f]]);
}
function desenharFrame(ext) {
  const f = ext ? [{ type: "Feature", geometry: { type: "Polygon", coordinates: [[[ext[0], ext[1]], [ext[2], ext[1]], [ext[2], ext[3]], [ext[0], ext[3]], [ext[0], ext[1]]]] } }] : [];
  mapa.getSource("frame")?.setData({ type: "FeatureCollection", features: f });
}
// nome dos pontos no mapa da tela, nas camadas em que a pessoa ligou a opção (etiquetas HTML: o mapa da tela não
// tem fonte própria para texto, e assim funciona sem internet)
const ROTULOS_MAX = 400;
let rotulosPontos = [];
async function atualizarRotulosPontos() {
  rotulosPontos.forEach(({ m }) => m.remove());
  rotulosPontos = [];
  for (const c of E.camadas) {
    const est = c.estilo ? JSON.parse(c.estilo) : {};
    if (!est.rotulos) continue;
    const gj = await api("GET", U(`/camadas/${c.id}/geojson`));
    for (const f of gj.features) {
      if (f.properties.tipo !== "ponto" || !f.properties.nome || rotulosPontos.length >= ROTULOS_MAX) continue;
      const el = Object.assign(document.createElement("div"), { className: "rotulo-ponto", textContent: f.properties.nome });
      const m = new maplibregl.Marker({ element: el, anchor: "left", offset: [7 * Math.max(0.5, Number(f.properties.escala) || 1), 0] })
        .setLngLat(f.geometry.coordinates).addTo(mapa);
      el.hidden = !c.visivel;
      rotulosPontos.push({ m, cid: c.id });
    }
  }
}
async function atualizarMapa(enquadrar = false) {
  E.camadas = await api("GET", U("/camadas"));
  carregarLimites();
  await atualizarCamadasMapa();
  atualizarRotulosPontos().catch((e) => aviso(e.message, true));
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
    if (E.modo === "ponto") {
      const cb = E.aoMarcar;
      pararMarcacao();
      cb?.(e.lngLat.lat, e.lngLat.lng);
      return;
    }
    if (E.modo === "escolher") {
      const f = feicaoSob(e.point);
      if (!f) return aviso("Aqui não há nenhuma área, linha ou ponto das suas camadas. Clique em cima de uma delas.", true);
      const c = E.camadas.find((x) => `c-${x.id}` === f.source);
      const cb = E.aoEscolher;
      pararEscolha();
      cb?.({ id: Number(f.properties.id), nome: f.properties.nome || `sem nome (nº ${f.properties.id})`, camada: c?.nome_legenda || "" });
      return;
    }
    const camadas = ["lugares", "fluxos", ...camadasNoMapa()].filter((id) => mapa.getLayer(id));
    const f = mapa.queryRenderedFeatures(e.point, { layers: camadas })[0];
    if (!f) return;
    const p = f.properties;
    let html;
    if (f.layer.id === "lugares") {
      const det = JSON.parse(p.detalhe || "[]");
      html = `<b>${esc(p.nome)}</b> — ${num(p.pessoas)} pessoa(s) ${selo(p.estado)}<br>` +
        det.map((x) => `<span class="amostra ponto" style="background:${esc(x.cor)}"></span> ${esc(x.genealogia)}: ${num(x.pessoas)}`).join("<br>");
    } else if (f.layer.id === "fluxos") {
      html = `<b>${esc(p.origem)} → ${esc(p.destino)}</b><br>${num(p.pessoas)} pessoa(s) — ${esc(p.genealogia)}` +
        (p.decada && p.decada !== "null" ? `<br>Nascidos em ${esc(p.decada)}` : "");
    } else {
      const c = E.camadas.find((x) => `c-${x.id}` === f.source);
      html = `<small>${esc(c?.nome_legenda || "")}</small>${tabelaAtributos(p)}`;
    }
    pop.setLngLat(e.lngLat).setHTML(html).addTo(mapa);
  });
  mapa.on("mousemove", (e) => {
    if (E.modo !== "escolher") return;
    const f = feicaoSob(e.point);
    mapa.getCanvas().style.cursor = f ? "pointer" : "";
    realcar(f ? { type: "Feature", geometry: f.geometry, properties: {} } : null);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (E.modo === "escolher") pararEscolha();
    if (E.modo === "ponto") pararMarcacao();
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

// Escolha de uma feição das camadas no mapa (etapa Associações). Os pontos de lugar e os fluxos ficam
// escondidos enquanto isso, senão eles cobrem os pontos do KML e o clique nunca chega à feição.
function feicaoSob(pt) {
  const camadas = camadasNoMapa().filter((id) => mapa.getLayoutProperty(id, "visibility") !== "none");
  if (!camadas.length) return null;
  const caixa = [[pt.x - 5, pt.y - 5], [pt.x + 5, pt.y + 5]];
  return mapa.queryRenderedFeatures(caixa, { layers: camadas })[0] || null;
}
function realcar(feature) {
  mapa?.getSource("realce")?.setData({ type: "FeatureCollection", features: feature ? [feature] : [] });
}
function faixaMapa(texto, rotulo, fn) {
  let f = $("#faixa-mapa");
  if (!texto) { f?.remove(); return; }
  if (!f) { f = document.createElement("div"); f.id = "faixa-mapa"; f.className = "faixa-mapa"; f.setAttribute("role", "status"); $(".palco").append(f); }
  f.innerHTML = `<span>${esc(texto)}</span>`;
  const b = document.createElement("button"); b.type = "button"; b.className = "sec"; b.textContent = rotulo; b.onclick = fn;
  f.append(b);
}
function ajustarCamadasEtapa() {
  if (!mapaPronto) return;
  const escolhendo = E.modo === "escolher";
  if (mapa.getLayer("lugares")) mapa.setLayoutProperty("lugares", "visibility", escolhendo ? "none" : "visible");
  // fluxos entre gerações ficam fora da conferência: antes dela, desenhariam palpites como se fossem resultados
  if (mapa.getLayer("fluxos")) mapa.setLayoutProperty("fluxos", "visibility", escolhendo || E.etapa === "associacoes" ? "none" : "visible");
}
function iniciarEscolha(aoEscolher) {
  E.modo = "escolher"; E.aoEscolher = aoEscolher;
  mapa.getCanvasContainer().classList.add("desenhando");
  ajustarCamadasEtapa();
  faixaMapa("Clique numa área, linha ou ponto das suas camadas. Os pontos de lugar ficam escondidos enquanto você escolhe.", "Cancelar (Esc)", pararEscolha);
  E.aoMudarEscolha?.();
}
function pararEscolha() {
  if (E.modo !== "escolher") return;
  E.modo = null; E.aoEscolher = null;
  mapa.getCanvasContainer().classList.remove("desenhando"); mapa.getCanvas().style.cursor = "";
  realcar(null); faixaMapa(null); ajustarCamadasEtapa();
  E.aoMudarEscolha?.();
}
// Marcar no mapa onde fica um lugar (etapa Associações): o clique só preenche a coordenada;
// a pessoa ainda confere e clica em Confirmar.
function iniciarMarcacao(nome, aoMarcar) {
  pararEscolha(); pararMarcacao();
  E.modo = "ponto"; E.aoMarcar = aoMarcar;
  mapa.getCanvasContainer().classList.add("desenhando");
  faixaMapa(`Clique no mapa onde fica ${nome}. Aproxime o mapa antes, se precisar.`, "Cancelar (Esc)", pararMarcacao);
  E.aoMudarMarcacao?.();
}
function pararMarcacao() {
  if (E.modo !== "ponto") return;
  E.modo = null; E.aoMarcar = null;
  mapa.getCanvasContainer().classList.remove("desenhando");
  faixaMapa(null);
  const f = E.aoMudarMarcacao; E.aoMudarMarcacao = null; f?.();
}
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
  pararEscolha(); pararMarcacao(); realcar(null);
  E.etapa = etapa; desenharEtapas(); ajustarCamadasEtapa();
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
  $("#lista-proj", p).innerHTML = lista.length ? lista.map((x) => `<div class="cartao clicavel projeto-item" data-id="${esc(x.id)}">
      <div class="projeto-info"><div class="titulo">${esc(x.nome)} ${x.id === E.pid ? '<span class="selo confirmada">aberto</span>' : ""}</div>
      <div class="dica">${esc(x.autor || "")} ${x.alterado ? "· alterado em " + esc(x.alterado.replace("T", " ")) : ""}</div></div>
      <button type="button" class="icone-btn perigo apagar-proj" title="Apagar este projeto" aria-label="Apagar o projeto ${esc(x.nome)}">${icone("lixo")}</button></div>`).join("")
    : `<div class="vazio">Nenhum projeto ainda. Crie o primeiro no formulário acima.</div>`;
  $$("#lista-proj .cartao", p).forEach((c) => c.addEventListener("click", () => abrirProjeto(c.dataset.id, "genealogia")));
  $$("#lista-proj .apagar-proj", p).forEach((b) => b.addEventListener("click", (e) => { e.stopPropagation(); apagarProjeto(lista.find((y) => y.id === b.closest(".cartao").dataset.id)); }));
  $("#np-criar", p).onclick = async () => {
    const corpo = { nome: $("#np-nome").value, autor: $("#np-autor").value, regiao: $("#np-regiao").value, periodo: $("#np-periodo").value };
    const r = await api("POST", "/api/projetos", corpo).catch((e) => aviso(e.message, true));
    if (r) abrirProjeto(r.id, "genealogia");
  };
};
// Apagar não destrói: o projeto vai para a pasta .lixeira e pode voltar pelo "Desfazer" do aviso.
async function apagarProjeto(x) {
  if (!confirm(`Apagar o projeto "${x.nome}"?\n\nEle sai da lista e vai para a lixeira do GenoMapa. Logo depois aparece um botão "Desfazer"; mais tarde, dá para recuperá-lo pela pasta .lixeira, dentro da pasta de projetos.`)) return;
  const r = await api("DELETE", `/api/projetos/${encodeURIComponent(x.id)}`).catch((er) => aviso(er.message, true));
  if (!r) return;
  if (E.pid === x.id) {
    E.pid = null; E.projeto = null;
    try { localStorage.setItem("genomapa-projeto", ""); } catch (_) { /* sem armazenamento */ }
  }
  aviso(`Projeto "${x.nome}" apagado.`, false, { rotulo: "Desfazer", fn: async () => {
    await api("POST", `/api/lixeira/${encodeURIComponent(r.lixeira)}/restaurar`);
    aviso(`Projeto "${x.nome}" recuperado.`); irPara("projeto");
  } });
  irPara("projeto");
}
async function abrirProjeto(pid, etapa) {
  E.pid = pid; E.mapaMexido = false;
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
      <figure class="geracoes" style="--cor-gen:${esc(g.cor)}">
        <figcaption>Pessoas por geração <span><i class="com"></i>com lugar identificado <i class="sem"></i>ainda sem lugar</span></figcaption>
        ${ger.map(([k, v]) => { const cl = (g.geracoes_com_lugar || {})[k] || 0; return `
        <div class="ger-linha" title="Geração ${k}: ${plural(v, "pessoa", "pessoas")}, ${num(cl)} com lugar">
          <span class="ger-rot">${k}ª</span>
          <span class="ger-trilho"><span class="ger-total" style="width:${(100 * v) / max}%"><span class="ger-com" style="width:${v ? (100 * cl) / v : 0}%"></span></span></span>
          <span class="ger-num"><b>${num(v)}</b>${cl < v ? ` <small class="falta">${num(v - cl)} sem lugar</small>` : ` <small>todas com lugar</small>`}</span>
        </div>`; }).join("")}
      </figure>
      <label class="campo">Nome na legenda<input class="g-nome" value="${esc(g.nome)}"></label>
      <label class="campo">Fonte<input class="g-fonte" value="${esc(g.fonte)}"></label>
      <div class="linha-botoes"><button class="peq g-salvar">Salvar</button><button class="peq perigo g-remover">Remover genealogia</button></div>`;
    const salvar = async () => { await api("PATCH", U(`/genealogias/${g.id}`), { nome: $(".g-nome", c).value, fonte: $(".g-fonte", c).value, cor: $("input[type=color]", c).value }); aviso("Genealogia salva."); atualizarLugaresMapa(); };
    $(".g-salvar", c).onclick = salvar;
    $("input[type=color]", c).onchange = salvar;
    $("input[type=color]", c).oninput = (ev) => $(".geracoes", c).style.setProperty("--cor-gen", ev.target.value);
    $(".g-remover", c).onclick = async () => { if (confirm(`Remover a genealogia "${g.nome}" do projeto?`)) { await api("DELETE", U(`/genealogias/${g.id}`)); E.projeto = await api("GET", U("")); atualizarLugaresMapa(); irPara("genealogia"); } };
    caixa.append(c);
  }
  p.append(caixa);
  if (gs.length) {
    const b = document.createElement("div");
    b.innerHTML = `<h2>Pessoas</h2><input id="busca-pessoa" class="campo-livre" type="search" placeholder="Buscar pelo nome…">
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
      else aviso(r.map((x) => `${x.arquivo}: ${plural(x.camadas.length, "camada", "camadas")}, ${plural(x.feicoes, "feição", "feições")}`).join(" | "));
      await atualizarMapa();
      const novas = E.camadas.filter((c) => r.some((x) => !x.erro && x.arquivo === c.arquivo));
      const feics = (await Promise.all(novas.map((c) => api("GET", U(`/camadas/${c.id}/feicoes`))))).flat();
      aproximarSeParado(feics.map((f) => f.caixa));
    });
    irPara("geo");
  }));
  p.append(blocoReferencias());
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
        <div class="nome">${esc(c.nome_legenda)}<small>${esc(textoTipos(c.tipos))} · ${esc(c.categoria)}</small></div>
        <div class="acoes-camada"><button class="peq sec editar" aria-expanded="false" title="Mudar o nome${/ponto/.test(c.tipos || "") ? ", o ícone e o tamanho dos pontos" : " na legenda"}">${icone("lapis", "lapis")} Editar</button><button class="peq sec" title="Aproximar o mapa desta camada">Aproximar</button><button class="peq perigo remover" title="Remover camada" aria-label="Remover a camada ${esc(c.nome_legenda)}">×</button></div>`;
      $("input", d).onchange = async (e) => { c.visivel = e.target.checked; visibilidadeCamada(c); await api("PATCH", U(`/camadas/${c.id}`), { visivel: c.visivel }); };
      const caixa = editorCamada(c);
      $("button.editar", d).onclick = (e) => {
        caixa.hidden = !caixa.hidden; e.currentTarget.setAttribute("aria-expanded", String(!caixa.hidden));
        if (!caixa.hidden) $("input", caixa).focus();
      };
      $$("button", d)[1].onclick = async () => { const fs = await api("GET", U(`/camadas/${c.id}/feicoes`)); zoomCaixas(fs.map((f) => f.caixa)); };
      $$("button", d)[2].onclick = async () => { if (confirm(`Remover a camada "${c.nome_legenda}"?`)) { await api("DELETE", U(`/camadas/${c.id}`)); await atualizarMapa(); irPara("geo"); } };
      lista.append(d, caixa);
    }
  }
  p.append(lista, rodape());
};
// Caixa "Editar" da camada na etapa 3: nome na legenda e, se a camada tem pontos, ícone e tamanho.
// Ícone, tamanho e nomes dos pontos ficam no estilo da camada; "Do arquivo" volta ao que veio do Google Earth.
function editorCamada(c) {
  const est = c.estilo ? JSON.parse(c.estilo) : {};
  const temPontos = /ponto/.test(c.tipos || "");
  const box = document.createElement("div");
  box.className = "editar-camada";
  box.hidden = true;
  const opIcone = MARCADORES.map(([v, r]) => `<option value="${esc(v)}" ${est.marcador === v ? "selected" : ""}>${r}</option>`).join("");
  const opTam = TAMANHOS_PONTO.map(([v, r]) => `<option value="${v}" ${Number(est.escala) === v ? "selected" : ""}>${r}</option>`).join("");
  box.innerHTML = `<label class="campo">Nome na legenda<input data-c="nome" value="${esc(c.nome_legenda)}" placeholder="${esc(c.nome_original || "")}"></label>
    ${temPontos ? `<div class="linha-botoes">
      <label class="campo">Ícone dos pontos<select data-c="marcador"><option value="">Do arquivo</option>${opIcone}</select></label>
      <label class="campo">Tamanho dos pontos<select data-c="escala"><option value="">Do arquivo</option>${opTam}</select></label></div>
      <label class="check"><input type="checkbox" data-c="rotulos" ${est.rotulos ? "checked" : ""}> Escrever o nome dos pontos no mapa</label>` : ""}
    <p class="dica">Vale para o mapa da tela e o mapa final. As cores ficam na etapa Simbologia e o nome de cada ${temPontos ? "ponto" : "feição"}, na Classificação.</p>
    <div class="linha-botoes"><button class="pri" data-c="salvar">Salvar</button><button class="sec" data-c="cancelar">Cancelar</button></div>`;
  const fechar = () => { box.hidden = true; box.previousElementSibling?.querySelector("button.editar")?.setAttribute("aria-expanded", "false"); };
  const salvar = async () => {
    const nome = $("[data-c=nome]", box).value.trim() || c.nome_original || c.nome_legenda;
    const novo = { ...est };
    if (temPontos) {
      const mk = $("[data-c=marcador]", box).value, tam = $("[data-c=escala]", box).value;
      if (mk) novo.marcador = mk; else delete novo.marcador;
      if (tam) novo.escala = parseFloat(tam); else delete novo.escala;
      if ($("[data-c=rotulos]", box).checked) novo.rotulos = true; else delete novo.rotulos;
    }
    await api("PATCH", U(`/camadas/${c.id}`), { nome_legenda: nome, estilo: novo });
    aviso(`${nome}: camada atualizada.`);
    await atualizarMapa(); irPara("geo");
  };
  $("[data-c=salvar]", box).onclick = salvar;
  $("[data-c=cancelar]", box).onclick = fechar;
  box.addEventListener("keydown", (e) => { if (e.key === "Escape") fechar(); else if (e.key === "Enter" && e.target.tagName === "INPUT") salvar(); });
  return box;
}

// Camadas de referência: dados oficiais baixados só para a área do mapa, e só quando a pessoa pede.
// O bloco começa fechado; nada vai à internet até ele ser aberto.
function blocoReferencias() {
  const d = document.createElement("details");
  d.className = "referencias";
  d.open = !!E.refAberto;
  d.innerHTML = `<summary><b>Camadas de referência</b> <span>Terras Indígenas, Unidades de Conservação, hidrelétricas, mineração</span></summary>
    <p class="dica">Dados oficiais e gratuitos da FUNAI, do MMA, da ANEEL e da ANM. O GenoMapa baixa só a região do seu mapa e guarda uma cópia no computador. Elas entram como camadas comuns: dá para mudar a cor, colorir por fase ou tipo e a fonte vai para os créditos.</p>
    <div class="ref-lista" aria-live="polite"></div>`;
  const carregar = () => ocupado(d, () => listarReferencias($(".ref-lista", d)));
  d.addEventListener("toggle", () => { E.refAberto = d.open; if (d.open && !d.dataset.ok) carregar(); });
  if (d.open) carregar();
  return d;
}
async function listarReferencias(caixa) {
  const cat = await api("GET", U("/referencias"));
  caixa.closest("details").dataset.ok = "1";
  caixa.innerHTML = cat.problema ? `<p class="ref-problema">${esc(cat.problema)}</p>` : "";
  const quant = (it, n) => `${num(n)} ${it.tipo === "ponto" ? (n === 1 ? "usina" : "usinas") : n === 1 ? "área" : "áreas"}`;
  for (const it of cat.itens) {
    const el = document.createElement("div");
    el.className = "ref-item";
    const amostra = it.tipo === "ponto" ? `<span class="amostra ponto" style="background:${esc(it.cor)}"></span>`
      : `<span class="amostra" style="background:${esc(it.cor)}55;border:1.5px solid ${esc(it.cor)}"></span>`;
    el.innerHTML = `${amostra}<div class="nome">${esc(it.nome)} <small class="orgao">${esc(it.orgao)}</small>
        <small>${esc(it.descricao)}</small><small class="ref-estado"></small></div>
      <button class="peq" type="button">${it.no_projeto ? "Atualizar" : "Adicionar ao projeto"}</button>`;
    const estado = $(".ref-estado", el), botao = $("button", el);
    botao.disabled = !cat.area;
    if (it.no_projeto) estado.textContent = `No projeto: ${quant(it, it.no_projeto.n)}. ${it.no_projeto.fonte}.`;
    else if (cat.area) {
      estado.textContent = "Vendo quanto há na região do mapa…";
      api("GET", U(`/referencias/${it.id}/estimativa`))
        .then((e) => {
          estado.textContent = e.n === 0 ? "Nada na região do mapa."
            : e.grande ? `${quant(it, e.n)} na região: área grande demais. Aproxime o enquadramento na etapa Composição.`
            : `${quant(it, e.n)} na região do mapa · cerca de ${e.kb < 1 ? "1" : num(e.kb)} KB${e.guardada ? " · já baixada" : ""}`;
          if (e.grande) botao.disabled = true;
        })
        .catch((e) => { estado.textContent = e.message; estado.classList.add("erro"); });
    }
    botao.onclick = async () => {
      botao.disabled = true; botao.textContent = "Baixando…"; el.classList.add("baixando");
      estado.classList.remove("erro"); estado.textContent = `Baixando de ${it.orgao}. Pode levar alguns segundos…`;
      try {
        const r = await api("POST", U(`/referencias/${it.id}`));
        aviso(`${r.nome}: ${quant(it, r.n)} adicionada(s) ao projeto${r.do_cache ? " (cópia guardada)" : ""}.`);
        await atualizarMapa();
        irPara("geo");
      } catch (e) {
        estado.textContent = e.message; estado.classList.add("erro");
        botao.disabled = false; botao.textContent = "Tentar de novo";
      } finally { el.classList.remove("baixando"); }
    };
    caixa.append(el);
  }
}
// Depois de enviar arquivos ou procurar coordenadas: aproxima da área dos dados, se a pessoa ainda não mexeu no mapa.
function aproximarSeParado(cx) {
  if (E.mapaMexido || !mapaPronto || !cx?.length) return;
  const b = [Math.min(...cx.map((c) => c[0])), Math.min(...cx.map((c) => c[1])), Math.max(...cx.map((c) => c[2])), Math.max(...cx.map((c) => c[3]))];
  mapa.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: { top: 100, bottom: 50, left: 60, right: 60 }, maxZoom: 10 });
}
const caixasLugares = (d) => (d?.lugares?.features || []).map(({ geometry: { coordinates: [x, y] } }) => [x, y, x, y]);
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
  p.innerHTML = `<h1>Classificação <span class="etiqueta-opcional">opcional</span></h1><p class="dica"><b>Dá para pular esta etapa:</b> sem ela, o mapa usa o nome dos arquivos. Aqui você diz o que cada camada representa: o nome na legenda pode ser diferente do nome do arquivo, a categoria orienta a simbologia e a fonte entra sozinha nas fontes do mapa.</p>
    <label class="campo">Camada<select id="cl-camada">${E.camadas.map((c) => `<option value="${esc(c.id)}">${esc(c.nome_legenda)} (${esc(textoTipos(c.tipos))})</option>`).join("")}</select></label>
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
      <div class="linha-botoes"><button class="pri" id="cl-salvar">Salvar nome, categoria e fonte</button></div></div>
      <h2>Feições</h2><p class="dica">Se quiser, preencha os atributos de cada feição. Clique no nome para ver no mapa. Cada campo é salvo ao sair dele.</p>
      <label class="check"><input type="checkbox" id="cl-mais" ${E.clMais ? "checked" : ""}> Mostrar mais campos (proprietário/família, genealogia, fonte, observações)</label>
      <div class="rolagem"><table class="tab larga feicoes ${E.clMais ? "" : "so-basico"}"><thead><tr><th>Nome</th><th>Tipo</th><th>Período</th><th class="extra">Proprietário / família</th><th class="extra">Genealogia</th><th class="extra">Fonte</th><th class="extra">Obs.</th></tr></thead><tbody id="cl-feic"></tbody></table></div>`;
    $("#cl-mais").onchange = (e) => { E.clMais = e.target.checked; $("table.feicoes", ficha).classList.toggle("so-basico", !E.clMais); };
    $("#cl-salvar").onclick = async () => {
      await api("PATCH", U(`/camadas/${c.id}`), { nome_legenda: $("#cl-nome").value, categoria: $("#cl-cat").value, fonte: $("#cl-fonte").value });
      E.camadas = await api("GET", U("/camadas")); aviso("Camada salva."); jaSalvou();
      const s = $("#cl-camada"); s.options[s.selectedIndex].textContent = `${$("#cl-nome").value} (${textoTipos(c.tipos)})`;
    };
    const fs = await api("GET", U(`/camadas/${c.id}/feicoes`));
    const lim = fs.slice(0, 400);
    $("#cl-feic").innerHTML = lim.map((f) => `<tr data-id="${f.id}">
      <td><input data-k="nome" value="${esc(f.nome)}" title="${esc(f.tipo)}"></td>
      <td><input data-k="f_tipo" value="${esc(f.f_tipo)}"></td><td><input data-k="f_periodo" value="${esc(f.f_periodo)}"></td>
      <td class="extra"><input data-k="f_proprietario" value="${esc(f.f_proprietario)}"></td>
      <td class="extra"><select data-k="f_genealogia"><option value=""></option>${gens.map((g) => `<option value="${esc(g.id)}" ${g.id === f.f_genealogia ? "selected" : ""}>${esc(g.nome)}</option>`).join("")}</select></td>
      <td class="extra"><input data-k="f_fonte" value="${esc(f.f_fonte)}"></td><td class="extra"><input data-k="f_obs" value="${esc(f.f_obs)}"></td></tr>`).join("")
      + (fs.length > lim.length ? `<tr><td colspan="7" class="dica">Mostrando 400 de ${num(fs.length)} feições.</td></tr>` : "");
    $$("#cl-feic tr[data-id]").forEach((tr) => {
      const f = fs.find((x) => String(x.id) === tr.dataset.id);
      tr.querySelector("[data-k=nome]").addEventListener("focus", () => { $$("#cl-feic tr").forEach((x) => x.classList.remove("sel")); tr.classList.add("sel"); zoomCaixas([f.caixa]); });
      $$("[data-k]", tr).forEach((inp) => inp.addEventListener("change", async () => {
        await api("PATCH", U(`/feicoes/${f.id}`), { [inp.dataset.k]: inp.value }).then(jaSalvou).catch((e) => aviso(e.message, true));
      }));
    });
  };
  // enquanto nada foi salvo aqui, o botão diz que a etapa pode ser pulada
  const rod = rodape("Pular para Associações →");
  const jaSalvou = () => { $(".pri", rod).textContent = "Avançar: Associações →"; };
  $("#cl-camada").onchange = mostrar;
  await mostrar();
  p.append(rod);
};

// 5. Associações ------------------------------------------------------
// Duas conferências diferentes, com nomes diferentes: a LOCALIZAÇÃO de cada lugar (aba Lugares) e o VÍNCULO
// de quem morava em cada lugar (abas Cores do GenoPro e Pessoas). Toda confirmação usa o verbo "Confirmar";
// toda mudança mostra um aviso, e o que se faz de uma vez só pode ser desfeito.
const ABAS_ASSOC = [
  ["lugares", "Lugares", "Onde fica cada lugar", "pino"],
  ["cores", "Cores", "Que lugar cada cor do GenoPro indica", "cores"],
  ["pessoas", "Pessoas", "Exceções, pessoa por pessoa", "pessoa"],
  ["feicoes", "Terras e áreas", "Ligar a uma área, linha ou ponto das camadas", "area"],
];
const ICONES = {
  pino: '<path d="M12 21s-6.5-5.7-6.5-11a6.5 6.5 0 0 1 13 0c0 5.3-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/>',
  cores: '<rect x="4" y="4" width="16" height="16" rx="1.5"/><path d="M12 4v16M4 12h16"/>',
  pessoa: '<circle cx="12" cy="8" r="3.5"/><path d="M5 20c.8-3.6 3.6-5.6 7-5.6s6.2 2 7 5.6"/>',
  area: '<path d="M4.5 8.5 10 4.5l8.5 2.8 1 7.7-6.5 4.5-7.5-2.8z"/>',
  busca: '<circle cx="11" cy="11" r="6"/><path d="m20 20-4.5-4.5"/>',
  seta: '<path d="M5 12h13M13 7l5 5-5 5"/>',
  check: '<path d="m5.5 12.5 4 4 9-9"/>',
  mira: '<circle cx="12" cy="12" r="7"/><path d="M12 2.5v4M12 17.5v4M2.5 12h4M17.5 12h4"/>',
  lixo: '<path d="M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12"/>',
  lapis: '<path d="M4 20l1-4.5L15.5 5a2.1 2.1 0 0 1 3 3L8 18.5z"/><path d="m13.5 7 3 3"/>',
};
const icone = (n, cls = "") => `<svg class="ico ${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONES[n]}</svg>`;
const deArquivo = (l) => (l.fonte || "").startsWith("seu arquivo (") || (l.fonte || "").startsWith("confirmado antes");
const plural = (n, um, varios) => `${num(n)} ${n === 1 ? um : varios}`;

TELAS.associacoes = async (p) => {
  const item = (id, ico, tit) => `<button type="button" class="conf-item" data-ir="${id}">
      <span class="conf-ico">${icone(ico)}</span>
      <span class="conf-txt"><span class="conf-tit">${tit}</span><span class="conf-num" data-num="${id}">…</span></span></button>`;
  p.innerHTML = `<h1>Associações</h1><p class="dica">Nada entra no mapa por suposição: confira onde fica cada lugar e quem morava nele.</p>
    <section class="conferencia" aria-label="Andamento da conferência">
      ${item("lugares", "pino", "Onde fica cada lugar")}${item("cores", "cores", "Quem morava em cada lugar")}
    </section>
    <div class="abas" role="tablist" aria-label="Partes da conferência">${ABAS_ASSOC.map(([id, nome, dica, ico]) =>
      `<button type="button" role="tab" id="aba-${id}" data-a="${id}" aria-controls="aba" title="${esc(dica)}">${icone(ico)}<span>${esc(nome)}</span></button>`).join("")}</div>
    <div id="aba" role="tabpanel"></div>
    <p id="as-resumo" class="resumo-etapa" role="status"></p>`;
  const botoes = $$(".abas button", p);
  const abrir = async (a, foco = false) => {
    pararEscolha();
    E.abaAssoc = a;
    botoes.forEach((b) => { const sim = b.dataset.a === a; b.classList.toggle("atual", sim); b.setAttribute("aria-selected", sim); b.tabIndex = sim ? 0 : -1; });
    if (foco) $(`#aba-${a}`, p).focus();
    const d = $("#aba", p); d.setAttribute("aria-labelledby", `aba-${a}`); d.innerHTML = "";
    await ocupado(d, () => ({ lugares: abaLugares, cores: abaCores, pessoas: abaPessoas, feicoes: abaFeicoes })[a](d));
  };
  botoes.forEach((b, i) => {
    b.onclick = () => abrir(b.dataset.a);
    b.onkeydown = (e) => {
      const passo = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (e.key === "Home" || e.key === "End") { e.preventDefault(); abrir(botoes[e.key === "Home" ? 0 : botoes.length - 1].dataset.a, true); }
      else if (passo) { e.preventDefault(); abrir(botoes[(i + passo + botoes.length) % botoes.length].dataset.a, true); }
    };
  });
  $$(".conf-item", p).forEach((b) => (b.onclick = () => abrir(b.dataset.ir, true)));
  p.append(rodape());
  await Promise.all([abrir(E.abaAssoc || "lugares"), atualizarResumoAssoc()]);
};

// Contagens nas abas e o que ainda falta conferir, logo acima do botão de avançar.
async function atualizarResumoAssoc() {
  const [lugares, cores] = await Promise.all([api("GET", U("/lugares")), api("GET", U("/cores"))]);
  const lg = lugares.filter((l) => l.pessoas > 0 || l.lat != null);
  const lgOk = lg.filter((l) => l.estado === "confirmada").length;
  const cr = cores.filter((c) => c.pessoas > 0 && c.lugar);
  const crOk = cr.filter((c) => c.confirmadas === c.pessoas).length;
  const pinta = (id, ok, total, rotulo) => {
    const n = $(`[data-num=${id}]`);
    if (!n) return;
    n.innerHTML = total ? `<b>${ok}</b> de ${plural(total, rotulo[0], rotulo[1])}` : "nada a conferir ainda";
    n.closest(".conf-item").classList.toggle("pronto", !!total && ok === total);
  };
  pinta("lugares", lgOk, lg.length, ["lugar confirmado", "lugares confirmados"]);
  pinta("cores", crOk, cr.length, ["cor confirmada", "cores confirmadas"]);
  // as cores já entram no mapa como sugeridas: dizer isso, para ninguém achar que precisa confirmar antes de seguir
  const nCores = $("[data-num=cores]");
  if (nCores && cr.length && !crOk) nCores.textContent = `${plural(cr.length, "sugerida", "sugeridas")} pela cor do GenoPro · confira na aba Cores`;
  const r = $("#as-resumo");
  if (!r) return;
  const faltam = [lg.length - lgOk && plural(lg.length - lgOk, "localização", "localizações"), cr.length - crOk && plural(cr.length - crOk, "cor", "cores")].filter(Boolean);
  r.classList.toggle("pronto", !faltam.length);
  r.textContent = !lg.length ? "Envie uma genealogia para ter lugares a conferir."
    : faltam.length ? `Falta confirmar ${faltam.join(" e ")}. Dá para avançar assim mesmo: o que não foi confirmado continua marcado como sugerido.`
    : "Tudo conferido: localizações e cores confirmadas.";
}

// Lê "latitude, longitude" em vários jeitos de escrever e explica o problema quando não dá.
function lerCoordenada(texto) {
  const t = texto.trim();
  const exemplo = "Digite a latitude e depois a longitude, separadas por vírgula. Exemplo: -27.76, -53.01";
  if (!t) return { erro: exemplo };
  const partes = (t.includes(";") ? t.split(";") : t.includes(".") ? t.split(/[,\s]+/) : t.split(/\s*,\s+|\s+/)).map((s) => s.trim()).filter(Boolean);
  if (partes.length !== 2) return { erro: exemplo };
  const [lat, lon] = partes.map((s) => Number(s.replace(",", ".")));
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return { erro: exemplo };
  if (Math.abs(lat) > 90 && Math.abs(lat) <= 180 && Math.abs(lon) <= 90) return { erro: "A latitude e a longitude parecem trocadas: a latitude vem primeiro e fica entre -90 e 90." };
  if (Math.abs(lat) > 90) return { erro: "A latitude precisa ficar entre -90 e 90." };
  if (Math.abs(lon) > 180) return { erro: "A longitude precisa ficar entre -180 e 180." };
  return { lat, lon };
}
function centroLugares(lugares, exceto) {
  const pts = lugares.filter((l) => l.id !== exceto && l.lat != null).map((l) => [l.lat, l.lon]);
  if (!pts.length) return null;
  const med = (v) => { const s = [...v].sort((a, b) => a - b); return s[Math.floor(s.length / 2)]; };
  return [med(pts.map((x) => x[0])), med(pts.map((x) => x[1]))];
}
function nomeFonte(fonte) {
  if (!fonte) return "";
  if (fonte.startsWith("seu arquivo")) return "seus arquivos";
  if (fonte === "digitado") return "digitada por você";
  return fonte.split(" (")[0];
}

async function abaLugares(d) {
  E.lugares = await api("GET", U("/lugares"));
  d.innerHTML = `<ol class="passos-dica"><li>Clique em <b>Procurar coordenadas</b>: o GenoMapa procura cada lugar nos seus arquivos e, se marcado, na internet.</li>
      <li>Confira a sugestão de cada lugar (clique no nome para ver no mapa). Se estiver errada, escolha outra, digite a coordenada ou marque o ponto no mapa.</li>
      <li>Clique em <b>Confirmar</b>.</li></ol>
    <div class="linha-botoes busca-linha"><button class="pri com-ico" id="lg-buscar">${icone("busca")}Procurar coordenadas</button>
      <label class="check"><input type="checkbox" id="lg-internet" ${E.buscaInternet === false ? "" : "checked"}> procurar também na internet (FUNAI, IBGE, OpenStreetMap)</label></div>
    <div id="lg-massa" class="linha-botoes massa"></div>
    <div id="lg-lista"></div>
    <div class="linha-botoes"><input id="lg-novo" class="campo-livre" placeholder="Nome de um lugar que falta" aria-label="Nome de um lugar que falta"><button class="sec" id="lg-add">Adicionar lugar</button></div>`;
  const recarregar = async () => { await atualizarLugaresMapa(); await abaLugares(d); atualizarResumoAssoc(); };
  const massa = () => {
    const sug = E.lugares.filter((l) => l.estado === "sugerida" && l.lat != null);
    const arq = sug.filter(deArquivo);
    const m = $("#lg-massa", d);
    m.innerHTML = "";
    const desfazer = (ids) => ({ rotulo: "Desfazer", fn: async () => {
      for (const id of ids) await api("PATCH", U(`/lugares/${id}`), { confirmar: false });
      aviso("Confirmação desfeita."); await recarregar();
    } });
    if (arq.length) {
      const b = document.createElement("button"); b.className = "peq";
      b.textContent = `Confirmar ${plural(arq.length, "que veio", "que vieram")} dos seus arquivos`;
      b.onclick = async () => { const r = await api("POST", U("/lugares/confirmar?so_arquivos=true")); aviso(`${plural(r.confirmados, "localização confirmada", "localizações confirmadas")}.`, false, desfazer(arq.map((l) => l.id))); await recarregar(); };
      m.append(b);
    }
    if (sug.length > arq.length) {
      const b = document.createElement("button"); b.className = "peq";
      b.textContent = `Confirmar todas as ${num(sug.length)} sugeridas…`;
      b.onclick = async () => {
        const daNet = sug.length - arq.length;
        if (!confirm(`Confirmar de uma vez ${plural(sug.length, "localização sugerida", "localizações sugeridas")}, inclusive ${plural(daNet, "que veio", "que vieram")} da internet?\n\nElas passam a valer como conferidas no mapa final. O ideal é olhar cada uma no mapa antes.`)) return;
        const r = await api("POST", U("/lugares/confirmar?so_arquivos=false"));
        aviso(`${plural(r.confirmados, "localização confirmada", "localizações confirmadas")}.`, false, desfazer(sug.map((l) => l.id))); await recarregar();
      };
      m.append(b);
    }
  };
  massa();
  $("#lg-buscar", d).onclick = () => ocupado(d, async () => {
    aviso("Procurando… a busca na internet pode levar alguns segundos por lugar.");
    E.buscaInternet = $("#lg-internet", d).checked;
    const r = await api("POST", U("/lugares/buscar"), { internet: E.buscaInternet, raio_km: 700 });
    aviso(`${r.sugeridos} de ${plural(r.total, "lugar", "lugares")} com sugestão.`); await recarregar();
    aproximarSeParado(caixasLugares(await api("GET", U("/mapa"))));
  });
  const add = async () => {
    const n = $("#lg-novo", d).value.trim();
    if (!n) return $("#lg-novo", d).focus();
    await api("POST", U("/lugares"), { nome: n }); aviso(`${n}: lugar adicionado.`); await recarregar();
  };
  $("#lg-add", d).onclick = add;
  $("#lg-novo", d).onkeydown = (e) => { if (e.key === "Enter") add(); };
  const lista = $("#lg-lista", d);
  if (!E.lugares.length) { lista.innerHTML = `<div class="vazio">Ainda não há lugares. Eles vêm das cores da legenda do GenoPro: envie uma genealogia na etapa 2.</div>`; return; }
  for (const l of E.lugares) {
    const div = document.createElement("div");
    div.className = "lugar-linha";
    div.dataset.id = l.id;
    const cands = l.candidatos || [];
    const atual = l.lat != null ? `${l.lat.toFixed(5)}, ${l.lon.toFixed(5)}` : "";
    const idx = cands.findIndex((c) => Math.abs(c.lat - l.lat) < 1e-6 && Math.abs(c.lon - l.lon) < 1e-6);
    const idErro = `lg-erro-${esc(l.id)}`;
    const est = () => (l.estado === "confirmada" ? "confirmada" : l.lat != null ? "sugerida" : "sem");
    div.classList.add(est());
    div.innerHTML = `<div class="cab"><span class="marca-estado ${est()}" aria-hidden="true">${icone("check")}</span><button type="button" class="nome-lugar" title="Ver no mapa">${esc(l.nome)}</button><span class="chip-pessoas" title="${plural(l.pessoas, "pessoa", "pessoas")} neste lugar">${icone("pessoa")}${num(l.pessoas)}</span>${selo(l.estado, "local")}</div>
      <div class="ctl">
        <select aria-label="Sugestões de localização para ${esc(l.nome)}">${cands.map((c, i) => `<option value="${i}" ${i === idx ? "selected" : ""}>${esc(c.rotulo.split(" — ")[0])} · ${esc(nomeFonte(c.fonte))}${c.dist ? ` · a ${num(Math.round(c.dist))} km do centro da região` : ""}</option>`).join("")}
          <option value="-1" ${idx < 0 ? "selected" : ""}>${cands.length ? "Outra localização (digitar abaixo)" : l.buscado ? "Nenhuma sugestão encontrada: digite abaixo" : "Ainda não procurado: use Procurar coordenadas"}</option></select>
        <div class="ctl-linha"><input value="${esc(atual)}" placeholder="latitude, longitude" inputmode="decimal" aria-label="Latitude e longitude de ${esc(l.nome)}" aria-describedby="${idErro}"><button type="button" class="peq com-ico marcar" title="Clicar no mapa onde fica ${esc(l.nome)}">${icone("pino")}<span>Marcar no mapa</span></button><button class="peq confirmar">Confirmar</button></div>
        <div class="erro-campo" id="${idErro}" hidden></div>
      </div>
      <div class="pe-lugar"><div class="dica fonte">${l.fonte ? `Localização atual: ${esc(nomeFonte(l.fonte))}${deArquivo(l) ? ` (${esc(l.fonte.replace(/^seu arquivo \(|\)$/g, ""))})` : ""}` : (l.buscado ? "Ainda sem localização." : "Ainda sem localização: clique em Procurar coordenadas, lá em cima.")}</div>
        <button type="button" class="peq sec com-ico nome-mapa-bt" aria-expanded="false" title="Escolher um nome mais curto para aparecer no mapa (o nome da genealogia não muda)">${icone("lapis")}<span></span></button></div>
      <div class="nome-mapa" hidden><label>Nome no mapa <input class="nm-inp" maxlength="60" value="${esc(l.nome_mapa || "")}" placeholder="${esc(l.nome)}" aria-describedby="nm-dica-${esc(l.id)}"></label><button type="button" class="peq nm-salvar">Salvar</button><button type="button" class="peq sec nm-limpar">Usar o original</button>
        <div class="dica" id="nm-dica-${esc(l.id)}">Só muda o nome escrito no mapa. Na genealogia, o lugar continua como “${esc(l.nome)}”.</div></div>`;
    // nome curto só para o mapa (nomes longos do GenoPro poluem o mapa final)
    const [bNm, caixaNm, inpNm] = [$(".nome-mapa-bt", div), $(".nome-mapa", div), $(".nm-inp", div)];
    const pintarNm = () => {
      const longo = !l.nome_mapa && l.nome.length > 24;
      $("span", bNm).textContent = l.nome_mapa ? `No mapa: ${l.nome_mapa}` : longo ? "Encurtar no mapa" : "Nome no mapa";
      bNm.classList.toggle("definido", !!l.nome_mapa); bNm.classList.toggle("longo", longo);
    };
    pintarNm();
    bNm.onclick = () => { const abrir = caixaNm.hidden; caixaNm.hidden = !abrir; bNm.setAttribute("aria-expanded", String(abrir)); if (abrir) { inpNm.focus(); inpNm.select(); } };
    const salvarNm = async (valor) => {
      const v = valor.replace(/\s+/g, " ").trim();
      await api("PATCH", U(`/lugares/${l.id}`), { nome_mapa: v, confirmar: null });
      l.nome_mapa = v && v !== l.nome ? v : null; inpNm.value = l.nome_mapa || "";
      pintarNm(); caixaNm.hidden = true; bNm.setAttribute("aria-expanded", "false"); bNm.focus();
      aviso(l.nome_mapa ? `${l.nome} vai aparecer no mapa como “${l.nome_mapa}”.` : `${l.nome} volta a aparecer no mapa com o nome original.`);
      atualizarLugaresMapa();
    };
    $(".nm-salvar", div).onclick = () => salvarNm(inpNm.value);
    $(".nm-limpar", div).onclick = () => salvarNm("");
    inpNm.onkeydown = (e) => { if (e.key === "Enter") salvarNm(inpNm.value); if (e.key === "Escape") { inpNm.value = l.nome_mapa || ""; bNm.click(); bNm.focus(); } };
    const [sel, inp, bt, erro, bMarcar] = [$("select", div), $(".ctl-linha input", div), $(".ctl-linha .confirmar", div), $(".erro-campo", div), $(".ctl-linha .marcar", div)];
    let insistir = null;   // coordenada que já recebeu um alerta de distância: o segundo clique confirma
    const mostrarErro = (msg) => { erro.textContent = msg || ""; erro.hidden = !msg; inp.setAttribute("aria-invalid", msg ? "true" : "false"); };
    const previa = (lat, lon) => { realcar({ type: "Feature", geometry: { type: "Point", coordinates: [lon, lat] }, properties: {} }); mapa.flyTo({ center: [lon, lat], zoom: Math.max(mapa.getZoom(), 8) }); };
    sel.onchange = () => {
      const c = cands[+sel.value]; mostrarErro(null); insistir = null; bt.textContent = "Confirmar";
      if (c) { inp.value = `${c.lat.toFixed(5)}, ${c.lon.toFixed(5)}`; previa(c.lat, c.lon); } else { inp.value = ""; inp.focus(); }
    };
    inp.oninput = () => {
      mostrarErro(null); insistir = null; bt.textContent = "Confirmar";
      const c = cands[+sel.value], v = lerCoordenada(inp.value);
      if (c && !(v.lat != null && Math.abs(c.lat - v.lat) < 1e-5 && Math.abs(c.lon - v.lon) < 1e-5)) sel.value = "-1";
    };
    inp.onchange = () => { const v = lerCoordenada(inp.value); if (v.lat != null) previa(v.lat, v.lon); };
    inp.onkeydown = (e) => { if (e.key === "Enter") bt.click(); };
    bMarcar.onclick = () => {
      if (E.modo === "ponto" && E.marcando === l.id) { pararMarcacao(); return; }
      iniciarMarcacao(l.nome, (lat, lon) => {
        sel.value = "-1"; mostrarErro(null); insistir = null; bt.textContent = "Confirmar";
        inp.value = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
        realcar({ type: "Feature", geometry: { type: "Point", coordinates: [lon, lat] }, properties: {} });
        aviso(`Ponto marcado para ${l.nome}. Confira e clique em Confirmar.`);
        bt.focus();
      });
      E.marcando = l.id; div.classList.add("marcando"); $("span", bMarcar).textContent = "Cancelar marcação";
      E.aoMudarMarcacao = () => { E.marcando = null; div.classList.remove("marcando"); $("span", bMarcar).textContent = "Marcar no mapa"; };
    };
    div.onmouseenter = () => { if (l.lat != null && E.modo == null) realcar({ type: "Feature", geometry: { type: "Point", coordinates: [l.lon, l.lat] }, properties: {} }); };
    div.onmouseleave = () => { if (!div.contains(document.activeElement)) realcar(null); };
    $(".nome-lugar", div).onclick = () => { if (l.lat != null) { previa(l.lat, l.lon); } else { aviso(`${l.nome} ainda não tem localização.`); inp.focus(); } };
    bt.onclick = async () => {
      const v = lerCoordenada(inp.value);
      if (v.erro) { mostrarErro(v.erro); inp.focus(); return; }
      const chave = `${v.lat},${v.lon}`;
      const centro = centroLugares(E.lugares, l.id);
      if (centro && insistir !== chave) {
        const dist = km(centro, [v.lat, v.lon]);
        if (dist > 300) {
          const trocada = km(centro, [v.lon, v.lat]) < 300;
          mostrarErro(trocada ? `Este ponto fica a ${num(Math.round(dist))} km dos outros lugares. Invertendo a ordem (${v.lon}, ${v.lat}) ele cai perto deles: a latitude vem primeiro. Corrija, ou clique de novo para confirmar assim mesmo.`
            : `Este ponto fica a ${num(Math.round(dist))} km dos outros lugares. Confira no mapa; se estiver certo, clique de novo para confirmar.`);
          previa(v.lat, v.lon); insistir = chave; bt.textContent = "Confirmar assim mesmo"; return;
        }
      }
      const c = cands.find((x) => Math.abs(x.lat - v.lat) < 1e-5 && Math.abs(x.lon - v.lon) < 1e-5);
      const igual = !!c;
      await api("PATCH", U(`/lugares/${l.id}`), { lat: v.lat, lon: v.lon, fonte: igual ? c.fonte : "digitado", feicao: igual ? c.feicao : null, confirmar: true });
      mostrarErro(null); insistir = null; bt.textContent = "Confirmar"; realcar(null);
      Object.assign(l, { lat: v.lat, lon: v.lon, estado: "confirmada", fonte: igual ? c.fonte : "digitado" });
      $(".selo", div).outerHTML = selo("confirmada", "local");
      $(".marca-estado", div).className = "marca-estado confirmada";
      div.classList.remove("sem", "sugerida"); div.classList.add("confirmada");
      $(".fonte", div).textContent = `Localização atual: ${nomeFonte(l.fonte)}`;
      aviso(`${l.nome}: localização confirmada.`);
      massa(); atualizarLugaresMapa(); atualizarResumoAssoc();
    };
    lista.append(div);
  }
}

async function abaCores(d) {
  const [cores, lugares] = await Promise.all([api("GET", U("/cores")), api("GET", U("/lugares"))]);
  const gens = Object.fromEntries((E.projeto.genealogias || []).map((g) => [g.id, g]));
  const usadas = cores.filter((c) => c.pessoas > 0);
  const vazias = cores.length - usadas.length;
  const pendentes = usadas.filter((c) => c.lugar && c.confirmadas !== c.pessoas);
  d.innerHTML = `<p class="dica">Cada cor da legenda do GenoPro indica um lugar. Confira se cada cor aponta para o lugar certo: confirmar uma cor confirma o vínculo de todas as pessoas com essa cor. Pessoas corrigidas à mão (aba Pessoas) não entram nesta contagem.</p>
    <div class="linha-botoes massa" id="cr-massa"></div><div id="cr-lista"></div>
    ${vazias ? `<p class="dica">${plural(vazias, "cor da legenda não é usada", "cores da legenda não são usadas")} por ninguém e ${vazias === 1 ? "ficou" : "ficaram"} de fora.</p>` : ""}`;
  const recarregar = async () => { await atualizarLugaresMapa(); await abaCores(d); atualizarResumoAssoc(); };
  if (pendentes.length) {
    const b = document.createElement("button"); b.className = "peq";
    b.textContent = `Confirmar ${pendentes.length === 1 ? "a cor sugerida" : `as ${pendentes.length} cores sugeridas`}`;
    b.onclick = async () => {
      const r = await api("POST", U("/cores/confirmar"));
      aviso(`${plural(r.confirmados, "vínculo confirmado", "vínculos confirmados")}.`, false, { rotulo: "Desfazer", fn: async () => {
        for (const c of pendentes) await api("PUT", U("/cores"), { genealogia: c.genealogia, assinatura: c.assinatura, lugar: c.lugar, confirmar: false });
        aviso("Confirmação desfeita."); await recarregar();
      } });
      await recarregar();
    };
    $("#cr-massa", d).append(b);
  }
  const opcoes = (atual) => `<option value="">Não é lugar</option>` + lugares.map((l) => `<option value="${esc(l.id)}" ${l.id === atual ? "selected" : ""}>${esc(l.nome)}</option>`).join("") + `<option value="+">+ Novo lugar…</option>`;
  if (!usadas.length) $("#cr-lista", d).innerHTML = `<div class="vazio">Nenhuma cor de lugar encontrada. As cores vêm da legenda da genealogia do GenoPro (etapa 2).</div>`;
  for (const c of usadas) {
    const div = document.createElement("div");
    div.className = "cor-linha";
    const estado = c.pessoas && c.confirmadas === c.pessoas ? "confirmada" : c.lugar ? "sugerida" : "sem";
    div.innerHTML = `<span class="icone-grande">${iconeGenoPro(c.assinatura, c.borda)}</span><div class="info"><b>${esc(c.nome_legenda)}</b>
      <small><span class="amostra ponto" style="background:${esc(gens[c.genealogia]?.cor || "#999")};border:0" title="${esc(gens[c.genealogia]?.nome || "")}"></span> ${plural(c.pessoas, "pessoa", "pessoas")} com esta cor no GenoPro</small></div>${selo(estado, "vinculo")}
      <div class="cor-destino">${icone("seta", "seta")}<select aria-label="Lugar indicado pela cor ${esc(c.nome_legenda)}">${opcoes(c.lugar)}</select><button class="peq">Confirmar</button></div>`;
    const sel = $("select", div);
    $("button", div).onclick = async () => {
      let lugar = sel.value || null;
      if (lugar === "+") { const n = prompt("Nome do novo lugar:"); if (!n?.trim()) return; lugar = (await api("POST", U("/lugares"), { nome: n.trim() })).id; }
      const antes = { lugar: c.lugar, confirmar: estado === "confirmada" };
      await api("PUT", U("/cores"), { genealogia: c.genealogia, assinatura: c.assinatura, lugar, confirmar: true });
      aviso(`${c.nome_legenda}: vínculo confirmado.`, false, { rotulo: "Desfazer", fn: async () => {
        await api("PUT", U("/cores"), { genealogia: c.genealogia, assinatura: c.assinatura, ...antes }); aviso("Desfeito."); await recarregar();
      } });
      await recarregar();
    };
    $("#cr-lista", d).append(div);
  }
}

async function abaPessoas(d) {
  const [lugares, cores] = await Promise.all([api("GET", U("/lugares")), api("GET", U("/cores"))]);
  const nomeLugar = Object.fromEntries(lugares.map((l) => [l.id, l.nome]));
  const daCor = Object.fromEntries(cores.map((c) => [`${c.genealogia}|${c.assinatura}`, c.lugar]));
  d.innerHTML = `<p class="dica">Use esta aba para as exceções: uma pessoa que morava num lugar diferente do que a cor do ícone indica. A escolha vale na hora.</p>
    <input id="ps-busca" class="campo-livre" type="search" placeholder="Buscar pessoa pelo nome…" aria-label="Buscar pessoa pelo nome">
    <div id="ps-corpo"></div>`;
  const busca = $("#ps-busca", d);
  const opc = (x) => {
    const lc = daCor[`${x.genealogia}|${x.assinatura}`];
    const pelaCor = (x.origem || "").startsWith("cor do ícone") || (!x.origem && !x.lugar);
    return `<option value="@cor" ${pelaCor ? "selected" : ""}>${esc(lc ? nomeLugar[lc] : "Sem lugar")} (pela cor do ícone)</option>`
      + `<option value="" ${!pelaCor && !x.lugar ? "selected" : ""}>Sem lugar</option>`
      + lugares.map((l) => `<option value="${esc(l.id)}" ${!pelaCor && l.id === x.lugar ? "selected" : ""}>${esc(l.nome)}</option>`).join("");
  };
  const marca = (e) => { const k = e === "confirmada" ? "confirmada" : e === "sugerida" ? "sugerida" : "nenhum";
    return `<span class="marca-estado pequena ${k}" title="${k === "nenhum" ? "sem lugar" : SELOS.vinculo[k]}" role="img" aria-label="${k === "nenhum" ? "sem lugar" : SELOS.vinculo[k]}">${icone("check")}</span>`; };
  const salvar = async (x, valor) => {
    const url = U(`/pessoas/${encodeURIComponent(x.id)}/lugar`);
    if (valor === "@cor") await api("DELETE", url); else await api("PUT", url, { papel: "referencia", lugar: valor || null });
  };
  const carregar = async () => {
    const ps = await api("GET", U(`/pessoas?q=${encodeURIComponent(busca.value)}&limite=300`));
    const corpo = $("#ps-corpo", d);
    if (!ps.length) {
      corpo.innerHTML = busca.value ? `<div class="vazio">Nenhuma pessoa com “${esc(busca.value)}” no nome. <button class="peq" type="button">Limpar busca</button></div>` : `<div class="vazio">Nenhuma pessoa: envie uma genealogia na etapa 2.</div>`;
      $("button", corpo)?.addEventListener("click", () => { busca.value = ""; carregar(); busca.focus(); });
      return;
    }
    corpo.innerHTML = `<div class="rolagem"><table class="tab pessoas"><thead><tr><th>Pessoa</th><th>Lugar</th></tr></thead><tbody></tbody></table></div>`;
    const tb = $("tbody", corpo);
    for (const x of ps) {
      const tr = document.createElement("tr");
      tr.innerHTML = `<td><span class="pessoa-nome"><span class="simbolo ${x.genero === "F" ? "f" : x.genero === "M" ? "m" : ""}">${x.assinatura ? iconeGenoPro(x.assinatura) : '<span class="icone-genopro"></span>'}</span><span>${esc(x.nome)}${x.geracao ? `<small>${x.geracao}ª geração</small>` : ""}</span></span></td><td><span class="lugar-pessoa"><span class="sit">${marca(x.estado)}</span><select aria-label="Lugar de ${esc(x.nome)}">${opc(x)}</select></span></td>`;
      const sel = $("select", tr);
      let anterior = sel.value;
      sel.onchange = async () => {
        const antes = anterior, valor = sel.value;
        await salvar(x, valor);
        anterior = valor;
        $(".sit", tr).innerHTML = marca(valor === "" ? null : valor === "@cor" ? "sugerida" : "confirmada");
        aviso(`${x.nome}: ${valor === "@cor" ? "volta a seguir a cor do ícone" : valor ? `agora em ${nomeLugar[valor]}` : "sem lugar"}.`, false, { rotulo: "Desfazer", fn: async () => {
          await salvar(x, antes); sel.value = antes; anterior = antes; aviso("Desfeito."); await carregar(); atualizarLugaresMapa(); atualizarResumoAssoc();
        } });
        if (valor === "@cor") await carregar();
        atualizarLugaresMapa(); atualizarResumoAssoc();
      };
      tb.append(tr);
    }
  };
  let t; busca.addEventListener("input", () => { clearTimeout(t); t = setTimeout(carregar, 250); });
  await carregar();
}

async function abaFeicoes(d) {
  const [as, camadas, familias, pessoas] = await Promise.all([api("GET", U("/associacoes")), api("GET", U("/camadas")),
    api("GET", U("/familias")), api("GET", U("/pessoas?limite=5000"))]);
  E.camadas = camadas;
  const gens = E.projeto.genealogias || [];
  const F = (E.formAssoc ||= { ent: gens[0]?.id || "", quem: "", rel: "viveu em", per: "", fonte: "", escolha: null });
  // nomes da lista de família/pessoa → { tipo, id }; nomes repetidos ganham a geração ou o número para se distinguir
  const quem = new Map();
  for (const f of familias) quem.set(quem.has(f.nome) ? `${f.nome} (${f.id})` : f.nome, { tipo: "familia", id: f.id, gen: f.genealogia });
  for (const x of pessoas) { const n = quem.has(x.nome) ? `${x.nome} (${x.geracao ? `${x.geracao}ª geração` : x.id})` : x.nome; quem.set(n, { tipo: "pessoa", id: x.id, gen: x.genealogia }); }
  const feicoes = (await Promise.all(camadas.map((c) => api("GET", U(`/camadas/${c.id}/feicoes`)).then((fs) => ({ c, fs }))))).filter((x) => x.fs.length);
  const porId = new Map(feicoes.flatMap(({ c, fs }) => fs.map((f) => [f.id, { ...f, camada: c.nome_legenda }])));
  const RELACOES = ["viveu em", "proprietária de", "nasceu em", "sepultada em", "origem", "outro"];
  d.innerHTML = `<p class="dica">Ligue uma genealogia, família ou pessoa a uma área, linha ou ponto das suas camadas. Exemplos: “a genealogia A viveu na Terra Y”, “a família B era proprietária da Fazenda Z”.</p>
    <h3>Ligações salvas (${as.length})</h3>
    ${as.length ? `<ul class="ligacoes">${as.map((a) => { const f = porId.get(Number(a.feicao)); return `<li>
        <span class="lig-ico">${icone(a.entidade_tipo === "pessoa" ? "pessoa" : a.entidade_tipo === "familia" ? "cores" : "area")}</span>
        <span class="lig-frase"><b>${esc(a.entidade_nome || a.entidade)}</b> <span class="lig-rel">${esc(a.relacao)}</span> <b>${esc(a.feicao_nome || `sem nome (nº ${a.feicao})`)}</b>
          <small>${[f?.camada, a.periodo, a.fonte && `fonte: ${a.fonte}`].filter(Boolean).map(esc).join(" · ")}</small></span>
        <button class="icone-btn perigo" data-id="${a.id}" title="Remover esta ligação" aria-label="Remover a ligação de ${esc(a.entidade_nome || a.entidade)} com ${esc(a.feicao_nome || "a feição")}">${icone("lixo")}</button></li>`; }).join("")}</ul>`
      : `<div class="vazio">Nenhuma ligação ainda. Preencha o formulário abaixo: escolha quem, a relação e onde.</div>`}
    <h3>Nova ligação</h3>
    ${feicoes.length ? "" : `<div class="vazio">As suas camadas ainda não têm áreas, linhas ou pontos. Envie arquivos na etapa 3 (Dados geográficos).</div>`}
    <div class="cartao" ${feicoes.length ? "" : "hidden"}>
      <div class="duas"><label class="campo">Genealogia<select id="as-ent">${gens.map((g) => `<option value="${esc(g.id)}" ${g.id === F.ent ? "selected" : ""}>${esc(g.nome)}</option>`).join("")}</select></label>
      <label class="campo">Relação<select id="as-rel">${RELACOES.map((r) => `<option ${r === F.rel ? "selected" : ""}>${r}</option>`).join("")}</select></label></div>
      <label class="campo">Família ou pessoa <span class="opcional">(opcional: vazio vale para a genealogia inteira)</span>
        <input id="as-quem" list="as-quem-lista" value="${esc(F.quem)}" placeholder="Comece a digitar um nome" autocomplete="off" aria-describedby="as-quem-erro"></label>
      <datalist id="as-quem-lista">${[...quem.keys()].map((n) => `<option value="${esc(n)}">`).join("")}</datalist>
      <div class="erro-campo" id="as-quem-erro" hidden></div>
      <label class="campo">Onde (área, linha ou ponto)<select id="as-lista"><option value="">Escolha da lista ou clique no mapa…</option>${feicoes.map(({ c, fs }) =>
        `<optgroup label="${esc(c.nome_legenda)}">${fs.slice(0, 800).map((f) => `<option value="${f.id}">${esc(f.nome || `sem nome (nº ${f.id})`)}</option>`).join("")}</optgroup>`).join("")}</select></label>
      <div class="linha-botoes escolha"><button class="sec com-ico" id="as-escolher" type="button">${icone("mira")}<span>Escolher no mapa</span></button><span id="as-feicao" class="dica" role="status"></span></div>
      <div class="duas"><label class="campo">Período<input id="as-per" value="${esc(F.per)}" placeholder="Ex.: 1850–1920"></label>
      <label class="campo">Fonte<input id="as-fonte" value="${esc(F.fonte)}" placeholder="Ex.: entrevista, 2024"></label></div>
      <div class="linha-botoes"><button class="pri" id="as-salvar">Salvar ligação</button></div>
    </div>`;
  const lista = $("#as-lista", d), info = $("#as-feicao", d), bEsc = $("#as-escolher", d), erroQuem = $("#as-quem-erro", d);
  const mostrarEscolha = () => {
    const f = F.escolha && porId.get(F.escolha.id);
    lista.value = F.escolha ? String(F.escolha.id) : "";
    info.textContent = E.modo === "escolher" ? "Clique no mapa…" : F.escolha ? `Escolhida: ${F.escolha.nome}${f?.camada ? ` (${f.camada})` : ""}` : "";
    $("span", bEsc).textContent = E.modo === "escolher" ? "Cancelar escolha" : "Escolher no mapa";
  };
  const escolher = (x) => {
    F.escolha = x ? { id: x.id, nome: x.nome } : null; mostrarEscolha();
    const f = x && porId.get(x.id);
    if (f?.caixa) zoomCaixas([f.caixa]);
  };
  mostrarEscolha();
  for (const [id, k] of [["#as-ent", "ent"], ["#as-rel", "rel"], ["#as-quem", "quem"], ["#as-per", "per"], ["#as-fonte", "fonte"]]) {
    $(id, d).addEventListener("input", (e) => { F[k] = e.target.value; if (k === "quem") { erroQuem.hidden = true; e.target.removeAttribute("aria-invalid"); } });
  }
  lista.onchange = () => { pararEscolha(); const f = porId.get(Number(lista.value)); escolher(f ? { id: f.id, nome: f.nome || `sem nome (nº ${f.id})` } : null); };
  bEsc.onclick = () => (E.modo === "escolher" ? pararEscolha() : iniciarEscolha(escolher));
  E.aoMudarEscolha = () => info.isConnected && mostrarEscolha();
  $("#as-salvar", d).onclick = async () => {
    const texto = F.quem.trim(), q = quem.get(texto);
    if (texto && !q) {
      erroQuem.textContent = `“${texto}” não está na genealogia. Escolha um nome da lista que aparece ao digitar, ou deixe vazio para a genealogia inteira.`;
      erroQuem.hidden = false; $("#as-quem", d).setAttribute("aria-invalid", "true"); $("#as-quem", d).focus(); return;
    }
    if (!F.escolha) { info.textContent = "Falta escolher onde: use a lista ou clique no mapa."; lista.focus(); return; }
    await api("POST", U("/associacoes"), { entidade_tipo: q ? q.tipo : "genealogia", entidade: q ? q.id : F.ent,
      feicao: F.escolha.id, relacao: F.rel, periodo: F.per, fonte: F.fonte });
    aviso("Ligação salva.");
    E.formAssoc = null; realcar(null); await abaFeicoes(d);
  };
  $$("button[data-id]", d).forEach((b) => (b.onclick = async () => {
    const a = as.find((x) => String(x.id) === b.dataset.id);
    await api("DELETE", U(`/associacoes/${a.id}`));
    aviso("Ligação removida.", false, { rotulo: "Desfazer", fn: async () => {
      await api("POST", U("/associacoes"), { entidade_tipo: a.entidade_tipo, entidade: a.entidade, feicao: a.feicao, relacao: a.relacao, periodo: a.periodo || "", fonte: a.fonte || "" });
      aviso("Ligação restaurada."); await abaFeicoes(d);
    } });
    await abaFeicoes(d);
  }));
}

// 6. Simbologia -------------------------------------------------------
// Cores para "colorir por atributo": bem diferentes entre si, de tons de terra, rio e mata, com urucum e jenipapo.
const PALETA_ATRIBUTO = ["#0f6e66", "#c43d1d", "#d9a21b", "#3c6e9e", "#7a4f9a", "#5d8a3a", "#b5651d", "#2a9d8f",
  "#a23e6d", "#1a2731", "#e07a5f", "#8d6e3f"];
TELAS.simbologia = async (p) => {
  const comp = await api("GET", U("/composicao"));
  E.camadas = await api("GET", U("/camadas"));
  E.projeto = await api("GET", U(""));
  const m = comp.mostrar;
  const resumoMapa = (await api("GET", U("/mapa"))).resumo;
  const rf = resumoMapa.fluxos || {};
  const coresAuto = resumoMapa.cores_decadas || {};
  const decadas = rf.decadas || [];
  const opDec = (k, vazio) => `<option value="">${vazio}</option>` +
    decadas.map((d) => `<option value="${d}" ${String(m[k] ?? "") === String(d) ? "selected" : ""}>${d}–${d + 9}</option>`).join("");
  const blocoDecadas = decadas.length ? `
    <label class="check sub-opcao"><input type="checkbox" data-m="fluxos_decadas" ${m.fluxos_decadas ? "checked" : ""}> Colorir os fluxos pela década de nascimento do filho</label>
    <div class="sub-opcao linha-campos">
      <label class="campo">Fluxos a partir de<select data-ms="fluxos_de">${opDec("fluxos_de", "o início")}</select></label>
      <label class="campo">até<select data-ms="fluxos_ate">${opDec("fluxos_ate", "o fim")}</select></label>
    </div>
    <p class="dica sub-opcao">${num(rf.com_data)} de ${num(rf.com_deslocamento)} pessoas que mudaram de lugar têm ano de nascimento no GenoPro. Ao escolher um período, os fluxos sem data ficam de fora. Para um mapa por período, escolha o período, exporte e repita.</p>
    <div class="sub-opcao estilo-decadas" id="sb-decadas" ${m.fluxos_decadas ? "" : "hidden"}>
      <div class="titulo-mini">Cor e espessura de cada década</div>
      <div class="lista-decadas"></div>
    </div>`
    : `<p class="dica sub-opcao">Para ver os fluxos por década, preencha a data de nascimento das pessoas no GenoPro.</p>`;
  p.innerHTML = `<h1>Simbologia</h1><p class="dica">A cor representa a genealogia — não o lugar. Uma mesma genealogia aparece em vários lugares, e várias genealogias podem dividir o mesmo lugar.</p>
    <h2>Cores das genealogias</h2><div id="sb-gens"></div>
    <h2>O que aparece no mapa</h2>
    <label class="check"><input type="checkbox" data-m="pontos" ${m.pontos ? "checked" : ""}> Lugares das pessoas (pontos na cor da genealogia)</label>
    <label class="check"><input type="checkbox" data-m="fluxos" ${m.fluxos ? "checked" : ""}> Fluxos entre gerações (pais → filhos)</label>
    <label class="campo sub-opcao">Espessura das linhas de fluxo<select data-ms="fluxos_espessura">
      ${[["fina", "Fina (bom para mapas com muitos fluxos)"], ["normal", "Normal"], ["grossa", "Grossa"]]
        .map(([k, n]) => `<option value="${k}" ${k === (m.fluxos_espessura || "normal") ? "selected" : ""}>${n}</option>`).join("")}</select></label>
    ${blocoDecadas}
    <label class="check"><input type="checkbox" data-m="calor" ${m.calor ? "checked" : ""}> Concentração de pessoas (mapa de calor)</label>
    <label class="campo sub-opcao">Legenda do mapa de calor<select data-ms="calor_legenda">
      ${[["texto", "Menos pessoas → mais pessoas"], ["numero", "Números (quantidade de pessoas)"]]
        .map(([k, n]) => `<option value="${k}" ${k === (m.calor_legenda || "texto") ? "selected" : ""}>${n}</option>`).join("")}</select></label>
    <label class="check"><input type="checkbox" data-m="nomes" ${m.nomes ? "checked" : ""}> Nomes dos lugares</label>
    <label class="check"><input type="checkbox" data-m="municipios" ${m.municipios ? "checked" : ""}> Limites municipais (IBGE)</label>
    <label class="check"><input type="checkbox" data-m="so_confirmadas" ${m.so_confirmadas ? "checked" : ""}> Usar só associações confirmadas</label>
    <label class="check"><input type="checkbox" data-m="logo" ${m.logo ? "checked" : ""}> Logo do GenoMapa acima do título</label>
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
  // cor e espessura de cada década (fluxos coloridos pela década de nascimento do filho)
  const caixaDec = $("#sb-decadas", p);
  if (caixaDec) {
    const estilos = { ...(m.fluxos_estilo_decadas || {}) };
    const ESP = [["fina", "Fina"], ["normal", "Normal"], ["grossa", "Grossa"]];
    const salvarDec = async (msg) => {
      m.fluxos_estilo_decadas = estilos;
      await api("PATCH", U("/composicao"), { mostrar: { fluxos_estilo_decadas: estilos } });
      await atualizarLugaresMapa(); aviso(msg);
    };
    for (const d of [...decadas, -1]) {
      const k = String(d), rot = d === -1 ? "Sem data" : `${d}–${d + 9}`, auto = coresAuto[k] || "#9a9a9a";
      const e = estilos[k] || {};
      const r = document.createElement("div");
      r.className = "linha-decada";
      r.innerHTML = `<input type="color" value="${esc(e.cor || auto)}" aria-label="Cor dos fluxos de ${rot}"><span class="rot">${rot}</span>
        <select aria-label="Espessura dos fluxos de ${rot}">${ESP.map(([v, n]) => `<option value="${v}" ${v === (e.largura || "normal") ? "selected" : ""}>${n}</option>`).join("")}</select>
        <button type="button" class="peq sec auto" ${e.cor || (e.largura && e.largura !== "normal") ? "" : "hidden"}>Voltar ao automático</button>`;
      const [cor, sel, bAuto] = [$("input", r), $("select", r), $(".auto", r)];
      const mudar = (campo, valor) => {
        const novo = { ...(estilos[k] || {}), [campo]: valor };
        if (novo.cor === auto || !novo.cor) delete novo.cor;
        if (novo.largura === "normal" || !novo.largura) delete novo.largura;
        if (Object.keys(novo).length) estilos[k] = novo; else delete estilos[k];
        bAuto.hidden = !estilos[k];
      };
      cor.onchange = () => { mudar("cor", cor.value); salvarDec(`Cor dos fluxos de ${rot} salva.`); };
      sel.onchange = () => { mudar("largura", sel.value); salvarDec(`Espessura dos fluxos de ${rot} salva.`); };
      bAuto.onclick = () => { delete estilos[k]; cor.value = auto; sel.value = "normal"; bAuto.hidden = true; salvarDec(`${rot}: cor e espessura automáticas.`); };
      $(".lista-decadas", caixaDec).append(r);
    }
  }
  $$("select[data-ms]", p).forEach((c) => (c.onchange = async () => {
    await api("PATCH", U("/composicao"), { mostrar: { [c.dataset.ms]: c.value } });
    if (c.dataset.ms === "fluxos_espessura") {
      E.espessuraFluxos = c.value; ajustarEspessuraFluxos();
      aviso("Espessura dos fluxos salva. Vale para este mapa e para o mapa final.");
    } else if (c.dataset.ms === "fluxos_de" || c.dataset.ms === "fluxos_ate") {
      await atualizarLugaresMapa();
      aviso("Período dos fluxos salvo. Vale para este mapa e para o mapa final.");
    } else aviso("Legenda do mapa de calor salva. Ela aparece na prévia da Composição.");
  }));
  $$("input[data-m]", p).forEach((c) => (c.onchange = async () => {
    await api("PATCH", U("/composicao"), { mostrar: { [c.dataset.m]: c.checked } });
    if (c.dataset.m === "fluxos_decadas" && $("#sb-decadas", p)) $("#sb-decadas", p).hidden = !c.checked;
    if (c.dataset.m === "municipios") carregarLimites(); else atualizarLugaresMapa();
  }));
  const cdiv = $("#sb-cam", p);
  for (const c of E.camadas) {
    const est = c.estilo ? JSON.parse(c.estilo) : {};
    const pa = est.por_atributo || {};
    const r = document.createElement("div");
    r.className = "cartao camada-estilo";
    const t = c.tipo_principal;
    const kCor = t === "ponto" ? "cor_ponto" : t === "linha" ? "cor_linha" : "cor_area";
    r.innerHTML = `<div class="titulo">${amostraCamada(c)} ${esc(c.nome_legenda)} <small class="dica">${esc(c.categoria)} · ${c.estilo ? "cores escolhidas por você" : "cores do arquivo"}</small></div>
      <label class="campo">Colorir<select data-a="modo"><option value="">Uma cor só, para a camada inteira</option></select></label>
      <div class="cor-unica linha-botoes">
        <label class="check">${t === "ponto" ? "Cor dos pontos" : t === "linha" ? "Cor das linhas" : "Cor das áreas"} <input type="color" data-k="${kCor}" value="${esc(est[kCor] || (t === "ponto" ? "#c43d1d" : t === "linha" ? "#555555" : "#c9b26b"))}"></label>
      </div>
      <div class="por-valor" hidden></div>
      <div class="linha-botoes">
        ${t === "area" ? `<label class="check">Contorno <input type="color" data-k="cor_linha" value="${esc(est.cor_linha || "#555555")}"></label>` : ""}
        ${t !== "ponto" ? `<label class="check">Espessura <input type="number" data-k="largura" min="0.5" max="10" step="0.5" value="${est.largura ?? 1.5}" style="width:60px"></label>` : ""}
        ${t === "area" ? `<label class="check">Opacidade <input type="range" data-k="alfa_area" min="0" max="1" step="0.05" value="${est.alfa_area ?? 0.45}"></label>` : ""}
      </div>
      <div class="linha-botoes"><button class="pri" data-a="aplicar">Aplicar cores</button><button class="sec" data-a="arquivo">Voltar às cores do arquivo</button></div>`;
    const modo = $("[data-a=modo]", r), unica = $(".cor-unica", r), porValor = $(".por-valor", r);
    // cores de cada valor: as que já estavam salvas, e para os novos, a próxima da paleta
    const cores = { ...(pa.cores || {}) };
    const nomesLeg = { ...(pa.rotulos || {}) };   // nome de cada valor na legenda (vazio = o próprio valor)
    const mostrarValores = async () => {
      const campo = modo.value;
      unica.hidden = !!campo; porValor.hidden = !campo;
      if (!campo) return;
      const vs = await api("GET", U(`/camadas/${c.id}/valores?campo=${encodeURIComponent(campo)}`));
      let i = Object.keys(cores).length;
      for (const v of vs) if (!cores[v.valor]) cores[v.valor] = PALETA_ATRIBUTO[i++ % PALETA_ATRIBUTO.length];
      porValor.innerHTML = `<p class="dica">Uma cor para cada valor de “${esc(modo.selectedOptions[0].textContent.replace(/^Por /, "").replace(/ \(.*$/, ""))}”. Os ${vs.length >= 60 ? "60 valores mais comuns" : "valores"} aparecem também na legenda do mapa final; à direita, dá para escrever como cada um aparece lá.</p>
        <ul class="valores-cor">${vs.map((v, j) => `<li><input type="color" data-v="${j}" value="${esc(cores[v.valor])}" aria-label="Cor para ${esc(v.valor || "sem valor")}"><span class="valor" title="${esc(v.valor || "(sem valor)")}">${esc(v.valor || "(sem valor)")}</span><span class="dica">${plural(v.n, "feição", "feições")}</span><input type="text" class="nome-leg" data-l="${j}" value="${esc(nomesLeg[v.valor] || "")}" placeholder="Nome na legenda" aria-label="Nome na legenda para ${esc(v.valor || "sem valor")}"></li>`).join("")}</ul>`;
      $$("[data-v]", porValor).forEach((inp) => (inp.oninput = () => (cores[vs[+inp.dataset.v].valor] = inp.value)));
      $$("[data-l]", porValor).forEach((inp) => (inp.oninput = () => {
        const v = vs[+inp.dataset.l].valor, t = inp.value.trim();
        if (t) nomesLeg[v] = t; else delete nomesLeg[v];
      }));
    };
    api("GET", U(`/camadas/${c.id}/campos`)).then((cs) => {
      modo.insertAdjacentHTML("beforeend", cs.filter((x) => x.distintos > 1).map((x) =>
        `<option value="${esc(x.campo)}" ${x.campo === pa.campo ? "selected" : ""}>Por ${esc(x.rotulo)} (${plural(x.distintos, "valor", "valores")})</option>`).join(""));
      if (pa.campo) mostrarValores();
    }).catch((e) => aviso(e.message, true));
    modo.onchange = mostrarValores;
    $("[data-a=aplicar]", r).onclick = async () => {
      const novo = {};   // ícone e tamanho (escolhidos na etapa 3) continuam
      for (const k of ["marcador", "escala", "rotulos"]) if (est[k] != null) novo[k] = est[k];
      $$("[data-k]", r).forEach((i) => { if (!i.closest("[hidden]")) novo[i.dataset.k] = i.type === "color" ? i.value : parseFloat(i.value); });
      if (modo.value) novo.por_atributo = { campo: modo.value, cores, ...(Object.keys(nomesLeg).length ? { rotulos: nomesLeg } : {}) };
      await api("PATCH", U(`/camadas/${c.id}`), { estilo: novo }); aviso(`${c.nome_legenda}: cores aplicadas.`); await atualizarMapa(); irPara("simbologia");
    };
    $("[data-a=arquivo]", r).onclick = async () => {
      const resto = Object.fromEntries(["marcador", "escala", "rotulos"].filter((k) => est[k] != null).map((k) => [k, est[k]]));
      await api("PATCH", U(`/camadas/${c.id}`), { estilo: resto }); aviso(`${c.nome_legenda}: cores do arquivo de volta.`); await atualizarMapa(); irPara("simbologia"); };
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
  p.innerHTML = `<h1>Mapa e enquadramento</h1><p class="dica">Navegue pelo mapa (zoom, arrastar, clique para ver atributos). Depois desenhe o retângulo com a área que vai para o mapa final. A proporção do retângulo é a da área do mapa na folha (igual em A4 e A3), então o que você enquadra é exatamente o que sai.</p>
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
  E.folha = c.folha;
  p.innerHTML = `<h1>Composição</h1><p class="dica">Textos do mapa final. Título vazio = título sugerido. As fontes das camadas e das genealogias entram sozinhas; aqui você acrescenta outras.</p>
    <label class="campo">Título<input data-c="titulo" value="${esc(c.titulo)}" placeholder="${esc(c.titulo_sugerido)}"></label>
    <label class="campo">Subtítulo<input data-c="subtitulo" value="${esc(c.subtitulo)}"></label>
    <div class="duas"><label class="campo">Região<input data-c="regiao" value="${esc(c.regiao)}"></label>
    <label class="campo">Período<input data-c="periodo" value="${esc(c.periodo)}"></label>
    <label class="campo">Autor(a) — "Elaboração"<input data-c="autor" value="${esc(c.autor)}"></label>
    <label class="campo">Ano<input data-c="ano" type="number" value="${esc(c.ano)}"></label></div>
    <label class="campo">Colaboração<input data-c="colaboracao" value="${esc(c.colaboracao)}"></label>
    <label class="campo">Fundo do mapa<select data-c="fundo">${Object.entries(FUNDOS_NOMES).map(([k, n]) => `<option value="${k}" ${k === (c.fundo || "simples") ? "selected" : ""}>${n}</option>`).join("")}</select></label>
    <label class="campo">Sistema de coordenadas<select data-c="sistema">
      ${[["auto", "Automático (recomendado)"], ["geo", "SIRGAS 2000 — coordenadas geográficas (graus)"], ["utm", "SIRGAS 2000 / UTM (metros)"]]
        .map(([k, n]) => `<option value="${k}" ${k === (c.sistema || "auto") ? "selected" : ""}>${n}</option>`).join("")}</select>
      <small class="dica" id="cp-sistema">No automático, mapas locais (até 150 km) que cabem num fuso saem em UTM; os demais, em graus.</small></label>
    <label class="campo">Tamanho da folha<select data-c="folha">
      ${[["A4 paisagem", "A4 paisagem (padrão)"], ["A3 paisagem", "A3 paisagem (mais espaço para a legenda, bom para muitas camadas)"]]
        .map(([k, n]) => `<option value="${k}" ${k === (c.folha || "A4 paisagem") ? "selected" : ""}>${n}</option>`).join("")}</select>
      <small class="dica">As duas folhas têm a mesma proporção: o enquadramento continua valendo.</small></label>
    <label class="check"><input type="checkbox" id="cp-loc" ${c.mostrar?.localizacao !== false ? "checked" : ""}> Mapa de localização (Brasil) no painel. Desmarque para sobrar mais espaço para a legenda.</label>
    <label class="campo">Outras fontes (uma por linha)<textarea data-c="fontes_extra">${esc(c.fontes_extra)}</textarea></label>
    <label class="campo">Observações<textarea data-c="observacoes">${esc(c.observacoes)}</textarea></label>
    <div class="linha-botoes"><button class="pri" id="cp-previa">Salvar e ver prévia</button></div>
    <p class="dica">Layout: título, legenda, localização e créditos à direita; norte no canto superior esquerdo; escala no canto inferior esquerdo. Mover elementos livremente chega numa próxima versão.</p>`;
  $("#cp-previa").onclick = async () => {
    const corpo = {};
    $$("[data-c]", p).forEach((i) => (corpo[i.dataset.c] = i.dataset.c === "ano" ? parseInt(i.value || "0", 10) : i.value));
    corpo.mostrar = { localizacao: $("#cp-loc").checked };
    await api("PATCH", U("/composicao"), corpo);
    E.folha = corpo.folha;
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
    const sist = decodeURIComponent(r.headers.get("X-Sistema") || "");
    if (sist && $("#cp-sistema")) $("#cp-sistema").textContent = sist;
    if (img.dataset.url) URL.revokeObjectURL(img.dataset.url);
    img.dataset.url = URL.createObjectURL(await r.blob());
    img.src = img.dataset.url;
    st.textContent = `Prévia da folha (${E.folha || "A4 paisagem"}) — é exatamente o que será exportado`;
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
    const ap = document.createElement("a");
    ap.href = "#"; ap.textContent = "Apoiar"; ap.className = "apoiar"; ap.title = "Apoie o GenoMapa com um PIX";
    ap.onclick = (ev) => { ev.preventDefault(); abrirApoio(); };
    $("#links-ajuda").append(ap);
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

// Apoio: o GenoMapa é gratuito; quem quiser ajudar a mantê-lo pode mandar um PIX.
const CHAVE_PIX = "3529c28a-66cc-442b-abf9-ab96c2ed0e1e";
function abrirApoio() {
  let d = $("#apoio");
  if (!d) {
    d = document.createElement("dialog");
    d.id = "apoio"; d.className = "apoio";
    d.innerHTML = `<h2>Apoie o GenoMapa</h2>
      <p>O GenoMapa é gratuito e de código aberto. Se ele ajuda na sua pesquisa, você pode contribuir com qualquer valor por PIX. O apoio ajuda a manter o programa e a fazer melhorias.</p>
      <label class="campo">Chave PIX (aleatória)<span class="chave-linha"><input readonly value="${CHAVE_PIX}" aria-label="Chave PIX"><button class="pri" type="button" data-a="copiar">Copiar chave</button></span></label>
      <p class="dica">No app do seu banco, escolha PIX, depois "Pagar com chave", e cole a chave.</p>
      <div class="linha-botoes"><button class="sec" type="button" data-a="fechar">Fechar</button></div>`;
    document.body.append(d);
    $("[data-a=fechar]", d).onclick = () => d.close();
    d.addEventListener("click", (ev) => { if (ev.target === d) d.close(); });
    $("[data-a=copiar]", d).onclick = async (ev) => {
      const inp = $("input", d);
      try { await navigator.clipboard.writeText(CHAVE_PIX); } catch (_) { inp.select(); document.execCommand("copy"); }
      ev.target.textContent = "Chave copiada";
      setTimeout(() => (ev.target.textContent = "Copiar chave"), 2500);
    };
  }
  d.showModal();
}
