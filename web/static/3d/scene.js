/**
 * Kedai Kopi Gayo — Ambient 3D Background (Three.js 0.160)
 * Obsidian & Brass theme — subtle, estetik, tidak mengganggu konten
 */
(function () {
  const container = document.getElementById('gayo-3d-container');
  if (!container || typeof THREE === 'undefined') return;

  const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
  let reduced = mq.matches;
  mq.addEventListener('change', e => { reduced = e.matches; });

  const W = () => window.innerWidth;
  const H = () => window.innerHeight;

  const scene    = new THREE.Scene();
  const camera   = new THREE.PerspectiveCamera(55, W() / H(), 0.1, 120);
  camera.position.set(0, 0, 10);

  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: false, powerPreference: 'low-power' });
  renderer.setSize(W(), H());
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.2));
  renderer.setClearColor(0x000000, 0);
  container.appendChild(renderer.domElement);

  /* ── Pencahayaan minimal & estetik ── */
  scene.add(new THREE.AmbientLight(0x1a1612, 1.2));
  const key = new THREE.DirectionalLight(0xbca37f, 1.8);
  key.position.set(6, 8, 4);
  scene.add(key);
  const fill = new THREE.DirectionalLight(0x8b7355, 0.6);
  fill.position.set(-8, -4, -3);
  scene.add(fill);

  /* ── Partikel debu emas — lebih banyak, lebih halus ── */
  const N = 180;
  const pos = new Float32Array(N * 3);
  const vel = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) {
    pos[i * 3]     = (Math.random() - 0.5) * 20;
    pos[i * 3 + 1] = (Math.random() - 0.5) * 16;
    pos[i * 3 + 2] = (Math.random() - 0.5) * 10;
    vel[i * 3]     = (Math.random() - 0.5) * 0.002;
    vel[i * 3 + 1] = Math.random() * 0.003 + 0.001;   // naik pelan
    vel[i * 3 + 2] = (Math.random() - 0.5) * 0.001;
  }
  const pGeo = new THREE.BufferGeometry();
  pGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const pMat = new THREE.PointsMaterial({
    color: 0xd4b896,
    size: 0.045,
    transparent: true,
    opacity: 0.45,
    sizeAttenuation: true,
  });
  const dust = new THREE.Points(pGeo, pMat);
  scene.add(dust);

  /* ── Cincin-cincin halus melayang (ambient rings) ── */
  const ringsMat = new THREE.MeshBasicMaterial({
    color: 0xbca37f,
    transparent: true,
    opacity: 0.06,
    wireframe: false,
    side: THREE.DoubleSide,
  });
  const ringsGroup = new THREE.Group();
  [[3.5, 0.03], [5.2, 0.025], [7.0, 0.018]].forEach(([r, t]) => {
    const geo = new THREE.TorusGeometry(r, t, 8, 80);
    const mesh = new THREE.Mesh(geo, ringsMat);
    mesh.rotation.x = Math.PI / 2 + (Math.random() - 0.5) * 0.6;
    mesh.rotation.z = (Math.random() - 0.5) * 0.4;
    ringsGroup.add(mesh);
  });
  ringsGroup.position.set(W() < 768 ? 0 : 2.5, -0.5, -2);
  scene.add(ringsGroup);

  /* ── Resize ── */
  window.addEventListener('resize', () => {
    camera.aspect = W() / H();
    camera.updateProjectionMatrix();
    renderer.setSize(W(), H());
    ringsGroup.position.x = W() < 768 ? 0 : 2.5;
  });

  /* ── Mouse parallax halus ── */
  let mx = 0, my = 0, tx = 0, ty = 0;
  window.addEventListener('mousemove', e => {
    mx = (e.clientX / W()) * 2 - 1;
    my = -(e.clientY / H()) * 2 + 1;
  });

  /* ── Animate ── */
  let visible = true;
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; });

  const posArr = pGeo.attributes.position.array;
  let t = 0;

  function animate() {
    requestAnimationFrame(animate);
    if (!visible || reduced) return;
    t += 0.004;

    /* partikel naik, wrap ke bawah */
    for (let i = 0; i < N; i++) {
      posArr[i * 3]     += vel[i * 3];
      posArr[i * 3 + 1] += vel[i * 3 + 1];
      posArr[i * 3 + 2] += vel[i * 3 + 2];
      if (posArr[i * 3 + 1] > 8) posArr[i * 3 + 1] = -8;
    }
    pGeo.attributes.position.needsUpdate = true;

    /* cincin berputar sangat pelan */
    ringsGroup.rotation.y += 0.0008;
    ringsGroup.rotation.x += 0.0003;

    /* parallax kamera */
    tx += (mx * 0.3 - tx) * 0.03;
    ty += (my * 0.2 - ty) * 0.03;
    camera.position.x = tx;
    camera.position.y = ty;
    camera.lookAt(0, 0, 0);

    renderer.render(scene, camera);
  }
  animate();
})();
