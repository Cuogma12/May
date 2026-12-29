import { describe, expect, it } from "vitest";
import { animationPose, type PoseInput } from "../src/animation";
import { blankDrawing, drawingBounds, preset } from "../src/drawing";

const idle: PoseInput = {
  time: 0,
  grounded: true,
  speed: 0,
  velocityY: 0,
  facing: 1,
  swing: 0,
  hurt: 0,
  landing: 0,
};
describe("poses applied to user drawings", () => {
  it("starts a new fighter with no supplied art", () => {
    const drawing = blankDrawing();
    expect(drawing.strokes).toEqual([]);
    expect(drawing.name).toBe("Quái của tôi");
    expect(preset().strokes.length).toBeGreaterThan(0);
  });
  it("moves alternate feet when walking and tucks the legs in the air", () => {
    const standing = animationPose(idle);
    const walking = animationPose({ ...idle, speed: 5.2, time: 0.15 });
    const jumping = animationPose({ ...idle, grounded: false, velocityY: -8 });
    expect(walking.motion).toBe("walk");
    expect(walking.legs[0].foot.y).not.toBe(walking.legs[1].foot.y);
    expect(jumping.motion).toBe("jump");
    expect(jumping.legs[0].foot.y).toBeLessThan(standing.legs[0].foot.y);
    expect(jumping.scaleY).toBeGreaterThan(standing.scaleY);
  });
  it("extends the leading arm in the facing direction and squashes on landing", () => {
    const right = animationPose({ ...idle, swing: 0.12 });
    const left = animationPose({ ...idle, swing: 0.12, facing: -1 });
    expect(right.arms[1].hand.x).toBeGreaterThan(
      animationPose(idle).arms[1].hand.x,
    );
    expect(left.arms[0].hand.x).toBeLessThan(
      animationPose(idle).arms[0].hand.x,
    );
    expect(animationPose({ ...idle, landing: 0.16 }).scaleY).toBeLessThan(1);
    expect(animationPose({ ...idle, hurt: 0.12 }).motion).toBe("hurt");
  });
  it("bounds a large user drawing without spreading hundreds of thousands of points", () => {
    const drawing = blankDrawing();
    drawing.strokes = Array.from({ length: 100 }, () => ({
      tool: "pen" as const,
      color: "#262a24",
      width: 7,
      points: Array.from({ length: 2000 }, () => ({ x: 200, y: 180 })),
    }));
    expect(drawingBounds(drawing)).toEqual({
      x: 168,
      y: 148,
      width: 64,
      height: 64,
    });
  });
});
