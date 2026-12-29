import { describe, expect, it } from "vitest";
import { preset } from "../src/drawing";
import { loadRoster, saveRoster, validDrawing } from "../src/storage";
describe("saved fighters", () => {
  it("round trips drawings and ignores corrupted or oversized data", () => {
    let data = "";
    const storage = {
      getItem: () => data,
      setItem: (_: string, value: string) => {
        data = value;
      },
    };
    const entry = { id: "one", drawing: preset(), savedAt: 100 };
    expect(saveRoster([entry], storage)).toBe(true);
    expect(loadRoster(storage)).toEqual([entry]);
    data = "{broken";
    expect(loadRoster(storage)).toEqual([]);
    data = JSON.stringify([
      { ...entry, drawing: { ...entry.drawing, weapon: "<script>" } },
    ]);
    expect(loadRoster(storage)).toEqual([]);
    expect(
      validDrawing({
        ...entry.drawing,
        strokes: Array(401).fill(entry.drawing.strokes[0]),
      }),
    ).toBe(false);
  });
  it("handles blocked storage without throwing or claiming to save", () => {
    expect(
      loadRoster({
        getItem: () => {
          throw new Error("blocked");
        },
      }),
    ).toEqual([]);
    expect(
      saveRoster([], {
        setItem: () => {
          throw new Error("quota");
        },
      }),
    ).toBe(false);
  });
  it("also survives a security error while accessing localStorage itself", () => {
    const original = Object.getOwnPropertyDescriptor(
      globalThis,
      "localStorage",
    );
    Object.defineProperty(globalThis, "localStorage", {
      configurable: true,
      get() {
        throw new Error("SecurityError");
      },
    });
    try {
      expect(loadRoster()).toEqual([]);
      expect(saveRoster([])).toBe(false);
    } finally {
      if (original) Object.defineProperty(globalThis, "localStorage", original);
      else Reflect.deleteProperty(globalThis, "localStorage");
    }
  });
});
