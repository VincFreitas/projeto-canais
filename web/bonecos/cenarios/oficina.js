// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Cenário "oficina": parede de tijolo, bancada de madeira, painel de ferramentas, caixotes e luminária pendurada.
import { kit } from "./comum.js";

export function criar(ctx) {
  const { THREE, util, ap } = ctx, K = kit(ctx), { V, mat, bloco, caixa } = K, { tom } = util;
  const acento = ap.cor_marca || "#e0703a", grupo = new THREE.Group();
  const parede = K.textura(512, 512, 91, (g, w, h, r) => {
    g.fillStyle = "#5b4a42"; g.fillRect(0, 0, w, h);
    for (let y = 0, l = 0; y < h; y += 32, l++) for (let x = (l % 2) * -32; x < w; x += 64) {
      const v = 120 + r() * 40 | 0; g.fillStyle = `rgb(${v + 40},${v * .55 | 0},${v * .42 | 0})`; g.fillRect(x + 3, y + 3, 58, 26);
    }
  }, 3);
  const piso = K.textura(512, 512, 92, (g, w, h, r) => {
    g.fillStyle = "#8d8a84"; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 1600; i++) { g.fillStyle = `rgba(0,0,0,${r() * .08})`; g.beginPath(); g.arc(r() * w, r() * h, 1 + r() * 6, 0, 7); g.fill(); }
  }, 4);
  grupo.add(K.sala({ largura: 15, altura: 4.8, fundo: 15, z: 2.5, parede, piso }));
  // bancada
  const madeira = mat("#a8743f", { aspereza: .8 });
  grupo.add(caixa(4, .08, 1, madeira, -1.8, .95, -4));
  for (const x of [-3.6, 0]) for (const z of [-4.4, -3.6]) grupo.add(caixa(.1, .95, .1, "#3a2d22", x, 0, z));
  grupo.add(caixa(.6, .3, .4, "#c0392b", -2.6, 1.03, -4.1));          // caixa de ferramentas
  grupo.add(caixa(.5, .22, .3, "#2c3e50", -1.2, 1.03, -4));
  // painel de ferramentas (silhuetas desenhadas)
  const painel = K.textura(512, 256, 93, (g, w, h, r) => {
    g.fillStyle = "#c9b48a"; g.fillRect(0, 0, w, h);
    g.fillStyle = "rgba(60,40,20,.45)";
    for (let y = 12; y < h; y += 24) for (let x = 12; x < w; x += 24) { g.beginPath(); g.arc(x, y, 3, 0, 7); g.fill(); }
    g.fillStyle = "#30343a";
    for (let i = 0; i < 7; i++) {
      const x = 40 + i * 66, a = r();
      if (a < .35) { g.fillRect(x - 6, 40, 12, 120); g.fillRect(x - 24, 30, 48, 26); }          // martelo
      else if (a < .7) { g.fillRect(x - 5, 40, 10, 150); g.beginPath(); g.arc(x, 40, 20, 0, 7); g.fill(); } // chave
      else { g.fillRect(x - 4, 30, 8, 110); g.fillRect(x - 12, 140, 24, 50); }                  // chave de fenda
    }
  });
  grupo.add(bloco(new THREE.PlaneGeometry(3.6, 1.8), new THREE.MeshStandardMaterial({ map: painel, roughness: .8 }), -1.8, 2.3, -4.95, { sombra: false }));
  // caixotes e barril à direita
  grupo.add(caixa(1, .8, 1, "#b8864f", 3.8, 0, -3.6), caixa(.8, .6, .8, "#9c6d3c", 3.7, .8, -3.6, { ry: .3 }));
  grupo.add(bloco(new THREE.CylinderGeometry(.42, .42, 1.1, 28), mat(acento, { aspereza: .5, metal: .3 }), 5.2, .55, -2.8));
  // luminária pendurada com lâmpada acesa
  grupo.add(bloco(new THREE.CylinderGeometry(.01, .01, 1.6, 6), mat("#222"), 0, 4, -1.5, { sombra: false }));
  grupo.add(bloco(new THREE.ConeGeometry(.45, .35, 28, 1, true), mat(tom(acento, -.2), { metal: .4 }), 0, 3.1, -1.5, { sombra: false }));
  grupo.add(bloco(new THREE.SphereGeometry(.12, 16, 12), mat("#fff4d6", { emissivo: 6 }), 0, 2.95, -1.5, { sombra: false }));
  const lampada = new THREE.PointLight(0xffd6a0, 22, 14, 1.4); lampada.position.set(0, 2.85, -1.5);
  lampada.castShadow = true; lampada.shadow.mapSize.set(ctx.sombra / 2, ctx.sombra / 2); grupo.add(lampada);
  grupo.add(new THREE.HemisphereLight(0xffe6c8, 0x3b2c22, .7));
  const janela = K.sol(0xffe2b8, 1.4, V(-6, 7, 6), 8); grupo.add(janela, janela.target);
  return {
    grupo, nome: "oficina",
    luz: { exposicao: .9, ambiente: .3, bloom: 1.1, neblina: null, fundo: 0x1a1512 },
    ambiente: ctx.ambiente(0xffe2b8, 0x3b2c22),
    palco: { centro: V(0, 0, 0), fundoZ: -4.5, frenteZ: 9.5, limite: { x0: -7.1, x1: 7.1, y0: .25, y1: 4.5, z0: -4.6, z1: 9.6 } },
    atualizar() {},
  };
}
