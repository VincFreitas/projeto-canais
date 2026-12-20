// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Peças comuns dos cenários: caixa de sala, céu em degradê, sol com sombra, móvel simples, estrelas. Tudo com semente.

export function kit(ctx) {
  const { THREE, util } = ctx;
  const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
  const mat = (cor, o = {}) => new THREE.MeshStandardMaterial({ color: new THREE.Color(cor), roughness: o.aspereza ?? .7,
    metalness: o.metal ?? 0, map: o.map || null, emissive: new THREE.Color(o.emissivo ? (o.corEmissiva || cor) : 0x000000),
    emissiveIntensity: o.emissivo || 0, transparent: !!o.opacidade, opacity: o.opacidade ?? 1 });
  function bloco(geo, material, x, y, z, { sombra = true, rx = 0, ry = 0, rz = 0 } = {}) {
    const m = new THREE.Mesh(geo, material.isMaterial ? material : mat(material));
    m.position.set(x, y, z); m.rotation.set(rx, ry, rz); m.castShadow = sombra; m.receiveShadow = true;
    return m;
  }
  const caixa = (w, h, d, cor, x, y, z, o) => bloco(new THREE.BoxGeometry(w, h, d), cor, x, y + h / 2, z, o);
  // sala fechada: paredes por dentro (caixa invertida) e piso, centradas em z
  function sala({ largura = 16, altura = 5, fundo = 16, z = 3, parede, piso }) {
    const g = new THREE.Group();
    const p = new THREE.Mesh(new THREE.BoxGeometry(largura, altura, fundo), new THREE.MeshStandardMaterial({ map: parede, roughness: .9, side: THREE.BackSide }));
    p.position.set(0, altura / 2, z); p.receiveShadow = true; g.add(p);
    const chao = new THREE.Mesh(new THREE.PlaneGeometry(largura, fundo), new THREE.MeshStandardMaterial({ map: piso, roughness: .65 }));
    chao.rotation.x = -Math.PI / 2; chao.position.set(0, .002, z); chao.receiveShadow = true; g.add(chao);
    return g;
  }
  // céu: esfera por dentro com degradê vertical (sem neblina e sem luz)
  function ceu(cores, raio = 380) {
    const tex = util.texCanvas(THREE, util.canvasRuido(8, 256, 3, (g, w, h) => {
      const gr = g.createLinearGradient(0, 0, 0, h); cores.forEach(([p, c]) => gr.addColorStop(p, c));
      g.fillStyle = gr; g.fillRect(0, 0, w, h);
    }));
    return new THREE.Mesh(new THREE.SphereGeometry(raio, 48, 24), new THREE.MeshBasicMaterial({ map: tex, side: THREE.BackSide, fog: false, depthWrite: false }));
  }
  function sol(cor, intensidade, pos, area = 9) {
    const l = new THREE.DirectionalLight(cor, intensidade);
    l.position.copy(pos); l.target.position.set(0, 0, 0);
    l.castShadow = true; l.shadow.mapSize.set(ctx.sombra, ctx.sombra);
    Object.assign(l.shadow.camera, { left: -area, right: area, top: area, bottom: -area, near: .5, far: pos.length() + 30 });
    l.shadow.bias = -.0005; l.shadow.normalBias = .03;
    return l;
  }
  function estrelas(n, raio, seed, tamanho = 1.4) {
    const r = util.semente(seed), pos = new Float32Array(n * 3), cor = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const u = r() * 2 - 1, a = r() * Math.PI * 2, s = Math.sqrt(1 - u * u);
      pos.set([Math.cos(a) * s * raio, u * raio, Math.sin(a) * s * raio], i * 3);
      const b = .55 + r() * .45, quente = r() < .2;
      cor.set([b, b * (quente ? .85 : .95), b * (quente ? .7 : 1)], i * 3);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3)); geo.setAttribute("color", new THREE.BufferAttribute(cor, 3));
    return new THREE.Points(geo, new THREE.PointsMaterial({ size: tamanho, sizeAttenuation: false, vertexColors: true, fog: false, toneMapped: false }));
  }
  // textura com desenho livre: f(g, w, h, r) com sorteio de semente
  const textura = (w, h, seed, f, rep) => util.texCanvas(THREE, util.canvasRuido(w, h, seed, f), rep);
  return { V, mat, bloco, caixa, sala, ceu, sol, estrelas, textura };
}
