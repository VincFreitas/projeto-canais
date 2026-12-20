// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Utilidades do motor de bonecos. Nada de sorteio sem semente nem relógio: o mesmo quadro sai sempre igual.

export function semente(s) {
  return () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}
export function hash(texto) {               // número estável a partir de um texto (semente por personagem)
  let h = 2166136261;
  for (const ch of String(texto)) { h ^= ch.codePointAt(0); h = Math.imul(h, 16777619); }
  return h >>> 0;
}
export const lerp = (a, b, k) => a + (b - a) * k;
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const suave = k => k * k * (3 - 2 * k);
export const janela = (t, a, b) => clamp((t - a) / (b - a));

export function canvasRuido(w, h, seed, f) {
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  f(c.getContext("2d"), w, h, semente(seed)); return c;
}
export function texCanvas(THREE, c, rep) {
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  if (rep) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep, rep); }
  return t;
}
export function texRadial(THREE, cores, seed = 1, grumos = 0) {
  return texCanvas(THREE, canvasRuido(256, 256, seed, (g, w, h, r) => {
    const gr = g.createRadialGradient(128, 128, 0, 128, 128, 128); cores.forEach(([p, c]) => gr.addColorStop(p, c));
    g.fillStyle = gr; g.fillRect(0, 0, w, h); g.globalCompositeOperation = "destination-out";
    for (let i = 0; i < grumos; i++) {
      g.fillStyle = `rgba(0,0,0,${r() * .5})`; g.beginPath();
      g.arc(128 + (r() - .5) * 220, 128 + (r() - .5) * 220, 10 + r() * 40, 0, 7); g.fill();
    }
  }));
}
// cor #rrggbb -> mais clara (k > 0) ou mais escura (k < 0)
export function tom(hex, k) {
  const n = parseInt(String(hex || "#808080").slice(1), 16), c = [n >> 16 & 255, n >> 8 & 255, n & 255];
  const f = v => Math.round(k >= 0 ? v + (255 - v) * k : v * (1 + k));
  return "#" + c.map(f).map(v => clamp(v, 0, 255).toString(16).padStart(2, "0")).join("");
}
// texto da palavra só com letras (para visemas e comparação)
export const letras = p => String(p).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]/g, "");
