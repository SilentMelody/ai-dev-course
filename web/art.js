// Contours are sampled from a continuous height field (marching squares).
function courseArt(canvas) {
  const type = canvas.dataset.art;
  const box = canvas.getBoundingClientRect();
  if (!box.width || !box.height) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.round(box.width * dpr);
  canvas.height = Math.round(box.height * dpr);
  const c = canvas.getContext("2d");
  c.scale(dpr, dpr);
  const w = box.width,
    h = box.height;
  function line(points, color, width = 1, fill) {
    c.beginPath();
    points.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
    if (fill) {
      c.closePath();
      c.fillStyle = fill;
      c.fill();
    }
    c.strokeStyle = color;
    c.lineWidth = width;
    c.lineJoin = "round";
    c.stroke();
  }
  function dot(x, y, r, color) {
    c.beginPath();
    c.arc(x, y, r, 0, Math.PI * 2);
    c.fillStyle = color;
    c.fill();
  }
  if (type === "map") {
    // Keep contour shapes and labels legible on narrow screens.
    const sx = Math.max(w / 520, h / 340);
    c.translate(w - 520 * sx, 0);
    c.scale(sx, h / 290);
    const terrain = (x, y) => {
      const hill = (a, b, s, t) => Math.exp(-((x - a) ** 2 / s ** 2 + (y - b) ** 2 / t ** 2));
      return (
        1.08 * hill(342, 101, 108, 91) +
        0.86 * hill(152, 213, 112, 75) +
        0.65 * hill(506, 255, 110, 103) +
        0.16 * Math.sin(x * 0.018 + y * 0.021) +
        0.045 * Math.cos(y * 0.079 + x * 0.024) +
        0.035 * Math.sin(x * 0.078 - y * 0.039)
      );
    };
    for (let x = 4; x < 525; x += 20) for (let y = 3; y < 292; y += 20) dot(x, y, 0.68, "#678774");
    const grid = 5,
      cols = 106,
      rows = 60;
    const values = Array.from({ length: rows }, (_, j) =>
      Array.from({ length: cols }, (_, i) => terrain(i * grid, j * grid)),
    );
    for (let k = 0; k < 38; k++) {
      const z = -0.3 + k * 0.044;
      c.beginPath();
      for (let j = 0; j < rows - 1; j++)
        for (let i = 0; i < cols - 1; i++) {
          const x = i * grid,
            y = j * grid,
            v = [values[j][i], values[j][i + 1], values[j + 1][i + 1], values[j + 1][i]];
          const corners = [
              [x, y],
              [x + grid, y],
              [x + grid, y + grid],
              [x, y + grid],
            ],
            hits = [];
          for (let a = 0; a < 4; a++) {
            const b = (a + 1) % 4;
            if (v[a] < z === v[b] < z) continue;
            const t = (z - v[a]) / (v[b] - v[a]);
            hits.push(corners[a].map((n, d) => n + t * (corners[b][d] - n)));
          }
          for (let n = 1; n < hits.length; n += 2) {
            c.moveTo(...hits[n - 1]);
            c.lineTo(...hits[n]);
          }
        }
      c.strokeStyle = k % 5 === 0 ? "#829d81" : "#4d7866";
      c.lineWidth = k % 5 === 0 ? 1.05 : 0.82;
      c.stroke();
    }
    c.beginPath();
    c.moveTo(55, 250);
    c.bezierCurveTo(90, 228, 97, 182, 166, 184);
    c.bezierCurveTo(230, 184, 180, 126, 253, 139);
    c.bezierCurveTo(320, 152, 295, 76, 377, 68);
    c.setLineDash([4, 5]);
    c.lineWidth = 2.3;
    c.strokeStyle = "#ffc77c";
    c.stroke();
    c.setLineDash([]);
    [
      [93, 210, "API"],
      [253, 139, "RAG"],
      [377, 68, "AGENT"],
    ].forEach(([x, y, name]) => {
      dot(x, y, 5.6, "#ffd394");
      dot(x, y, 2.2, "#275347");
      c.font = "bold 10px monospace";
      const n = c.measureText(name).width;
      c.fillStyle = "#183e33";
      c.fillRect(x + 9, y - 17, n + 11, 17);
      c.fillStyle = "#f5d8a4";
      c.fillText(name, x + 14, y - 5);
    });
    c.translate(466, 40);
    line(
      [
        [0, -9],
        [-4, 6],
        [0, 3],
        [4, 6],
        [0, -9],
      ],
      "#c3cdb3",
      1,
      "#adc2a7",
    );
    return;
  }
  const palette = [
    ["#dce9d9", "#49735d", "#a9c6a5"],
    ["#f2e1d2", "#976446", "#ddb692"],
    ["#dce7ec", "#557586", "#abc7d2"],
    ["#ede8d4", "#847649", "#d1c59d"],
    ["#e5e0ed", "#76648a", "#c3b4cf"],
    ["#dcebe5", "#547d70", "#accdbc"],
    ["#eedede", "#896867", "#d8b9b5"],
    ["#dce5df", "#576f62", "#b2c4b7"],
  ][Number(type)];
  const [bg, ink, mid] = palette;
  c.fillStyle = bg;
  c.fillRect(0, 0, w, h);
  const scale = Math.min(w / 280, h / 103, 1.5);
  c.translate(w / 2, h / 2);
  c.scale(scale, scale);
  const W = w / scale,
    H = h / scale;
  for (let x = -W / 2 + 6; x < W / 2; x += 9)
    for (let y = -H / 2 + 5; y < H / 2; y += 9) dot(x, y, 0.56, ink + "58");
  // Fine drafting marks establish a shared scale for the eight study diagrams.
  for (const [x, y] of [
    [-W / 2 + 16, -H / 2 + 14],
    [W / 2 - 16, H / 2 - 14],
  ]) {
    line(
      [
        [x - 3, y],
        [x + 3, y],
      ],
      ink + "88",
      0.8,
    );
    line(
      [
        [x, y - 3],
        [x, y + 3],
      ],
      ink + "88",
      0.8,
    );
  }
  const P = (x, y, z) => [x * 0.93 - y * 0.88, (x + y) * 0.36 - z + 13];
  const path = (a, width = 1.4, fill) =>
    line(
      a.map((p) => P(...p)),
      ink,
      width,
      fill,
    );
  function slab(x, y, z, dx, dy, dz) {
    path(
      [
        [x, y + dy, z],
        [x + dx, y + dy, z],
        [x + dx, y + dy, z + dz],
        [x, y + dy, z + dz],
      ],
      1.3,
      mid,
    );
    path(
      [
        [x + dx, y, z],
        [x + dx, y + dy, z],
        [x + dx, y + dy, z + dz],
        [x + dx, y, z + dz],
      ],
      1.3,
      mid,
    );
    path(
      [
        [x, y, z + dz],
        [x + dx, y, z + dz],
        [x + dx, y + dy, z + dz],
        [x, y + dy, z + dz],
      ],
      1.4,
      bg,
    );
  }
  const n = Number(type);
  if (n === 0) {
    slab(-33, -19, -8, 68, 40, 4);
    path(
      [
        [-30, -15, -4],
        [31, -15, -4],
        [31, -22, 36],
        [-30, -22, 36],
      ],
      1.7,
      mid,
    );
    path(
      [
        [-26, -16, 0],
        [27, -16, 0],
        [27, -21, 32],
        [-26, -21, 32],
      ],
      1,
      bg,
    );
    path(
      [
        [-20, -20, 24],
        [-14, -19, 19],
        [-20, -18, 15],
      ],
      1.9,
    );
    path(
      [
        [-11, -18, 15],
        [-1, -18, 15],
      ],
      1.8,
    );
    for (let i = 0; i < 3; i++) for (let j = 0; j < 7; j++) slab(-23 + j * 7, -10 + i * 5, -3, 5, 2, 0);
    path(
      [
        [-5, 7, -3],
        [11, 7, -3],
        [11, 13, -3],
        [-5, 13, -3],
        [-5, 7, -3],
      ],
      0.8,
    );
  } else if (n === 1) {
    const pts = [
      [-61, -5],
      [-47, 19],
      [-24, -22],
      [-14, 9],
      [5, -3],
      [18, -30],
      [34, 17],
      [56, -13],
      [52, 30],
      [5, 32],
    ];
    [
      [0, 1],
      [0, 2],
      [0, 3],
      [1, 3],
      [1, 9],
      [2, 3],
      [2, 4],
      [2, 5],
      [3, 4],
      [3, 9],
      [4, 5],
      [4, 6],
      [4, 7],
      [4, 9],
      [5, 7],
      [6, 7],
      [6, 8],
      [6, 9],
      [7, 8],
      [8, 9],
    ].forEach(([a, b]) => line([pts[a], pts[b]], ink, 1.35));
    pts.forEach(([x, y], i) => {
      dot(x, y, i === 4 ? 7 : 4.6, ink);
      dot(x, y, i === 4 ? 4.5 : 2.7, i === 4 ? mid : bg);
    });
  } else if (n === 2) {
    slab(-54, -12, -3, 29, 24, 17);
    slab(29, -12, -3, 29, 24, 17);
    for (let i = 0; i < 3; i++) {
      const y = -6 + i * 6;
      path(
        [
          [-25, y, 6],
          [-12, y, 6],
          [-3, y - 13, 6],
          [13, y - 13, 6],
          [18, y, 6],
          [29, y, 6],
        ],
        1.6,
      );
    }
    for (const x of [-49, 34])
      for (let j = 0; j < 3; j++)
        path(
          [
            [x + j * 6, -3, 14],
            [x + j * 6, 5, 14],
          ],
          1.4,
        );
  } else if (n === 3) {
    [0, 1, 2].forEach((i) => slab(-29, -25, -14 + i * 12, 58, 50, 4));
    for (let j = 0; j < 3; j++)
      path(
        [
          [-16, -12 + j * 8, 14],
          [14, -12 + j * 8, 14],
        ],
        1,
      );
  } else if (n === 4) {
    slab(-28, -16, -12, 56, 32, 40);
    for (const x of [-13, 10]) {
      let [a, b] = P(x, 16, 13);
      dot(a, b, 3.2, ink);
    }
    path(
      [
        [-8, 16, 0],
        [7, 16, 0],
      ],
      1.8,
    );
    path(
      [
        [0, -3, 28],
        [0, -3, 37],
      ],
      1.6,
    );
    dot(...P(0, -3, 38), 3, ink);
  } else if (n === 5) {
    [
      [-45, 0, -19, -18],
      [-45, 0, -19, 23],
      [-8, -18, 29, 0],
      [-8, 23, 29, 0],
    ].forEach(([x, y, a, b]) =>
      path([
        [x, y, 5],
        [(x + a) / 2, y, 5],
        [(x + a) / 2, b, 5],
        [a, b, 5],
      ]),
    );
    [
      [-51, -5],
      [-20, -24],
      [-20, 17],
      [28, -5],
    ].forEach(([x, y]) => slab(x, y, 0, 14, 12, 9));
  } else if (n === 6) {
    slab(-36, -18, -7, 72, 36, 3);
    [10, 19, 30, 43].forEach((v, i) => slab(-28 + i * 15, -8, -4, 10, 16, v));
  } else {
    slab(-27, -25, -10, 54, 46, 5);
    path(
      [
        [-13, 4, -5],
        [-13, 4, 37],
      ],
      2.3,
    );
    path(
      [
        [-13, 4, 37],
        [14, 4, 37],
        [9, 4, 29],
        [14, 4, 21],
        [-13, 4, 21],
      ],
      1.3,
      mid,
    );
  }
}
const artObserver = new ResizeObserver((entries) => entries.forEach(({ target }) => courseArt(target)));
function observeArt() {
  artObserver.disconnect();
  document.querySelectorAll("canvas[data-art]").forEach((el) => artObserver.observe(el));
}
