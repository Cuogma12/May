import { beforeAll, describe, expect, it } from "vitest";
import { preset } from "../src/drawing";
import {
  DuelSimulation,
  emptyControls,
  initPhysics,
  type Controls,
} from "../src/physics";
beforeAll(async () => {
  await initPhysics();
});
const idle = (): [Controls, Controls] => [emptyControls(), emptyControls()];
function settle(sim: DuelSimulation, frames = 120): void {
  for (let i = 0; i < frames; i++) sim.step(idle());
}

describe("physical duels", () => {
  it("supports all rigs on the platform without collapsing or losing health", () => {
    for (const rig of ["round", "tall", "wide"] as const) {
      const sim = new DuelSimulation([preset(rig), preset(rig)]);
      try {
        settle(sim, 360);
        expect(sim.outcome).toBeNull();
        for (const fighter of sim.fighters) {
          expect(fighter.hp).toBe(100);
          expect(fighter.body.translation().y).toBeLessThan(10);
          expect(Math.abs(fighter.body.rotation())).toBeLessThan(1.2);
        }
      } finally {
        sim.destroy();
      }
    }
  });
  it("can jump from the floor and moves using the selected controls", () => {
    const sim = new DuelSimulation([preset(), preset()]);
    try {
      settle(sim);
      const start = { ...sim.fighters[0].body.translation() };
      for (let i = 0; i < 15; i++)
        sim.step([
          { left: false, right: true, jump: true, attack: false },
          emptyControls(),
        ]);
      expect(sim.fighters[0].body.translation().x).toBeGreaterThan(
        start.x + 0.2,
      );
      expect(sim.fighters[0].body.translation().y).toBeLessThan(start.y - 0.8);
    } finally {
      sim.destroy();
    }
  });
  it("only damages an opponent within range and respects cooldown", () => {
    const sim = new DuelSimulation([preset(), preset()]);
    try {
      settle(sim);
      const attack = { ...emptyControls(), attack: true };
      sim.step([attack, emptyControls()]);
      expect(sim.fighters[1].hp).toBe(100);
      const a = sim.fighters[0].body.translation();
      sim.fighters[1].body.setTranslation({ x: a.x + 1.4, y: a.y }, true);
      sim.fighters[0].cooldown = 0;
      sim.step([attack, emptyControls()]);
      expect(sim.fighters[1].hp).toBe(91);
      sim.step([attack, emptyControls()]);
      expect(sim.fighters[1].hp).toBe(91);
    } finally {
      sim.destroy();
    }
  });
  it("ends a fall with a winner and stops advancing after completion", () => {
    const sim = new DuelSimulation([preset(), preset()]);
    try {
      sim.fighters[0].body.setTranslation({ x: -3, y: 20 }, true);
      sim.fighters[0].limbs.forEach((l) =>
        l.setTranslation({ x: -3, y: 20 }, true),
      );
      sim.step(idle());
      expect(sim.outcome).toEqual({ winner: 1, reason: "fall" });
      const time = sim.elapsed;
      sim.step(idle());
      expect(sim.elapsed).toBe(time);
    } finally {
      sim.destroy();
    }
  });
  it("lets both players hit when colliding, including a leaning tall rig", () => {
    const sim = new DuelSimulation([
      preset(),
      { ...preset("tall"), weapon: "hammer" },
    ]);
    try {
      settle(sim);
      for (let i = 0; i < 300 && !sim.outcome; i++) {
        sim.step([
          { ...emptyControls(), right: true, attack: true },
          { ...emptyControls(), left: true, attack: true },
        ]);
      }
      expect(sim.fighters[0].hp).toBeLessThan(100);
      expect(sim.fighters[1].hp).toBeLessThan(100);
    } finally {
      sim.destroy();
    }
  });
  it("finishes a 60 second match and the bot can approach and attack", () => {
    const sim = new DuelSimulation([preset(), preset()], true);
    try {
      for (let i = 0; i < 3660 && !sim.outcome; i++) sim.step(idle());
      expect(sim.outcome).not.toBeNull();
      expect(sim.fighters[0].hp < 100 || sim.outcome?.reason === "fall").toBe(
        true,
      );
    } finally {
      sim.destroy();
    }
    const timeout = new DuelSimulation([preset(), preset()]);
    try {
      settle(timeout, 3660);
      expect(timeout.outcome).toEqual({ winner: null, reason: "time" });
    } finally {
      timeout.destroy();
    }
  });
});
