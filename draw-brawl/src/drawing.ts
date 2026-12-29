export const INK = "#262a24";
export const COLORS = [
  "#262a24",
  "#ff704d",
  "#b9e47b",
  "#87b5ee",
  "#f6cd58",
  "#f3a6bf",
  "#ffffff",
];
export type Tool = "pen" | "eraser" | "eye";
export type Rig = "round" | "tall" | "wide";
export type Weapon = "fist" | "hammer" | "spear";
export interface Point {
  x: number;
  y: number;
}
export interface Stroke {
  points: Point[];
  color: string;
  width: number;
  tool: Tool;
  fill?: string;
  closed?: boolean;
}
export interface FighterDrawing {
  name: string;
  rig: Rig;
  weapon: Weapon;
  strokes: Stroke[];
  bodyColor: string;
}
export function blankDrawing(name = "Quái của tôi"): FighterDrawing {
  return {
    name,
    rig: "round",
    weapon: "fist",
    strokes: [],
    bodyColor: INK,
  };
}
export const WEAPONS = {
  fist: {
    name: "Găng đấm",
    note: "Nhanh & gọn",
    damage: 9,
    range: 1.8,
    cooldown: 0.36,
    force: 5.8,
  },
  hammer: {
    name: "Búa tạ",
    note: "Chậm mà thấm",
    damage: 19,
    range: 2.05,
    cooldown: 0.85,
    force: 10.5,
  },
  spear: {
    name: "Cây giáo",
    note: "Giữ khoảng cách",
    damage: 12,
    range: 2.75,
    cooldown: 0.62,
    force: 6.2,
  },
} as const;

function ellipse(x: number, y: number, rx: number, ry: number): Point[] {
  return Array.from({ length: 48 }, (_, i) => ({
    x: x + Math.cos((i / 48) * Math.PI * 2) * rx,
    y: y + Math.sin((i / 48) * Math.PI * 2) * ry,
  }));
}

export function preset(rig: Rig = "round", color = "#b9e47b"): FighterDrawing {
  const torso =
    rig === "tall"
      ? [
          { x: 250, y: 340 },
          { x: 227, y: 226 },
          { x: 241, y: 109 },
          { x: 275, y: 81 },
          { x: 329, y: 105 },
          { x: 352, y: 241 },
          { x: 330, y: 340 },
        ]
      : rig === "wide"
        ? [
            { x: 170, y: 319 },
            { x: 182, y: 240 },
            { x: 219, y: 192 },
            { x: 321, y: 184 },
            { x: 389, y: 219 },
            { x: 414, y: 312 },
            { x: 343, y: 343 },
            { x: 230, y: 344 },
          ]
        : [
            { x: 201, y: 315 },
            { x: 184, y: 242 },
            { x: 211, y: 168 },
            { x: 245, y: 177 },
            { x: 264, y: 127 },
            { x: 298, y: 173 },
            { x: 344, y: 150 },
            { x: 354, y: 198 },
            { x: 386, y: 236 },
            { x: 371, y: 315 },
            { x: 319, y: 347 },
            { x: 254, y: 350 },
          ];
  const eyeY = rig === "tall" ? 204 : 246;
  const eyeX = rig === "tall" ? 288 : 282;
  const strokes: Stroke[] = [
    {
      points: torso,
      color: INK,
      fill: color,
      width: 5,
      tool: "pen",
      closed: true,
    },
    { points: [{ x: eyeX, y: eyeY }], color: INK, width: 48, tool: "eye" },
    {
      points: [
        { x: eyeX - 23, y: eyeY + 55 },
        { x: eyeX + 4, y: eyeY + 65 },
        { x: eyeX + 36, y: eyeY + 46 },
      ],
      color: INK,
      width: 5,
      tool: "pen",
    },
    {
      points: [
        { x: eyeX + 3, y: eyeY + 61 },
        { x: eyeX + 10, y: eyeY + 47 },
        { x: eyeX + 19, y: eyeY + 56 },
      ],
      color: INK,
      fill: "#fff",
      width: 3,
      tool: "pen",
      closed: true,
    },
  ];
  return {
    name: rig === "tall" ? "Cao Kều" : rig === "wide" ? "Bé Bè" : "Bé Cục Súc",
    rig,
    weapon: "fist",
    strokes,
    bodyColor: color,
  };
}

export function paintStroke(
  ctx: CanvasRenderingContext2D,
  stroke: Stroke,
): void {
  const points = stroke.points;
  if (!points.length) return;
  ctx.save();
  ctx.globalCompositeOperation =
    stroke.tool === "eraser" ? "destination-out" : "source-over";
  ctx.strokeStyle = stroke.color;
  ctx.lineWidth = stroke.width;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  if (stroke.tool === "eye") {
    ctx.beginPath();
    ctx.ellipse(
      points[0].x,
      points[0].y,
      stroke.width * 0.58,
      stroke.width * 0.63,
      -0.12,
      0,
      Math.PI * 2,
    );
    ctx.fillStyle = "#fff";
    ctx.fill();
    ctx.lineWidth = 4;
    ctx.strokeStyle = INK;
    ctx.stroke();
    ctx.beginPath();
    ctx.ellipse(
      points[0].x + 5,
      points[0].y + 1,
      stroke.width * 0.23,
      stroke.width * 0.31,
      0.1,
      0,
      Math.PI * 2,
    );
    ctx.fillStyle = INK;
    ctx.fill();
    ctx.restore();
    return;
  }
  ctx.beginPath();
  ctx.moveTo(points[0].x, points[0].y);
  if (points.length === 1) {
    ctx.lineTo(points[0].x + 0.1, points[0].y + 0.1);
  } else if (stroke.closed) {
    const loop = [...points, points[0], points[1]];
    ctx.moveTo((loop[0].x + loop[1].x) / 2, (loop[0].y + loop[1].y) / 2);
    for (let i = 1; i < loop.length - 1; i++) {
      ctx.quadraticCurveTo(
        loop[i].x,
        loop[i].y,
        (loop[i].x + loop[i + 1].x) / 2,
        (loop[i].y + loop[i + 1].y) / 2,
      );
    }
    ctx.closePath();
  } else {
    for (let i = 1; i < points.length; i++) {
      const next = points[i + 1] ?? points[i];
      ctx.quadraticCurveTo(
        points[i].x,
        points[i].y,
        (points[i].x + next.x) / 2,
        (points[i].y + next.y) / 2,
      );
    }
  }
  if (stroke.fill) {
    ctx.fillStyle = stroke.fill;
    ctx.fill();
  }
  ctx.stroke();
  ctx.restore();
}

export function drawRig(
  ctx: CanvasRenderingContext2D,
  color: string,
  time = 0,
): void {
  const sway = Math.sin(time * 3) * 6;
  const paths = [
    [
      { x: 226, y: 323 },
      { x: 214 + sway, y: 382 },
      { x: 191 + sway, y: 421 },
      { x: 220 + sway, y: 423 },
    ],
    [
      { x: 337, y: 323 },
      { x: 350 - sway, y: 378 },
      { x: 371 - sway, y: 419 },
      { x: 393 - sway, y: 419 },
    ],
    [
      { x: 213, y: 252 },
      { x: 161, y: 277 + sway },
      { x: 147, y: 322 + sway },
    ],
    [
      { x: 361, y: 253 },
      { x: 409, y: 282 - sway },
      { x: 428, y: 244 - sway },
    ],
  ];
  for (const points of paths) {
    paintStroke(ctx, { points, color: INK, width: 14, tool: "pen" });
    paintStroke(ctx, { points, color, width: 6, tool: "pen" });
  }
  for (const [x, y] of [
    [147, 323 + sway],
    [428, 244 - sway],
  ]) {
    paintStroke(ctx, {
      points: ellipse(x, y, 13, 14),
      closed: true,
      fill: color,
      color: INK,
      width: 4,
      tool: "pen",
    });
  }
}

export function renderDrawing(
  canvas: HTMLCanvasElement,
  drawing: FighterDrawing,
  rig = true,
  time = 0,
): void {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const scale = Math.min(canvas.width / 580, canvas.height / 500);
  ctx.save();
  ctx.translate(
    (canvas.width - 580 * scale) / 2,
    (canvas.height - 500 * scale) / 2,
  );
  ctx.scale(scale, scale);
  const empty = !drawing.strokes.some((s) => s.tool !== "eraser");
  canvas.dataset.empty = String(empty);
  if (rig && !empty) {
    const bounds = drawingBounds(drawing);
    const sx = Math.min(1.7, Math.max(0.4, (bounds.width - 64) / 200));
    const sy = Math.min(1.6, Math.max(0.4, (bounds.height - 64) / 200));
    ctx.save();
    ctx.translate(
      bounds.x + bounds.width / 2 - 282 * sx,
      bounds.y + bounds.height / 2 - 240 * sy,
    );
    ctx.scale(sx, sy);
    drawRig(ctx, drawing.bodyColor, time);
    ctx.restore();
  }
  // Erasing the drawing must not erase the generated limbs.
  const layer = document.createElement("canvas");
  layer.width = 580;
  layer.height = 500;
  const ink = layer.getContext("2d")!;
  for (const stroke of drawing.strokes) paintStroke(ink, stroke);
  ctx.drawImage(layer, 0, 0);
  ctx.restore();
}

export function drawingBounds(drawing: FighterDrawing): {
  x: number;
  y: number;
  width: number;
  height: number;
} {
  let minX = Infinity,
    maxX = -Infinity,
    minY = Infinity,
    maxY = -Infinity;
  for (const stroke of drawing.strokes) {
    if (stroke.tool === "eraser") continue;
    for (const p of stroke.points) {
      minX = Math.min(minX, p.x);
      maxX = Math.max(maxX, p.x);
      minY = Math.min(minY, p.y);
      maxY = Math.max(maxY, p.y);
    }
  }
  if (!Number.isFinite(minX))
    return { x: 180, y: 130, width: 220, height: 230 };
  return {
    x: Math.max(0, minX - 32),
    y: Math.max(0, minY - 32),
    width: Math.max(50, maxX - minX + 64),
    height: Math.max(50, maxY - minY + 64),
  };
}

export function fighterCanvas(drawing: FighterDrawing): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = 580;
  canvas.height = 500;
  renderDrawing(canvas, drawing, false);
  const bounds = drawingBounds(drawing);
  const cropped = document.createElement("canvas");
  cropped.width = Math.ceil(bounds.width);
  cropped.height = Math.ceil(bounds.height);
  cropped
    .getContext("2d")!
    .drawImage(
      canvas,
      bounds.x,
      bounds.y,
      bounds.width,
      bounds.height,
      0,
      0,
      bounds.width,
      bounds.height,
    );
  return cropped;
}

export function hasDrawing(drawing: FighterDrawing): boolean {
  const canvas = fighterCanvas(drawing);
  const data = canvas
    .getContext("2d")!
    .getImageData(0, 0, canvas.width, canvas.height).data;
  let visible = 0;
  for (let i = 3; i < data.length; i += 4) if (data[i] > 80) visible++;
  return visible >= 120;
}

export class DrawingEditor {
  private redoStack: Stroke[] = [];
  private current: Stroke | null = null;
  private pointer: number | null = null;
  private resize: ResizeObserver;
  tool: Tool = "pen";
  color = INK;
  width = 7;
  constructor(
    private canvas: HTMLCanvasElement,
    public drawing: FighterDrawing,
    private changed: () => void,
    private limited: () => void = () => {},
  ) {
    this.resize = new ResizeObserver(() => {
      const rect = canvas.getBoundingClientRect();
      canvas.width = Math.max(
        1,
        Math.round(rect.width * Math.min(devicePixelRatio || 1, 2)),
      );
      canvas.height = Math.max(
        1,
        Math.round(rect.height * Math.min(devicePixelRatio || 1, 2)),
      );
      this.render();
    });
    this.resize.observe(canvas);
    canvas.addEventListener("pointerdown", this.down);
    canvas.addEventListener("pointermove", this.move);
    canvas.addEventListener("pointerup", this.up);
    canvas.addEventListener("pointercancel", this.cancel);
    canvas.addEventListener("lostpointercapture", this.cancel);
    this.render();
  }
  private point(event: PointerEvent): Point {
    const rect = this.canvas.getBoundingClientRect();
    const scale = Math.min(rect.width / 580, rect.height / 500);
    return {
      x: Math.max(
        0,
        Math.min(
          580,
          (event.clientX - rect.left - (rect.width - 580 * scale) / 2) / scale,
        ),
      ),
      y: Math.max(
        0,
        Math.min(
          500,
          (event.clientY - rect.top - (rect.height - 500 * scale) / 2) / scale,
        ),
      ),
    };
  }
  private down = (event: PointerEvent): void => {
    if (event.button !== 0 || this.pointer !== null) return;
    if (this.drawing.strokes.length >= 400) {
      this.limited();
      return;
    }
    event.preventDefault();
    this.pointer = event.pointerId;
    this.canvas.setPointerCapture(event.pointerId);
    this.current = {
      points: [this.point(event)],
      color: this.color,
      width:
        this.tool === "eye"
          ? 30
          : this.tool === "eraser"
            ? this.width * 4
            : this.width,
      tool: this.tool,
    };
    this.render();
  };
  private move = (event: PointerEvent): void => {
    if (
      !this.current ||
      event.pointerId !== this.pointer ||
      this.tool === "eye"
    )
      return;
    if (this.current.points.length >= 2500) return;
    const point = this.point(event);
    const last = this.current.points.at(-1)!;
    if (Math.hypot(point.x - last.x, point.y - last.y) < 1.5) return;
    this.current.points.push(point);
    this.render();
  };
  private up = (event: PointerEvent): void => {
    if (!this.current || event.pointerId !== this.pointer) return;
    if (
      this.drawing.strokes.length === 0 &&
      this.current.tool === "pen" &&
      this.current.color !== "#ffffff"
    ) {
      this.drawing.bodyColor = this.current.color;
    }
    this.drawing.strokes.push(this.current);
    this.current = null;
    this.pointer = null;
    this.redoStack = [];
    this.render();
    this.changed();
  };
  private cancel = (): void => {
    this.current = null;
    this.pointer = null;
    this.render();
  };
  render(): void {
    renderDrawing(
      this.canvas,
      this.current
        ? { ...this.drawing, strokes: [...this.drawing.strokes, this.current] }
        : this.drawing,
    );
  }
  undo(): void {
    const stroke = this.drawing.strokes.pop();
    if (stroke) this.redoStack.push(stroke);
    this.render();
    this.changed();
  }
  redo(): void {
    const stroke = this.redoStack.pop();
    if (stroke) this.drawing.strokes.push(stroke);
    this.render();
    this.changed();
  }
  clear(): void {
    this.drawing.strokes = [];
    this.redoStack = [];
    this.render();
    this.changed();
  }
  get canUndo(): boolean {
    return this.drawing.strokes.length > 0;
  }
  get canRedo(): boolean {
    return this.redoStack.length > 0;
  }
  destroy(): void {
    this.resize.disconnect();
    this.canvas.removeEventListener("pointerdown", this.down);
    this.canvas.removeEventListener("pointermove", this.move);
    this.canvas.removeEventListener("pointerup", this.up);
    this.canvas.removeEventListener("pointercancel", this.cancel);
    this.canvas.removeEventListener("lostpointercapture", this.cancel);
  }
}
