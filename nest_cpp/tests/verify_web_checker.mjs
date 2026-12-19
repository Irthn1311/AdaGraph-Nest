/**
 * Automated verifier using the official IT Hackathon 2026 web checker engine
 * (https://it-hackathon-2026.vercel.app/assets/layoutAnalysis.worker-ClhI_8TV.js).
 *
 * Usage: node tests/verify_web_checker.mjs <input.json> <output_for_web.json>
 */
import fs from "fs";
import https from "https";
import path from "path";

const WORKER_URL = "https://it-hackathon-2026.vercel.app/assets/layoutAnalysis.worker-ClhI_8TV.js";

function fetchText(url) {
  return new Promise((res, rej) => {
    https.get(url, (r) => {
      if (r.statusCode !== 200) return rej(new Error(`HTTP ${r.statusCode}`));
      let s = "";
      r.on("data", (c) => (s += c));
      r.on("end", () => res(s));
    }).on("error", rej);
  });
}

function displayCode(index) {
  let t = index + 1;
  let out = "";
  while (t > 0) {
    t--;
    out = String.fromCharCode(65 + (t % 26)) + out;
    t = Math.floor(t / 26);
  }
  return out;
}

const [, , inPath, outPath] = process.argv;
if (!inPath || !outPath) {
  console.error("Usage: node verify_web_checker.mjs <input.json> <output_for_web.json>");
  process.exit(1);
}

const wjs = await fetchText(WORKER_URL);
const code = wjs.slice(0, wjs.indexOf("const Y=self;")) + "\nmodule.exports = { Mt, F };";
const mod = { exports: {} };
new Function("module", "exports", code)(mod, mod.exports);
const { Mt, F } = mod.exports;

const inD = JSON.parse(fs.readFileSync(inPath, "utf8"));
const outD = JSON.parse(fs.readFileSync(outPath, "utf8"));
const fname = path.basename(inPath);
const Se = (e) => {
  const t = Number(e.toFixed(6));
  return Object.is(t, -0) ? 0 : t;
};

const pieces = inD.pieces.map((p, i) => ({
  id: `${fname}::${displayCode(i)}`,
  count: p.quantity,
  polygon: p.vertices,
  circleRadius: p.radius,
}));
const byId = new Map(pieces.map((p) => [p.id, p]));

const items = outD.placements.map((rec, idx) => {
  const ref = rec.piece_ref || `${fname}::${rec.piece_id}`;
  const p = byId.get(ref);
  if (!p) throw new Error(`Unknown piece_ref ${ref} at #${idx}`);
  if (p.circleRadius !== undefined) {
    return {
      uid: `p-${idx}`,
      piece: p.id,
      kit: rec.set_id,
      rot: 0,
      x: Se(rec.center[0] - p.circleRadius),
      y: Se(rec.center[1] - p.circleRadius),
    };
  }
  const n = rec.vertices;
  for (const deg of [0, 90, 180, 270]) {
    const s = F(p.polygon, deg, 0, 0);
    const rx = Se(n[0][0] - s[0][0]);
    const ry = Se(n[0][1] - s[0][1]);
    if (F(p.polygon, deg, rx, ry).every(([c, mv], h) => Math.abs(c - n[h][0]) < 1e-5 && Math.abs(mv - n[h][1]) < 1e-5)) {
      return { uid: `p-${idx}`, piece: p.id, kit: rec.set_id, rot: deg, x: rx, y: ry };
    }
  }
  if (typeof rec.rotation === "number" && typeof rec.x === "number" && typeof rec.y === "number") {
    return { uid: `p-${idx}`, piece: p.id, kit: rec.set_id, rot: rec.rotation, x: rec.x, y: rec.y };
  }
  throw new Error(`Could not fit rotation at #${idx}`);
});

const prob = { L: inD.L, W: inD.W, g: 1, pieces };
const sources = [{ name: fname, pieces: pieces.map((p) => ({ id: p.id, count: p.count })) }];
const res = Mt({ problem: prob, sources, items, cutItems: [] });
console.log(JSON.stringify({ valid: res.valid, n: res.n, WA_mm2: res.WA, util: res.util, errorCount: res.errorCount }));
if (!res.valid) {
  console.error("First errors:", res.firstErrors);
  process.exit(2);
}
