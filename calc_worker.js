// calc_worker.js - 都道府県ポリゴンIDW変形計算用 Web Worker

const KM_PER_DEG_LAT = 111.32;
const IDW_K_NEIGHBORS = 6;
const IDW_EPSILON = 0.06;

let origCoords = null; // Float32Array [lat0, lon0, lat1, lon1, ...]
let totalVerts = 0;

self.onmessage = function (e) {
  const msg = e.data;

  if (msg.type === "init") {
    origCoords = msg.origCoords;
    totalVerts = origCoords.length >> 1;
    self.postMessage({ type: "inited", totalVerts });
    return;
  }

  if (msg.type === "warp") {
    if (!origCoords) return;
    const {
      jobId,
      origLat,
      origLon,
      kmPerMin,
      muniLats,
      muniLons,
      muniWarpTimes
    } = msg;

    const gridStep = 0.4;
    const grid = new Map();
    const mCount = muniLats.length;

    for (let i = 0; i < mCount; i++) {
      const wt = muniWarpTimes[i];
      if (!isFinite(wt)) continue;
      const gx = Math.floor(muniLons[i] / gridStep);
      const gy = Math.floor(muniLats[i] / gridStep);
      const key = `${gx},${gy}`;
      let arr = grid.get(key);
      if (!arr) {
        arr = [];
        grid.set(key, arr);
      }
      arr.push(i);
    }

    const cosLat0 = Math.cos((origLat * Math.PI) / 180);
    const kmPerDegLon = KM_PER_DEG_LAT * cosLat0;
    const outCoords = new Float32Array(totalVerts * 2);

    for (let v = 0; v < totalVerts; v++) {
      const vLat = origCoords[v * 2];
      const vLon = origCoords[v * 2 + 1];

      const gx = Math.floor(vLon / gridStep);
      const gy = Math.floor(vLat / gridStep);
      let cands = [];

      for (let rad = 1; rad <= 4; rad++) {
        cands = [];
        for (let dx = -rad; dx <= rad; dx++) {
          for (let dy = -rad; dy <= rad; dy++) {
            const arr = grid.get(`${gx + dx},${gy + dy}`);
            if (arr) {
              for (let k = 0; k < arr.length; k++) cands.push(arr[k]);
            }
          }
        }
        if (cands.length >= IDW_K_NEIGHBORS) break;
      }

      if (cands.length === 0) {
        outCoords[v * 2] = vLat;
        outCoords[v * 2 + 1] = vLon;
        continue;
      }

      const top = new Array(cands.length);
      for (let i = 0; i < cands.length; i++) {
        const idx = cands[i];
        const dLat = muniLats[idx] - vLat;
        const dLon = muniLons[idx] - vLon;
        top[i] = [dLat * dLat + dLon * dLon, muniWarpTimes[idx]];
      }
      top.sort((a, b) => a[0] - b[0]);

      let wSum = 0;
      let tSum = 0;
      const kCount = Math.min(IDW_K_NEIGHBORS, top.length);
      for (let i = 0; i < kCount; i++) {
        const w = 1.0 / (Math.sqrt(top[i][0]) + IDW_EPSILON);
        wSum += w;
        tSum += w * top[i][1];
      }
      const estTime = tSum / wSum;

      const kx = (vLon - origLon) * kmPerDegLon;
      const ky = (vLat - origLat) * KM_PER_DEG_LAT;
      const geoDist = Math.hypot(kx, ky);

      if (geoDist < 0.05) {
        outCoords[v * 2] = origLat;
        outCoords[v * 2 + 1] = origLon;
      } else {
        const scale = (estTime * kmPerMin) / geoDist;
        outCoords[v * 2] = origLat + (ky * scale) / KM_PER_DEG_LAT;
        outCoords[v * 2 + 1] = origLon + (kx * scale) / kmPerDegLon;
      }
    }

    // Transferable Objects でゼロコピー転送
    self.postMessage({ type: "warped", jobId, outCoords }, [outCoords.buffer]);
  }
};