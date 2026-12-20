// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Cenário "espaco": os personagens de pé num asteroide, com estrelas, um planeta com anéis e a luz dura do sol.
import { kit } from "./comum.js";

export function criar(ctx) {
  const { THREE, util, ap } = ctx, K = kit(ctx), { V, mat, bloco } = K;
  const acento = ap.cor_marca || "#7b5cff", grupo = new THREE.Group(), r = util.semente(121);
  grupo.add(K.estrelas(2600, 300, 122, 1.6), K.estrelas(500, 300, 123, 2.6));
  // névoa colorida ao fundo (tom do canal), bem fraca
  const nevoa = K.textura(512, 256, 124, (g, w, h, rr) => {
    g.fillStyle = "#000"; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 24; i++) {
      const x = rr() * w, y = h * .3 + rr() * h * .4, s = 20 + rr() * 70, gr = g.createRadialGradient(x, y, 0, x, y, s);
      gr.addColorStop(0, `${acento}18`); gr.addColorStop(1, `${acento}00`); g.fillStyle = gr; g.fillRect(x - s, y - s, 2 * s, 2 * s);
    }
  });
  grupo.add(new THREE.Mesh(new THREE.SphereGeometry(280, 32, 16), new THREE.MeshBasicMaterial({ map: nevoa, side: THREE.BackSide,
    transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false })));
  // planeta com faixas e anel
  const faixas = K.textura(512, 256, 125, (g, w, h, rr) => {
    for (let y = 0; y < h; y += 8) { const v = rr(); g.fillStyle = v < .33 ? "#d9a66b" : v < .66 ? "#b77b4a" : "#efd3a6"; g.fillRect(0, y, w, 8 + rr() * 10); }
  });
  const planeta = bloco(new THREE.SphereGeometry(26, 64, 32), new THREE.MeshStandardMaterial({ map: faixas, roughness: .8 }), -55, 28, -150, { sombra: false });
  planeta.rotation.z = .3; grupo.add(planeta);
  const anel = bloco(new THREE.RingGeometry(34, 50, 96), new THREE.MeshBasicMaterial({ color: 0x9c8466, side: THREE.DoubleSide, transparent: true, opacity: .6, fog: false }),
    -55, 28, -150, { sombra: false, rx: 1.25, ry: .2 });
  grupo.add(anel);
  // asteroide: chão de pedra com crateras
  const rocha = K.textura(512, 512, 126, (g, w, h, rr) => {
    g.fillStyle = "#77716b"; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 70; i++) {
      const x = rr() * w, y = rr() * h, s = 6 + rr() * 28;
      g.fillStyle = "rgba(30,28,26,.35)"; g.beginPath(); g.arc(x, y, s, 0, 7); g.fill();
      g.strokeStyle = "rgba(200,195,185,.35)"; g.lineWidth = 3; g.beginPath(); g.arc(x - 2, y - 2, s, 3.4, 5.6); g.stroke();
    }
  }, 3);
  const chao = bloco(new THREE.CylinderGeometry(7, 5.5, 2.4, 40, 1), new THREE.MeshStandardMaterial({ map: rocha, roughness: .95 }), 0, -1.2, -.5);
  chao.receiveShadow = true; grupo.add(chao);
  for (let i = 0; i < 10; i++) {
    const s = .2 + r() * .5, a = r() * Math.PI * 2, d = 2.6 + r() * 3.6;
    const pedra = bloco(new THREE.DodecahedronGeometry(s, 0), mat("#6b655f", { aspereza: 1 }), Math.cos(a) * d, s * .4, -.5 + Math.sin(a) * d * .6 - .8);
    pedra.material.flatShading = true; grupo.add(pedra);
  }
  // sol: disco forte e luz dura de lado
  grupo.add(bloco(new THREE.SphereGeometry(5, 24, 16), new THREE.MeshBasicMaterial({ color: new THREE.Color(10, 9, 8) }), 140, 60, -200, { sombra: false }));
  const sol = K.sol(0xfff6ea, 3.4, V(16, 12, 6), 9); grupo.add(sol, sol.target);
  grupo.add(new THREE.HemisphereLight(0x9aa6ff, 0x3a3040, .9));
  return {
    grupo, nome: "espaco",
    luz: { exposicao: .55, ambiente: .25, bloom: 2.6, neblina: null, fundo: 0x000000 },
    ambiente: ctx.ambiente(0x2a2f5a, 0x0a0810),
    palco: { centro: V(0, 0, 0), fundoZ: -4, frenteZ: 30 },
    atualizar(t) { planeta.rotation.y = t * .02; },
  };
}
