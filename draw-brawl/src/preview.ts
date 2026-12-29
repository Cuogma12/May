import { animationPose, type Motion, type Vec } from "./animation";
import { fighterCanvas, hasDrawing, INK, type FighterDrawing } from "./drawing";

export class FighterPreview {
  private frame = 0;
  private time = 0;
  private previous = 0;
  private lastRender = 0;
  private texture: HTMLCanvasElement | null = null;
  private disposed = false;
  motion: Motion = "idle";

  constructor(
    private canvas: HTMLCanvasElement,
    private drawing: FighterDrawing,
  ) {
    this.invalidate();
    this.frame = requestAnimationFrame(this.tick);
  }
  invalidate(): void {
    this.texture = hasDrawing(this.drawing)
      ? fighterCanvas(this.drawing)
      : null;
    this.canvas.dataset.empty = String(!this.texture);
    this.previous = 0;
  }
  private tick = (timestamp: number): void => {
    if (this.disposed) return;
    this.frame = requestAnimationFrame(this.tick);
    const dt = this.previous
      ? Math.min(0.05, (timestamp - this.previous) / 1000)
      : 0;
    this.previous = timestamp;
    if (document.hidden) return;
    this.time += dt;
    if (timestamp - this.lastRender < 1000 / 30) return;
    this.lastRender = timestamp;
    this.render();
  };
  private render(): void {
    const ctx = this.canvas.getContext("2d")!;
    const w = this.canvas.width,
      h = this.canvas.height;
    ctx.clearRect(0, 0, w, h);
    this.canvas.dataset.motion = this.motion;
    if (!this.texture) return;
    const cycle = (this.time % 1.5) / 1.5;
    const air = this.motion === "jump" && cycle > 0.13 && cycle < 0.85;
    const progress = air ? (cycle - 0.13) / 0.72 : 0;
    const pose = animationPose({
      time: this.time,
      facing: 1,
      speed: this.motion === "walk" ? 5.2 : 0,
      velocityY: air ? -Math.cos(progress * Math.PI) * 9 : 0,
      grounded: !air,
      swing:
        this.motion === "attack" && cycle < 0.48
          ? 0.24 * (1 - cycle / 0.48)
          : 0,
      hurt: 0,
      landing:
        this.motion === "jump" && cycle >= 0.85 && cycle < 0.97
          ? 0.16 * (1 - (cycle - 0.85) / 0.12)
          : 0,
      tall: this.drawing.rig === "tall",
    });
    const z = h / 4.9,
      ground = h * 0.88;
    const x = w * 0.49,
      y =
        ground -
        (this.drawing.rig === "tall" ? 1.75 : 1.48) * z -
        (air ? Math.sin(progress * Math.PI) * z * 0.95 : 0) +
        pose.bob * z;
    ctx.fillStyle = "#262a2415";
    ctx.beginPath();
    ctx.ellipse(x, ground + 6, z * 0.95, z * 0.12, 0, 0, Math.PI * 2);
    ctx.fill();
    const line = (points: Vec[], width: number, color: string) => {
      ctx.beginPath();
      ctx.moveTo(x + points[0].x * z, y + points[0].y * z);
      ctx.quadraticCurveTo(
        x + points[1].x * z,
        y + points[1].y * z,
        x + points[2].x * z,
        y + points[2].y * z,
      );
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.lineWidth = width * z;
      ctx.strokeStyle = color;
      ctx.stroke();
    };
    for (const leg of pose.legs) {
      line([leg.hip, leg.knee, leg.foot], 0.2, INK);
      line([leg.hip, leg.knee, leg.foot], 0.095, this.drawing.bodyColor);
    }
    for (const arm of pose.arms) {
      line([arm.shoulder, arm.elbow, arm.hand], 0.18, INK);
      line([arm.shoulder, arm.elbow, arm.hand], 0.08, this.drawing.bodyColor);
    }
    const height = (this.drawing.rig === "tall" ? 3.1 : 2.5) * z;
    const width = Math.min(
      3.25 * z,
      (height * this.texture.width) / this.texture.height,
    );
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(pose.tilt);
    ctx.scale(pose.scaleX, pose.scaleY);
    ctx.drawImage(this.texture, -width / 2, -height / 2, width, height);
    ctx.restore();
    const hand = pose.arms[1].hand;
    ctx.save();
    ctx.translate(x + hand.x * z, y + hand.y * z);
    ctx.rotate(pose.weaponAngle);
    ctx.scale(z, z);
    ctx.lineWidth = 0.06;
    ctx.strokeStyle = INK;
    if (this.drawing.weapon === "hammer") {
      ctx.beginPath();
      ctx.roundRect(0, -0.06, 0.75, 0.12, 0.04);
      ctx.fillStyle = "#c99b67";
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      ctx.roundRect(0.6, -0.35, 0.43, 0.7, 0.06);
      ctx.fillStyle = "#87b5ee";
      ctx.fill();
      ctx.stroke();
    } else if (this.drawing.weapon === "spear") {
      ctx.beginPath();
      ctx.moveTo(-0.15, 0);
      ctx.lineTo(0.95, 0);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0.9, -0.14);
      ctx.lineTo(1.3, 0);
      ctx.lineTo(0.9, 0.14);
      ctx.closePath();
      ctx.fillStyle = "#d2d5cb";
      ctx.fill();
      ctx.stroke();
    } else {
      ctx.beginPath();
      ctx.roundRect(-0.21, -0.22, 0.48, 0.44, 0.12);
      ctx.fillStyle = "#ff704d";
      ctx.fill();
      ctx.stroke();
    }
    ctx.restore();
  }
  destroy(): void {
    this.disposed = true;
    cancelAnimationFrame(this.frame);
  }
}
