// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
// Exemplo de efeito do motor de bonecos: o canhão de Newton num globo de mesa. Três tiros cada vez mais rápidos; o
// último dá a volta no globo. Gravidade de verdade (μ/r²), integrada com passo fixo de 1/480 s: o mesmo t dá sempre
// o mesmo quadro. Só usa o kit que a página entrega (nada de import, rede ou relógio).
export function efeito(kit, cena) {
  const { THREE, V, clamp } = kit;
  const RG = .36, base = V(kit.palco.meio, 2.3, kit.palco.z - .7);   // flutua entre os personagens, acima das cabeças
  const globoG = new THREE.Group(); globoG.position.copy(base); cena.add(globoG);
  const mapa = kit.textura(512, 256, 21, (g, w, h, r) => {
    g.fillStyle = "#123c6b"; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 40; i++) {
      g.fillStyle = `rgba(${90 + r() * 40},${100 + r() * 40},${55 + r() * 20},.9)`;
      g.beginPath(); g.ellipse(r() * w, h * .2 + r() * h * .6, 8 + r() * 40, 5 + r() * 22, r() * 3, 0, 7); g.fill();
    }
  });
  const globo = new THREE.Mesh(new THREE.SphereGeometry(RG, 64, 48), new THREE.MeshStandardMaterial({ map: mapa, roughness: .55 }));
  globo.castShadow = true; globoG.add(globo);
  const anel = kit.bloco(new THREE.TorusGeometry(.2, .012, 12, 64), kit.mat("#9fe8ff", { emissivo: 2.5 }), base.x, base.y - RG - .08, base.z,
                        { sombra: false, rx: Math.PI / 2 });
  cena.add(anel);                                                     // base magnética: o globo flutua sobre ela
  // montanha com o canhão no alto do globo
  const morro = new THREE.Group(); morro.position.y = RG - .012; globoG.add(morro);
  morro.add(kit.bloco(new THREE.ConeGeometry(.075, .085, 24), kit.mat("#6d5a48", { aspereza: .9 }), 0, .0425, 0));
  morro.add(kit.bloco(new THREE.ConeGeometry(.028, .032, 24), kit.mat("#f4f4f4"), 0, .07, 0));
  const canhao = new THREE.Group(); canhao.position.y = .088; morro.add(canhao);
  canhao.add(kit.bloco(new THREE.CylinderGeometry(.009, .012, .06, 16), kit.mat("#24262b", { metal: .8, aspereza: .35 }), .02, .006, 0, { rz: -Math.PI / 2 }));

  // trajetórias: a bala mais rápida dá a volta em P_ORB segundos (velocidade de órbita circular)
  const R0 = RG + .086, angCanhao = .05 / R0, P_ORB = 2.4;
  const VC = 2 * Math.PI * R0 / P_ORB, MU = VC * VC * R0, DT = 1 / 480;
  const ac = (x, y) => { const r3 = Math.pow(x * x + y * y, 1.5); return [-MU * x / r3, -MU * y / r3]; };
  function voo(fator) {
    let x = 0, y = R0, vx = VC * fator, vy = 0, ang = 0, t = 0, tipo = "voa";
    const pts = [[x, y]];
    while (t < P_ORB * 1.2) {
      const [ax1, ay1] = ac(x, y), [ax2, ay2] = ac(x + vx * DT / 2, y + vy * DT / 2);
      const [ax3, ay3] = ac(x + (vx + ax1 * DT / 2) * DT / 2, y + (vy + ay1 * DT / 2) * DT / 2);
      const [ax4, ay4] = ac(x + (vx + ax2 * DT / 2) * DT, y + (vy + ay2 * DT / 2) * DT);
      const a0 = Math.atan2(x, y);
      x += DT * (vx + DT * (ax1 + ax2 + ax3) / 6); y += DT * (vy + DT * (ay1 + ay2 + ay3) / 6);
      vx += DT * (ax1 + 2 * ax2 + 2 * ax3 + ax4) / 6; vy += DT * (ay1 + 2 * ay2 + 2 * ay3 + ay4) / 6;
      let da = Math.atan2(x, y) - a0; if (da < -Math.PI) da += 2 * Math.PI; if (da > Math.PI) da -= 2 * Math.PI; ang += da;
      t += DT;
      if (Math.round(t * 480) % 4 === 0) pts.push([x, y]);
      if (Math.hypot(x, y) <= RG + .008) { tipo = "pousa"; break; }
      if (ang >= 2 * Math.PI - angCanhao) { tipo = "bate"; break; }
    }
    pts.push([x, y]);
    return { pts, dur: t, tipo };
  }
  const cores = ["#ffb14a", "#ffd23f", "#5ef2c8"];
  const BALAS = [.5, .8, 1].map((f, i) => {
    const v = voo(f);
    const bala = kit.bloco(new THREE.SphereGeometry(.011, 16, 12), kit.mat("#24262b", { metal: .8 }), 0, 0, 0, { sombra: false });
    bala.visible = false; globoG.add(bala);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(v.pts.flatMap(([x, y]) => [x, y, .004]), 3));
    const rastro = new THREE.Points(geo, new THREE.PointsMaterial({ color: new THREE.Color(cores[i]), size: 5, sizeAttenuation: false, toneMapped: false }));
    rastro.visible = false; globoG.add(rastro);
    return { ...v, bala, rastro, t0: kit.inicio + i * 1.3 };
  });
  return {
    atualizar(t) {
      globo.rotation.y = t * .12;
      globoG.position.y = base.y + .006 * Math.sin(t * 1.4);
      let recuo = 0;
      for (const B of BALAS) {
        const d = t - B.t0, vis = d >= 0;
        recuo += d > 0 && d < .4 ? Math.exp(-d * 9) * .012 : 0;
        const idx = Math.min(B.pts.length - 1, Math.floor(clamp(d / B.dur) * (B.pts.length - 1)));
        B.bala.visible = vis && (d < B.dur || B.tipo === "pousa");
        if (vis) B.bala.position.set(B.pts[idx][0], B.pts[idx][1], .004);
        B.rastro.visible = vis; B.rastro.geometry.setDrawRange(0, Math.max(1, idx + 1));
      }
      canhao.position.x = -recuo;
    },
  };
}
