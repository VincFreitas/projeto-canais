// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Câmeras do motor de bonecos. Cada tipo devolve dois enquadramentos (A no começo do plano, B no fim) e a curva;
// bonecos.js anda de A para B com a distância em escala logarítmica. Enquadramento = {x, y, z, d, ang, el, fov}:
// o ponto olhado, a distância, o giro em volta (0 = de frente) e a inclinação (0 = nivelada).
// Primeiro plano nunca inclina (a câmera nivelada põe o rosto no terço de cima e a legenda fica abaixo dele).
// A lista precisa ser igual a bonecos.CAMERAS no Python (o teste confere).

const com = (e, extra) => ({ ...e, ...extra });

// c = {plano, lado (+1/-1), alvoObjeto (bool), geral(frac), corpo(frac), perto(frac), objeto(frac), dur}
export const CAMERAS = {
  geral(c) {
    const A = c.geral(.48), B = c.geral(.54);
    return { A: com(A, { x: A.x - .12 * c.lado }), B: com(B, { x: B.x + .12 * c.lado }), dur: c.dur, ease: "sine.inOut" };
  },
  aproxima(c) {
    return { A: c.alvoObjeto ? c.geral(.5) : c.corpo(.62), B: c.alvoObjeto ? c.objeto(.5) : c.perto(.55),
             dur: Math.min(c.dur, 3.2), ease: "power2.inOut" };
  },
  afasta(c) {
    return { A: c.alvoObjeto ? c.objeto(.5) : c.perto(.55), B: c.geral(.5), dur: Math.min(c.dur, 3.2), ease: "power2.inOut" };
  },
  gira(c) {
    // sem alvo, gira em volta do grupo todo (conversa num plano só); com alvo, em volta de quem ou do que for
    const e = c.alvoObjeto ? c.objeto(.45) : c.semAlvo ? c.geral(.5) : c.corpo(.58);
    return { A: com(e, { ang: -.42 * c.lado }), B: com(e, { ang: .42 * c.lado }), dur: c.dur, ease: "sine.inOut" };
  },
  segue(c) {
    const e = c.corpo(.58);
    return { A: com(e, { ang: .18 * c.lado }), B: com(c.corpo(.62), { ang: .1 * c.lado }), dur: c.dur, ease: "sine.inOut", segue: true };
  },
  sobe_desce(c) {
    const e = c.geral(.5);
    return { A: com(e, { el: -.06 }), B: com(e, { el: .34, d: e.d * 1.15 }), dur: c.dur, ease: "sine.inOut", vaiEVolta: true };
  },
  chicote(c) {         // o chicote é a entrada do plano (bonecos.js); depois assenta como "aproxima"
    return CAMERAS.aproxima(c);
  },
  mergulho(c) {
    const longe = c.geral(.35);
    return { A: com(longe, { d: longe.d * 2.6, el: .32 }), B: c.alvoObjeto ? c.objeto(.62) : c.perto(.6),
             dur: Math.min(c.dur, 1.4), ease: "power3.inOut", atraso: .2, borra: true };
  },
};
