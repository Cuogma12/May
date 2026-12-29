import {
  Application,
  Container,
  Graphics,
  Sprite,
  Text,
  Texture,
} from "pixi.js";
import { fighterCanvas, type FighterDrawing } from "./drawing";
import { animationPose, rotatePoint, type Vec } from "./animation";
import {
  DuelSimulation,
  emptyControls,
  initPhysics,
  type Controls,
  type Outcome,
} from "./physics";

const KEYMAP = [
  { left: "KeyA", right: "KeyD", jump: "KeyW", attack: "KeyF" },
  { left: "ArrowLeft", right: "ArrowRight", jump: "ArrowUp", attack: "KeyL" },
] as const;
interface Callbacks {
  update: (hp: [number, number], seconds: number) => void;
  ended: (outcome: Outcome) => void;
  pause: () => void;
}
export class Arena {
  private app = new Application();
  private scene = new Container();
  private background = new Graphics();
  private limbs: Graphics[] = [];
  private weapons: Graphics[] = [];
  private sprites: Sprite[] = [];
  private particles: { text: Text; life: number; x: number; y: number }[] = [];
  private sim!: DuelSimulation;
  private keys = new Set<string>();
  private controls: [Controls, Controls] = [emptyControls(), emptyControls()];
  private stopped = false;
  private disposed = false;
  private ready = false;
  private accumulator = 0;
  private countdown = 2.5;
  private announced = false;
  private zoom = 1;
  private offsetY = 0;
  private countdownText = new Text({
    text: "3",
    style: {
      fontFamily: "Bricolage Grotesque Variable, sans-serif",
      fontSize: 92,
      fontWeight: "800",
      fill: "#262a24",
      stroke: { color: "#fffdf4", width: 8 },
    },
  });
  constructor(
    private host: HTMLElement,
    private drawings: [FighterDrawing, FighterDrawing],
    private bot: boolean,
    private callbacks: Callbacks,
  ) {}

  async init(): Promise<void> {
    await initPhysics();
    if (this.disposed) return;
    await this.app.init({
      resizeTo: this.host,
      backgroundAlpha: 0,
      antialias: true,
      resolution: Math.min(devicePixelRatio || 1, 2),
      autoDensity: true,
      preference: "webgl",
    });
    this.ready = true;
    if (this.disposed) {
      this.app.destroy(true);
      return;
    }
    this.sim = new DuelSimulation(this.drawings, this.bot);
    this.host.append(this.app.canvas);
    this.app.canvas.setAttribute("aria-label", "Sàn đấu Nét Chiến");
    this.app.stage.addChild(this.scene);
    this.scene.addChild(this.background);
    this.sim.fighters.forEach((f) => {
      const limbs = new Graphics();
      this.limbs.push(limbs);
      this.scene.addChild(limbs);
      const sprite = new Sprite(Texture.from(fighterCanvas(f.drawing)));
      sprite.anchor.set(0.5);
      this.sprites.push(sprite);
      this.scene.addChild(sprite);
      const weapon = new Graphics();
      this.weapons.push(weapon);
      this.scene.addChild(weapon);
    });
    this.countdownText.anchor.set(0.5);
    this.app.stage.addChild(this.countdownText);
    window.addEventListener("keydown", this.keydown);
    window.addEventListener("keyup", this.keyup);
    window.addEventListener("blur", this.lostFocus);
    document.addEventListener("visibilitychange", this.visibility);
    this.app.ticker.add(this.tick);
    this.host.dataset.ready = "true";
  }
  private keydown = (e: KeyboardEvent): void => {
    if (
      e.target instanceof HTMLInputElement ||
      e.target instanceof HTMLTextAreaElement
    )
      return;
    if (
      KEYMAP.some((map) => Object.values(map).includes(e.code as never)) ||
      e.code === "Escape"
    )
      e.preventDefault();
    if (e.code === "Escape" && !e.repeat) this.callbacks.pause();
    this.keys.add(e.code);
  };
  private keyup = (e: KeyboardEvent): void => {
    this.keys.delete(e.code);
  };
  private visibility = (): void => {
    if (document.hidden) this.lostFocus();
  };
  private lostFocus = (): void => {
    this.keys.clear();
    this.controls = [emptyControls(), emptyControls()];
    if (!this.stopped && !this.announced) this.callbacks.pause();
  };
  setPaused(value: boolean): void {
    this.stopped = value;
    this.keys.clear();
    this.controls = [emptyControls(), emptyControls()];
    this.accumulator = 0;
  }
  setTouch(control: keyof Controls, pressed: boolean): void {
    this.controls[0][control] = pressed;
  }
  private tick = (): void => {
    if (this.disposed) return;
    const dt = Math.min(this.app.ticker.deltaMS / 1000, 0.1);
    if (!this.stopped) {
      if (this.countdown > 0) this.countdown -= dt;
      else {
        this.countdown = Math.max(-1, this.countdown - dt);
        this.accumulator += dt;
        while (this.accumulator >= 1 / 60 && !this.sim.outcome) {
          const inputs = this.controls.map((touch, i) =>
            Object.fromEntries(
              Object.entries(KEYMAP[i]).map(([action, key]) => [
                action,
                touch[action as keyof Controls] || this.keys.has(key),
              ]),
            ),
          ) as unknown as [Controls, Controls];
          this.sim.step(inputs);
          this.accumulator -= 1 / 60;
          for (const hit of this.sim.hits) {
            const text = new Text({
              text: `-${hit.damage}`,
              style: {
                fontFamily: "Bricolage Grotesque Variable, sans-serif",
                fontSize: 24,
                fontWeight: "800",
                fill: "#ff704d",
                stroke: { color: "#fffdf4", width: 4 },
              },
            });
            text.anchor.set(0.5);
            this.scene.addChild(text);
            this.particles.push({ text, x: hit.x, y: hit.y, life: 0.7 });
          }
        }
      }
      for (const particle of this.particles) particle.life -= dt;
    }
    this.draw();
    this.callbacks.update(
      [this.sim.fighters[0].hp, this.sim.fighters[1].hp],
      Math.max(0, Math.ceil(60 - this.sim.elapsed)),
    );
    if (this.sim.outcome && !this.announced) {
      this.announced = true;
      this.callbacks.ended(this.sim.outcome);
    }
  };
  private draw(): void {
    const w = this.app.screen.width;
    const h = this.app.screen.height;
    this.zoom = Math.min(w / 21, h / 10.8);
    const z = this.zoom;
    this.scene.position.set((w - 24 * z) / 2, 0);
    this.offsetY = h * 0.76 - 10 * z;
    const y = this.offsetY + 10 * z;
    const bg = this.background.clear();
    bg.ellipse(12 * z, y + 1.8 * z, 8.4 * z, 0.55 * z).fill({
      color: "#262a24",
      alpha: 0.07,
    });
    bg.roundRect(4 * z + 5, y + 8, 16 * z, 0.65 * z, 8).fill("#262a24");
    bg.roundRect(4 * z, y, 16 * z, 0.65 * z, 8)
      .fill("#d3eaa5")
      .stroke({ color: "#262a24", width: 3 });
    for (let x = 4.5; x < 20; x += 1)
      bg.moveTo(x * z, y + 0.32 * z)
        .lineTo((x + 0.28) * z, y + 0.65 * z)
        .stroke({ color: "#262a24", width: 1, alpha: 0.2 });
    this.sim.fighters.forEach((f, i) => {
      const p = f.body.translation();
      const sprite = this.sprites[i];
      const bodyX = p.x * z;
      const pose = animationPose({
        time: this.sim.elapsed,
        speed: f.movement * 5.2,
        velocityY: f.body.linvel().y,
        grounded: f.grounded,
        facing: f.facing,
        swing: f.swing,
        hurt: f.flash,
        landing: f.landing,
        tall: f.drawing.rig === "tall",
      });
      const bodyY =
        (f.grounded
          ? y - (f.drawing.rig === "tall" ? 1.75 : 1.48) * z
          : p.y * z + this.offsetY) +
        pose.bob * z;
      const bodyAngle = f.body.rotation() * 0.3 + pose.tilt;
      const height = (f.drawing.rig === "tall" ? 3.1 : 2.5) * z;
      const ratio = sprite.texture.width / sprite.texture.height;
      sprite.scale.set(
        (Math.min(height * ratio, 3.25 * z) / sprite.texture.width) *
          pose.scaleX *
          f.facing,
        (height / sprite.texture.height) * pose.scaleY,
      );
      sprite.position.set(bodyX, bodyY);
      sprite.rotation = bodyAngle;
      sprite.tint = f.flash > 0 ? "#ff9374" : "#ffffff";
      const limb = this.limbs[i].clear();
      const screenPoint = (point: Vec) => {
        const rotated = rotatePoint(point, bodyAngle * 0.65);
        return { x: bodyX + rotated.x * z, y: bodyY + rotated.y * z };
      };
      const drawLimb = (a: Vec, b: Vec, c: Vec) => {
        const start = screenPoint(a),
          middle = screenPoint(b),
          end = screenPoint(c);
        limb
          .moveTo(start.x, start.y)
          .quadraticCurveTo(middle.x, middle.y, end.x, end.y)
          .stroke({
            color: "#262a24",
            width: z * 0.22,
            cap: "round",
            join: "round",
          });
        limb
          .moveTo(start.x, start.y)
          .quadraticCurveTo(middle.x, middle.y, end.x, end.y)
          .stroke({
            color: f.drawing.bodyColor,
            width: z * 0.1,
            cap: "round",
            join: "round",
          });
      };
      for (const leg of pose.legs) {
        drawLimb(leg.hip, leg.knee, leg.foot);
        const foot = screenPoint(leg.foot);
        limb
          .moveTo(foot.x - 0.08 * z, foot.y)
          .lineTo(foot.x + f.facing * 0.22 * z, foot.y)
          .stroke({ color: "#262a24", width: z * 0.17, cap: "round" });
      }
      for (const arm of pose.arms) {
        drawLimb(arm.shoulder, arm.elbow, arm.hand);
        const hand = screenPoint(arm.hand);
        limb
          .circle(hand.x, hand.y, z * 0.15)
          .fill(f.drawing.bodyColor)
          .stroke({ color: "#262a24", width: 2 });
      }
      const weapon = this.weapons[i].clear();
      const hand = screenPoint(pose.arms[f.facing === 1 ? 1 : 0].hand);
      weapon.position.set(hand.x, hand.y);
      weapon.rotation = f.facing * pose.weaponAngle + bodyAngle * 0.35;
      weapon.scale.set(f.facing, 1);
      if (f.drawing.weapon === "hammer") {
        weapon
          .roundRect(0, -0.06 * z, 1.15 * z, 0.14 * z, 2)
          .fill("#c99b67")
          .stroke({ color: "#262a24", width: 2 });
        weapon
          .roundRect(0.85 * z, -0.48 * z, 0.6 * z, 0.95 * z, 5)
          .fill("#87b5ee")
          .stroke({ color: "#262a24", width: 3 });
      } else if (f.drawing.weapon === "spear") {
        weapon
          .moveTo(0, 0)
          .lineTo(1.7 * z, 0)
          .stroke({ color: "#262a24", width: 5 });
        weapon
          .poly([1.6 * z, -0.18 * z, 2.1 * z, 0, 1.6 * z, 0.18 * z])
          .fill("#d2d5cb")
          .stroke({ color: "#262a24", width: 2 });
      } else {
        weapon
          .roundRect(-0.23 * z, -0.26 * z, 0.55 * z, 0.52 * z, 7)
          .fill(i === 0 ? "#ff704d" : "#87b5ee")
          .stroke({ color: "#262a24", width: 3 });
      }
    });
    this.countdownText.position.set(w / 2, h * 0.25);
    this.countdownText.visible = this.countdown > -0.5;
    this.countdownText.text =
      this.countdown > 0.5 ? String(Math.ceil(this.countdown)) : "CHIẾN!";
    this.countdownText.scale.set(Math.min(1, w / 600));
    this.particles = this.particles.filter((p) => {
      if (p.life <= 0) {
        p.text.destroy();
        return false;
      }
      p.text.position.set(
        p.x * z,
        p.y * z + this.offsetY - (1 - p.life / 0.7) * 55,
      );
      p.text.alpha = Math.min(1, p.life * 3);
      return true;
    });
  }
  destroy(): void {
    this.disposed = true;
    window.removeEventListener("keydown", this.keydown);
    window.removeEventListener("keyup", this.keyup);
    window.removeEventListener("blur", this.lostFocus);
    document.removeEventListener("visibilitychange", this.visibility);
    if (this.ready) {
      this.app.ticker.remove(this.tick);
      this.sim?.destroy();
      for (const sprite of this.sprites) sprite.texture.destroy(true);
      this.app.destroy(true, { children: true });
    }
  }
}
