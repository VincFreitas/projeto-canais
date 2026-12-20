// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Cenário "cidade": praça calçada no fim da tarde, rua atrás, prédios com janelas acesas e postes.
import { kit } from "./comum.js";

export function criar(ctx) {
  const { THREE, util, ap } = ctx, K = kit(ctx), { V, mat, bloco, caixa } = K;
  const acento = ap.cor_marca || "#ff8a3d", grupo = new THREE.Group(), r = util.semente(111);
  grupo.add(K.ceu([[0, "#2b2a5e"], [.3, "#7a4f86"], [.45, "#f08a5d"], [.5, "#ffd7a0"], [1, "#ffd7a0"]]));
  const calcada = K.textura(512, 512, 112, (g, w, h, rr) => {
    g.fillStyle = "#b3aba0"; g.fillRect(0, 0, w, h);
    for (let y = 0; y < h; y += 64) for (let x = 0; x < w; x += 64) {
      const v = 150 + rr() * 30 | 0; g.fillStyle = `rgb(${v},${v - 6},${v - 14})`; g.fillRect(x + 2, y + 2, 60, 60);
    }
  }, 40);
  grupo.add(bloco(new THREE.PlaneGeometry(90, 50), new THREE.MeshStandardMaterial({ map: calcada, roughness: .85 }), 0, .001, 20, { rx: -Math.PI / 2, sombra: false }));
  const asfalto = K.textura(512, 128, 113, (g, w, h, rr) => {
    g.fillStyle = "#3a3d42"; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 1500; i++) { g.fillStyle = `rgba(255,255,255,${rr() * .05})`; g.fillRect(rr() * w, rr() * h, 2, 2); }
    g.fillStyle = "#f2d14b"; for (let x = 0; x < w; x += 64) g.fillRect(x, h / 2 - 3, 36, 6);
  }, 0);
  asfalto.wrapS = THREE.RepeatWrapping; asfalto.repeat.set(8, 1);
  grupo.add(bloco(new THREE.PlaneGeometry(120, 7), new THREE.MeshStandardMaterial({ map: asfalto, roughness: .9 }), 0, 0, -7.5, { rx: -Math.PI / 2, sombra: false }));
  grupo.add(caixa(120, .16, 1.2, "#9c958a", 0, 0, -3.6, { sombra: false }));
  // prédios com janelas (algumas acesas)
  const janelas = seed => K.textura(256, 512, seed, (g, w, h, rr) => {
    g.fillStyle = "#1c1d24"; g.fillRect(0, 0, w, h);
    for (let y = 16; y < h - 16; y += 40) for (let x = 16; x < w - 16; x += 40) {
      g.fillStyle = rr() < .45 ? (rr() < .5 ? "#ffd98a" : "#fff1c4") : "#2c3140"; g.fillRect(x, y, 24, 26);
    }
  });
  for (let i = 0; i < 9; i++) {
    const w = 5 + r() * 4, h = 9 + r() * 16, x = -26 + i * 6.5, cor = ["#6d5a72", "#4f5d75", "#8a6a5c", "#5b6b5f"][i % 4];
    const tex = janelas(120 + i);
    const corpo = new THREE.Mesh(new THREE.BoxGeometry(w, h, 5), [mat(cor), mat(cor), mat(cor), mat(cor),
      new THREE.MeshStandardMaterial({ map: tex, emissiveMap: tex, emissive: new THREE.Color(1, 1, 1), emissiveIntensity: 1.3, roughness: .6 }), mat(cor)]);
    corpo.position.set(x, h / 2, -15 - r() * 4); corpo.castShadow = true; corpo.receiveShadow = true; grupo.add(corpo);
  }
  // postes com lâmpada (o brilho pega na lâmpada)
  for (const x of [-6, 6]) {
    grupo.add(bloco(new THREE.CylinderGeometry(.06, .08, 4.2, 10), mat("#2d3036", { metal: .5 }), x, 2.1, -3.4));
    grupo.add(bloco(new THREE.BoxGeometry(.9, .06, .1), mat("#2d3036", { metal: .5 }), x + .4, 4.2, -3.4));
    grupo.add(bloco(new THREE.SphereGeometry(.16, 16, 12), new THREE.MeshBasicMaterial({ color: new THREE.Color(8, 6.5, 4) }), x + .8, 4.05, -3.4, { sombra: false }));
    const l = new THREE.PointLight(0xffc98a, 10, 9, 1.5); l.position.set(x + .8, 3.9, -3.4); grupo.add(l);
  }
  // banco e lixeira na cor do canal
  grupo.add(caixa(2, .08, .55, acento, -3.4, .45, -2.6), caixa(2, .5, .08, acento, -3.4, .5, -2.85));
  grupo.add(bloco(new THREE.CylinderGeometry(.25, .22, .8, 20), mat(acento, { metal: .3 }), 3.6, .4, -2.7));
  const sol = K.sol(0xffb27a, 2.2, V(-18, 9, 8), 12); grupo.add(sol, sol.target);
  grupo.add(new THREE.HemisphereLight(0xb7a2d8, 0x5a4a3a, .8));
  return {
    grupo, nome: "cidade",
    luz: { exposicao: .72, ambiente: .45, bloom: 5, neblina: { cor: 0xd79a8a, densidade: .012 }, fundo: 0x7a4f86 },
    ambiente: ctx.ambiente(0xb7a2d8, 0x5a4a3a),
    palco: { centro: V(0, 0, 0), fundoZ: -3, frenteZ: 20 },
    atualizar() {},
  };
}
