// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Página do motor de bonecos: monta o vídeo inteiro a partir dos dados que o Python manda (darkops/bonecos.dados) e
// desenha qualquer instante sob pedido. Tudo vive numa timeline GSAP pausada; quadro(t) só busca o instante e desenha.
// Para o mesmo t sair igual em qualquer ordem: as tweens gravam o valor de partida numa varredura única ao iniciar,
// e cada busca parte do zero (a GSAP desenha as tweens na ordem de início, então a que começou depois vence).
// API: window.__bonecos = {iniciar(dados), quadro(t), catalogo(), caixas(t), info}; window.__pronto = true.
import * as THREE from "three";
import { gsap } from "gsap";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { Pass, FullScreenQuad } from "three/addons/postprocessing/Pass.js";
import * as util from "./util.js";
import { semente, hash, clamp, lerp, suave, janela, letras } from "./util.js";
import { LARG, ALT, CHAO, PADRAO, criarBoneco } from "./boneco.js";
import { CENARIOS } from "./cenarios/index.js";
import { kit as kitCenario } from "./cenarios/comum.js";
import { GESTOS, EXPRESSOES, PIADAS, expressao } from "./gestos.js";
import { CAMERAS } from "./cameras.js";
import { PECAS, cartao } from "./pecas.js";

const K = .0025;                       // metros por unidade de desenho do boneco (altura 1: uns 1,75 m)
const NARRADOR = "narrador";
const info = { erros: [] };
window.addEventListener("error", e => info.erros.push(String(e.message || e)));
window.addEventListener("unhandledrejection", e => info.erros.push(String((e.reason && e.reason.message) || e.reason)));
const $ = id => document.getElementById(id);
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);

let D, W, H, DUR, FPS, FOV, TAN, renderer, scene, camera, composer, acum, brilho, pmrem, tl;
const CEN = {}, PESS = [], POR_ID = {}, BOCA = {}, TRECHOS = {}, ENFASE = {}, PISCA = {}, OLHAR = {};
let PLANOS = [], GRUPOS = [], BORRA = [], EFEITO = null, CTX = null;
const C = { x: 0, y: 1, z: 0, ld: Math.log(5), ang: 0, el: 0, yaw: 0, roll: 0 };   // câmera na timeline

// ------------------------------------------------------------------------------------------------ boca e olhos
// boca por som (visema): [abre, largo, redondo]; vogal pesa mais; boca fecha na borda de cada fala
const VIS = { a: [.85, .55, 0], e: [.5, .85, 0], i: [.28, 1, 0], o: [.62, .22, .85], u: [.3, .05, 1], m: [0, .45, 0],
              f: [.08, .62, 0], s: [.13, .8, 0], c: [.24, .55, .1] };
function fonemas(pal) {
  const s = letras(pal).replace(/[0-9]/g, ""), out = [];
  for (let i = 0; i < s.length; i++) {
    const ch = s[i], ant = s[i - 1] || "", prox = s[i + 1] || "";
    if (ch === "h" || (ch === "u" && "qg".includes(ant) && prox && "ei".includes(prox))) continue;
    const k = "aeiou".includes(ch) ? ch : "mbp".includes(ch) ? "m" : "fv".includes(ch) ? "f"
      : ("szxj".includes(ch) || (ch === "c" && prox && "ei".includes(prox))) ? "s" : "c";
    if (out.length && out[out.length - 1] === k && !"aeiou".includes(k)) continue;
    out.push(k);
  }
  return out.length ? out : ["c", "a"];
}
function chavesBoca(ps) {
  const k = [];
  ps.forEach((p, i) => {
    const f = fonemas(p.palavra), pesos = f.map(x => "aeiou".includes(x) ? 1.5 : 1), soma = pesos.reduce((a, b) => a + b, 0);
    const ant = ps[i - 1], prox = ps[i + 1];
    if (!ant || p.inicio - ant.fim > .12) k.push({ t: p.inicio - .035, v: VIS.m });
    let acc = p.inicio;
    f.forEach((x, j) => { const d = (p.fim - p.inicio) * pesos[j] / soma; k.push({ t: acc + d * .45, v: VIS[x] }); acc += d; });
    if (!prox || prox.inicio - p.fim > .12) k.push({ t: p.fim + .045, v: VIS.m });
  });
  return k.sort((a, b) => a.t - b.t);
}
function bocaBruta(k, t) {
  if (!k.length || t <= k[0].t || t >= k[k.length - 1].t) return VIS.m;
  let lo = 0, hi = k.length - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (k[m].t <= t) lo = m; else hi = m; }
  const s = suave(clamp((t - k[lo].t) / Math.max(.001, k[hi].t - k[lo].t)));
  return k[lo].v.map((x, j) => lerp(x, k[hi].v[j], s));
}
function bocaEm(id, t) {
  if (!(TRECHOS[id] || []).some(([a, b]) => t >= a && t <= b)) return null;
  const s = [t - .028, t, t + .028].map(x => bocaBruta(BOCA[id], x));
  return [0, 1, 2].map(j => (s[0][j] + s[1][j] * 2 + s[2][j]) / 4);
}
const aceno = (id, t) => (ENFASE[id] || []).reduce((s, a) => s + (t > a && t < a + .55 ? Math.sin((t - a) / .55 * Math.PI) : 0), 0);
function piscadas(seed) {
  const r = semente(seed), L = []; let t = .9 + r() * 1.4;
  while (t < DUR) { L.push(t); t += 2.2 + r() * 2.5; }
  return L;
}
function piscar(id, t) {
  let v = 0;
  for (const b of PISCA[id] || []) {
    const d = t - b; if (d < 0 || d > .27) continue;
    v = Math.max(v, d < .07 ? suave(d / .07) : d < .11 ? 1 : 1 - suave((d - .11) / .16));
  }
  return v;
}

// ------------------------------------------------------------------------------------------------ personagens
function personagem(id, p, texSombra) {
  const ap = p.aparencia || {}, b = criarBoneco(id, ap), tex = new THREE.CanvasTexture(b.canvas);
  tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const mat = new THREE.MeshBasicMaterial({ map: tex, alphaTest: .5, alphaToCoverage: true, side: THREE.DoubleSide,
                                            toneMapped: false, fog: false });
  const k = K * (ap.altura || 1);
  const geo = new THREE.PlaneGeometry(LARG * k, ALT * k); geo.translate(0, (CHAO - ALT / 2) * k, 0);
  const m = new THREE.Mesh(geo, mat); m.castShadow = true;
  const somb = new THREE.Mesh(new THREE.CircleGeometry(.38 * (ap.corpo || 1), 32),
    new THREE.MeshBasicMaterial({ map: texSombra, transparent: true, depthWrite: false, toneMapped: false }));
  somb.rotation.x = -Math.PI / 2; somb.scale.set(1, .55, 1); somb.position.y = .012;
  const g = new THREE.Group(); g.add(m, somb); g.visible = false; scene.add(g);
  const P = { ...PADRAO }, A = { ...PADRAO }, L = { x: 0, z: 0, vis: 0 };
  return { id, b, tex, m, g, mat, k, altura: 1.75 * (ap.altura || 1), P, A, L, fase: (hash(id) % 628) / 100, ultimo: null };
}

// pose final = timeline + camadas que nunca param (respiração, boca, aceno, piscada, tremor, atenção, ação sobreposta)
function poseFinal(p, t, olhar) {
  const B = p.P, A = p.A, X = { ...B }, fase = p.fase;
  X.ombro += .5 + .5 * Math.sin(t * 1.75 + fase);
  X.inclina += .012 * Math.sin(t * 1.33 + fase);
  const b = bocaEm(p.id, t), fala = b ? clamp(b[0] * 1.8) : 0, ac = aceno(p.id, t);
  X.cabAng += .018 * Math.sin(t * 1.61 + fase * 2) + fala * .035 * Math.sin(t * 7.7 + fase) - .05 * ac;
  X.cabY += fala * 3 * Math.sin(t * 12.3) + 5 * ac;
  X.sobr += .3 * ac;
  if (b) { X.abre = b[0]; X.largo = b[1]; X.redondo = b[2]; }
  X.palpebra = Math.max(X.palpebra, piscar(p.id, t));
  const m = X.medo;
  if (m > 0) {
    X.peDx += Math.sin(t * 38) * m * 4; X.peEx += Math.sin(t * 41 + 1) * m * 4;
    X.agacha += m * .03 * Math.sin(t * 36); X.quadril += Math.sin(t * 33) * m * 2.5;
  }
  if (!(OLHAR[p.id] || []).some(([a, z]) => t >= a && t < z)) {     // atenção: quem escuta olha para quem fala
    X.olharX = clamp(X.olharX + .55 * olhar, -1, 1); X.vira = clamp(X.vira + .22 * olhar, -.6, .6);
  }
  X.balanco = clamp(-(B.inclina - A.inclina) * 9 - (B.maoDx - A.maoDx) * .002 + (B.pulo - A.pulo) * .006
                    + .05 * Math.sin(t * 2.3 + fase), -.7, .7);
  X.cabeloAng = clamp(-(B.cabAng - A.cabAng) * 7 + (B.pulo - A.pulo) * .004, -.5, .5);
  X.t = t;
  return X;
}

// ------------------------------------------------------------------------------------------------ planos e câmera
function lado(v, padrao) { return v === "esquerda" ? -1 : v === "direita" ? 1 : padrao; }
function vagas(n) {
  return n <= 1 ? [[0, 0]] : n === 2 ? [[-.55, 0], [.55, 0]] : [[-.85, .1], [0, -.45], [.85, .1]];
}
function presentesDe(plano, cena) {
  const ok = (plano.presentes || []).filter(q => POR_ID[q]);
  if (ok.length) return ok.slice(0, 3);
  if (cena && POR_ID[cena.quem]) {
    const outro = PESS.find(p => p.id !== cena.quem);
    return outro ? [cena.quem, outro.id] : [cena.quem];
  }
  return PESS.slice(0, 2).map(p => p.id);
}
// enquadramento de uma caixa {x0, x1, y0, y1, z}: a caixa ocupa `frac` da altura e no máximo 80% da largura;
// câmera nivelada com o centro da caixa em `n` (de -1 a 1, para cima), acima da legenda
function enquadra(c, frac, n, largura = true, el = 0) {
  const h = c.y1 - c.y0, w = c.x1 - c.x0, asp = W / H;
  let d = h / (frac * 2 * TAN);
  if (largura) d = Math.max(d, w / (.8 * 2 * TAN * asp));
  const y = Math.max(.35, (c.y0 + c.y1) / 2 - n * d * TAN);
  return { x: (c.x0 + c.x1) / 2, y, z: c.z, d, ang: 0, el };
}
// objetos do plano: no "onde" pedido (relativo ao centro do cenário) ou ao lado do grupo, alternando os lados
function posicionarObjetos(pl, centro, caixa) {
  const saida = {};
  let dir = caixa.x1 + .55, esq = caixa.x0 - .55;
  (pl.objetosLista || []).forEach((o, j) => {
    const p = o.dados, peca = o.peca;
    if (Array.isArray(p.onde)) o.obj.position.set(centro.x + p.onde[0], centro.y + p.onde[1], centro.z + p.onde[2]);
    else {
      const largura = .9 * (p.escala || 1), y = peca.ancora === "centro" ? 1.3 : 0;
      const x = j % 2 ? esq - largura / 2 : dir + largura / 2;
      if (j % 2) esq -= largura + .2; else dir += largura + .2;
      o.obj.position.set(x, centro.y + y, centro.z - .3);
    }
    o.obj.updateMatrixWorld(true);
    const b = new THREE.Box3().setFromObject(o.obj), alto = Math.max(.8, b.max.y - b.min.y);
    o.caixa = { x0: b.min.x - .15, x1: b.max.x + .15, y0: b.max.y - alto, y1: b.max.y + .1, z: (b.min.z + b.max.z) / 2 };
    caixa.x0 = Math.min(caixa.x0, b.min.x); caixa.x1 = Math.max(caixa.x1, b.max.x); caixa.y1 = Math.max(caixa.y1, b.max.y);
    saida[p.id] = { x: (b.min.x + b.max.x) / 2, z: o.caixa.z, topo: b.max.y, objeto: true };
  });
  return saida;
}
const quadroCam = e => ({ x: e.x, y: e.y, z: e.z, ld: Math.log(Math.max(.3, e.d)), ang: e.ang || 0, el: e.el || 0 });

function montarPlanos(T) {
  let ant = null;
  PLANOS.forEach((pl, k) => {
    const cena = D.cenas[pl.cena] || null, cen = CEN[pl.cenario], centro = cen.palco.centro;
    const presentes = presentesDe(pl, cena), vs = vagas(presentes.length);
    pl.presentesIds = presentes;
    const dur = Math.max(.05, pl.fim - pl.ini);
    const entram = new Map(), lugares = {};
    for (const a of D.acoes || []) if (a.plano === k && a.entra) entram.set(a.quem, a);
    for (const p of PESS) {
      const i = presentes.indexOf(p.id);
      if (i < 0) { T.set(p.L, { vis: 0 }, pl.ini); continue; }
      const x = vs[i][0] * (presentes.length > 1 ? 1 : 0), z = vs[i][1];
      lugares[p.id] = { x: centro.x + x, z: centro.z + z, altura: p.altura };
      const e = entram.get(p.id);
      T.set(p.L, { x: e ? x + lado(e.entra, -1) * 3.2 : x, z, vis: 1 }, pl.ini);
    }
    pl.lugares = lugares;
    // câmera: caixas dos presentes, dos objetos e do alvo
    const caixaGrupo = { x0: 1e9, x1: -1e9, y0: 0, y1: 1.85, z: 0 };
    for (const q of presentes) {
      const l = lugares[q], m = .27 * l.altura;
      caixaGrupo.x0 = Math.min(caixaGrupo.x0, l.x - m); caixaGrupo.x1 = Math.max(caixaGrupo.x1, l.x + m);
      caixaGrupo.y1 = Math.max(caixaGrupo.y1, 1.05 * l.altura); caixaGrupo.z += l.z / presentes.length;
    }
    if (!presentes.length) Object.assign(caixaGrupo, { x0: centro.x - .9, x1: centro.x + .9, z: centro.z });
    const soPessoas = { ...caixaGrupo };
    pl.alvos = { ...lugares, ...posicionarObjetos(pl, centro, caixaGrupo) };
    // objetos entram no plano geral, mas sem afastar demais a câmera de quem está em cena
    caixaGrupo.x0 = Math.max(caixaGrupo.x0, soPessoas.x0 - .7); caixaGrupo.x1 = Math.min(caixaGrupo.x1, soPessoas.x1 + .7);
    pl.caixa = { ...caixaGrupo };
    const cam = pl.camera || { tipo: "geral" };
    const obj = (pl.objs || {})[cam.alvo];
    const alvo = lugares[cam.alvo] ? cam.alvo : lugares[cena && cena.quem] ? cena.quem : presentes[0];
    const la = lugares[alvo] || { x: centro.x, z: centro.z, altura: 1.75 };
    const caixaDe = (y0, y1, w) => ({ x0: la.x - w * la.altura, x1: la.x + w * la.altura, y0: y0 * la.altura, y1: y1 * la.altura, z: la.z });
    const ctx = {
      plano: pl, lado: lado(cam.lado, k % 2 ? -1 : 1), alvoObjeto: !!obj, semAlvo: !cam.alvo, dur,
      geral: f => enquadra(caixaGrupo, f, .2, true, .12),
      corpo: f => enquadra(caixaDe(.35, 1.05, .2), f, .22, false),
      perto: f => enquadra(caixaDe(.6, 1.05, .15), f, .22, false),
      objeto: f => enquadra(obj ? obj.caixa : caixaGrupo, f, .15, false),
    };
    const spec = (CAMERAS[cam.tipo] || CAMERAS.geral)(ctx);
    const A = quadroCam(spec.A), B = quadroCam(spec.B);
    const chicote = k > 0 && (pl.chicote ?? (cam.tipo === "chicote" || (ant && ant.cenario !== pl.cenario)));
    pl.chicoteEntrada = chicote;
    let comeco = pl.ini;
    if (k === 0) {                         // sobrevoo de abertura: do alto e de longe até o primeiro enquadramento
      const S = { ...A, ld: A.ld + Math.log(1.9), el: .3, ang: A.ang + .35 * ctx.lado, yaw: 0, roll: 0 };
      T.set(C, S, 0);
      const voo = Math.min(1.6, dur * .5);
      T.to(C, { ...A, duration: voo, ease: "power2.inOut" }, 0);
      comeco = voo;
    } else if (chicote) {
      const s = lado(cam.lado, k % 2 ? 1 : -1);
      T.to(C, { yaw: 1.2 * s, duration: .2, ease: "power3.in" }, pl.ini - .2);
      T.set(C, { ...A, yaw: -1.2 * s, roll: 0 }, pl.ini);
      T.to(C, { yaw: 0, duration: .25, ease: "power3.out" }, pl.ini);
      BORRA.push([pl.ini - .26, pl.ini + .27, 9]);
    } else {
      T.set(C, { ...A, yaw: 0, roll: 0 }, pl.ini);
    }
    const atraso = spec.atraso || 0, livre = Math.max(.1, pl.fim - comeco - atraso);
    const anda = Math.max(.1, Math.min(spec.dur || livre, livre));
    if (spec.vaiEVolta) {
      T.to(C, { ...B, duration: anda / 2, ease: spec.ease }, comeco + atraso);
      T.to(C, { ...A, duration: anda / 2, ease: spec.ease }, comeco + atraso + anda / 2);
    } else {
      T.to(C, { ...B, duration: anda, ease: spec.ease }, comeco + atraso);
    }
    if (spec.borra) BORRA.push([comeco + atraso, comeco + atraso + anda, 7]);
    pl.segue = !!spec.segue; pl.alvo = alvo;
    ant = pl;
  });
}

// objetos de cada plano (peça 3D ou cartão do ilustrador), escondidos até o plano entrar
async function montarObjetos() {
  for (const pl of PLANOS) {
    pl.objetosLista = []; pl.objs = {};
    if (!(pl.objetos || []).length) continue;
    pl.objetosG = new THREE.Group(); pl.objetosG.visible = false; scene.add(pl.objetosG);
    for (const o of pl.objetos) {
      let peca = null;
      try {
        if (o.peca && PECAS[o.peca]) peca = PECAS[o.peca](THREE, o.cor, util);
        else if (o.svg) peca = await cartao(THREE, o.svg);
        else info.erros.push(`objeto ${o.id}: peça ${o.peca || o.cartao} indisponível`);
      } catch (e) { info.erros.push(`objeto ${o.id}: ${e.message || e}`); }
      if (!peca) continue;
      const obj = new THREE.Group(); obj.add(peca.obj); obj.scale.setScalar(o.escala || 1);
      pl.objetosG.add(obj);
      const item = { dados: o, peca, obj, caixa: null };
      pl.objetosLista.push(item); pl.objs[o.id] = item;
    }
  }
}

// efeito especial do vídeo (cenas/<slug>.3d.js): só desse endereço, com o kit; se quebrar, sai do vídeo e vira erro
async function montarEfeito() {
  const ef = D.efeito;
  if (!ef || !ef.url) return;
  if (!/^\/cenas\/[a-z0-9-]+\.3d\.js$/.test(ef.url)) { info.erros.push(`efeito fora de cenas/: ${ef.url}`); return; }
  const k = Math.min(Math.max(0, ef.plano | 0), PLANOS.length - 1), pl = PLANOS[k], cen = CEN[pl.cenario];
  try {
    const mod = await import(ef.url);
    if (typeof mod.efeito !== "function") throw new Error("falta export function efeito(kit, cena)");
    const grupo = new THREE.Group(); grupo.visible = false; scene.add(grupo);
    const kit = { ...kitCenario(CTX), THREE, util, semente, hash, clamp, lerp, suave, janela, tom: util.tom,
                  inicio: Number(ef.t) || pl.ini, plano: { ini: pl.ini, fim: pl.fim }, aparencia: D.aparencia || {},
                  palco: { centro: cen.palco.centro.clone(), direita: pl.caixa.x1, esquerda: pl.caixa.x0,
                           meio: (pl.caixa.x0 + pl.caixa.x1) / 2, topo: pl.caixa.y1, z: pl.caixa.z },
                  largura: W, altura: H };
    const r = mod.efeito(kit, grupo);
    EFEITO = { grupo, plano: k, atualizar: r && typeof r.atualizar === "function" ? r.atualizar : () => {} };
  } catch (e) { info.erros.push(`efeito: ${e.message || e}`); EFEITO = null; }
}

// ações presas às palavras (já com t calculado no Python)
function montarAcoes(T) {
  for (const a of D.acoes || []) {
    const p = POR_ID[a.quem]; if (!p) continue;
    const pl = PLANOS[a.plano] || PLANOS[0], lug = (pl.lugares || {})[a.quem];
    const outroId = a.alvo && a.alvo !== "camera" ? a.alvo : (pl.presentesIds || []).find(q => q !== a.quem);
    const outro = (pl.alvos || {})[outroId], alto = !!(outro && outro.objeto && outro.topo > 1.9);
    const s = lado(a.lado, outro && lug ? Math.sign(outro.x - lug.x) || 1 : 1);
    const t = Math.max(0, a.t);
    if (a.gesto === "anda") {
      const ini = lug || { x: 0, z: 0 }, centro = CEN[pl.cenario].palco.centro;
      const destino = Array.isArray(a.onde) ? { x: a.onde[0], z: a.onde[1] }
        : { x: ini.x - centro.x + s * .6, z: ini.z - centro.z };
      const dur = clamp(Math.hypot(destino.x - (ini.x - centro.x), destino.z - (ini.z - centro.z)) / 1.2, .6, 2.5);
      GESTOS.anda({ tl: T, P: p.P, t, s, dur });
      T.to(p.L, { x: destino.x, z: destino.z, duration: dur, ease: "sine.inOut" }, t);
    } else if (a.gesto) {
      GESTOS[a.gesto]({ tl: T, P: p.P, t, s, alto, dur: 1 });
    } else if (a.expressao) {
      expressao({ tl: T, P: p.P, t, nome: a.expressao });
    } else if (a.piada) {
      PIADAS[a.piada]({ tl: T, P: p.P, t });
    } else if (a.olhar) {
      const alvoL = (pl.alvos || {})[a.olhar], ss = a.olhar === "camera" || !alvoL || !lug ? 0 : Math.sign(alvoL.x - lug.x);
      T.to(p.P, { olharX: .85 * ss, vira: .35 * ss, olharY: 0, duration: .25, ease: "power2.out" }, t);
      T.to(p.P, { olharX: 0, vira: 0, duration: .4, ease: "power2.inOut" }, t + 2.6);
      (OLHAR[a.quem] ||= []).push([t - .05, t + 3]);
    } else if (a.entra) {
      const x = lug ? lug.x - CEN[pl.cenario].palco.centro.x : 0;
      GESTOS.anda({ tl: T, P: p.P, t, s: -lado(a.entra, -1), dur: .9 });
      T.to(p.L, { x, duration: .9, ease: "power2.out" }, t);
    } else if (a.sai) {
      const x0 = lug ? lug.x - CEN[pl.cenario].palco.centro.x : 0;
      GESTOS.anda({ tl: T, P: p.P, t, s: lado(a.sai, 1), dur: .9 });
      T.to(p.L, { x: x0 + lado(a.sai, 1) * 3.2, duration: .9, ease: "power2.in" }, t);
      T.set(p.L, { vis: 0 }, t + .9);
    }
  }
}

// ------------------------------------------------------------------------------------------------ legenda e capa
function montarLegenda() {
  GRUPOS = [];
  for (const c of D.cenas) {
    const ps = c.palavras || [];
    let g = null;
    for (let i = 0; i < ps.length; i++) {
      const p = ps[i], fecha = /[.!?;:,…]$/.test(p.palavra);
      if (!g || g.palavras.length >= 3 || g.letras + p.palavra.length > 18 || p.inicio - g.fim > .25) {
        g = { palavras: [], letras: 0, inicio: p.inicio, fim: p.fim, quem: c.quem || NARRADOR }; GRUPOS.push(g);
      }
      g.palavras.push(p); g.letras += p.palavra.length + 1; g.fim = p.fim;
      if (fecha) g = null;
    }
  }
}
let legendaAtual = "";
function painel(t) {
  let k = -1;
  for (let i = 0; i < GRUPOS.length; i++) if (t >= GRUPOS[i].inicio - .03) k = i; else break;
  const g = GRUPOS[k], prox = GRUPOS[k + 1];
  const visivel = g && t < Math.min(g.fim + .35, prox ? prox.inicio : 1e9);
  const leg = $("legenda"), linha = $("linha");
  let chave = "";
  if (visivel) {
    const cor = (D.cores || {})[g.quem] || (D.aparencia || {}).legenda_cor || "#ffd84a";
    let acesa = 0;
    g.palavras.forEach((p, j) => { if (t >= p.inicio - .03) acesa = j; });
    chave = k + ":" + acesa;
    if (chave !== legendaAtual) {
      linha.textContent = "";
      g.palavras.forEach((p, j) => {
        const s = document.createElement("span");
        s.textContent = p.palavra.replace(/[.,:;!?…]+$/, "");
        if (j === acesa) s.style.color = cor;
        linha.appendChild(s);
        if (j < g.palavras.length - 1) linha.appendChild(document.createTextNode(" "));
      });
      linha.style.transform = "none";
      const larg = linha.offsetWidth, max = W * .92;
      linha.dataset.ajuste = larg > max ? String(max / larg) : "1";
    }
  } else if (legendaAtual) linha.textContent = "";
  legendaAtual = chave;
  const ajuste = Number(linha.dataset.ajuste || 1), entra = visivel ? suave(clamp((t - g.inicio) / .08)) : 0;
  linha.style.transform = `scale(${ajuste * (.86 + .14 * entra)})`;
  $("capa").style.opacity = String(1 - suave(janela(t, .55, .8)));
}

// ------------------------------------------------------------------------------------------------ desenho
class Acumulado extends Pass {          // desfoque de movimento: média de sub-quadros (chicote e mergulho)
  constructor(w, h) {
    super(); this.needsSwap = false;
    this.sub = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: 4 });
    this.quad = new FullScreenQuad(new THREE.MeshBasicMaterial({ map: this.sub.texture, transparent: true,
      blending: THREE.AdditiveBlending, depthTest: false, depthWrite: false, toneMapped: false }));
    this.instantes = [0];
  }
  render(r, w, read) {
    const autoClear = r.autoClear, n = this.instantes.length;
    r.setRenderTarget(read); r.setClearColor(0x000000, 1); r.clear();
    for (const ti of this.instantes) {
      montar(ti);
      r.autoClear = true; r.setRenderTarget(this.sub); r.clear(); r.render(scene, camera);
      r.autoClear = false; this.quad.material.opacity = 1 / n; r.setRenderTarget(read); this.quad.render(r);
    }
    r.autoClear = autoClear;
  }
}

// sempre do zero para a frente: o mesmo t dá o mesmo estado em qualquer ordem de pedido; o mínimo de 0,1 ms faz
// os "set" do instante 0 valerem (voltando ao 0 exato a GSAP desfaz os de duração zero)
function avaliar(t) { tl.seek(0, false); tl.seek(Math.min(Math.max(t, 1e-4), DUR), false); }
function planoEm(t) {
  let k = 0;
  for (let i = 0; i < PLANOS.length; i++) if (t >= PLANOS[i].ini) k = i; else break;
  return k;
}
function falanteEm(t) {
  for (const c of D.cenas) if (t >= c.ini && t < c.ini + c.dur) return c.quem || NARRADOR;
  return null;
}
const corFundo = new THREE.Color();
function montar(t) {
  avaliar(Math.max(0, t - .05)); for (const p of PESS) Object.assign(p.A, p.P);
  avaliar(t);
  const k = planoEm(t), pl = PLANOS[k], cen = CEN[pl.cenario];
  for (const nome in CEN) CEN[nome].grupo.visible = nome === pl.cenario;
  PLANOS.forEach((p, i) => { if (p.objetosG) p.objetosG.visible = i === k; });
  if (EFEITO) {
    EFEITO.grupo.visible = EFEITO.plano === k;
    if (EFEITO.grupo.visible) {
      try { EFEITO.atualizar(t); }
      catch (e) { info.erros.push(`efeito: ${e.message || e}`); EFEITO.grupo.visible = false; EFEITO = null; }
    }
  }
  renderer.toneMappingExposure = cen.luz.exposicao;
  scene.environment = cen.ambiente; scene.environmentIntensity = cen.luz.ambiente;
  scene.background = corFundo.set(cen.luz.fundo);
  scene.fog = cen.neblina || null;
  if (brilho) brilho.threshold = cen.luz.bloom;
  cen.atualizar(t);
  // câmera
  const dist = Math.exp(C.ld);
  let ax = C.x;
  if (pl.segue && POR_ID[pl.alvo] && pl.lugares[pl.alvo]) ax += .6 * (cen.palco.centro.x + POR_ID[pl.alvo].L.x - pl.lugares[pl.alvo].x);
  camera.position.set(ax + dist * Math.sin(C.ang) * Math.cos(C.el), C.y + dist * Math.sin(C.el), C.z + dist * Math.cos(C.ang) * Math.cos(C.el));
  const lim = cen.palco.limite;
  if (lim) camera.position.set(clamp(camera.position.x, lim.x0, lim.x1), clamp(camera.position.y, lim.y0, lim.y1),
                               clamp(camera.position.z, lim.z0, lim.z1));
  camera.lookAt(ax, C.y, C.z); camera.rotateY(C.yaw); camera.rotateZ(C.roll);
  camera.updateMatrixWorld();
  for (const o of pl.objetosLista || []) {
    if (o.peca.cartaz) o.obj.rotation.y = Math.atan2(camera.position.x - o.obj.position.x, camera.position.z - o.obj.position.z);
    if (o.dados.gira && o.peca.gira !== undefined) {
      const alvo = o.peca.gira || o.obj, ang = t * o.dados.gira * Math.PI * 2;
      if (o.peca.eixo === "z") alvo.rotation.z = ang; else alvo.rotation.y = ang;
    } else if (o.dados.gira) o.obj.rotation.y = t * o.dados.gira * Math.PI * 2;
  }
  // personagens
  const quem = falanteEm(t), direita = V(1, 0, 0).applyQuaternion(camera.quaternion);
  const fal = POR_ID[quem] && POR_ID[quem].L.vis > .5 && pl.presentesIds.includes(quem) ? POR_ID[quem] : null;
  for (const p of PESS) {
    const vis = p.L.vis > .5 && pl.presentesIds.includes(p.id);
    p.g.visible = vis;
    if (!vis) { p.ultimo = null; continue; }
    p.g.position.set(cen.palco.centro.x + p.L.x, cen.palco.centro.y, cen.palco.centro.z + p.L.z);
    p.g.rotation.y = Math.atan2(camera.position.x - p.g.position.x, camera.position.z - p.g.position.z);
    let olhar = 0;
    if (fal && fal !== p) olhar = Math.sign(fal.g.position.clone().sub(p.g.position).dot(direita)) || 0;
    p.ultimo = p.b.desenhar(poseFinal(p, t, olhar));
    p.tex.needsUpdate = true;
    p.mat.color.setScalar(cen.luz.personagem ?? 1);
  }
}

function quadro(t) {
  t = clamp(t, 0, DUR);
  const b = BORRA.find(([a, z]) => t > a && t < z), n = b ? b[2] : 1, obt = 1 / FPS;
  acum.instantes = n === 1 ? [t] : Array.from({ length: n }, (_, i) => t - obt * (1 - i / (n - 1)));
  composer.render();
  montar(t);
  painel(t);
  return true;
}

// caixa de cada personagem visível na tela, em pixels do vídeo [x0, y0, x1, y1] (a conferência acusa quem fala fora)
// caixas na tela, em pixels: do corpo inteiro (padrão) ou só da cabeça (parte "rosto": cabelo incluído)
function caixas(t, parte) {
  if (t !== undefined) montar(clamp(t, 0, DUR));
  const saida = {};
  for (const p of PESS) {
    if (!p.g.visible || !p.ultimo) continue;
    p.m.updateMatrixWorld();
    const [rx, ry, rr] = p.ultimo.rosto;
    const [x0, y0, x1, y1] = parte === "rosto" ? [rx - rr * 1.1, ry - rr * 1.35, rx + rr * 1.1, ry + rr] : p.ultimo.caixa;
    const xs = [], ys = [];
    for (const [x, y] of [[x0, y0], [x1, y0], [x0, y1], [x1, y1]]) {
      const v = p.m.localToWorld(V(x * p.k, -y * p.k, 0)).project(camera);
      xs.push((v.x + 1) / 2 * W); ys.push((1 - v.y) / 2 * H);
    }
    saida[p.id] = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)].map(v => Math.round(v));
  }
  return saida;
}

function catalogo() {
  return { cenarios: Object.keys(CENARIOS), cameras: Object.keys(CAMERAS), gestos: Object.keys(GESTOS),
           expressoes: Object.keys(EXPRESSOES), piadas: Object.keys(PIADAS), pecas: Object.keys(PECAS) };
}

// ------------------------------------------------------------------------------------------------ iniciar
function ambiente(cima, baixo) {
  const c = document.createElement("canvas"); c.width = 64; c.height = 32;
  const g = c.getContext("2d"), gr = g.createLinearGradient(0, 0, 0, 32);
  gr.addColorStop(0, "#" + new THREE.Color(cima).getHexString()); gr.addColorStop(1, "#" + new THREE.Color(baixo).getHexString());
  g.fillStyle = gr; g.fillRect(0, 0, 64, 32);
  const t = new THREE.CanvasTexture(c); t.mapping = THREE.EquirectangularReflectionMapping; t.colorSpace = THREE.SRGBColorSpace;
  const env = pmrem.fromEquirectangular(t).texture; t.dispose();
  return env;
}

async function iniciar(dados) {
  D = dados; W = D.largura; H = D.altura; DUR = Math.max(.1, D.duracao); FPS = D.fps || 30;
  const q = D.qualidade || {}, esc = q.escala || 1, w = Math.round(W * esc), h = Math.round(H * esc);
  FOV = W < H ? 36 : 30; TAN = Math.tan(FOV * Math.PI / 360);
  document.documentElement.style.setProperty("--largura", W + "px");
  document.documentElement.style.setProperty("--altura", H + "px");
  renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(1); renderer.setSize(w, h, false);
  renderer.domElement.style.width = W + "px"; renderer.domElement.style.height = H + "px";
  renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  $("palco").appendChild(renderer.domElement);
  scene = new THREE.Scene();
  camera = new THREE.PerspectiveCamera(FOV, W / H, .05, 600);
  pmrem = new THREE.PMREMGenerator(renderer);
  const ap = D.aparencia || {};
  const ctx = { THREE, util, ap, sombra: q.sombra || 2048, ambiente };
  CTX = ctx;
  PLANOS = (D.planos || []).map(p => ({ ...p }));
  for (const p of PLANOS) if (!CENARIOS[p.cenario]) { info.erros.push(`cenário desconhecido: ${p.cenario}`); p.cenario = "sala"; }
  if (!PLANOS.length) PLANOS = [{ cena: 0, ini: 0, fim: DUR, cenario: "sala", camera: { tipo: "geral" } }];
  for (const nome of new Set(PLANOS.map(p => p.cenario))) {
    const c = CENARIOS[nome].criar(ctx);
    c.grupo.visible = false; scene.add(c.grupo);
    if (c.luz.neblina) c.neblina = new THREE.FogExp2(c.luz.neblina.cor, c.luz.neblina.densidade);
    CEN[nome] = c;
  }
  const texSombra = util.texRadial(THREE, [[0, "rgba(0,0,0,.55)"], [.6, "rgba(0,0,0,.25)"], [1, "rgba(0,0,0,0)"]]);
  for (const [id, p] of Object.entries(D.personagens || {})) {
    if (id === NARRADOR || !p || !p.aparencia) continue;
    const x = personagem(id, p, texSombra); PESS.push(x); POR_ID[id] = x;
  }
  // fala: boca, aceno nas palavras longas, piscadas com semente
  const porQuem = {};
  for (const c of D.cenas || []) for (const p of c.palavras || []) (porQuem[c.quem || NARRADOR] ||= []).push(p);
  for (const p of PESS) {
    const ps = (porQuem[p.id] || []).slice().sort((a, b) => a.inicio - b.inicio);
    BOCA[p.id] = chavesBoca(ps);
    ENFASE[p.id] = ps.filter(x => x.fim - x.inicio > .36).map(x => x.inicio);
    PISCA[p.id] = piscadas((D.semente || 1) * 7919 + hash(p.id) % 7919);
  }
  for (const c of D.cenas || []) {
    const ps = c.palavras || [];
    if (ps.length && POR_ID[c.quem]) (TRECHOS[c.quem] ||= []).push([ps[0].inicio - .06, ps[ps.length - 1].fim + .08]);
  }
  // timeline: câmera, lugares, ações; depois a varredura que grava os valores de partida
  tl = gsap.timeline({ paused: true, defaults: { lazy: false } });
  const T = { to: (a, v, p) => tl.to(a, v, Math.max(0, p)), set: (a, v, p) => tl.set(a, v, Math.max(0, p)) };
  BORRA = [];
  await montarObjetos();
  montarPlanos(T);
  montarAcoes(T);
  await montarEfeito();
  tl.set({}, {}, DUR);
  for (let s = 0; s <= DUR; s += 1 / 60) tl.seek(s, false);
  tl.seek(DUR, false); tl.seek(0, false);
  montarLegenda();
  // capa (o quadro 0 vira a capa do Reel) e estilo da legenda
  $("capa-titulo").textContent = D.capa || D.titulo || "";
  const leg = $("legenda");
  leg.style.fontSize = Math.round(Math.min(W, H) * .087) + "px";
  leg.style.top = W < H ? "61%" : "76%";
  if (ap.legenda_fonte) leg.style.fontFamily = `"${String(ap.legenda_fonte).replace(/"/g, "")}", "Arial Black", Arial, sans-serif`;
  $("capa").style.setProperty("--marca", ap.cor_marca || "#ffd84a");
  // pós: desfoque de movimento, brilho e saída
  composer = new EffectComposer(renderer);
  composer.setPixelRatio(1); composer.setSize(w, h);
  acum = new Acumulado(w, h); composer.addPass(acum);
  brilho = null;
  if (q.bloom !== false) { brilho = new UnrealBloomPass(new THREE.Vector2(w / 2, h / 2), .26, .5, 1.1); composer.addPass(brilho); }
  composer.addPass(new OutputPass());
  quadro(0);
  return { planos: PLANOS.length, personagens: PESS.map(p => p.id), erros: info.erros.slice() };
}

window.__bonecos = { iniciar, quadro, catalogo, caixas, info };
window.__pronto = true;
