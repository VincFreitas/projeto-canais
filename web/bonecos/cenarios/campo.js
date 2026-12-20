// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Cenário "campo": gramado com morros, árvores, cerca e sol forte (ao ar livre o brilho só pega no sol).
import { kit } from "./comum.js";

export function criar(ctx) {
  const { THREE, util, ap } = ctx, K = kit(ctx), { V, mat, bloco } = K;
  const acento = ap.cor_marca || "#e94f37", grupo = new THREE.Group(), r = util.semente(101);
  grupo.add(K.ceu([[0, "#3d8be0"], [.42, "#8cc4f2"], [.5, "#e8f1f2"], [1, "#e8f1f2"]]));
  const grama = K.textura(512, 512, 102, (g, w, h, rr) => {
    g.fillStyle = "#5aa53c"; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 5000; i++) { const v = rr(); g.fillStyle = v < .5 ? "rgba(40,110,30,.35)" : "rgba(150,210,90,.3)"; g.fillRect(rr() * w, rr() * h, 2, 5); }
  }, 24);
  const chao = bloco(new THREE.CircleGeometry(180, 64), new THREE.MeshStandardMaterial({ map: grama, roughness: .95 }), 0, 0, 0, { rx: -Math.PI / 2, sombra: false });
  grupo.add(chao);
  // morros ao fundo
  for (let i = 0; i < 7; i++) {
    const s = 14 + r() * 22, m = bloco(new THREE.SphereGeometry(1, 32, 16), mat(i % 2 ? "#4e9a3a" : "#3f8a35", { aspereza: 1 }),
      -70 + i * 24 + (r() - .5) * 10, -s * .55, -60 - r() * 40, { sombra: false });
    m.scale.set(s * 1.6, s, s); grupo.add(m);
  }
  // árvores
  const arvore = (x, z, k) => {
    const g = new THREE.Group();
    g.add(bloco(new THREE.CylinderGeometry(.14 * k, .2 * k, 1.6 * k, 10), mat("#6b4a2c"), 0, .8 * k, 0));
    for (let j = 0; j < 3; j++) {
      const copa = bloco(new THREE.IcosahedronGeometry(.9 * k, 1), mat(j % 2 ? "#3f9a3c" : "#4fae46", { aspereza: .9 }), (r() - .5) * .8 * k, (1.9 + j * .45) * k, (r() - .5) * .5 * k);
      copa.material.flatShading = true; g.add(copa);
    }
    g.position.set(x, 0, z); return g;
  };
  for (const [x, z, k] of [[-5.5, -6, 1.3], [-8, -12, 1.6], [6.5, -8, 1.5], [10, -15, 1.8], [-14, -20, 2], [3, -22, 2.2]]) grupo.add(arvore(x, z, k));
  // cerca atrás dos personagens
  for (let i = 0; i < 13; i++) grupo.add(bloco(new THREE.BoxGeometry(.1, .9, .1), mat("#e8dcc4"), -6 + i, .45, -3.6));
  for (const y of [.35, .7]) grupo.add(bloco(new THREE.BoxGeometry(12.2, .07, .05), mat("#e8dcc4"), 0, y, -3.6));
  // flores com a cor do canal
  for (let i = 0; i < 40; i++) grupo.add(bloco(new THREE.SphereGeometry(.05, 8, 6), mat(i % 3 ? acento : "#ffffff", { emissivo: .2 }), (r() - .5) * 14, .05, -3 + r() * 5, { sombra: false }));
  // sol: disco forte (passa do limiar do brilho) e a luz dele
  grupo.add(bloco(new THREE.SphereGeometry(9, 24, 16), new THREE.MeshBasicMaterial({ color: new THREE.Color(9, 8, 6), fog: false }), 120, 95, -260, { sombra: false }));
  const sol = K.sol(0xfff0d6, 3.2, V(14, 22, 10), 11); grupo.add(sol, sol.target);
  grupo.add(new THREE.HemisphereLight(0xcfe6ff, 0x4f7a32, .9));
  return {
    grupo, nome: "campo",
    luz: { exposicao: .62, ambiente: .55, bloom: 5, neblina: { cor: 0xdbe9f2, densidade: .006 }, fundo: 0x8cc4f2 },
    ambiente: ctx.ambiente(0xcfe6ff, 0x4f7a32),
    palco: { centro: V(0, 0, 0), fundoZ: -3.5, frenteZ: 30 },
    atualizar() {},
  };
}
