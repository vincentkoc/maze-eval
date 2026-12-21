"use strict";

// Compress the source clip’s 14.5 seconds to 12.5 without changing the ratios.
const FPS = 60;
const FRAMES = 750;
const SLOWEST = 504;
const reference = [
  { name: "Rust", mark: "rust", ms: 166.1, finish: SLOWEST, note: "100% bounds-checked" },
  { name: "Forge 0.3.0", mark: "forge", ms: 63.6, finish: Math.round(224 * SLOWEST / 584), note: "100% bounds-checked" },
  { name: "Rattle", mark: "rattle", ms: 59.4, finish: Math.round(209 * SLOWEST / 584), note: "0% bounds-checked" },
];

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return (sorted[mid] + sorted[Math.floor((sorted.length - 1) / 2)]) / 2e6;
}

const languages = [
  { name: "Rust", mark: "rust", builds: ["rust", "rust_unchecked", "forge"] },
  { name: "Rattle", mark: "rattle", builds: ["rattle", "rattle_checked"] },
  { name: "Zig", mark: "zig", builds: ["zig", "wave", "bidir", "zig_fast", "wave_fast", "bidir_fast", "zig_vec", "zig_vec_fast"] },
  { name: "ASM", mark: "asm", builds: ["asm", "asm_simd"] },
  { name: "C++", mark: "cpp", builds: ["cpp", "cpp_pgo", "cpp_bits"] },
];

const reverseBuilds = new Set(["wave", "wave_fast", "zig_vec", "zig_vec_fast", "asm_simd", "cpp_bits"]);
const buildCount = Object.keys(race.samples_ns).length;
const rounds = race.samples_ns.rattle.length;

function buildLabel(key) {
  const { rustc, forge, rattle, clang } = race.machine;
  const compiler = {
    rust: "rustc " + rustc.split(" ")[1],
    forge: "Forge " + forge,
    rattle: rattle.split("-")[0],
    asm: "x86-64",
    cpp: "Clang " + clang.match(/version (\d+)/)[1],
  };
  if (key === "rust_unchecked") return compiler.rust + " · unchecked";
  if (key === "rust" || key === "forge") return compiler[key] + " · checked";
  if (key === "rattle") return compiler.rattle + " · unchecked";
  if (key === "rattle_checked") return compiler.rattle + " · checked";
  if (key === "asm_simd") return "x86-64 · SIMD";
  if (key === "cpp_bits") return compiler.cpp + " · branchless";
  if (key === "cpp_pgo") return compiler.cpp + " PGO · FIFO";
  if (compiler[key]) return compiler[key] + " · FIFO";
  const mode = key.endsWith("_fast") ? "ReleaseFast" : "ReleaseSafe";
  if (key.startsWith("zig_vec")) return mode + " · AVX2";
  const search = key.startsWith("wave") ? "bitset" : key.startsWith("bidir") ? "2-way BFS" : "FIFO";
  return mode + " · " + search;
}

function finalists(samples) {
  const times = Object.fromEntries(Object.entries(samples).map(([key, ns]) => [key, median(ns)]));
  const lanes = languages.map(({ name, mark, builds }) => {
    // Compare full medians. An exact tie keeps the first listed build.
    const key = builds.reduce((a, b) => times[b] < times[a] ? b : a);
    return { name, mark, key, ms: times[key], note: buildLabel(key),
             reverse: reverseBuilds.has(key), bidir: key.startsWith("bidir") };
  });
  lanes.sort((a, b) => b.ms - a.ms);
  for (const lane of lanes) lane.finish = Math.round(SLOWEST * lane.ms / lanes[0].ms);
  return lanes;
}

const local = finalists(race.samples_ns);

function levels(pops) {
  const depth = [];
  return pops.map(([u, p]) => {
    depth[u] = u === p ? 1 : depth[p] + 1;
    return { u, p, step: depth[u] };
  });
}

const forward = levels(race.trace);
const backward = levels(race.reverse);
// Both traces contain complete layers up to the meeting point. Advance
// the smaller frontier, breaking equal sizes toward the entrance as in Zig.
function twoWayTrace() {
  const layers = [forward, backward].map(trace => {
    const rows = [];
    for (const entry of trace) (rows[entry.step - 1] ??= []).push(entry);
    return rows;
  });
  const depth = [0, 0];
  const trace = [forward[0], backward[0]];
  for (let step = 2; step <= race.path.length; step++) {
    const side = layers[0][depth[0]].length <= layers[1][depth[1]].length ? 0 : 1;
    for (const { u, p } of layers[side][++depth[side]]) trace.push({ u, p, step });
  }
  const meet = layers[0][depth[0]].find(a => layers[1][depth[1]].some(b => b.u === a.u));
  return { trace, meet: meet.u };
}

const twoWay = twoWayTrace();
const clamp = x => Math.min(1, Math.max(0, x));
const lerp = (a, b, t) => a + (b - a) * t;
const ink = "#171717", red = "#ff4718", darkRed = "#dc3608";
const canvas = document.querySelector("canvas");
const ctx = canvas.getContext("2d", { alpha: false });
ctx.scale(canvas.width / 1280, canvas.height / 720);
ctx.lineCap = ctx.lineJoin = "round";
ctx.textBaseline = "middle";

function text(s, x, y, size, weight, color = ink, align = "center", width = null) {
  ctx.save();
  ctx.font = `${weight} ${size}px "Helvetica Neue", Arial, sans-serif`;
  ctx.textAlign = align;
  ctx.fillStyle = color;
  ctx.translate(x, y);
  if (width) ctx.scale(width / ctx.measureText(s).width, 1);
  ctx.fillText(s, 0, 0);
  ctx.restore();
}

function circle(x, y, r, color, stroke = 0) {
  ctx.beginPath();
  ctx.arc(x, y, r, 0, 2 * Math.PI);
  if (stroke) {
    ctx.strokeStyle = color;
    ctx.lineWidth = stroke;
    ctx.stroke();
  } else {
    ctx.fillStyle = color;
    ctx.fill();
  }
}

function line(a, b, width, color) {
  ctx.lineWidth = width;
  ctx.strokeStyle = color;
  ctx.beginPath();
  ctx.moveTo(...a);
  ctx.lineTo(...b);
  ctx.stroke();
}

function mark(type, x) {
  ctx.save();
  ctx.translate(x, 79.5);
  ctx.fillStyle = ink;
  if (type === "rust") {
    for (let i = 0; i < 32; i++) {
      ctx.rotate(Math.PI / 16);
      ctx.fillRect(-1.15, -22.5, 2.3, 4);
    }
    circle(0, 0, 18.6, ink, 4.6);
    for (let i = 0; i < 5; i++) {
      const a = i * 2 * Math.PI / 5;
      const px = 15.5 * Math.sin(a), py = -15.5 * Math.cos(a);
      circle(px, py, 3.5, ink);
      circle(px, py, 1.25, "white");
    }
    text("R", 0, 1, 26, 1000, ink, "center", 26);
    ctx.fillStyle = ink;
    ctx.fillRect(-14, -9, 9, 4);
    ctx.fillRect(-14, 6, 12, 4);
  } else if (type === "cpp") {
    ctx.fill(new Path2D("M0 -24L22 -12V12L0 24L-22 12V-12Z"));
    text("C", -5, 1, 31, 900, "white", "center", 21);
    for (const x of [7, 15]) {
      line([x - 2.5, 0], [x + 2.5, 0], 1.8, "white");
      line([x, -2.5], [x, 2.5], 1.8, "white");
    }
  } else if (type === "asm") {
    for (let side = 0; side < 4; side++) {
      for (let pin = -12; pin <= 12; pin += 8) ctx.fillRect(pin - 2, -23, 4, 7);
      ctx.rotate(Math.PI / 2);
    }
    ctx.fill(new Path2D("M-18 -18H18V18H-18Z M-12 -12H12V12H-12Z M-8 -8H8V8H-8Z"), "evenodd");
  } else if (type === "forge") {
    ctx.fill(new Path2D("M-14 -22H25L28 -19V-9H-14ZM-28 -7H28V6H17V10H23V13H25V22H-18V10H-12V6L-28 1Z"));
  } else if (type === "rattle") {
    ctx.fill(new Path2D("M-27 19L-12 -19H-4L11 19H2L-1 11H-15L-18 19Z M-12 4H-4L-8 -7Z M3 -19H12L27 19H18Z"), "evenodd");
  } else {
    ctx.fill(new Path2D("M-25 -18H24L11 -5H3L-7 7H13L25 -5V18H-24L-11 5H-3L7 -7H-13L-25 5Z"));
  }
  ctx.restore();
}

function header(lane) {
  const widths = { Rust: 89, "Forge 0.3.0": 228, Rattle: 112, Zig: 64, ASM: 98, "C++": 91 };
  const w = widths[lane.name];
  const icon = lane.mark === "rust" ? 45 : 55;
  const left = -(w + icon + 12) / 2;
  mark(lane.mark, left + icon / 2);
  text(lane.name, -left, 82, 43, 850, ink, "right", w);
  if (!lane.key && lane.mark === "forge") {
    ctx.beginPath();
    ctx.roundRect(68, 31, 79, 22, 11);
    ctx.fillStyle = "#fff3e9";
    ctx.fill();
    ctx.strokeStyle = "#f0c2ae";
    ctx.lineWidth = 0.8;
    ctx.stroke();
    text("upcoming", 107, 43, 12.5, 700, "#ac3513", "center", 63);
  }
  if (lane.key) {
    text(lane.note, 0, 139, 21, 550, lane.reverse || lane.bidir ? "#ac3513" : "#216451");
    return;
  }
  text(lane.note, 0, 129, 18, 500, lane.mark === "rattle" ? "#706d68" : "#216451",
       "center", lane.mark === "rattle" ? 171 : 191);
}

// Coordinates are centered on each board. Outside points are the two portals.
function point(u) {
  return [(u % 11 - 5) * 34, 227 + Math.floor(u / 11) * 34];
}
const entrance = [0, 202.5], exit = [0, 535.5];
const walls = new Path2D();
function wall(x, y, dx, dy) {
  walls.moveTo(x, y);
  walls.lineTo(x + dx, y + dy);
}
for (const [u, dirs] of race.maze.entries()) {
  const [x, y] = point(u);
  if (!dirs.includes("N") && u !== 5) wall(x - 17, y - 17, 34, 0);
  if (!dirs.includes("W")) wall(x - 17, y - 17, 0, 34);
  if (u % 11 === 10) wall(x + 17, y - 17, 0, 34);
  if (u >= 88 && u !== 93) wall(x - 17, y + 17, 34, 0);
}

function board(lane, frame, highlight) {
  ctx.strokeStyle = ink;
  ctx.lineWidth = 9.4;
  ctx.stroke(walls);
  const { finish, reverse, bidir } = lane;
  const start = reverse ? exit : entrance;
  const target = bidir ? point(twoWay.meet) : reverse ? entrance : exit;
  const trace = bidir ? twoWay.trace : reverse ? backward : forward;
  const progress = clamp(frame / finish) * (race.path.length + (bidir ? 0 : 1));
  const done = frame >= finish;
  const fade = clamp((frame - finish) / 30);
  if (!bidir) circle(...target, 8.5, red, 3);
  let count = 0;
  function segment(a, b, step) {
    const t = clamp(progress - step + 1);
    if (t === 0) return;
    const tip = [lerp(a[0], b[0], t), lerp(a[1], b[1], t)];
    line(a, tip, 7.2, red);
    if (t < 1) circle(...tip, 6.8, red);
  }
  ctx.globalAlpha = 1 - fade;
  for (const { u, p, step } of trace) {
    if (progress >= step) count++;
    const origin = u === race.path[0] ? entrance : exit;
    segment(u === p ? origin : point(p), point(u), step);
  }
  if (!bidir) segment(point(reverse ? race.path[0] : race.path.at(-1)), target, race.path.length + 1);
  ctx.globalAlpha = 1;
  circle(...start, 6.5, red);
  if (bidir) circle(...exit, 6.5, red);
  const labelY = lane.key ? 582 : 540;
  if (!done) {
    text(`${count} / 99 cells`, -187, labelY, lane.key ? 29 : 20, 500, "#525252", "left");
    return;
  }
  ctx.globalAlpha = fade;
  const route = [entrance, ...race.path.map(point), exit];
  for (let i = 1; i < route.length; i++) line(route[i-1], route[i], 8.7, darkRed);
  circle(...start, 7, darkRed);
  ctx.globalAlpha = 1;
  circle(...target, 10, red);
  const [x, y] = target;
  line([x - 4, y], [x - 1, y + 3], 2.2, "white");
  line([x - 1, y + 3], [x + 4.5, y - 4], 2.2, "white");
  ctx.globalAlpha = clamp((frame - finish) / 15);
  text(`${race.path.length - 1} moves`, -187, labelY, lane.key ? 29 : 20, 600, ink, "left", lane.key ? 132 : 91);
  const score = lane.ms.toFixed(1);
  text(score + " ms", 187, labelY + 1, lane.key ? 45 : 30, 800, highlight ? darkRed : ink, "right", (score.length * 17 + 29) * (lane.key ? 1.6 : 1));
  ctx.globalAlpha = 1;
}

function draw(frame, mode) {
  const original = mode === "reference";
  const lanes = original ? reference : local;
  ctx.fillStyle = "white";
  ctx.fillRect(0, 0, 1280, 720);
  if (!original) {
    text("SLOWEST", 26, 40, 14, 700, "#666", "left");
    text("FASTEST", 1254, 40, 14, 700, darkRed, "right");
    line([112, 40], [1168, 40], 1.4, "#d0d0ce");
    for (const dy of [-5, 5]) line([1161, 40 + dy], [1168, 40], 1.8, "#888");
  }
  const pitch = original ? 1240 / 3 : 1254 / lanes.length;
  const best = Math.min(...lanes.map(l => l.ms));
  lanes.forEach((lane, i) => {
    const cx = 640 + (i - (lanes.length - 1) / 2) * pitch;
    if (i > 0) {
      ctx.font = original ? "20px Georgia, serif" : "15px Georgia, serif";
      ctx.textAlign = "center";
      ctx.fillStyle = "#777";
      ctx.fillText("VS", cx - pitch / 2, original ? 81 : 124);
    }
    ctx.save();
    ctx.translate(cx, original ? 0 : 60);
    if (!original) ctx.scale(0.79, 0.79);
    header(lane);
    ctx.restore();
    ctx.save();
    ctx.translate(cx, original ? 0 : 111);
    if (!original) ctx.scale(0.60, 0.60);
    board(lane, frame, original ? lane.finish !== SLOWEST : lane.ms === best);
    ctx.restore();
  });
  const complete = frame >= SLOWEST + 44;
  const replay = "BFS replay   •   Speed scaled to 250,000 solves";
  const summary = "250,000 solves   •   Median of 12 runs   •   O3   •   Rattle proofs off";
  if (original) {
    text(complete ? summary : replay, 640, 630, 23, 500, "#525252", "center", complete ? 690 : 501);
  } else {
    const cpu = race.machine.cpu.replace(/ \d+-Core Processor$/, "")
      .replace("INTEL(R) XEON(R) PLATINUM", "Intel Xeon Platinum");
    text(complete ? "250,000 solves   •   Median of " + rounds + " runs   •   Rattle proofs off" : replay,
         640, 565, 23, 550, "#333");
    text(cpu + "   •   One Linux CPU   •   Best median per language   •   " + buildCount + " builds",
         640, 607, 17, 500, "#666");
  }
  text("@vincent_koc", 640, 685, 16, 550, "#747474");
}
