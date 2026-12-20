// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Cenário "sala": sala de estar com janela, sofá, estante, tapete e luminária. Desenho próprio, em código.
export function criar(ctx) {
  const { THREE, util, ap } = ctx;
  const { texCanvas, canvasRuido, semente, tom } = util;
  const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
  const grupo = new THREE.Group();
  const acento = ap.cor_marca || "#3f8fd2";

  const parede = texCanvas(THREE, canvasRuido(512, 512, 71, (g, w, h, r) => {
    g.fillStyle = tom(acento, -.55); g.fillRect(0, 0, w, h);
    for (let x = 0; x < w; x += 64) { g.fillStyle = "rgba(255,255,255,.05)"; g.fillRect(x, 0, 30, h); }
    for (let i = 0; i < 2500; i++) { g.fillStyle = `rgba(0,0,0,${r() * .05})`; g.fillRect(r() * w, r() * h, 2, 2); }
  }), 3);
  const sala = new THREE.Mesh(new THREE.BoxGeometry(16, 5, 16), new THREE.MeshStandardMaterial({ map: parede, roughness: .9, side: THREE.BackSide }));
  sala.position.set(0, 2.5, 3); sala.receiveShadow = true; grupo.add(sala);
  const piso = new THREE.Mesh(new THREE.PlaneGeometry(16, 16), new THREE.MeshStandardMaterial({ roughness: .62, map: texCanvas(THREE, canvasRuido(512, 512, 72, (g, w, h, r) => {
    for (let y = 0; y < h; y += 32) { const v = 95 + r() * 30 | 0; g.fillStyle = `rgb(${v + 50},${v + 22},${v - 10})`; g.fillRect(0, y, w, 32);
      g.fillStyle = "rgba(0,0,0,.35)"; g.fillRect(0, y, w, 2); g.fillRect(r() * w, y, 2, 32); }
  }), 5) }));
  piso.rotation.x = -Math.PI / 2; piso.position.set(0, .002, 3); piso.receiveShadow = true; grupo.add(piso);
  const tapete = new THREE.Mesh(new THREE.CircleGeometry(2.2, 64), new THREE.MeshStandardMaterial({ color: new THREE.Color(tom(acento, -.2)), roughness: 1 }));
  tapete.rotation.x = -Math.PI / 2; tapete.position.set(0, .006, .4); tapete.scale.set(1.4, 1, 1); tapete.receiveShadow = true; grupo.add(tapete);

  // janela com céu claro (luz que entra), no fundo à esquerda
  const ceuTex = texCanvas(THREE, canvasRuido(256, 256, 73, (g, w, h) => {
    const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, "#8ec5ff"); gr.addColorStop(1, "#f6e7c8");
    g.fillStyle = gr; g.fillRect(0, 0, w, h);
  }));
  const vidro = new THREE.Mesh(new THREE.PlaneGeometry(2.4, 1.8), new THREE.MeshBasicMaterial({ map: ceuTex, toneMapped: false }));
  vidro.position.set(-2.6, 2.3, -4.98); grupo.add(vidro);
  const madeira = new THREE.MeshStandardMaterial({ color: 0x6b4a32, roughness: .6 });
  for (const [x, y, w, h] of [[-2.6, 3.24, 2.6, .1], [-2.6, 1.36, 2.6, .1], [-3.85, 2.3, .1, 1.98], [-1.35, 2.3, .1, 1.98], [-2.6, 2.3, .06, 1.8]]) {
    const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, .08), madeira); b.position.set(x, y, -4.94); grupo.add(b);
  }
  // sofá
  const tecido = new THREE.MeshStandardMaterial({ color: new THREE.Color(tom(acento, .15)), roughness: .95 });
  const sofa = new THREE.Group(); sofa.position.set(1.4, 0, -3.6); grupo.add(sofa);
  for (const [x, y, z, w, h, d] of [[0, .3, 0, 2.6, .45, .9], [0, .75, -.38, 2.6, .7, .2], [-1.25, .55, 0, .2, .55, .9], [1.25, .55, 0, .2, .55, .9]]) {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), tecido); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; sofa.add(m);
  }
  // estante com livros
  { const r = semente(74);
    for (const y of [.6, 1.25, 1.9]) {
      const tab = new THREE.Mesh(new THREE.BoxGeometry(1.6, .05, .35), madeira); tab.position.set(4.6, y, -4.75); grupo.add(tab);
      let x = 3.85;
      while (x < 5.3) { const wl = .07 + r() * .1, hl = .22 + r() * .28;
        const l = new THREE.Mesh(new THREE.BoxGeometry(wl, hl, .26), new THREE.MeshStandardMaterial({ color: new THREE.Color().setHSL(r(), .45, .35 + r() * .2), roughness: .7 }));
        l.position.set(x + wl / 2, y + .03 + hl / 2, -4.72); l.castShadow = true; grupo.add(l); x += wl + .015; }
    }
  }
  // luminária de pé e planta
  const lum = new THREE.Group(); lum.position.set(-1.2, 0, -3.9); grupo.add(lum);
  const haste = new THREE.Mesh(new THREE.CylinderGeometry(.025, .025, 1.6, 12), new THREE.MeshStandardMaterial({ color: 0x2b2b2b, metalness: .6, roughness: .4 }));
  haste.position.y = .8; lum.add(haste);
  const cupula = new THREE.Mesh(new THREE.ConeGeometry(.28, .32, 32, 1, true), new THREE.MeshStandardMaterial({ color: 0xfff1cf, emissive: 0xffd9a0, emissiveIntensity: .8, side: THREE.DoubleSide }));
  cupula.position.y = 1.7; lum.add(cupula);
  const vaso = new THREE.Mesh(new THREE.CylinderGeometry(.22, .17, .45, 24), new THREE.MeshStandardMaterial({ color: 0xc9673f, roughness: .8 }));
  vaso.position.set(-4.4, .22, -4.2); vaso.castShadow = true; grupo.add(vaso);
  { const r = semente(75), verde = new THREE.MeshStandardMaterial({ color: 0x3f8a3a, roughness: .7 });
    for (let i = 0; i < 9; i++) { const f = new THREE.Mesh(new THREE.SphereGeometry(.16 + r() * .1, 12, 8), verde);
      f.position.set(-4.4 + (r() - .5) * .5, .6 + r() * .7, -4.2 + (r() - .5) * .4); f.scale.y = 1.6; f.castShadow = true; grupo.add(f); } }
  // quadro na parede (desenho próprio: órbita e estrelas)
  const quadro = new THREE.Mesh(new THREE.PlaneGeometry(1.4, 1), new THREE.MeshStandardMaterial({ roughness: .8, map: texCanvas(THREE, canvasRuido(512, 360, 76, (g, w, h, r) => {
    g.fillStyle = tom(acento, -.7); g.fillRect(0, 0, w, h); g.strokeStyle = tom(acento, .5); g.lineWidth = 6;
    g.beginPath(); g.ellipse(w / 2, h / 2, 170, 70, -.3, 0, 7); g.stroke();
    g.fillStyle = "#ffd23f"; g.beginPath(); g.arc(w / 2, h / 2, 34, 0, 7); g.fill();
    g.fillStyle = "#fff"; for (let i = 0; i < 40; i++) g.fillRect(r() * w, r() * h, 3, 3);
  })) }));
  quadro.position.set(1.4, 2.6, -4.97); grupo.add(quadro);

  // luzes
  const ceu = new THREE.HemisphereLight(0xfff1dc, 0x4a3a30, .9); grupo.add(ceu);
  const janela = new THREE.DirectionalLight(0xfff0d8, 2.4);
  janela.position.set(-5, 6, 4); janela.target.position.set(0, 0, -1);
  janela.castShadow = true; janela.shadow.mapSize.set(ctx.sombra, ctx.sombra);
  Object.assign(janela.shadow.camera, { left: -7, right: 7, top: 7, bottom: -4, near: .5, far: 25 });
  janela.shadow.bias = -.0005; janela.shadow.normalBias = .03;
  grupo.add(janela, janela.target);
  const abajur = new THREE.PointLight(0xffc98a, 6, 7, 1.6); abajur.position.set(-1.2, 1.75, -3.6); grupo.add(abajur);

  return {
    grupo, nome: "sala",
    luz: { exposicao: .9, ambiente: .35, bloom: 1.1, neblina: null, fundo: 0x1a1a1a },
    ambiente: ctx.ambiente(0xfff2dc, 0x5a4636),
    palco: { centro: V(0, 0, 0), fundoZ: -4.5, frenteZ: 10, limite: { x0: -7.6, x1: 7.6, y0: .25, y1: 4.7, z0: -4.6, z1: 10.6 } },
    atualizar() {},
  };
}
