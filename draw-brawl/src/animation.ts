/** Shared procedural poses for the studio preview and live fighters. */
export type Motion = "idle" | "walk" | "jump" | "attack" | "hurt";
export interface Vec {
  x: number;
  y: number;
}
export interface PoseInput {
  time: number;
  speed: number;
  velocityY: number;
  grounded: boolean;
  facing: number;
  swing: number;
  hurt: number;
  landing: number;
  tall?: boolean;
}
export interface Pose {
  motion: Motion;
  scaleX: number;
  scaleY: number;
  tilt: number;
  bob: number;
  legs: { hip: Vec; knee: Vec; foot: Vec }[];
  arms: { shoulder: Vec; elbow: Vec; hand: Vec }[];
  weaponAngle: number;
}
const clamp = (n: number, min: number, max: number) =>
  Math.min(max, Math.max(min, n));

export function animationPose(input: PoseInput): Pose {
  const { time, grounded, facing } = input;
  const walking = grounded ? clamp(Math.abs(input.speed) / 5.2, 0, 1) : 0;
  const air = grounded ? 0 : 1;
  const attack =
    input.swing > 0
      ? Math.sin((1 - clamp(input.swing / 0.24, 0, 1)) * Math.PI)
      : 0;
  const hurt = clamp(input.hurt / 0.16, 0, 1);
  const landing = clamp(input.landing / 0.16, 0, 1);
  const phase = time * 13;
  const height = input.tall ? 1.18 : 1;
  const motion: Motion =
    hurt > 0
      ? "hurt"
      : input.swing > 0
        ? "attack"
        : !grounded
          ? "jump"
          : walking > 0.08
            ? "walk"
            : "idle";
  const stretch = air * clamp(-input.velocityY / 11, -0.06, 0.13);
  const breathe = grounded ? Math.sin(time * 3.4) * 0.018 : 0;
  const legs = [-1, 1].map((side, i) => {
    const cycle = phase + i * Math.PI;
    const stride = Math.sin(cycle) * 0.5 * walking;
    const lift = Math.max(0, Math.cos(cycle)) * 0.38 * walking;
    return {
      hip: { x: side * 0.34, y: 0.58 * height },
      knee: {
        x: side * 0.39 + stride * 0.55 + air * side * 0.23,
        y: (1.02 - lift * 0.55 - air * 0.22) * height,
      },
      foot: {
        x: side * 0.4 + stride + air * side * 0.27,
        y: (1.48 - lift - air * 0.36 + landing * 0.08) * height,
      },
    };
  });
  const arms = [-1, 1].map((side, i) => {
    const lead = side === facing;
    const stride = Math.sin(phase + i * Math.PI) * walking;
    return {
      shoulder: { x: side * 0.58, y: -0.12 },
      elbow: {
        x: side * (0.91 + (lead ? attack * 0.3 : 0)),
        y: 0.22 + stride * 0.13 - air * 0.6,
      },
      hand: {
        x:
          side * (1.06 + (lead ? attack * 0.88 : -attack * 0.23)) +
          stride * 0.16,
        y:
          0.48 +
          stride * 0.29 -
          air * 1.12 -
          (lead ? attack * 0.53 : attack * 0.15),
      },
    };
  });
  return {
    motion,
    scaleX: 1 - stretch * 0.5 - breathe + landing * 0.17 + hurt * 0.08,
    scaleY: 1 + stretch + breathe - landing * 0.2 - hurt * 0.09,
    tilt:
      facing * (walking * 0.08 + attack * 0.13) +
      Math.sin(time * 61) * hurt * 0.08,
    bob: grounded
      ? -Math.abs(Math.sin(phase)) * walking * 0.065 +
        Math.sin(time * 3.4) * 0.025
      : 0,
    legs,
    arms,
    weaponAngle: -0.23 - attack * 0.55,
  };
}

export function rotatePoint(point: Vec, angle: number): Vec {
  return {
    x: point.x * Math.cos(angle) - point.y * Math.sin(angle),
    y: point.x * Math.sin(angle) + point.y * Math.cos(angle),
  };
}
