import RAPIER from "@dimforge/rapier2d-compat";
import { WEAPONS, type FighterDrawing } from "./drawing";
export interface Controls {
  left: boolean;
  right: boolean;
  jump: boolean;
  attack: boolean;
}
export interface Fighter {
  body: RAPIER.RigidBody;
  limbs: RAPIER.RigidBody[];
  drawing: FighterDrawing;
  hp: number;
  facing: number;
  cooldown: number;
  swing: number;
  flash: number;
  jumpLock: number;
  grounded: boolean;
  movement: number;
  landing: number;
}
export interface Hit {
  x: number;
  y: number;
  damage: number;
  facing: number;
}
export type Outcome = {
  winner: 0 | 1 | null;
  reason: "knockout" | "fall" | "time";
};
let initialized: Promise<void> | null = null;
export function initPhysics(): Promise<void> {
  return (initialized ??= RAPIER.init());
}
export const emptyControls = (): Controls => ({
  left: false,
  right: false,
  jump: false,
  attack: false,
});

export class DuelSimulation {
  readonly world = new RAPIER.World({ x: 0, y: 23 });
  readonly fighters: [Fighter, Fighter];
  elapsed = 0;
  outcome: Outcome | null = null;
  hits: Hit[] = [];
  constructor(
    drawings: [FighterDrawing, FighterDrawing],
    private bot = false,
  ) {
    this.world.timestep = 1 / 60;
    this.world.createCollider(
      RAPIER.ColliderDesc.cuboid(8, 0.28)
        .setTranslation(12, 10.28)
        .setFriction(0.9),
    );
    this.fighters = [
      this.makeFighter(7.4, drawings[0], 0),
      this.makeFighter(16.6, drawings[1], 1),
    ];
  }
  private makeFighter(
    x: number,
    drawing: FighterDrawing,
    index: number,
  ): Fighter {
    const radius = drawing.rig === "wide" ? 0.73 : 0.5;
    const half = drawing.rig === "tall" ? 0.83 : 0.48;
    const body = this.world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic()
        .setTranslation(x, 7.1)
        .setLinearDamping(0.5)
        .setAngularDamping(3)
        .setCcdEnabled(true),
    );
    const groups = index === 0 ? (2 << 16) | 5 : (4 << 16) | 3;
    this.world.createCollider(
      RAPIER.ColliderDesc.capsule(half, radius)
        .setDensity(2)
        .setFriction(0.7)
        .setRestitution(0.05)
        .setCollisionGroups(groups),
      body,
    );
    const limbs: RAPIER.RigidBody[] = [];
    for (let i = 0; i < 4; i++) {
      const side = i % 2 === 0 ? -1 : 1;
      const arm = i >= 2;
      const anchor = {
        x: side * (arm ? radius + 0.06 : 0.35),
        y: arm ? -0.12 : half + 0.1,
      };
      const limb = this.world.createRigidBody(
        RAPIER.RigidBodyDesc.dynamic()
          .setTranslation(x + anchor.x, 7.1 + anchor.y + 0.34)
          .setAngularDamping(2),
      );
      this.world.createCollider(
        RAPIER.ColliderDesc.capsule(0.27, 0.12)
          .setDensity(0.45)
          .setFriction(1)
          .setCollisionGroups(groups),
        limb,
      );
      this.world
        .createImpulseJoint(
          RAPIER.JointData.revolute(anchor, { x: 0, y: -0.34 }),
          body,
          limb,
          true,
        )
        .setContactsEnabled(false);
      limbs.push(limb);
    }
    return {
      body,
      limbs,
      drawing,
      hp: 100,
      facing: index === 0 ? 1 : -1,
      cooldown: 0,
      swing: 0,
      flash: 0,
      jumpLock: 0,
      grounded: false,
      movement: 0,
      landing: 0,
    };
  }
  private botInput(): Controls {
    const [target, bot] = this.fighters;
    const dx = target.body.translation().x - bot.body.translation().x;
    const x = bot.body.translation().x;
    return {
      left: x > 18 || (dx < -1.35 && x > 4.8),
      right: x < 6 || (dx > 1.35 && x < 19.2),
      jump: Math.sin(this.elapsed * 2.7) > 0.97 && Math.abs(dx) < 4,
      attack: Math.abs(dx) < WEAPONS[bot.drawing.weapon].range,
    };
  }
  step(inputs: [Controls, Controls]): void {
    if (this.outcome) return;
    const dt = 1 / 60;
    this.elapsed += dt;
    this.hits = [];
    if (this.bot) inputs = [inputs[0], this.botInput()];
    this.fighters.forEach((fighter, index) => {
      const input = inputs[index];
      const body = fighter.body;
      const position = body.translation();
      const velocity = body.linvel();
      const movement = Number(input.right) - Number(input.left);
      fighter.movement = movement;
      fighter.landing = Math.max(0, fighter.landing - dt);
      if (movement) fighter.facing = movement;
      body.setLinvel(
        {
          x:
            velocity.x +
            (movement * 5.2 - velocity.x) * (movement ? 0.12 : 0.025),
          y: velocity.y,
        },
        true,
      );
      body.applyTorqueImpulse(
        (-body.rotation() * 29 - body.angvel() * 8) * dt,
        true,
      );
      fighter.jumpLock = Math.max(0, fighter.jumpLock - dt);
      const feet = Math.max(
        ...fighter.limbs.slice(0, 2).map((l) => l.translation().y + 0.39),
      );
      const grounded =
        feet > 9.7 &&
        feet < 10.5 &&
        position.x > 3.7 &&
        position.x < 20.3 &&
        Math.abs(velocity.y) < 2;
      if (grounded && !fighter.grounded && velocity.y > 0.5)
        fighter.landing = 0.16;
      fighter.grounded = grounded;
      if (input.jump && grounded && fighter.jumpLock <= 0) {
        fighter.grounded = false;
        body.setLinvel({ x: body.linvel().x, y: -9.7 }, true);
        fighter.limbs.forEach((limb) =>
          limb.setLinvel({ x: body.linvel().x, y: -9.7 }, true),
        );
        fighter.jumpLock = 0.45;
      }
      fighter.cooldown = Math.max(0, fighter.cooldown - dt);
      fighter.swing = Math.max(0, fighter.swing - dt);
      fighter.flash = Math.max(0, fighter.flash - dt);
      if (input.attack && fighter.cooldown <= 0) this.attack(index);
      // Small alternating impulses let the free joints wobble as the fighter walks.
      fighter.limbs.forEach((limb, i) =>
        limb.applyTorqueImpulse(
          Math.sin(this.elapsed * (movement ? 17 : 3) + i * 2) *
            (movement ? 0.009 : 0.001),
          true,
        ),
      );
    });
    this.world.step();
    const fallen = this.fighters.map(
      (f) =>
        f.body.translation().y > 15 ||
        f.body.translation().x < -2 ||
        f.body.translation().x > 26,
    );
    if (fallen.some(Boolean))
      this.outcome = {
        winner: fallen[0] && fallen[1] ? null : fallen[0] ? 1 : 0,
        reason: "fall",
      };
    else if (this.fighters.some((f) => f.hp <= 0))
      this.outcome = {
        winner: this.fighters.every((f) => f.hp <= 0)
          ? null
          : this.fighters[0].hp <= 0
            ? 1
            : 0,
        reason: "knockout",
      };
    else if (this.elapsed >= 60)
      this.outcome = {
        winner:
          this.fighters[0].hp === this.fighters[1].hp
            ? null
            : this.fighters[0].hp > this.fighters[1].hp
              ? 0
              : 1,
        reason: "time",
      };
  }
  private attack(index: number): void {
    const attacker = this.fighters[index];
    const defender = this.fighters[1 - index];
    const weapon = WEAPONS[attacker.drawing.weapon];
    attacker.cooldown = weapon.cooldown;
    attacker.swing = 0.24;
    const a = attacker.body.translation();
    const b = defender.body.translation();
    const dx = b.x - a.x;
    // Measure reach from the body surfaces. Center distance alone makes a
    // rotated, tall capsule physically block fists before they can connect.
    const extent = (fighter: Fighter) => {
      const half = fighter.drawing.rig === "tall" ? 0.83 : 0.48;
      const radius = fighter.drawing.rig === "wide" ? 0.73 : 0.5;
      return {
        x: radius + Math.abs(Math.sin(fighter.body.rotation())) * half,
        y: radius + Math.abs(Math.cos(fighter.body.rotation())) * half,
      };
    };
    const attackerSize = extent(attacker);
    const defenderSize = extent(defender);
    const gapX = Math.max(0, Math.abs(dx) - attackerSize.x - defenderSize.x);
    const gapY = Math.max(
      0,
      Math.abs(b.y - a.y) - attackerSize.y - defenderSize.y,
    );
    if (
      Math.hypot(gapX, gapY) > weapon.range - 1 ||
      dx * attacker.facing < -0.4
    )
      return;
    defender.hp = Math.max(0, defender.hp - weapon.damage);
    defender.flash = 0.16;
    defender.body.applyImpulse(
      { x: attacker.facing * weapon.force, y: -weapon.force * 0.35 },
      true,
    );
    defender.body.applyTorqueImpulse(attacker.facing * 0.9, true);
    this.hits.push({
      x: b.x,
      y: b.y - 0.7,
      damage: weapon.damage,
      facing: attacker.facing,
    });
  }
  destroy(): void {
    this.world.free();
  }
}
