// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Cenário "laboratorio": bancada com vidraria, estante de frascos, quadro de fórmulas e luz fria de teto.
import { kit } from "./comum.js";

export function criar(ctx) {
  const { THREE, util, ap } = ctx, K = kit(ctx), { V, mat, bloco, caixa } = K;
  const acento = ap.cor_marca || "#20b2aa", grupo = new THREE.Group();
  const parede = K.textura(512, 512, 81, (g, w, h) => {
    g.fillStyle = "#e9eef0"; g.fillRect(0, 0, w, h);
    g.strokeStyle = "rgba(90,110,120,.25)"; g.lineWidth = 2;
    for (let x = 0; x <= w; x += 64) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.stroke(); }
    for (let y = 0; y <= h; y += 64) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }
    g.fillStyle = acento; g.fillRect(0, h * .62, w, 22);
  }, 3);
  const piso = K.textura(512, 512, 82, (g, w, h, r) => {
    g.fillStyle = "#b9c3c8"; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 900; i++) { g.fillStyle = `rgba(40,60,70,${r() * .06})`; g.fillRect(r() * w, r() * h, 3, 3); }
    g.strokeStyle = "rgba(60,80,90,.3)"; g.lineWidth = 3;
    for (let x = 0; x <= w; x += 128) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.stroke(); g.beginPath(); g.moveTo(0, x); g.lineTo(w, x); g.stroke(); }
  }, 4);
  grupo.add(K.sala({ largura: 14, altura: 4.6, fundo: 14, z: 2.5, parede, piso }));

  // bancada no fundo, com vidraria colorida (um pouco de brilho próprio)
  grupo.add(caixa(6.4, .92, .9, "#dfe6ea", 0, 0, -3.9));
  grupo.add(caixa(6.6, .06, 1, "#2f3a40", 0, .92, -3.9, { sombra: false }));
  const r = util.semente(83), cores = [acento, "#ff7a59", "#8bd450", "#ffd23f", "#7fb8ff"];
  for (let i = 0; i < 9; i++) {
    const x = -2.9 + i * .72 + (r() - .5) * .2, h = .22 + r() * .3, c = cores[i % cores.length];
    const vidro = bloco(new THREE.CylinderGeometry(.09 + r() * .05, .12, h, 24), mat("#dff6ff", { opacidade: .45, aspereza: .1 }), x, .98 + h / 2, -3.85);
    const liquido = bloco(new THREE.CylinderGeometry(.1, .11, h * .55, 24), mat(c, { emissivo: .55 }), x, .98 + h * .28, -3.85, { sombra: false });
    grupo.add(vidro, liquido);
  }
  // estante com frascos à direita
  grupo.add(caixa(1.6, 2.6, .45, "#8a9aa3", 4.6, 0, -4.2));
  for (let k = 0; k < 4; k++) {
    grupo.add(caixa(1.5, .04, .42, "#5c6b73", 4.6, .5 + k * .6, -4.15, { sombra: false }));
    for (let j = 0; j < 3; j++) grupo.add(caixa(.22, .28, .22, cores[(k + j) % cores.length], 4.1 + j * .5, .54 + k * .6, -4.1));
  }
  // quadro de fórmulas na parede do fundo
  const quadro = K.textura(512, 256, 84, (g, w, h) => {
    g.fillStyle = "#f8fbfb"; g.fillRect(0, 0, w, h); g.strokeStyle = "#2a3a44"; g.lineWidth = 3;
    g.font = "bold 34px Arial, sans-serif"; g.fillStyle = "#1f4f8f";
    g.fillText("E = m·c²", 34, 70); g.fillText("F = m·a", 300, 120); g.fillText("v = d / t", 60, 190);
    g.beginPath(); g.moveTo(260, 200); g.quadraticCurveTo(330, 140, 470, 210); g.stroke();
  });
  grupo.add(bloco(new THREE.PlaneGeometry(2.6, 1.3), new THREE.MeshStandardMaterial({ map: quadro, roughness: .5 }), -2.6, 2.4, -4.47, { sombra: false }));
  // luz fria de teto: painéis acesos (o brilho pega neles) e a luz que cai
  for (const x of [-3, 0, 3]) grupo.add(bloco(new THREE.BoxGeometry(1.8, .06, .6), mat("#ffffff", { emissivo: 3.2 }), x, 4.55, -.5, { sombra: false }));
  grupo.add(new THREE.HemisphereLight(0xeaf6ff, 0x5a6a70, 1.1));
  const teto = K.sol(0xf2fbff, 2.2, V(1.5, 9, 5), 8); grupo.add(teto, teto.target);
  const lado = new THREE.PointLight(new THREE.Color(acento), 4, 8, 1.6); lado.position.set(-4, 1.8, -2.6); grupo.add(lado);
  return {
    grupo, nome: "laboratorio",
    luz: { exposicao: .85, ambiente: .4, bloom: 1.1, neblina: null, fundo: 0x1d2428 },
    ambiente: ctx.ambiente(0xf2fbff, 0x63737a),
    palco: { centro: V(0, 0, 0), fundoZ: -4, frenteZ: 9, limite: { x0: -6.6, x1: 6.6, y0: .25, y1: 4.3, z0: -4.1, z1: 9.1 } },
    atualizar() {},
  };
}
