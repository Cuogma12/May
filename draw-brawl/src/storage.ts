import type { FighterDrawing, Rig, Weapon } from "./drawing";
const KEY = "net-chien:roster:v1";
export interface SavedFighter {
  id: string;
  drawing: FighterDrawing;
  savedAt: number;
}

export function validDrawing(value: unknown): value is FighterDrawing {
  if (!value || typeof value !== "object") return false;
  const d = value as FighterDrawing;
  return (
    typeof d.name === "string" &&
    d.name.length <= 32 &&
    (["round", "tall", "wide"] as Rig[]).includes(d.rig) &&
    (["fist", "hammer", "spear"] as Weapon[]).includes(d.weapon) &&
    /^#[a-f\d]{6}$/i.test(d.bodyColor) &&
    Array.isArray(d.strokes) &&
    d.strokes.length <= 400 &&
    d.strokes.every(
      (s) =>
        s &&
        ["pen", "eraser", "eye"].includes(s.tool) &&
        typeof s.color === "string" &&
        /^#[a-f\d]{3,6}$/i.test(s.color) &&
        (!s.fill || /^#[a-f\d]{3,6}$/i.test(s.fill)) &&
        Number.isFinite(s.width) &&
        s.width > 0 &&
        s.width <= 100 &&
        Array.isArray(s.points) &&
        s.points.length <= 2500 &&
        s.points.every(
          (p) =>
            p &&
            Number.isFinite(p.x) &&
            Number.isFinite(p.y) &&
            p.x >= 0 &&
            p.x <= 580 &&
            p.y >= 0 &&
            p.y <= 500,
        ),
    )
  );
}

export function loadRoster(storage?: Pick<Storage, "getItem">): SavedFighter[] {
  try {
    const data: unknown = JSON.parse(
      (storage ?? localStorage).getItem(KEY) ?? "[]",
    );
    if (!Array.isArray(data)) return [];
    return data
      .filter(
        (v) =>
          v &&
          typeof v.id === "string" &&
          /^[a-z\d-]{1,80}$/i.test(v.id) &&
          Number.isFinite(v.savedAt) &&
          validDrawing(v.drawing),
      )
      .slice(0, 12);
  } catch {
    return [];
  }
}

export function saveRoster(
  roster: SavedFighter[],
  storage?: Pick<Storage, "setItem">,
): boolean {
  try {
    (storage ?? localStorage).setItem(KEY, JSON.stringify(roster.slice(0, 12)));
    return true;
  } catch {
    return false;
  }
}
