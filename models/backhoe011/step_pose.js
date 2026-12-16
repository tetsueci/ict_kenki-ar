// 小型バックホウ（backhoe011）の可動部。ステップモデルの kenki_pose.js の S = { … } の中へ 1 つ足す形（chain・els・m2・D はそちらのもの）
//   リンクは 2 本の先のピンが重なる角度、シリンダは相手のピンへ向く角度を毎回計算する（元の式は tools/make_backhoe011.py の solve）
mini(k, q) {
  const P = Object.fromEntries(k.parts.map((p) => [p.name, p.pivot])), LV = 310.072, LK = 280.6, tip = P.bucket_cyl1;
  const at = (v) => Math.atan2(v[1], v[0]), yz = (n) => [P[n][1], P[n][2]], sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
  const circ = (a, b, s) => { const d = sub(b, a), n = Math.hypot(...d), t = (LV * LV - LK * LK + n * n) / (2 * n), h = s * Math.sqrt(Math.max(0, LV * LV - t * t)); return [a[0] + (d[0] * t - d[1] * h) / n, a[1] + (d[1] * t + d[0] * h) / n]; };
  const lv = yz("lever"), bk = yz("bucket"), l0 = yz("link"), t0 = [tip[1], tip[2]], far = (s) => Math.hypot(...sub(circ(lv, l0, s), t0)), side = far(1) < far(-1) ? 1 : -1;
  const a = q.bucket * D, r = sub(l0, bk), lk = [bk[0] + r[0] * Math.cos(a) - r[1] * Math.sin(a), bk[1] + r[0] * Math.sin(a) + r[1] * Math.cos(a)], t = circ(lv, lk, side);
  const ang = { turret: q.turret, swing: q.swing, boom: q.boom, arm: q.arm, bucket: q.bucket, blade: q.blade, lever: (at(sub(t, lv)) - at(sub(t0, lv))) / D, link: (at(sub(t, lk)) - at(sub(t0, l0))) / D - q.bucket };
  const M0 = chain(k, ang, {}), par = Object.fromEntries(k.parts.map((p) => [p.name, p]));
  for (const c of ["boom", "arm", "bucket", "blade", "swing"]) for (const [n, m] of [[c + "_cyl0", c + "_cyl1"], [c + "_cyl1", c + "_cyl0"]]) {
    const w = new THREE.Vector3().setFromMatrixPosition(M0[m]).applyMatrix4(M0[par[n].parent].clone().invert()), pp = P[par[n].parent], i = par[n].axis[2] ? [0, 1] : [1, 2];
    const now = [w.x + pp[0] - P[n][0], w.y + pp[1] - P[n][1], w.z + pp[2] - P[n][2]], old = [0, 1, 2].map((j) => P[m][j] - P[n][j]);
    ang[n] = (at(i.map((j) => now[j])) - at(i.map((j) => old[j]))) / D;
  }
  const M = chain(k, ang, {}), e = new THREE.Vector3(0, -637.2, 252.2).applyMatrix4(M.bucket);
  return { parts: els(M), hidden: [], read: `作業半径 ${m2(Math.hypot(e.x, e.y))}／刃先の高さ ${m2(e.z)}` };
},
