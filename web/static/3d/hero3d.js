/**
 * Kedai Kopi Gayo — Hero 3D Showcase
 * Objek detail, lighting cinematic, animasi halus
 */
(function () {
  const canvas = document.getElementById('hero-3d-canvas');
  if (!canvas || typeof THREE === 'undefined') return;

  const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
  let reduced = mq.matches;
  mq.addEventListener('change', e => { reduced = e.matches; });

  const W = () => canvas.clientWidth  || 500;
  const H = () => canvas.clientHeight || 500;

  const scene  = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, W() / H(), 0.1, 100);
  camera.position.set(0, 0.3, 7.5);

  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(0x000000, 0);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.4;

  function resize() {
    renderer.setSize(W(), H(), false);
    camera.aspect = W() / H();
    camera.updateProjectionMatrix();
  }
  resize();
  new ResizeObserver(resize).observe(canvas.parentElement);

  /* ═══ PENCAHAYAAN CINEMATIC ═══ */
  // Ambient hangat
  scene.add(new THREE.AmbientLight(0x7a5c38, 3.5));
  // Key light — atas kanan depan
  const key = new THREE.DirectionalLight(0xfff5e0, 8.0);
  key.position.set(4, 6, 7);
  scene.add(key);
  // Fill — kiri depan, hangat
  const fill = new THREE.DirectionalLight(0xffcf80, 4.0);
  fill.position.set(-5, 0, 5);
  scene.add(fill);
  // Rim — belakang bawah, biru keunguan untuk kontur
  const rim = new THREE.DirectionalLight(0xc8b4f0, 1.5);
  rim.position.set(0, -4, -5);
  scene.add(rim);
  // Point bawah — ground bounce
  const bounce = new THREE.PointLight(0xd4a060, 2.5, 10);
  bounce.position.set(0, -3, 2);
  scene.add(bounce);

  /* ═══ MATERIAL ═══ */
  // Porselen hitam mengkilap — seperti keramik premium
  const matPorcelain = new THREE.MeshStandardMaterial({
    color: 0x1e1810, roughness: 0.08, metalness: 0.0,
  });
  // Kuningan gilded
  const matGold = new THREE.MeshStandardMaterial({
    color: 0xd4a84b, roughness: 0.15, metalness: 1.0,
  });
  // Coklat kopi matte
  const matCoffee = new THREE.MeshStandardMaterial({
    color: 0x4a2e18, roughness: 0.55, metalness: 0.05,
  });
  // Kertas/kemasan krem
  const matPaper = new THREE.MeshStandardMaterial({
    color: 0xf0e2c0, roughness: 0.75, metalness: 0.0,
  });
  // Kaca bening (V60)
  const matGlass = new THREE.MeshStandardMaterial({
    color: 0xd0e8f0, roughness: 0.05, metalness: 0.0,
    transparent: true, opacity: 0.55,
  });
  // Plastik putih (V60 ring)
  const matWhite = new THREE.MeshStandardMaterial({
    color: 0xe8e0d0, roughness: 0.4, metalness: 0.0,
  });

  /* ═══ HELPERS ═══ */
  function lathe(pts, segs = 64) {
    return new THREE.LatheGeometry(pts.map(([x,y]) => new THREE.Vector2(x, y)), segs);
  }
  function mesh(geo, mat) { return new THREE.Mesh(geo, mat); }
  function torus(r, t, r2 = 12, r3 = 64) { return new THREE.TorusGeometry(r, t, r2, r3); }
  function cyl(rt, rb, h, s = 32) { return new THREE.CylinderGeometry(rt, rb, h, s); }
  function box(w, h, d) { return new THREE.BoxGeometry(w, h, d); }
  function sphere(r, ws = 32, hs = 24) { return new THREE.SphereGeometry(r, ws, hs); }

  /* ════════════════════════════════════════
     OBJEK 1 — CANGKIR ESPRESSO DETAIL
  ════════════════════════════════════════ */
  function makeCup() {
    const g = new THREE.Group();

    // Badan cangkir (lathe smooth)
    const bodyGeo = lathe([
      [0.05, -0.75], [0.62, -0.75], [0.70, -0.70],
      [0.80, -0.50], [0.84, -0.20], [0.88, 0.10],
      [0.90, 0.40],  [0.88, 0.68],  [0.82, 0.75],
      [0.05, 0.75]
    ]);
    const cup = mesh(bodyGeo, matPorcelain);
    g.add(cup);

    // Bagian dalam (gelap)
    const innerGeo = lathe([
      [0.05, 0.74], [0.76, 0.74], [0.80, 0.68],
      [0.80, 0.30], [0.76, -0.60], [0.05, -0.65]
    ]);
    const inner = mesh(innerGeo, new THREE.MeshStandardMaterial({ color: 0x0d0a08, roughness: 0.9 }));
    g.add(inner);

    // Bibir atas — gold rim
    const lipRing = mesh(torus(0.86, 0.025, 12, 80), matGold);
    lipRing.rotation.x = Math.PI / 2;
    lipRing.position.y = 0.74;
    g.add(lipRing);

    // Handle — torus elips
    const hGeo = new THREE.TorusGeometry(0.38, 0.055, 14, 40, Math.PI * 1.1);
    const handle = mesh(hGeo, matPorcelain);
    handle.position.set(0.9, 0.08, 0);
    handle.rotation.z = -Math.PI * 0.08;
    g.add(handle);

    // Gold accent strip di badan
    const stripGeo = lathe([
      [0.835, 0.0], [0.880, 0.0], [0.880, -0.04], [0.835, -0.04]
    ], 64);
    g.add(mesh(stripGeo, matGold));

    // Alas (piring cangkir)
    const saucerGeo = lathe([
      [0.06, -0.84], [0.30, -0.88], [1.30, -0.88],
      [1.40, -0.84], [1.42, -0.80], [1.38, -0.78],
      [0.90, -0.78], [0.76, -0.76], [0.06, -0.76]
    ]);
    g.add(mesh(saucerGeo, matPorcelain));

    // Gold ring pada alas
    const sRing = mesh(torus(1.38, 0.018, 10, 80), matGold);
    sRing.rotation.x = Math.PI / 2;
    sRing.position.y = -0.80;
    g.add(sRing);

    // Kopi di dalam (lingkaran coklat gelap)
    const coffeeGeo = new THREE.CircleGeometry(0.74, 48);
    const coffee = mesh(coffeeGeo, new THREE.MeshStandardMaterial({ color: 0x1a0d05, roughness: 0.95, metalness: 0 }));
    coffee.rotation.x = -Math.PI / 2;
    coffee.position.y = 0.70;
    g.add(coffee);

    return g;
  }

  /* ════════════════════════════════════════
     OBJEK 2 — BIJI KOPI (cluster)
  ════════════════════════════════════════ */
  function makeBean() {
    const g = new THREE.Group();

    function singleBean(scale, rx, ry, rz, px, py, pz) {
      const b = new THREE.Group();
      // Bentuk biji — sphere stretch
      const geo = sphere(1.0, 48, 36);
      geo.scale(0.9, 0.62, 0.52);
      const bMesh = mesh(geo, matCoffee);
      b.add(bMesh);
      // Lipatan tengah
      const cr = mesh(torus(0.52, 0.030, 10, 48, Math.PI * 1.85), matGold);
      cr.rotation.z = Math.PI / 2;
      cr.scale.y = 0.35;
      b.add(cr);
      // Kilau permukaan
      const sheen = mesh(sphere(0.98, 24, 18), new THREE.MeshStandardMaterial({
        color: 0x7a4a28, roughness: 0.25, metalness: 0.3,
        transparent: true, opacity: 0.4,
      }));
      sheen.scale.set(0.9, 0.62, 0.52);
      b.add(sheen);

      b.scale.setScalar(scale);
      b.rotation.set(rx, ry, rz);
      b.position.set(px, py, pz);
      return b;
    }

    // Biji utama tengah
    g.add(singleBean(1.15, 0, 0.3, 0.1, 0, 0, 0));
    // Biji kanan bawah
    g.add(singleBean(0.78, 0.4, -0.5, 0.3, 0.9, -0.55, 0.2));
    // Biji kiri atas
    g.add(singleBean(0.72, -0.3, 0.8, -0.2, -0.85, 0.5, -0.1));
    // Biji belakang
    g.add(singleBean(0.65, 0.6, 0.2, 0.5, 0.2, 0.3, -0.5));

    // Halo cahaya di sekeliling (orbit rings)
    for (let i = 0; i < 3; i++) {
      const halo = mesh(
        torus(1.6 + i * 0.45, 0.012, 6, 80),
        new THREE.MeshStandardMaterial({
          color: 0xd4a84b, roughness: 0.1, metalness: 1,
          transparent: true, opacity: 0.18 - i * 0.04
        })
      );
      halo.rotation.x = Math.PI / 2 + i * 0.4;
      halo.rotation.z = i * 0.6;
      g.add(halo);
    }

    return g;
  }

  /* ════════════════════════════════════════
     OBJEK 3 — V60 GLASS DRIPPER
  ════════════════════════════════════════ */
  function makeV60() {
    const g = new THREE.Group();

    // Kerucut kaca (lathe)
    const coneGeo = lathe([
      [0.10, 0.90], [0.40, 0.70], [0.80, 0.30],
      [1.20, -0.20], [1.52, -0.80], [1.55, -0.90],
    ]);
    g.add(mesh(coneGeo, matGlass));

    // Ring bibir putih
    const topRing = mesh(torus(1.55, 0.06, 14, 72), matWhite);
    topRing.rotation.x = Math.PI / 2;
    topRing.position.y = 0.90;
    g.add(topRing);

    // Handle kiri-kanan (tab)
    [-1, 1].forEach(side => {
      const tab = mesh(box(0.28, 0.14, 0.12), matWhite);
      tab.position.set(side * 1.66, 0.90, 0);
      g.add(tab);
    });

    // Rusuk spiral dalam (8 buah)
    for (let i = 0; i < 8; i++) {
      const angle = (i / 8) * Math.PI * 2;
      const rib = mesh(
        new THREE.BoxGeometry(0.022, 1.5, 0.018),
        new THREE.MeshStandardMaterial({ color: 0xd0e8f0, roughness: 0.1, transparent: true, opacity: 0.5 })
      );
      rib.position.set(Math.cos(angle) * 0.6, 0, Math.sin(angle) * 0.6);
      rib.rotation.y = -angle;
      rib.rotation.z = -0.52;
      g.add(rib);
    }

    // Leher bawah
    const neck = mesh(cyl(0.14, 0.10, 0.5, 24), matGlass);
    neck.position.y = -1.15;
    g.add(neck);
    const neckRing = mesh(torus(0.14, 0.022, 10, 36), matGold);
    neckRing.rotation.x = Math.PI / 2;
    neckRing.position.y = -0.90;
    g.add(neckRing);

    // Filter kertas dalam (krem)
    const filterGeo = lathe([
      [0.08, 0.80], [0.35, 0.60], [0.72, 0.15],
      [1.08, -0.35], [1.35, -0.75]
    ]);
    const filterMesh = mesh(filterGeo, new THREE.MeshStandardMaterial({
      color: 0xf5ead0, roughness: 0.9, metalness: 0,
      transparent: true, opacity: 0.85,
    }));
    g.add(filterMesh);

    // Bubuk kopi di dalam filter
    const groundGeo = lathe([
      [0.08, -0.0], [0.55, -0.1], [0.75, -0.2], [0.08, -0.2]
    ]);
    g.add(mesh(groundGeo, new THREE.MeshStandardMaterial({ color: 0x2a1508, roughness: 0.95 })));

    return g;
  }

  /* ════════════════════════════════════════
     OBJEK 4 — KEMASAN KOPI PREMIUM
  ════════════════════════════════════════ */
  function makeBag() {
    const g = new THREE.Group();

    // Badan kantong (lathe untuk kelengkungan sisi)
    // Kita pakai BoxGeometry tapi dengan subdivisi + vertex displacement
    const bagShape = new THREE.Shape();
    bagShape.moveTo(-0.75, -1.1);
    bagShape.lineTo(-0.78, -0.3);
    bagShape.bezierCurveTo(-0.80, 0.4, -0.72, 0.9, -0.60, 1.05);
    bagShape.lineTo(0.60, 1.05);
    bagShape.bezierCurveTo(0.72, 0.9, 0.80, 0.4, 0.78, -0.3);
    bagShape.lineTo(0.75, -1.1);
    bagShape.closePath();

    const extSettings = {
      depth: 0.52,
      bevelEnabled: true,
      bevelSize: 0.025,
      bevelThickness: 0.02,
      bevelSegments: 2
    };
    const bagGeo = new THREE.ExtrudeGeometry(bagShape, extSettings);
    bagGeo.center();
    const bag = mesh(bagGeo, new THREE.MeshStandardMaterial({
      color: 0x1a1208, roughness: 0.35, metalness: 0.3,
    }));
    g.add(bag);

    // Label cream di tengah
    const labelShape = new THREE.Shape();
    labelShape.moveTo(-0.55, -0.38);
    labelShape.lineTo(-0.55, 0.38);
    labelShape.lineTo(0.55, 0.38);
    labelShape.lineTo(0.55, -0.38);
    labelShape.closePath();
    const labelGeo = new THREE.ExtrudeGeometry(labelShape, { depth: 0.015, bevelEnabled: false });
    labelGeo.center();
    const label = mesh(labelGeo, matPaper);
    label.position.z = 0.265;
    g.add(label);

    // Bingkai gold pada label
    const framePoints = [
      [-0.52, -0.35], [0.52, -0.35], [0.52, 0.35], [-0.52, 0.35], [-0.52, -0.35]
    ];
    const framePts3D = framePoints.map(([x, y]) => new THREE.Vector3(x, y, 0.28));
    const frameCurve = new THREE.CatmullRomCurve3(framePts3D, true);
    const frameGeo = new THREE.TubeGeometry(frameCurve, 80, 0.012, 8, true);
    g.add(mesh(frameGeo, matGold));

    // Teks "GAYO" simulasi — tiga bar horizontal
    [-0.08, 0.0, 0.08].forEach((y, i) => {
      const bar = mesh(box(0.4 - i * 0.06, 0.018, 0.012), matGold);
      bar.position.set(0, y, 0.278);
      g.add(bar);
    });

    // Segel lipat atas (seal)
    const sealGeo = new THREE.BoxGeometry(1.52, 0.22, 0.52);
    const seal = mesh(sealGeo, new THREE.MeshStandardMaterial({
      color: 0x2a1e10, roughness: 0.3, metalness: 0.5
    }));
    seal.position.y = 1.05;
    g.add(seal);

    // Garis kuningan segel
    const sealLine = mesh(box(1.55, 0.03, 0.56), matGold);
    sealLine.position.y = 0.945;
    g.add(sealLine);

    // Lubang gantungan
    const hole = mesh(torus(0.08, 0.025, 10, 28), matGold);
    hole.rotation.x = Math.PI / 2;
    hole.position.set(0, 1.14, 0);
    g.add(hole);

    // Lekukan bawah
    const baseFold = mesh(box(1.52, 0.18, 0.52), new THREE.MeshStandardMaterial({
      color: 0x120e08, roughness: 0.4, metalness: 0.4
    }));
    baseFold.position.y = -1.0;
    g.add(baseFold);

    return g;
  }

  /* ════ Daftarkan model ════ */
  const models = {
    cup:  { obj: makeCup(),  label: 'Cangkir Espresso' },
    bean: { obj: makeBean(), label: 'Biji Arabika Gayo' },
    v60:  { obj: makeV60(),  label: 'V60 Pour Over'    },
    bag:  { obj: makeBag(),  label: 'Kemasan Premium'  },
  };

  const pivot = new THREE.Group();
  scene.add(pivot);
  let current = 'cup';
  pivot.add(models[current].obj);

  /* ════ Efek cahaya ambient melayang ════ */
  const sparkCount = 40;
  const sparkGeo   = new THREE.BufferGeometry();
  const sparkPos   = new Float32Array(sparkCount * 3);
  const sparkPhase = [];
  for (let i = 0; i < sparkCount; i++) {
    const r = 2.0 + Math.random() * 0.8;
    const theta = Math.random() * Math.PI * 2;
    const phi   = Math.acos(2 * Math.random() - 1);
    sparkPos[i*3]   = r * Math.sin(phi) * Math.cos(theta);
    sparkPos[i*3+1] = r * Math.cos(phi);
    sparkPos[i*3+2] = r * Math.sin(phi) * Math.sin(theta);
    sparkPhase.push(Math.random() * Math.PI * 2);
  }
  sparkGeo.setAttribute('position', new THREE.BufferAttribute(sparkPos, 3));
  const sparkMat = new THREE.PointsMaterial({
    color: 0xf0c060, size: 0.045, transparent: true, opacity: 0.55, sizeAttenuation: true
  });
  const sparks = new THREE.Points(sparkGeo, sparkMat);
  pivot.add(sparks);

  /* ════ API global ════ */
  window.GayoHero = {
    show(key) {
      if (key === current || !models[key]) return;
      pivot.remove(models[current].obj);
      current = key;
      pivot.add(models[current].obj);
      pivot.rotation.y = 0;
      pivot.rotation.x = 0;
      autoRotate = true;
      const lbl = document.getElementById('hero3d-label');
      if (lbl) lbl.textContent = models[current].label;
    }
  };

  /* ════ Drag / touch ════ */
  let isDragging = false, lastX = 0, lastY = 0, velX = 0, velY = 0, autoRotate = true;

  canvas.addEventListener('mousedown', e => { isDragging = true; autoRotate = false; lastX = e.clientX; lastY = e.clientY; velX = velY = 0; });
  window.addEventListener('mouseup',   () => { isDragging = false; });
  window.addEventListener('mousemove', e => {
    if (!isDragging) return;
    velX = (e.clientX - lastX) * 0.014; velY = (e.clientY - lastY) * 0.009;
    pivot.rotation.y += velX; pivot.rotation.x += velY;
    lastX = e.clientX; lastY = e.clientY;
  });
  canvas.addEventListener('touchstart', e => { isDragging = true; autoRotate = false; lastX = e.touches[0].clientX; lastY = e.touches[0].clientY; }, { passive: true });
  window.addEventListener('touchend',   () => { isDragging = false; });
  window.addEventListener('touchmove',  e => {
    if (!isDragging) return;
    velX = (e.touches[0].clientX - lastX) * 0.014; velY = (e.touches[0].clientY - lastY) * 0.009;
    pivot.rotation.y += velX; pivot.rotation.x += velY;
    lastX = e.touches[0].clientX; lastY = e.touches[0].clientY;
  }, { passive: true });

  /* ════ Animate ════ */
  let visible = true, t = 0;
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; });
  const spArr = sparkGeo.attributes.position.array;

  function animate() {
    requestAnimationFrame(animate);
    if (!visible) return;
    t += 0.016;

    if (!reduced) {
      if (autoRotate) {
        pivot.rotation.y += 0.007;
        pivot.rotation.x = Math.sin(t * 0.18) * 0.10;
      } else {
        velX *= 0.90; velY *= 0.90;
        pivot.rotation.y += velX; pivot.rotation.x += velY;
        if (Math.abs(velX) < 0.001 && Math.abs(velY) < 0.001) autoRotate = true;
      }
      // sparks orbital
      for (let i = 0; i < sparkCount; i++) {
        const ph = sparkPhase[i];
        const r  = 1.9 + Math.sin(t * 0.7 + ph) * 0.3;
        const th = (i / sparkCount) * Math.PI * 2 + t * 0.04 + ph * 0.1;
        const ph2 = Math.acos(Math.sin(t * 0.25 + ph));
        spArr[i*3]   = r * Math.sin(ph2) * Math.cos(th);
        spArr[i*3+1] = r * Math.cos(ph2);
        spArr[i*3+2] = r * Math.sin(ph2) * Math.sin(th);
      }
      sparkGeo.attributes.position.needsUpdate = true;
      sparkMat.opacity = 0.35 + Math.sin(t * 1.1) * 0.15;
    }
    renderer.render(scene, camera);
  }
  animate();
})();
