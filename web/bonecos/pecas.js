// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Objetos 3D do motor de bonecos, feitos de formas simples com contorno de tinta (o mesmo traço dos personagens).
// Cada peça devolve {obj, ancora}: "base" fica de pé no chão (y = 0), "centro" flutua no lugar pedido.
// A lista precisa ser igual a bonecos.PECAS_3D no Python (o teste confere).

// contorno: a mesma forma, por dentro, empurrada para fora pela normal e pintada de tinta
function tinta(THREE, largura) {
  const m = new THREE.MeshBasicMaterial({ color: 0x111111, side: THREE.BackSide });
  m.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace("#include <begin_vertex>",
      `#include <begin_vertex>\n  transformed += normalize(normal) * ${largura.toFixed(4)};`);
  };
  m.customProgramCacheKey = () => "tinta" + largura.toFixed(4);
  return m;
}
function parte(THREE, geo, cor, { metal = .05, aspereza = .55, contorno = .014, emissivo = 0 } = {}) {
  const g = new THREE.Group();
  const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: new THREE.Color(cor), metalness: metal,
    roughness: aspereza, emissive: new THREE.Color(cor), emissiveIntensity: emissivo }));
  m.castShadow = true; m.receiveShadow = true;
  g.add(m);
  if (contorno > 0) g.add(new THREE.Mesh(geo, tinta(THREE, contorno)));
  return g;
}
const em = (o, x, y, z, rx = 0, ry = 0, rz = 0) => { o.position.set(x, y, z); o.rotation.set(rx, ry, rz); return o; };

export const PECAS = {
  caixa(THREE, cor) {
    const g = new THREE.Group();
    g.add(em(parte(THREE, new THREE.BoxGeometry(.62, .5, .62), cor || "#c58b4a"), 0, .25, 0));
    g.add(em(parte(THREE, new THREE.BoxGeometry(.64, .06, .14), "#e8d3a8", { contorno: .008 }), 0, .505, 0));
    return { obj: g, ancora: "base" };
  },
  cilindro(THREE, cor) {
    const g = new THREE.Group();
    g.add(em(parte(THREE, new THREE.CylinderGeometry(.3, .3, .8, 40), cor || "#4a90d9"), 0, .4, 0));
    g.add(em(parte(THREE, new THREE.CylinderGeometry(.31, .31, .06, 40), "#e9eef4", { metal: .4, contorno: .008 }), 0, .8, 0));
    return { obj: g, ancora: "base" };
  },
  globo(THREE, cor, util) {
    const g = new THREE.Group();
    const mapa = util.texCanvas(THREE, util.canvasRuido(256, 128, 91, (c, w, h, r) => {
      c.fillStyle = cor || "#2f7fd1"; c.fillRect(0, 0, w, h);
      c.fillStyle = "#5fb04a";
      for (let i = 0; i < 9; i++) { c.beginPath(); c.ellipse(r() * w, 20 + r() * (h - 40), 12 + r() * 30, 8 + r() * 18, r() * 3, 0, 7); c.fill(); }
    }));
    const esfera = new THREE.Mesh(new THREE.SphereGeometry(.38, 48, 32), new THREE.MeshStandardMaterial({ map: mapa, roughness: .5 }));
    esfera.castShadow = true;
    const bola = new THREE.Group(); bola.add(esfera, new THREE.Mesh(esfera.geometry, tinta(THREE, .012)));
    bola.position.y = .66; bola.rotation.z = .41; g.add(bola);
    g.add(em(parte(THREE, new THREE.TorusGeometry(.45, .018, 8, 48, Math.PI), "#b08d3c", { metal: .6, contorno: .006 }), 0, .66, 0, 0, 0, Math.PI / 2 + .41));
    g.add(em(parte(THREE, new THREE.CylinderGeometry(.04, .04, .24, 12), "#6b4b2a"), 0, .12, 0));
    g.add(em(parte(THREE, new THREE.CylinderGeometry(.2, .24, .05, 32), "#6b4b2a"), 0, .025, 0));
    return { obj: g, ancora: "base", gira: bola };
  },
  seta(THREE, cor) {
    const g = new THREE.Group(), c = cor || "#ff4a3d";
    g.add(em(parte(THREE, new THREE.CylinderGeometry(.07, .07, .7, 20), c), -.15, 0, 0, 0, 0, Math.PI / 2));
    g.add(em(parte(THREE, new THREE.ConeGeometry(.18, .34, 24), c), .37, 0, 0, 0, 0, -Math.PI / 2));
    return { obj: g, ancora: "centro" };
  },
  engrenagem(THREE, cor) {
    const forma = new THREE.Shape(), dentes = 12, R = .4, r = .32;
    for (let i = 0; i < dentes * 4; i++) {
      const a = i / (dentes * 4) * Math.PI * 2, raio = (i % 4 === 1 || i % 4 === 2) ? R : r;
      if (i === 0) forma.moveTo(Math.cos(a) * raio, Math.sin(a) * raio); else forma.lineTo(Math.cos(a) * raio, Math.sin(a) * raio);
    }
    forma.closePath();
    const furo = new THREE.Path(); furo.absarc(0, 0, .09, 0, Math.PI * 2, true); forma.holes.push(furo);
    const geo = new THREE.ExtrudeGeometry(forma, { depth: .1, bevelEnabled: true, bevelThickness: .015, bevelSize: .012, bevelSegments: 2 });
    geo.center();
    const roda = parte(THREE, geo, cor || "#9aa3ad", { metal: .7, aspereza: .35, contorno: .01 });
    const g = new THREE.Group(); g.add(roda);
    return { obj: g, ancora: "centro", gira: roda, eixo: "z" };
  },
  alavanca(THREE, cor) {
    const g = new THREE.Group();
    g.add(em(parte(THREE, new THREE.ConeGeometry(.2, .32, 3), "#7a7f87", { metal: .4 }), 0, .16, 0));
    g.add(em(parte(THREE, new THREE.BoxGeometry(1.5, .06, .2), cor || "#c58b4a"), 0, .35, 0, 0, 0, -.2));
    g.add(em(parte(THREE, new THREE.BoxGeometry(.3, .26, .3), "#4a90d9"), -.62, .62, 0, 0, 0, -.2));
    return { obj: g, ancora: "base" };
  },
  mola(THREE, cor) {
    class Helice extends THREE.Curve {
      getPoint(k, alvo = new THREE.Vector3()) {
        const a = k * Math.PI * 2 * 7;
        return alvo.set(Math.cos(a) * .2, .05 + k * .7, Math.sin(a) * .2);
      }
    }
    const g = new THREE.Group();
    g.add(parte(THREE, new THREE.TubeGeometry(new Helice(), 280, .03, 10), cor || "#c9ced6", { metal: .8, aspereza: .3, contorno: .008 }));
    g.add(em(parte(THREE, new THREE.CylinderGeometry(.26, .26, .05, 32), "#5a5f66"), 0, .025, 0));
    return { obj: g, ancora: "base" };
  },
  foguete(THREE, cor) {
    const g = new THREE.Group(), c = cor || "#f2f2f0";
    g.add(em(parte(THREE, new THREE.CylinderGeometry(.18, .2, .9, 32), c), 0, .65, 0));
    g.add(em(parte(THREE, new THREE.ConeGeometry(.18, .34, 32), "#ff4a3d"), 0, 1.27, 0));
    g.add(em(parte(THREE, new THREE.CylinderGeometry(.08, .08, .03, 24), "#7fd3ff", { emissivo: .4, contorno: .006 }), 0, .85, .18, Math.PI / 2, 0, 0));
    for (let i = 0; i < 3; i++) {
      const a = i / 3 * Math.PI * 2, aleta = parte(THREE, new THREE.BoxGeometry(.04, .3, .2), "#ff4a3d");
      aleta.position.set(Math.cos(a) * .2, .3, Math.sin(a) * .2); aleta.rotation.y = -a; g.add(aleta);
    }
    g.add(em(parte(THREE, new THREE.CylinderGeometry(.12, .16, .14, 24), "#3b3f46", { metal: .6 }), 0, .14, 0));
    return { obj: g, ancora: "base" };
  },
};

// cartão: a peça do ilustrador (SVG já no traço do canal, montado no Python) num plano voltado para a câmera
export async function cartao(THREE, svg) {
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
  const img = new Image(); img.src = url;
  await img.decode();
  const c = document.createElement("canvas"); c.width = img.naturalWidth || 512; c.height = img.naturalHeight || 512;
  c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
  URL.revokeObjectURL(url);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const geo = new THREE.PlaneGeometry(1, c.height / c.width); geo.translate(0, c.height / c.width / 2, 0);
  const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ map: tex, alphaTest: .5, alphaToCoverage: true,
    side: THREE.DoubleSide, toneMapped: false, fog: false }));
  m.castShadow = true;
  const g = new THREE.Group(); g.add(m);
  return { obj: g, ancora: "base", cartaz: true };
}
