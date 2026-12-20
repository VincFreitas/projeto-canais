// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Boneco 2D articulado, redesenhado num canvas a cada quadro (traço próprio do projeto, nada de outra obra).
// Esqueleto: quadril > tronco > pescoço > cabeça; ombro > cotovelo > mão e quadril > joelho > pé por IK de dois ossos.
// Braços e pernas são "mangueira": uma curva que passa pela junta, então todo gesto sai em arco, nunca quebrado.
// A aparência vem das medidas do personagem (altura, corpo, cabeça, cabelo, pele, roupa, acessório e detalhe).
// Coordenadas de desenho: chão em y = 0, para cima é negativo, centro do corpo em x = 0.
import { semente, hash, tom, clamp, lerp } from "./util.js";

export const LARG = 680, ALT = 920, CHAO = 895, ESCALA = 1.25;
const TINTA = "#111", TRACO = 9;

export const PADRAO = {
  x: 0, quadril: 0, pulo: 0, agacha: 0, senta: 0, estica: 1, inclina: 0, ombro: 0,
  cabAng: 0, cabX: 0, cabY: 0, vira: 0,
  olharX: 0, olharY: 0, palpebra: 0, olhoAbre: 1, sobr: 0, sobrAng: 0,
  abre: 0, largo: .5, redondo: 0, sorriso: .25,
  maoDx: 80, maoDy: -272, maoEx: -80, maoEy: -272, dedoD: 0, dedoE: 0,
  peDx: 32, peDy: 0, peEx: -32, peEy: 0,
  fuligem: 0, arrepio: 0, controle: 0, balanco: 0, cabeloAng: 0, t: 0, luz: 1, medo: 0,
};

// medidas do desenho a partir da aparência (faixas conferidas no Python: altura .8-1.25, corpo .7-1.4, cabeça .8-1.3)
export function medidas(ap = {}) {
  const c = ap.cabeca ?? 1, k = ap.corpo ?? 1, roupa = ap.roupa || "#1f8a7a";
  return {
    pele: ap.pele || "#e0ac7e", cabelo: ap.cor_cabelo || "#2d1b12", roupa, roupa2: ap.roupa2 || tom(roupa, -.22),
    calca: ap.calca || "#26324a", sapato: ap.sapato || "#26262a",
    manga: ap.acessorio === "jaleco" ? 1 : ap.manga === "curta" ? .42 : 1,
    tipoCabelo: ap.cabelo || "curto", acessorio: ap.acessorio || "", detalhe: ap.detalhe || "", sardas: !!ap.sardas,
    pesc: 96 + 10 * (c - 1), rx: 80 * c * (.93 + .1 * k), ry: 104 * c * (1.08 - .08 * k),
    olhoY: -4 * c, olhoDx: 36 * c, bocaY: 58 * c, sobrY: -42 * c, olhoR: 18.5 * c,
    larguraOmbro: 60 * k, quadrilL: 25 * k, perna: 42 * (.85 + .15 * k),
  };
}

function ik(sx, sy, tx, ty, l1, l2, fora) {
  let dx = tx - sx, dy = ty - sy, d = Math.hypot(dx, dy);
  const max = l1 + l2 - .5;
  if (d > max) { dx *= max / d; dy *= max / d; d = max; }
  if (d < 1) d = 1;
  const a = Math.atan2(dy, dx), b = Math.acos(clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1));
  const c1 = [sx + Math.cos(a + b) * l1, sy + Math.sin(a + b) * l1], c2 = [sx + Math.cos(a - b) * l1, sy + Math.sin(a - b) * l1];
  const junta = (c1[0] - c2[0]) * fora > 0 ? c1 : c2;
  return { jx: junta[0], jy: junta[1], fx: sx + dx, fy: sy + dy };
}

export function criarBoneco(id, ap = {}) {
  const T = medidas(ap), SEM = hash(id) % 997;
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(LARG * ESCALA); canvas.height = Math.round(ALT * ESCALA);
  const g = canvas.getContext("2d");
  const sobrCor = tom(T.cabelo, -.35), nariz = tom(T.pele, -.35);

  const contorno = (path, cor, largura = TRACO) => { g.lineWidth = largura; g.strokeStyle = cor; g.stroke(path); };
  function sombrear(path, luz, alfa = .17, dist = 15) {
    g.save(); g.clip(path);
    const p2 = new Path2D(); p2.rect(-3000, -3000, 6000, 6000);
    p2.addPath(path, new DOMMatrix().translate(luz * dist, -dist * .55));
    g.fillStyle = `rgba(30,12,48,${alfa})`; g.fill(p2, "evenodd"); g.restore();
  }
  function forma(path, cor, luz, sombra = true) {
    g.fillStyle = cor; g.fill(path);
    if (sombra) sombrear(path, luz);
    contorno(path, TINTA);
  }
  // mangueira: curva quadrática que passa pela junta; "parte" pinta só o começo (manga curta)
  function mangueira(s, j, f, largura, cor, cor2, parte) {
    const cx = 2 * j[0] - (s[0] + f[0]) / 2, cy = 2 * j[1] - (s[1] + f[1]) / 2;
    const curva = (w, c, ate = 1) => {
      g.beginPath(); g.moveTo(s[0], s[1]);
      if (ate >= 1) g.quadraticCurveTo(cx, cy, f[0], f[1]);
      else {
        const p01 = [lerp(s[0], cx, ate), lerp(s[1], cy, ate)], p12 = [lerp(cx, f[0], ate), lerp(cy, f[1], ate)];
        g.quadraticCurveTo(p01[0], p01[1], lerp(p01[0], p12[0], ate), lerp(p01[1], p12[1], ate));
      }
      g.lineWidth = w; g.strokeStyle = c; g.stroke();
    };
    curva(largura + TRACO * 1.25, TINTA);
    curva(largura, cor2 || cor);
    if (cor2) curva(largura, cor, parte);
    return Math.atan2(f[1] - cy, f[0] - cx);
  }
  function mao(x, y, ang, dedo, controle) {
    if (dedo > .03) {
      const L = 16 + 24 * dedo;
      g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(ang) * (18 + L), y + Math.sin(ang) * (18 + L));
      g.lineWidth = 12 + TRACO; g.strokeStyle = TINTA; g.stroke(); g.lineWidth = 12; g.strokeStyle = T.pele; g.stroke();
    }
    const p = new Path2D(); p.arc(x, y, 19, 0, 7); forma(p, T.pele, 0, false);
    const pol = new Path2D(); pol.arc(x + Math.cos(ang - 1.2) * 16, y + Math.sin(ang - 1.2) * 16, 7.5, 0, 7);
    g.fillStyle = T.pele; g.fill(pol); contorno(pol, TINTA, 6);
    if (controle > .5) {   // controle com botão vermelho (segurar objeto pequeno)
      g.save(); g.translate(x, y); g.rotate(ang + Math.PI / 2);
      const r = new Path2D(); r.roundRect(-13, -34, 26, 44, 5); forma(r, "#3b3f46", 0, false);
      const b = new Path2D(); b.arc(0, -22, 6, 0, 7); g.fillStyle = "#ff3b30"; g.fill(b); contorno(b, TINTA, 4);
      g.restore();
    }
  }
  function sapato(x, y, lado) {
    const p = new Path2D();
    p.moveTo(x - 20 * lado, y + 2); p.lineTo(x + 42 * lado, y + 2);
    p.quadraticCurveTo(x + 44 * lado, y - 18, x + 18 * lado, y - 22); p.lineTo(x - 12 * lado, y - 24);
    p.quadraticCurveTo(x - 24 * lado, y - 20, x - 20 * lado, y + 2); p.closePath();
    forma(p, T.sapato, 0, false);
  }
  function olho(cx, cy, rx, ry, P) {
    if (P.palpebra > .9) {
      g.beginPath(); g.moveTo(cx - rx - 2, cy + 2); g.quadraticCurveTo(cx, cy + 13, cx + rx + 2, cy + 2);
      g.lineWidth = 8; g.strokeStyle = TINTA; g.stroke(); return;
    }
    const e = new Path2D(); e.ellipse(cx, cy, rx, Math.max(2, ry), 0, 0, 7);
    g.fillStyle = "#fff"; g.fill(e);
    g.save(); g.clip(e);
    const px = cx + P.olharX * rx * .45, py = cy + P.olharY * ry * .42 + 2;
    g.fillStyle = TINTA; g.beginPath(); g.arc(px, py, Math.max(4, 9.5 - (P.olhoAbre - 1) * 4), 0, 7); g.fill();
    g.fillStyle = "#fff"; g.beginPath(); g.arc(px + 3, py - 3.5, 2.6, 0, 7); g.fill();
    if (P.palpebra > .02) {   // pálpebra desce como cortina, com a borda curva
      const y = cy - ry + 2 * ry * P.palpebra;
      g.fillStyle = T.pele;
      g.beginPath(); g.moveTo(cx - rx - 4, cy - ry - 4); g.lineTo(cx + rx + 4, cy - ry - 4); g.lineTo(cx + rx + 4, y);
      g.quadraticCurveTo(cx, y + 7, cx - rx - 4, y); g.closePath(); g.fill();
      g.beginPath(); g.moveTo(cx - rx - 4, y); g.quadraticCurveTo(cx, y + 7, cx + rx + 4, y);
      g.lineWidth = 6; g.strokeStyle = TINTA; g.stroke();
    }
    g.restore();
    contorno(e, TINTA, 7);
  }
  function sobrancelha(cx, cy, lado, P) {
    const yi = cy - P.sobr * 13 - P.sobrAng * 11, yo = cy - P.sobr * 13 + P.sobrAng * 5;
    const xi = cx - lado * 17, xo = cx + lado * 21;
    g.beginPath(); g.moveTo(xi, yi); g.quadraticCurveTo((xi + xo) / 2, Math.min(yi, yo) - 8, xo, yo);
    g.lineWidth = 9; g.strokeStyle = sobrCor; g.stroke();
  }
  function boca(cx, cy, P) {
    const w = 23 + P.largo * 19 - P.redondo * 11;
    const h = P.abre * (44 - 10 * P.largo) + P.redondo * P.abre * 8;
    const canto = -P.sorriso * 11;
    if (h < 4.5) {
      g.beginPath(); g.moveTo(cx - w, cy + canto); g.quadraticCurveTo(cx, cy + 8 + 10 * P.sorriso, cx + w, cy + canto);
      g.lineWidth = 8; g.strokeStyle = TINTA; g.stroke(); return;
    }
    const m = .55 + .25 * P.redondo, cima = h * (.12 + .42 * P.redondo) + 2;
    const p = new Path2D();
    p.moveTo(cx - w, cy + canto);
    p.bezierCurveTo(cx - w * m, cy - cima, cx + w * m, cy - cima, cx + w, cy + canto);
    p.bezierCurveTo(cx + w * m, cy + h, cx - w * m, cy + h, cx - w, cy + canto);
    p.closePath();
    g.fillStyle = "#5a1414"; g.fill(p);
    g.save(); g.clip(p);
    if (P.redondo < .6 && h > 12) { g.fillStyle = "#fff"; g.fillRect(cx - w, cy - cima - 4, 2 * w, Math.min(12, h * .3) + 4); }
    g.fillStyle = "#e8737a"; g.beginPath(); g.ellipse(cx, cy + h * .78, w * .55, h * .32, 0, 0, 7); g.fill();
    g.restore();
    contorno(p, TINTA, 8);
  }
  function fuligemRosto(path, P, fx = 0) {     // fuligem de desenho animado: manchas, com os olhos limpos
    if (P.fuligem < .02) return;
    const furos = new Path2D(); furos.rect(-220, -220, 440, 440);
    for (const s of [-1, 1]) furos.ellipse(s * T.olhoDx + fx, T.olhoY + 2, 33, 31 * P.olhoAbre, 0, 0, 7);
    g.save(); g.clip(path); g.clip(furos, "evenodd");
    g.fillStyle = `rgba(70,60,52,${.62 * P.fuligem})`; g.fillRect(-220, -220, 440, 440);
    const r = semente(31 + SEM);
    for (let i = 0; i < 14; i++) {
      g.fillStyle = `rgba(28,22,18,${.38 * P.fuligem})`;
      g.beginPath(); g.ellipse((r() - .5) * 150, (r() - .5) * 190, 10 + r() * 20, 7 + r() * 14, r() * 3, 0, 7); g.fill();
    }
    g.restore();
  }
  function fumacinha(P, topo) {
    if (P.fuligem < .02) return;
    for (let i = 0; i < 4; i++) {
      const k = ((P.t * .55 + i / 4) % 1);
      g.fillStyle = `rgba(120,116,112,${.55 * (1 - k) * P.fuligem})`;
      g.beginPath(); g.arc(Math.sin(k * 6 + i) * 18 + (i - 1.5) * 22, topo - k * 110, 12 + k * 26, 0, 7); g.fill();
    }
  }

  // ---------------- cabelos ----------------
  const corCabelo = P => P.fuligem > .5 ? tom(T.cabelo, -.45) : T.cabelo;
  function cabeloAtras(P, sh) {                       // parte de trás (cabelo longo, coque)
    const rx = T.rx, ry = T.ry;
    if (T.tipoCabelo === "longo") {
      const p = new Path2D();
      p.moveTo(-rx - 14 + sh, -ry * .2);
      p.quadraticCurveTo(-rx - 30 + sh, ry * 1.1 + P.cabeloAng * 30, -rx * .4 + sh, ry * 1.25);
      p.lineTo(rx * .4 + sh, ry * 1.25);
      p.quadraticCurveTo(rx + 30 + sh, ry * 1.1 - P.cabeloAng * 30, rx + 14 + sh, -ry * .2);
      p.quadraticCurveTo(sh, -ry * 1.5, -rx - 14 + sh, -ry * .2); p.closePath();
      forma(p, corCabelo(P), P.luz);
    } else if (T.tipoCabelo === "coque") {
      const b = new Path2D(); b.arc(sh * 1.3, -ry - 30 - P.arrepio * 14, 36 * (T.ry / 104), 0, 7);
      forma(b, corCabelo(P), P.luz);
    }
  }
  function cabeloFrente(P, sh) {
    const rx = T.rx, ry = T.ry, tipo = T.tipoCabelo, cor = corCabelo(P);
    if (tipo === "careca") {
      for (const s of [-1, 1]) {
        const p = new Path2D(); p.ellipse(s * (rx - 6) + sh, -ry * .15, 16, 30, 0, 0, 7); forma(p, cor, 0, false);
      }
      return;
    }
    if (tipo === "cacheado") {
      const k = rx / 88;
      for (const [x, y] of [[-82, -42], [-62, -92], [-12, -114], [44, -102], [86, -52], [92, 6], [-90, 12]]) {
        const c = new Path2D(); c.arc(x * k + sh, y * (ry / 98) + (Math.abs(y) > 80 ? -P.arrepio * 12 : 0), (38 + P.arrepio * 6) * k, 0, 7);
        g.fillStyle = cor; g.fill(c); contorno(c, TINTA);
      }
      return;
    }
    if (tipo === "espetado") {
      const kx = rx / 78, ky = ry / 110;
      const pontas = [[-66, -98], [-22, -122], [26, -128], [72, -100]];
      const vales = [[-76, -40], [-40, -70], [0, -78], [40, -74], [66, -36]];
      const c = new Path2D();
      c.moveTo(vales[0][0] * kx + sh, vales[0][1] * ky);
      pontas.forEach(([x, y], i) => {
        const k = 1 + P.arrepio * (.35 + .2 * (i % 2));
        const ang = P.cabeloAng * (1 + i * .25) + P.arrepio * (i - 1.5) * .18;
        const bx = (vales[i][0] + vales[i + 1][0]) / 2, by = (vales[i][1] + vales[i + 1][1]) / 2;
        const vx = (x - bx) * k, vy = (y - by) * k;
        c.lineTo((bx + vx * Math.cos(ang) - vy * Math.sin(ang)) * kx + sh, (by + vx * Math.sin(ang) + vy * Math.cos(ang)) * ky);
        c.lineTo(vales[i + 1][0] * kx + sh, vales[i + 1][1] * ky);
      });
      c.quadraticCurveTo(-4 * kx + sh, -74 * ky, vales[0][0] * kx + sh, vales[0][1] * ky); c.closePath();
      forma(c, cor, P.luz);
      return;
    }
    // curto, longo e coque: calota com franja; o arrepio levanta a franja
    const p = new Path2D(), a = P.arrepio * 18;
    p.moveTo(-rx - 6 + sh, -ry * .05);
    p.quadraticCurveTo(-rx - 8 + sh, -ry * 1.12 - a, sh, -ry * 1.14 - a);
    p.quadraticCurveTo(rx + 8 + sh, -ry * 1.12 - a, rx + 6 + sh, -ry * .05);
    p.quadraticCurveTo(rx * .7 + sh, -ry * .55, rx * .25 + sh, -ry * .62 - a * .3);
    p.quadraticCurveTo(-rx * .1 + sh, -ry * .45, -rx * .45 + sh, -ry * .6 - a * .3);
    p.quadraticCurveTo(-rx * .8 + sh, -ry * .5, -rx - 6 + sh, -ry * .05);
    p.closePath();
    forma(p, cor, P.luz);
  }
  function acessorioCabeca(P, sh, fx) {
    const rx = T.rx, ry = T.ry;
    if (T.acessorio === "oculos") {
      const r = T.olhoR + 6.5;
      g.beginPath();
      for (const s of [-1, 1]) { g.moveTo(s * T.olhoDx + fx + r, T.olhoY); g.arc(s * T.olhoDx + fx, T.olhoY, r, 0, 7); }
      g.moveTo(-T.olhoDx + fx + r, T.olhoY - 2); g.lineTo(T.olhoDx + fx - r, T.olhoY - 2);
      g.lineWidth = 7; g.strokeStyle = TINTA; g.stroke();
    } else if (T.acessorio === "capacete") {
      const cor = "#f2c94c", p = new Path2D();
      p.moveTo(-rx - 8 + sh, -ry * .55); p.quadraticCurveTo(-rx + sh, -ry * 1.45, sh, -ry * 1.42);
      p.quadraticCurveTo(rx + sh, -ry * 1.45, rx + 8 + sh, -ry * .55); p.closePath();
      forma(p, cor, P.luz);
      const aba = new Path2D(); aba.roundRect(-rx - 26 + sh, -ry * .62, 2 * rx + 52, 18, 9); forma(aba, tom(cor, -.12), 0, false);
      g.beginPath(); g.moveTo(sh, -ry * 1.4); g.lineTo(sh, -ry * .62); g.lineWidth = 7; g.strokeStyle = tom(cor, -.25); g.stroke();
    } else if (T.acessorio === "chapeu") {
      const cor = tom(T.roupa2, -.35), aba = new Path2D();
      aba.ellipse(sh, -ry * .78, rx + 42, 17, 0, 0, 7); forma(aba, cor, 0, false);
      const copa = new Path2D(); copa.moveTo(-rx * .72 + sh, -ry * .8); copa.lineTo(-rx * .6 + sh, -ry * 1.42);
      copa.quadraticCurveTo(sh, -ry * 1.55, rx * .6 + sh, -ry * 1.42); copa.lineTo(rx * .72 + sh, -ry * .8); copa.closePath();
      forma(copa, cor, P.luz);
      g.fillStyle = T.roupa; g.fillRect(-rx * .7 + sh, -ry * .98, rx * 1.4, 14);
    }
  }
  function cabeca(P) {
    const sh = -P.vira * 7, fx = P.vira * 16;
    cabeloAtras(P, sh);
    if (T.tipoCabelo !== "cacheado" && T.tipoCabelo !== "longo") {     // orelhas
      for (const s of [-1, 1]) {
        const o = new Path2D(); o.ellipse(s * (T.rx - 1) + sh * (s === Math.sign(P.vira || 1) ? 1.6 : .4), 8, 12 - Math.abs(P.vira) * 3, 22, 0, 0, 7);
        forma(o, T.pele, 0, false);
      }
    }
    const rosto = new Path2D(); rosto.ellipse(0, 0, T.rx, T.ry, 0, 0, 7);
    forma(rosto, T.pele, P.luz);
    fuligemRosto(rosto, P, fx);
    cabeloFrente(P, sh);
    if (T.sardas && P.fuligem < .5) {
      const r = semente(9 + SEM);
      g.fillStyle = tom(T.pele, -.3);
      for (let i = 0; i < 7; i++) { g.beginPath(); g.arc(fx + (r() < .5 ? -1 : 1) * (26 + r() * 22), T.bocaY * .62 + r() * 16, 3.6, 0, 7); g.fill(); }
    }
    const ry = (T.olhoR + 3) * P.olhoAbre;
    for (const s of [-1, 1]) olho(s * T.olhoDx + fx, T.olhoY, T.olhoR, ry, P);
    for (const s of [-1, 1]) sobrancelha(s * T.olhoDx + fx, T.sobrY, s, P);
    acessorioCabeca(P, sh, fx);
    const ny = T.bocaY * .42;
    g.beginPath(); g.moveTo(fx * 1.25 - 3, ny - 12); g.quadraticCurveTo(fx * 1.25 + 10 + P.vira * 4, ny, fx * 1.25 - 1, ny + 5);
    g.lineWidth = 6; g.strokeStyle = nariz; g.stroke();
    boca(fx * 1.12, T.bocaY, P);
    fumacinha(P, -T.ry - 50);
  }

  function tronco(P) {
    const L = T.larguraOmbro + 4, ob = -P.ombro * 8;
    const p = new Path2D();
    p.moveTo(-L + 18, -228 + ob); p.quadraticCurveTo(-L - 6, -226 + ob, -L - 4, -200 + ob);
    p.lineTo(-L + 6, 14); p.lineTo(L - 6, 14); p.lineTo(L + 4, -200 + ob);
    p.quadraticCurveTo(L + 6, -226 + ob, L - 18, -228 + ob); p.closePath();
    forma(p, T.roupa, P.luz);
    if (T.acessorio === "jaleco") {             // jaleco aberto por cima da roupa
      for (const s of [-1, 1]) {
        const j = new Path2D();
        j.moveTo(s * (L - 18), -228 + ob); j.quadraticCurveTo(s * (L + 6), -226 + ob, s * (L + 6), -200 + ob);
        j.lineTo(s * (L + 4), 60); j.lineTo(s * 18, 60); j.lineTo(s * 22, -120); j.lineTo(s * 12, -222 + ob); j.closePath();
        forma(j, "#f4f4f2", P.luz);
      }
      const bolso = new Path2D(); bolso.roundRect(-L + 6, -150, 30, 30, 4); contorno(bolso, TINTA, 5);
    }
    g.save(); g.clip(p);
    if (T.detalhe === "cracha" && T.acessorio !== "jaleco") {
      g.fillStyle = tom(T.roupa, .45); g.fillRect(-120, -40, 240, 17);
      g.strokeStyle = TINTA; g.lineWidth = 5; g.strokeRect(-120, -40, 240, 17);
      g.beginPath(); g.moveTo(0, -222); g.lineTo(0, 12); g.lineWidth = 6; g.strokeStyle = T.roupa2; g.stroke();
    }
    g.restore();
    if (T.detalhe === "cracha") {           // crachá pendurado: balança com o tronco (ação sobreposta)
      g.save(); g.translate(14, -214); g.rotate(P.balanco);
      g.beginPath(); g.moveTo(-10, 0); g.lineTo(-4, 92); g.moveTo(10, 0); g.lineTo(4, 92);
      g.lineWidth = 4; g.strokeStyle = "#d64545"; g.stroke();
      const cr = new Path2D(); cr.roundRect(-20, 88, 40, 52, 6); forma(cr, "#fff", 0, false);
      g.fillStyle = T.roupa2; g.fillRect(-12, 98, 24, 10); g.restore();
    } else if (T.detalhe === "gravata") {   // gravata: nó fixo, lâmina balança
      g.beginPath(); g.moveTo(-34, -226 + ob); g.lineTo(0, -192); g.lineTo(34, -226 + ob);
      g.lineWidth = 7; g.strokeStyle = TINTA; g.stroke();
      g.save(); g.translate(0, -196); g.rotate(P.balanco * 1.4);
      const gr = new Path2D(); gr.moveTo(-9, 0); gr.lineTo(9, 0); gr.lineTo(15, 100); gr.lineTo(0, 120); gr.lineTo(-15, 100); gr.closePath();
      forma(gr, "#d64545", 0, false); g.restore();
      const no = new Path2D(); no.roundRect(-12, -206, 24, 18, 5); forma(no, "#b83333", 0, false);
    } else if (T.acessorio !== "jaleco") {
      g.beginPath(); g.moveTo(-28, -226 + ob); g.quadraticCurveTo(0, -196, 28, -226 + ob);
      g.lineWidth = 7; g.strokeStyle = TINTA; g.stroke();
    }
  }

  // desenha a pose e devolve a caixa do corpo em unidades de desenho [x0, y0, x1, y1] (y para cima é negativo)
  function desenhar(P) {
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, canvas.width, canvas.height);
    g.setTransform(ESCALA, 0, 0, ESCALA, LARG / 2 * ESCALA, CHAO * ESCALA);
    g.lineJoin = "round"; g.lineCap = "round";
    const sy = P.estica, sx = 1 / Math.sqrt(sy);
    g.translate(P.x, -P.pulo); g.scale(sx, sy);
    const H = [P.quadril, -250 + P.agacha * 62 + P.senta * 170];
    const ci = Math.cos(P.inclina), si = Math.sin(P.inclina);
    const noTronco = (x, y) => [H[0] + x * ci - y * si, H[1] + x * si + y * ci];
    const pontos = [];
    for (const [lado, px, py] of [[-1, P.peEx, P.peEy], [1, P.peDx, P.peDy]]) {
      const q = [H[0] + lado * T.quadrilL, H[1]];
      const r = ik(q[0], q[1], px + lado * P.senta * 60, py - 24, 115, 115, lado);
      mangueira(q, [r.jx, r.jy], [r.fx, r.fy], T.perna, T.calca);
      sapato(r.fx, r.fy + 24, lado);
      pontos.push([r.fx - 30, r.fy + 24], [r.fx + 30, r.fy + 24], [r.jx, r.jy]);
    }
    g.save(); g.translate(H[0], H[1]); g.rotate(P.inclina);
    const pesc = new Path2D(); pesc.rect(-19, -256, 38, 46); forma(pesc, T.pele, 0, false);
    tronco(P);
    g.translate(0, -232); g.rotate(P.cabAng); g.translate(P.cabX, -T.pesc + P.cabY);
    cabeca(P);
    g.restore();
    const topoCab = noTronco(P.cabX, -232 - T.pesc + P.cabY - T.ry * 1.25 - 20);
    pontos.push(topoCab, noTronco(-T.rx - 14, -232 - T.pesc), noTronco(T.rx + 14, -232 - T.pesc));
    for (const [lado, mx, my, dedo] of [[-1, P.maoEx, P.maoEy, P.dedoE], [1, P.maoDx, P.maoDy, P.dedoD]]) {
      const s = noTronco(lado * T.larguraOmbro, -205 - P.ombro * 8);
      const alvo = noTronco(mx, my + 250);
      const r = ik(s[0], s[1], alvo[0], alvo[1], 96, 96, lado);
      const ang = mangueira(s, [r.jx, r.jy], [r.fx, r.fy], 30, T.pele, T.acessorio === "jaleco" ? "#f4f4f2" : T.roupa, T.manga);
      mao(r.fx, r.fy, ang, dedo, lado < 0 ? P.controle : 0);
      pontos.push([r.fx - 22, r.fy - 22], [r.fx + 22, r.fy + 22], s);
    }
    const xs = pontos.map(p => P.x + p[0] * sx), ys = pontos.map(p => -P.pulo + p[1] * sy);
    const rosto = noTronco(P.cabX, -232 - T.pesc + P.cabY);
    return { caixa: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)],
             rosto: [P.x + rosto[0] * sx, -P.pulo + rosto[1] * sy, T.ry * sy] };
  }
  return { canvas, desenhar, id };
}
