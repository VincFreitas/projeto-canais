// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Gestos, expressões e piadas visuais: cada um vira passos na timeline GSAP pausada (com antecipação antes e
// assentamento depois), em unidades de desenho do boneco. Tempos e curvas de docs/movimento.md, os mesmos de
// darkops/camada.py (TEMPO e CURVA; o teste confere).
// As listas precisam ser iguais às do Python (bonecos.GESTOS, EXPRESSOES e PIADAS; o teste confere).

export const TEMPO = { rapido: .14, medio: .28, lento: .5 };
export const CURVA = { entra: "back.out(1.8)", bate: "power4.in", assenta: "elastic.out(1, .5)", sai: "power2.in",
                       respira: "sine.inOut" };
export const REPOUSO = { maoDx: 80, maoDy: -272, maoEx: -80, maoEy: -272, dedoD: 0, dedoE: 0, controle: 0 };
const CRUZADOS = { maoDx: -42, maoDy: -352, maoEx: 42, maoEy: -347, dedoD: 0, dedoE: 0 };

// mão do lado s (+1 direita da tela, -1 esquerda) em x, y; o x vem espelhado para a esquerda
function mao(s, x, y, dedo = 0) {
  return s > 0 ? { maoDx: x, maoDy: y, dedoD: dedo } : { maoEx: -x, maoEy: y, dedoE: dedo };
}

// a = {tl, P, t, s (lado do alvo), alto (alvo acima da cabeça), dur} ; P é a pose do personagem na timeline
export const GESTOS = {
  fala({ tl, P, t, s }) {
    tl.to(P, { ...mao(s, 64, -258), duration: TEMPO.rapido * .8, ease: "power2.out" }, t - .12);
    tl.to(P, { ...mao(s, 178, -445), sobr: .3, duration: TEMPO.medio, ease: CURVA.entra }, t);
    tl.to(P, { ...mao(s, 150, -405), duration: .3, ease: CURVA.respira }, t + .5);
    tl.to(P, { ...REPOUSO, sobr: 0, duration: .45, ease: "power2.inOut" }, t + .95);
  },
  aponta({ tl, P, t, s, alto }) {
    tl.to(P, { ...mao(s, 120, -258), agacha: .1, duration: .16, ease: "power2.out" }, t - .26);
    if (alto) tl.to(P, { ...mao(s, 110, -720, 1), agacha: 0, olharY: -1, olharX: .15 * s, cabAng: -.12, vira: 0,
                         duration: .34, ease: "back.out(1.7)" }, t - .08);
    else tl.to(P, { ...mao(s, 300, -520, 1), agacha: 0, olharX: .8 * s, vira: .4 * s, sobr: .4,
                    duration: .3, ease: "back.out(1.7)" }, t - .08);
    tl.to(P, { ...REPOUSO, olharY: 0, cabAng: 0, duration: .45, ease: "power2.inOut" }, t + 1.3);
  },
  explica({ tl, P, t }) {
    tl.to(P, { maoDx: 110, maoDy: -300, maoEx: -110, maoEy: -300, duration: .14, ease: "power2.out" }, t - .16);
    tl.to(P, { maoDx: 230, maoDy: -560, maoEx: -220, maoEy: -520, dedoD: 0, dedoE: 0, sorriso: .55, sobr: .45,
               duration: TEMPO.medio, ease: CURVA.entra }, t);
    tl.to(P, { maoDx: 195, maoDy: -505, maoEx: -205, maoEy: -470, duration: .5, ease: CURVA.respira }, t + .55);
    tl.to(P, { ...REPOUSO, sobr: .1, duration: .45, ease: "power2.inOut" }, t + 1.3);
  },
  pensa({ tl, P, t, s }) {
    tl.to(P, { ...mao(s, 30, -515, .4), cabAng: .08 * s, olharY: -.7, olharX: .4 * s, sobrAng: .5, sorriso: .1,
               duration: .4, ease: "power2.inOut" }, t - .1);
    tl.to(P, { ...REPOUSO, cabAng: 0, olharY: 0, olharX: 0, sobrAng: 0, duration: .45, ease: "power2.inOut" }, t + 1.7);
  },
  espanta({ tl, P, t }) {
    tl.to(P, { agacha: .12, duration: .1, ease: "power2.out" }, t - .12);
    tl.to(P, { agacha: 0, pulo: 16, olhoAbre: 1.35, sobr: 1, sobrAng: .4, arrepio: .6, maoDx: 150, maoDy: -500,
               maoEx: -140, maoEy: -490, duration: .16, ease: "power2.out" }, t - .02);
    tl.to(P, { pulo: 0, duration: .2, ease: CURVA.bate }, t + .14);
    tl.to(P, { arrepio: 0, olhoAbre: 1.1, sobr: .5, sobrAng: 0, ...REPOUSO, duration: .6, ease: "power2.inOut" }, t + 1.1);
  },
  ri({ tl, P, t }) {
    tl.to(P, { cabAng: -.12, sorriso: .95, palpebra: .55, duration: .2, ease: CURVA.entra }, t);
    for (let i = 0; i < 6; i++) tl.to(P, { ombro: i % 2 ? 0 : 1, cabY: i % 2 ? 0 : 6, duration: .12, ease: "sine.inOut" }, t + .15 + i * .13);
    tl.to(P, { cabAng: 0, palpebra: 0, sorriso: .6, ombro: 0, cabY: 0, duration: .4, ease: "power2.inOut" }, t + 1.05);
  },
  cruza_bracos({ tl, P, t }) {
    tl.to(P, { ...CRUZADOS, sobr: .1, cabAng: .04, duration: .4, ease: "power2.inOut" }, t - .1);
  },
  acena({ tl, P, t, s }) {
    tl.to(P, { ...mao(s, 165, -700), sorriso: .75, duration: TEMPO.medio, ease: CURVA.entra }, t - .1);
    for (let i = 0; i < 5; i++) tl.to(P, { ...(s > 0 ? { maoDx: i % 2 ? 130 : 215 } : { maoEx: i % 2 ? -130 : -215 }),
                                           duration: .17, ease: "sine.inOut" }, t + .18 + i * .17);
    tl.to(P, { ...REPOUSO, duration: .45, ease: "power2.inOut" }, t + 1.15);
  },
  pula({ tl, P, t }) {
    tl.to(P, { agacha: .38, estica: .88, duration: .18, ease: "power2.out" }, t - .22);
    tl.to(P, { agacha: 0, estica: 1.14, pulo: 60, arrepio: 1, olhoAbre: 1.3, sobr: 1, sobrAng: .3, maoDx: 190, maoDy: -560,
               maoEx: -190, maoEy: -560, duration: .24, ease: "power2.out" }, t - .04);
    tl.to(P, { pulo: 0, estica: 1.04, duration: .22, ease: "power2.in" }, t + .2);
    tl.to(P, { estica: .84, agacha: .28, duration: .07, ease: "power2.out" }, t + .42);
    tl.to(P, { estica: 1, agacha: 0, duration: .5, ease: "elastic.out(1,.45)" }, t + .49);
    tl.to(P, { arrepio: 0, olhoAbre: 1, sobr: .4, sobrAng: 0, ...REPOUSO, duration: .6, ease: "power2.inOut" }, t + .9);
  },
  agacha({ tl, P, t }) {
    tl.to(P, { agacha: .5, estica: .9, maoDx: 140, maoDy: -230, maoEx: -140, maoEy: -230, duration: .22, ease: "power2.out" }, t - .1);
    tl.to(P, { agacha: 0, estica: 1, ...REPOUSO, duration: .45, ease: CURVA.entra }, t + 1.1);
  },
  cai_sentado({ tl, P, t }) {
    tl.to(P, { senta: 1, estica: .86, olhoAbre: 1.3, sobr: .9, maoDx: 190, maoDy: -330, maoEx: -190, maoEy: -330,
               duration: .26, ease: CURVA.bate }, t - .05);
    tl.to(P, { estica: 1, duration: .5, ease: CURVA.assenta }, t + .21);
    tl.to(P, { olhoAbre: 1, sobr: .3, duration: .4, ease: "power2.inOut" }, t + .8);
    tl.to(P, { senta: 0, ...REPOUSO, duration: .5, ease: "power2.inOut" }, t + 2.1);
  },
  segura({ tl, P, t, s }) {
    tl.to(P, { ...mao(s, 140, -430), controle: 0, duration: TEMPO.medio, ease: CURVA.entra }, t - .1);
    tl.to(P, { ...REPOUSO, duration: .45, ease: "power2.inOut" }, t + 2.2);
  },
  empurra({ tl, P, t, s }) {
    tl.to(P, { inclina: -.06 * s, ...mao(s, 60, -300), duration: .16, ease: "power2.out" }, t - .2);
    tl.to(P, { inclina: .22 * s, agacha: .12, maoDx: s > 0 ? 215 : -40, maoDy: -430, maoEx: s > 0 ? 40 : -215, maoEy: -440,
               duration: .22, ease: "power3.out" }, t - .04);
    tl.to(P, { inclina: 0, agacha: 0, ...REPOUSO, duration: .5, ease: "power2.inOut" }, t + .9);
  },
  anda({ tl, P, t, dur = 1 }) {          // as pernas; o deslocamento é do grupo do personagem (bonecos.js)
    const passos = Math.max(2, Math.round(dur / .3));
    for (let i = 0; i < passos; i++) {
      const k = i % 2 ? 1 : -1;
      tl.to(P, { peDx: 32 + 46 * k, peEx: -32 + 46 * k, pulo: 7, cabY: 3, duration: dur / passos / 2, ease: "sine.out" }, t + i * dur / passos);
      tl.to(P, { pulo: 0, cabY: 0, duration: dur / passos / 2, ease: "sine.in" }, t + (i + .5) * dur / passos);
    }
    tl.to(P, { peDx: 32, peEx: -32, pulo: 0, duration: .2, ease: "power2.out" }, t + dur);
  },
};

export const EXPRESSOES = {
  neutra: { sorriso: .25, sobr: 0, sobrAng: 0, olhoAbre: 1, palpebra: 0, medo: 0 },
  feliz: { sorriso: .8, sobr: .35, sobrAng: 0, olhoAbre: 1.05, palpebra: .1, medo: 0 },
  surpresa: { sorriso: .1, sobr: 1, sobrAng: .3, olhoAbre: 1.35, palpebra: 0, medo: 0 },
  medo: { sorriso: -.3, sobr: .6, sobrAng: .8, olhoAbre: 1.25, palpebra: 0, medo: .6 },
  duvida: { sorriso: .05, sobr: .3, sobrAng: -.5, olhoAbre: 1, palpebra: .2, medo: 0, cabAng: .08 },
  brava: { sorriso: -.4, sobr: -.3, sobrAng: -.8, olhoAbre: .95, palpebra: .3, medo: 0 },
  triste: { sorriso: -.45, sobr: .3, sobrAng: .9, olhoAbre: 1, palpebra: .35, medo: 0, olharY: .5 },
  marota: { sorriso: .65, sobr: .2, sobrAng: -.4, olhoAbre: 1, palpebra: .45, medo: 0 },
};
export function expressao({ tl, P, t, nome }) {
  tl.to(P, { ...EXPRESSOES[nome], duration: TEMPO.medio, ease: CURVA.entra }, t - .05);
}

export const PIADAS = {
  fuligem({ tl, P, t }) {
    tl.set(P, { fuligem: 1, arrepio: 1, palpebra: 0, olhoAbre: 1.35 }, t);
    tl.to(P, { pulo: 26, estica: 1.1, duration: .08, ease: "power2.out" }, t);
    tl.to(P, { pulo: 0, estica: 1, duration: .3, ease: "power2.in" }, t + .08);
    tl.to(P, { arrepio: .3, olhoAbre: 1.1, duration: .8, ease: "power2.inOut" }, t + .9);
    tl.to(P, { fuligem: 0, arrepio: 0, duration: .8, ease: "power2.inOut" }, t + 4);
  },
  arrepio({ tl, P, t }) {
    tl.to(P, { arrepio: 1, olhoAbre: 1.25, sobr: .8, duration: .14, ease: "power2.out" }, t);
    tl.to(P, { arrepio: 0, olhoAbre: 1, sobr: .2, duration: .8, ease: "power2.inOut" }, t + 1);
  },
  cabelo_em_pe({ tl, P, t }) {
    tl.to(P, { arrepio: 1.6, sobr: 1, sobrAng: .4, olhoAbre: 1.35, estica: 1.06, duration: .16, ease: CURVA.entra }, t);
    tl.to(P, { arrepio: 0, sobr: .3, sobrAng: 0, olhoAbre: 1, estica: 1, duration: .6, ease: "power2.inOut" }, t + 1.3);
  },
  tremor({ tl, P, t }) {
    tl.to(P, { medo: 1.1, sobrAng: .8, sorriso: -.3, duration: .2, ease: "power2.out" }, t);
    tl.to(P, { medo: 0, sobrAng: 0, sorriso: .1, duration: .5, ease: "power2.inOut" }, t + 1.7);
  },
};
