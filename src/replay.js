"use strict";

// Screen time from the 60 Hz clip, independent of the machine that opens it.
const FPS = 60;
const FRAMES = 870;
const SLOWEST = 584;
const reference = [
  { name: "Rust", mark: "rust", ms: 166.1, finish: 584, note: "100% bounds-checked" },
  { name: "Forge 0.3.0", mark: "forge", ms: 63.6, finish: 224, note: "100% bounds-checked" },
  { name: "Rattle", mark: "rattle", ms: 59.4, finish: 209, note: "0% bounds-checked" },
];

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  return (sorted[5] + sorted[6]) / 2e6;
}

const local = [
  { name: "Rust", mark: "rust", key: "rust", note: "FIFO · fixed buffers" },
  { name: "Zig", mark: "zig", key: "zig", note: "FIFO · fixed buffers" },
  { name: "Zig Wave", mark: "zig", key: "wave", note: "u128 · reverse BFS", reverse: true },
];
for (const lane of local) lane.ms = median(race.samples_ns[lane.key]);
const slowestMs = Math.max(...local.map(lane => lane.ms));
for (const lane of local) lane.finish = Math.round(SLOWEST * lane.ms / slowestMs);

function levels(pops) {
  const depth = [];
  return pops.map(([u, p]) => {
    depth[u] = u === p ? 1 : depth[p] + 1;
    return { u, p, step: depth[u] };
  });
}

const forward = levels(race.trace);
const backward = levels(race.reverse);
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
  const widths = { Rust: 89, "Forge 0.3.0": 228, Rattle: 112, Zig: 64, "Zig Wave": 186 };
  const w = widths[lane.name];
  const icon = lane.mark === "rust" ? 45 : 55;
  const left = -(w + icon + 12) / 2;
  mark(lane.mark, left + icon / 2);
  text(lane.name, -left, 82, 43, 850, ink, "right", w);
  if (lane.mark === "forge") {
    ctx.beginPath();
    ctx.roundRect(68, 31, 79, 22, 11);
    ctx.fillStyle = "#fff3e9";
    ctx.fill();
    ctx.strokeStyle = "#f0c2ae";
    ctx.lineWidth = 0.8;
    ctx.stroke();
    text("upcoming", 107, 43, 12.5, 700, "#ac3513", "center", 63);
  }
  text(lane.note, 0, 129, 18, 500, lane.mark === "rattle" ? "#706d68" : "#216451",
       "center", lane.mark === "rattle" ? 171 : lane.key ? null : 191);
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

function board(lane, frame, slow) {
  ctx.strokeStyle = ink;
  ctx.lineWidth = 9.4;
  ctx.stroke(walls);
  const { finish, reverse } = lane;
  const start = reverse ? exit : entrance;
  const target = reverse ? entrance : exit;
  const trace = reverse ? backward : forward;
  const progress = clamp(frame / finish) * (race.path.length + 1);
  const done = frame >= finish;
  const fade = clamp((frame - finish) / 30);
  circle(...target, 8.5, red, 3);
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
    segment(u === p ? start : point(p), point(u), step);
  }
  segment(point(reverse ? race.path[0] : race.path.at(-1)), target, race.path.length + 1);
  ctx.globalAlpha = 1;
  circle(...start, 6.5, red);
  if (!done) {
    text(`${count} / 99 cells`, -187, 540, 20, 500, "#525252", "left");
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
  text(`${race.path.length - 1} moves`, -187, 540, 20, 600, ink, "left", 91);
  const score = lane.ms.toFixed(1);
  text(score + " ms", 187, 541, 30, 800, slow ? ink : darkRed, "right", score.length * 17 + 29);
  ctx.globalAlpha = 1;
}

function draw(frame, mode) {
  const original = mode === "reference";
  const lanes = original ? reference : local;
  ctx.fillStyle = "white";
  ctx.fillRect(0, 0, 1280, 720);
  for (const x of [433.33, 846.67]) {
    ctx.font = "20px Georgia, serif";
    ctx.textAlign = "center";
    ctx.fillStyle = "#737373";
    ctx.fillText("VS", x, 81);
  }
  lanes.forEach((lane, i) => {
    ctx.save();
    ctx.translate(640 + (i - 1) * 1240 / 3, 0);
    header(lane);
    board(lane, frame, lane.finish === SLOWEST);
    ctx.restore();
  });
  const replay = "BFS replay   •   Speed scaled to 250,000 solves";
  const summary = "250,000 solves   •   Median of 12 runs   •   O3   •   Rattle proofs off";
  const localNote = `${race.machine.cpu}   •   250,000 solves   •   Median of 12 runs`;
  const caption = frame < 648 ? replay : original ? summary : localNote;
  text(caption, 640, 638, 23, 500, "#525252", "center",
       caption === replay ? 501 : original ? 690 : null);
}
