import "@fontsource/be-vietnam-pro/vietnamese-400.css";
import "@fontsource/be-vietnam-pro/latin-400.css";
import "@fontsource/be-vietnam-pro/vietnamese-600.css";
import "@fontsource/be-vietnam-pro/latin-600.css";
import "@fontsource/be-vietnam-pro/vietnamese-700.css";
import "@fontsource/be-vietnam-pro/latin-700.css";
import "@fontsource-variable/bricolage-grotesque";
import "./style.css";
import {
  COLORS,
  blankDrawing,
  DrawingEditor,
  hasDrawing,
  preset,
  renderDrawing,
  WEAPONS,
  type FighterDrawing,
  type Rig,
  type Tool,
  type Weapon,
} from "./drawing";
import { icon } from "./icons";
import { loadRoster, saveRoster, type SavedFighter } from "./storage";
import type { Arena } from "./arena";
import type { Controls, Outcome } from "./physics";
import type { Motion } from "./animation";
import { FighterPreview } from "./preview";

const app = document.querySelector<HTMLDivElement>("#app")!;
let fighters: [FighterDrawing, FighterDrawing] = [
  blankDrawing(),
  { ...preset("tall", "#87b5ee"), weapon: "hammer" },
];
let localOpponent = blankDrawing("Quái người 2");
let botOpponent = fighters[1];
let active: 0 | 1 = 0;
let mode: "bot" | "local" = "bot";
let page: "studio" | "arena" | "collection" = "studio";
let editor: DrawingEditor | null = null;
let arena: Arena | null = null;
let preview: FighterPreview | null = null;
let roster: SavedFighter[] = loadRoster();
let paused = false;
let session = 0;
let toastTimer: ReturnType<typeof setTimeout>;
const escapeHTML = (text: string): string =>
  text.replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ]!,
  );

function shell(content: string): void {
  preview?.destroy();
  preview = null;
  editor?.destroy();
  editor = null;
  arena?.destroy();
  arena = null;
  session++;
  app.innerHTML = `
    <aside class="rail" aria-label="Điều hướng chính">
      <a href="#studio" class="brand-mark" aria-label="Nét Chiến — Xưởng vẽ">N<span>!</span></a>
      <nav>
        <button class="rail-button ${page === "studio" ? "active" : ""}" data-nav="studio" title="Xưởng vẽ" aria-label="Xưởng vẽ">${icon("pencil")}<span>Vẽ</span></button>
        <button class="rail-button ${page === "arena" ? "active" : ""}" data-nav="arena" title="Vào sàn đấu" aria-label="Vào sàn đấu">${icon("arena")}<span>Đấu</span></button>
        <button class="rail-button ${page === "collection" ? "active" : ""}" data-nav="collection" title="Bộ sưu tập" aria-label="Bộ sưu tập">${icon("gallery")}<span>Quái</span></button>
      </nav>
      <button class="rail-button help-button" data-action="help" title="Cách chơi" aria-label="Cách chơi">${icon("help")}</button>
      <span class="rail-foot">V.01</span>
    </aside>
    <div class="workspace">
      <header class="topbar"><a class="wordmark" href="#studio">NÉT CHIẾN<span>®</span></a><span class="brand-caption">VẼ LINH TINH. CHIẾN HẾT MÌNH.</span>
      <div class="topbar-right"><span class="offline-badge"><span></span>Chơi ngay trên máy</span><button class="help-link" data-action="help">Cách chơi ${icon("help")}</button></div></header>
      ${content}
      <footer class="site-footer"><span>KHÔNG CẦN VẼ ĐẸP. CHỈ CẦN CÓ GAN.</span><span>Vẽ bằng chuột hoặc chạm bằng ngón tay ${icon("pencil")}</span></footer>
    </div>
    <div class="toast" role="status" aria-live="polite"></div>
    <dialog class="help-dialog"><button class="dialog-close icon-button" aria-label="Đóng hướng dẫn">${icon("close")}</button><span class="eyebrow">LUẬT CỦA XÓM</span><h2>Vẽ xong.<br>Lên sàn thôi.</h2><p>Tạo hai con quái, chọn vũ khí, rồi đấm nhau trong 60 giây. Hết máu hoặc rơi khỏi sàn là thua. Hết giờ thì ai nhiều máu hơn thắng.</p><div class="help-controls"><div><b>NGƯỜI CHƠI 1</b><p><kbd>A</kbd><kbd>D</kbd> di chuyển</p><p><kbd>W</kbd> nhảy · <kbd>F</kbd> đánh</p></div><div><b>NGƯỜI CHƠI 2</b><p><kbd>←</kbd><kbd>→</kbd> di chuyển</p><p><kbd>↑</kbd> nhảy · <kbd>L</kbd> đánh</p></div></div><p class="muted">Điện thoại: chọn Đấu máy và dùng nút cảm ứng. <kbd>Esc</kbd> để tạm dừng. Rời tab cũng tự dừng trận.</p><button class="primary full-width" data-close-help>Đã rõ. Để tôi lo!</button></dialog>`;
  document.querySelectorAll<HTMLButtonElement>("[data-nav]").forEach(
    (button) =>
      (button.onclick = () => {
        if (button.dataset.nav === "arena") void startMatch();
        else if (button.dataset.nav === "collection") showCollection();
        else showStudio();
      }),
  );
  document.querySelectorAll<HTMLAnchorElement>('a[href="#studio"]').forEach(
    (link) =>
      (link.onclick = (e) => {
        e.preventDefault();
        showStudio();
      }),
  );
  const dialog = document.querySelector<HTMLDialogElement>(".help-dialog")!;
  document.querySelectorAll<HTMLButtonElement>('[data-action="help"]').forEach(
    (button) =>
      (button.onclick = () => {
        if (arena && !paused) togglePause();
        dialog.showModal();
      }),
  );
  dialog.querySelector<HTMLButtonElement>(".dialog-close")!.onclick = () =>
    dialog.close();
  dialog.querySelector<HTMLButtonElement>("[data-close-help]")!.onclick = () =>
    dialog.close();
}

function toast(message: string): void {
  const el = document.querySelector<HTMLDivElement>(".toast")!;
  el.textContent = message;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 3000);
}

function showStudio(): void {
  page = "studio";
  shell(`<main class="studio">
    <section class="page-heading"><div><span class="eyebrow"><span class="tiny-squiggle">〰</span> XƯỞNG TẠO QUÁI</span><h1>Vẽ xấu<span class="coral">.</span> Đánh đau<span class="green">.</span></h1><p>Một nét vẽ ngớ ngẩn. Một đối thủ xấu số. Bắt đầu thôi.</p></div><div class="heading-sticker">100%<br><span>cây nhà<br>lá vườn</span></div></section>
    <div class="studio-grid">
      <section class="drawing-panel" aria-label="Khu vực vẽ quái">
        <div class="panel-top"><div class="player-tabs" role="group" aria-label="Chọn người chơi"><button data-player="0" class="${active === 0 ? "selected" : ""}"><span class="player-dot p1"></span>Quái của bạn</button><button data-player="1" class="${active === 1 ? "selected" : ""}"><span class="player-dot p2"></span>Quái đối thủ</button></div><span class="paper-corner">CỨ VẼ ĐI!</span></div>
        <div class="canvas-area">
          <div class="drawing-tools" role="toolbar" aria-label="Công cụ vẽ"><button data-tool="pen" class="tool active" title="Bút vẽ" aria-label="Bút vẽ" aria-pressed="true">${icon("pencil")}</button><button data-tool="eraser" class="tool" title="Tẩy" aria-label="Tẩy" aria-pressed="false">${icon("eraser")}</button><button data-tool="eye" class="tool" title="Thêm mắt" aria-label="Thêm mắt" aria-pressed="false">${icon("eye")}</button><span class="tool-divider"></span><button class="tool" data-action="undo" title="Hoàn tác" aria-label="Hoàn tác">${icon("undo")}</button><button class="tool" data-action="redo" title="Làm lại nét vẽ" aria-label="Làm lại nét vẽ">${icon("redo")}</button><span class="tool-divider"></span><button class="tool" data-action="clear" title="Xóa bản vẽ" aria-label="Xóa bản vẽ">${icon("trash")}</button></div>
          <span class="canvas-note">đẹp hay không<br>không quan trọng <svg viewBox="0 0 66 32" aria-hidden="true"><path d="M2 3q36-2 49 23m-12-3 13 5 5-12"/></svg></span>
          <canvas id="drawing-canvas" aria-label="Bảng vẽ quái. Dùng chuột hoặc ngón tay để vẽ."></canvas>
          <div class="drawing-placeholder"><span class="placeholder-pencil">${icon("pencil")}</span><b>Tự vẽ quái của bạn ở đây.</b><span>Vẽ phần thân. Tay chân sẽ tự gắn.</span><small>Thích tròn, méo hay nguệch ngoạc đều được.</small></div>
          <div class="canvas-bottom"><span><span class="live-dot"></span>NÉT VẼ CỦA BẠN LÀ NHÂN VẬT</span><button class="text-button" data-action="random">${icon("dice")}Dùng mẫu</button></div>
        </div>
        <div class="drawing-bottom"><div class="swatches" role="group" aria-label="Màu bút">${COLORS.map((color, i) => `<button class="swatch ${i === 0 ? "selected" : ""}" data-color="${color}" style="--swatch:${color}" title="Màu ${["mực đen", "cam", "xanh lá", "xanh dương", "vàng", "hồng", "trắng"][i]}" aria-label="Màu ${["mực đen", "cam", "xanh lá", "xanh dương", "vàng", "hồng", "trắng"][i]}" aria-pressed="${i === 0}"></button>`).join("")}</div><label class="brush-size">Nét bút<input id="brush-size" type="range" min="3" max="22" value="7" aria-label="Độ dày nét bút"><span id="brush-value">7</span></label></div>
      </section>
      <aside class="fighter-settings">
        <div class="settings-heading"><span class="step-pill">QUÁI VẬT CỦA BẠN</span><button class="icon-button" data-action="save" title="Lưu quái" aria-label="Lưu quái">${icon("save")}</button></div>
        <label class="field-label" for="fighter-name">Đặt cái tên cho oách</label><div class="name-field"><input id="fighter-name" maxlength="32" value="${escapeHTML(fighters[active].name)}" placeholder="Tên quái của bạn">${icon("pencil")}</div>
        <fieldset class="rig-field"><legend>Chọn dáng đứng</legend><div class="rig-options">${(["round", "tall", "wide"] as Rig[]).map((rig, i) => `<button class="rig-option ${fighters[active].rig === rig ? "selected" : ""}" data-rig="${rig}" aria-pressed="${fighters[active].rig === rig}"><canvas data-rig-preview="${rig}" width="150" height="130"></canvas><span>${["Tròn vo", "Lêu nghêu", "Bè ngang"][i]}</span></button>`).join("")}</div><p class="field-hint">Chỉ đổi dáng chuyển động, giữ nguyên nét vẽ của bạn.</p></fieldset>
        <fieldset class="weapon-field"><legend>Chọn đồ nghề</legend><div class="weapon-options">${(Object.keys(WEAPONS) as Weapon[]).map((weapon) => `<button class="weapon-option ${fighters[active].weapon === weapon ? "selected" : ""}" data-weapon="${weapon}" aria-pressed="${fighters[active].weapon === weapon}"><span class="weapon-icon ${weapon}">${icon(weapon)}</span><span><b>${WEAPONS[weapon].name}</b><small>${WEAPONS[weapon].note}</small></span><span class="radio-dot"></span></button>`).join("")}</div></fieldset>
        <section class="motion-preview" aria-label="Xem thử chuyển động"><span class="eyebrow">VẼ XONG LÀ CỬ ĐỘNG</span><div class="preview-stage"><canvas id="motion-preview" width="520" height="370" aria-label="Nhân vật từ bản vẽ của bạn"></canvas><p class="preview-empty">Vẽ vài nét để xem<br>quái của bạn sống dậy.</p></div><div class="motion-options" role="group" aria-label="Chọn chuyển động">${(
          [
            ["idle", "Đứng"],
            ["walk", "Đi"],
            ["jump", "Nhảy"],
            ["attack", "Đánh"],
          ] as const
        )
          .map(
            ([value, label]) =>
              `<button data-motion="${value}" aria-pressed="${value === "idle"}" class="${value === "idle" ? "selected" : ""}">${label}</button>`,
          )
          .join("")}</div></section>
      </aside>
    </div>
    <section class="launch-bar"><div class="opponent-preview"><canvas id="opponent-preview" width="110" height="100"></canvas><div><span class="eyebrow">ĐỐI THỦ ĐANG CHỜ</span><b id="opponent-name">${escapeHTML(fighters[1 - active].name)}</b><button class="text-button" data-action="edit-opponent">Chỉnh quái đối thủ ${icon("pencil")}</button></div></div><div class="launch-actions"><div class="mode-selector" role="group" aria-label="Chế độ chơi"><button data-mode="bot" class="${mode === "bot" ? "selected" : ""}" aria-pressed="${mode === "bot"}">${icon("bot")}Đấu máy</button><button data-mode="local" class="${mode === "local" ? "selected" : ""}" aria-pressed="${mode === "local"}">${icon("keyboard")}2 người</button></div><button class="primary battle-button" data-action="fight">${icon("arena")}LÊN SÀN THÔI!</button></div></section>
    <div class="under-launch"><span>${icon("check")}Không đăng nhập. Không chờ đợi. Chỉ có chiến.</span><span>1 sàn đấu · 2 quái vật · 60 giây hỗn loạn</span></div>
  </main>`);
  editor = new DrawingEditor(
    document.querySelector("#drawing-canvas")!,
    fighters[active],
    updateEditor,
    () => toast("Bản vẽ đã đủ 400 nét. Hoàn tác hoặc xóa bớt để vẽ tiếp nhé."),
  );
  document.querySelectorAll<HTMLButtonElement>("[data-player]").forEach(
    (b) =>
      (b.onclick = () => {
        active = Number(b.dataset.player) as 0 | 1;
        showStudio();
      }),
  );
  document.querySelectorAll<HTMLButtonElement>("[data-tool]").forEach(
    (b) =>
      (b.onclick = () => {
        editor!.tool = b.dataset.tool as Tool;
        document.querySelectorAll("[data-tool]").forEach((t) => {
          t.classList.toggle("active", t === b);
          t.setAttribute("aria-pressed", String(t === b));
        });
      }),
  );
  document.querySelectorAll<HTMLButtonElement>("[data-color]").forEach(
    (b) =>
      (b.onclick = () => {
        editor!.color = b.dataset.color!;
        document.querySelectorAll("[data-color]").forEach((t) => {
          t.classList.toggle("selected", t === b);
          t.setAttribute("aria-pressed", String(t === b));
        });
      }),
  );
  document.querySelector<HTMLInputElement>("#brush-size")!.oninput = (e) => {
    editor!.width = Number((e.target as HTMLInputElement).value);
    document.querySelector("#brush-value")!.textContent = String(editor!.width);
  };
  document.querySelector<HTMLInputElement>("#fighter-name")!.oninput = (e) => {
    fighters[active].name = (e.target as HTMLInputElement).value;
  };
  document.querySelectorAll<HTMLButtonElement>("[data-rig]").forEach(
    (b) =>
      (b.onclick = () => {
        fighters[active].rig = b.dataset.rig as Rig;
        preview?.invalidate();
        document.querySelectorAll("[data-rig]").forEach((t) => {
          t.classList.toggle("selected", t === b);
          t.setAttribute("aria-pressed", String(t === b));
        });
      }),
  );
  document.querySelectorAll<HTMLButtonElement>("[data-weapon]").forEach(
    (b) =>
      (b.onclick = () => {
        fighters[active].weapon = b.dataset.weapon as Weapon;
        document.querySelectorAll("[data-weapon]").forEach((t) => {
          t.classList.toggle("selected", t === b);
          t.setAttribute("aria-pressed", String(t === b));
        });
      }),
  );
  document.querySelectorAll<HTMLButtonElement>("[data-mode]").forEach(
    (b) =>
      (b.onclick = () => {
        const nextMode = b.dataset.mode as "bot" | "local";
        if (nextMode === mode) return;
        if (mode === "bot") botOpponent = fighters[1];
        else localOpponent = fighters[1];
        mode = nextMode;
        fighters[1] = mode === "bot" ? botOpponent : localOpponent;
        showStudio();
      }),
  );
  action("undo", () => editor!.undo());
  action("redo", () => editor!.redo());
  action("clear", () => editor!.clear());
  action("random", () => {
    const rigs: Rig[] = ["round", "tall", "wide"];
    const colors = COLORS.slice(1, 6);
    const drawing = preset(
      rigs[Math.floor(Math.random() * 3)],
      colors[Math.floor(Math.random() * colors.length)],
    );
    drawing.weapon = fighters[active].weapon;
    fighters[active] = drawing;
    showStudio();
  });
  action("edit-opponent", () => {
    active = (1 - active) as 0 | 1;
    showStudio();
  });
  action("save", saveFighter);
  action("fight", () => void startMatch());
  document
    .querySelectorAll<HTMLCanvasElement>("[data-rig-preview]")
    .forEach((c) =>
      renderDrawing(c, preset(c.dataset.rigPreview as Rig, "#d7d9cc")),
    );
  renderDrawing(
    document.querySelector("#opponent-preview")!,
    fighters[1 - active],
  );
  preview = new FighterPreview(
    document.querySelector("#motion-preview")!,
    fighters[active],
  );
  document.querySelectorAll<HTMLButtonElement>("[data-motion]").forEach(
    (button) =>
      (button.onclick = () => {
        preview!.motion = button.dataset.motion as Motion;
        document.querySelectorAll("[data-motion]").forEach((other) => {
          other.classList.toggle("selected", other === button);
          other.setAttribute("aria-pressed", String(other === button));
        });
      }),
  );
  const opponentLabel = document.querySelector(".opponent-preview .eyebrow")!;
  opponentLabel.textContent =
    active === 1
      ? "QUÁI CỦA BẠN"
      : mode === "bot"
        ? "ĐỐI THỦ MÁY · MẪU CÓ SẴN"
        : "QUÁI CỦA NGƯỜI CHƠI 2";
  document.querySelector('[data-player="1"]')!.innerHTML =
    `<span class="player-dot p2"></span>${mode === "bot" ? "Đối thủ máy" : "Quái người 2"}`;
  document.querySelector(".settings-heading .step-pill")!.textContent =
    active === 0
      ? "QUÁI VẬT CỦA BẠN"
      : mode === "bot"
        ? "ĐỐI THỦ MÁY"
        : "QUÁI NGƯỜI CHƠI 2";
  updateEditor();
}

function action(name: string, handler: () => void): void {
  document
    .querySelectorAll<HTMLButtonElement>(`[data-action="${name}"]`)
    .forEach((button) => (button.onclick = handler));
}
function updateEditor(): void {
  const undo = document.querySelector<HTMLButtonElement>(
    '[data-action="undo"]',
  );
  const redo = document.querySelector<HTMLButtonElement>(
    '[data-action="redo"]',
  );
  if (undo) undo.disabled = !editor?.canUndo;
  if (redo) redo.disabled = !editor?.canRedo;
  preview?.invalidate();
}

function saveFighter(): void {
  if (!hasDrawing(fighters[active]))
    return toast("Vẽ một chút đã, quái đang tàng hình rồi!");
  const drawing = structuredClone(fighters[active]);
  drawing.name = drawing.name.trim() || "Quái chưa có tên";
  const next = [
    { id: crypto.randomUUID(), drawing, savedAt: Date.now() },
    ...roster,
  ].slice(0, 12);
  if (!saveRoster(next))
    return toast("Bộ nhớ trình duyệt đã đầy hoặc bị chặn. Chưa lưu được quái.");
  roster = next;
  toast(`Đã cất ${drawing.name} vào bộ sưu tập!`);
}

function showCollection(): void {
  page = "collection";
  shell(
    `<main class="collection"><section class="page-heading"><div><span class="eyebrow">BĂNG NHÓM CỦA BẠN</span><h1>Toàn quái<span class="coral"> kiệt.</span></h1><p>${roster.length ? "Đội hình cây nhà lá vườn. Chọn một đứa để lên sàn." : "Chưa có quái nào. Vào xưởng vẽ rồi bấm biểu tượng lưu để cất quái vào đây."}</p></div><button class="primary" data-action="back-studio">${icon("pencil")}Tạo quái mới</button></section><div class="collection-grid">${roster.map((item, i) => `<article class="saved-card"><span class="saved-number">QUÁI #${String(i + 1).padStart(2, "0")}</span><canvas width="360" height="310" data-saved-preview="${item.id}"></canvas><h2>${escapeHTML(item.drawing.name)}</h2><p>${WEAPONS[item.drawing.weapon].name}</p><div class="saved-actions"><button class="secondary" data-use="${item.id}">Chọn quái</button><button class="icon-button" data-export="${item.id}" title="Tải ảnh PNG" aria-label="Tải ảnh ${escapeHTML(item.drawing.name)}">${icon("download")}</button><button class="icon-button" data-delete="${item.id}" title="Xóa quái" aria-label="Xóa ${escapeHTML(item.drawing.name)}">${icon("trash")}</button></div></article>`).join("")}${roster.length ? "" : `<button class="empty-card" data-action="back-studio"><span>+</span><b>Chỗ này dành cho<br>một huyền thoại.</b><small>Vẽ con đầu tiên</small></button>`}</div></main>`,
  );
  action("back-studio", showStudio);
  document
    .querySelectorAll<HTMLCanvasElement>("[data-saved-preview]")
    .forEach((c) =>
      renderDrawing(
        c,
        roster.find((f) => f.id === c.dataset.savedPreview)!.drawing,
      ),
    );
  document.querySelectorAll<HTMLButtonElement>("[data-use]").forEach(
    (b) =>
      (b.onclick = () => {
        fighters[active] = structuredClone(
          roster.find((f) => f.id === b.dataset.use)!.drawing,
        );
        showStudio();
        toast("Quái đã sẵn sàng!");
      }),
  );
  document.querySelectorAll<HTMLButtonElement>("[data-delete]").forEach(
    (b) =>
      (b.onclick = () => {
        const next = roster.filter((f) => f.id !== b.dataset.delete);
        if (!saveRoster(next))
          return toast("Chưa xóa được khỏi bộ nhớ trình duyệt.");
        roster = next;
        showCollection();
      }),
  );
  document.querySelectorAll<HTMLButtonElement>("[data-export]").forEach(
    (b) =>
      (b.onclick = () => {
        const drawing = roster.find((f) => f.id === b.dataset.export)!.drawing;
        const canvas = document.createElement("canvas");
        canvas.width = 1160;
        canvas.height = 1000;
        renderDrawing(canvas, drawing);
        const link = document.createElement("a");
        link.href = canvas.toDataURL("image/png");
        link.download = `${drawing.name.replace(/[^\p{L}\p{N} -]/gu, "").slice(0, 40) || "net-chien"}.png`;
        link.click();
      }),
  );
}

async function startMatch(): Promise<void> {
  if (!fighters.every(hasDrawing)) {
    if (page !== "studio") showStudio();
    return toast("Cả hai quái đều cần có nét vẽ trước khi lên sàn.");
  }
  fighters.forEach((f) => {
    f.name = f.name.trim() || "Quái chưa có tên";
  });
  page = "arena";
  paused = false;
  shell(
    `<main class="arena-page"><section class="arena-heading"><button class="text-button" data-action="back-studio">${icon("pencil")}Về xưởng vẽ</button><span class="eyebrow">${mode === "bot" ? "ĐẤU TẬP VỚI MÁY" : "HAI NGƯỜI · MỘT BÀN PHÍM"}</span><button class="secondary small" data-action="pause">${icon("pause")}Tạm dừng</button></section><section class="arena-card"><div class="match-hud"><div class="health player-one"><div><span>P1</span><b>${escapeHTML(fighters[0].name)}</b></div><div class="health-track"><div id="hp-0"></div></div><small id="hp-value-0">100 / 100</small></div><div class="match-clock"><span>CÒN LẠI</span><strong id="clock">60</strong><span>GIÂY</span></div><div class="health player-two"><div><b>${escapeHTML(fighters[1].name)}</b><span>${mode === "bot" ? "MÁY" : "P2"}</span></div><div class="health-track"><div id="hp-1"></div></div><small id="hp-value-1">100 / 100</small></div></div><div id="arena-canvas"><span class="arena-loading">Đang mở cửa sàn đấu…</span></div><div class="arena-doodle">VẼ CÀNG NGÁO · ĐÁNH CÀNG HĂNG</div><div id="arena-overlay" class="arena-overlay" hidden></div></section><section class="controls-strip"><div><span class="control-player">P1</span><span><kbd>A</kbd><kbd>D</kbd> Di chuyển</span><span><kbd>W</kbd> Nhảy</span><span><kbd>F</kbd> Đánh</span></div><span class="controls-vs">VS</span><div>${mode === "local" ? '<span class="control-player blue">P2</span><span><kbd>←</kbd><kbd>→</kbd> Di chuyển</span><span><kbd>↑</kbd> Nhảy</span><span><kbd>L</kbd> Đánh</span>' : `${icon("bot")}<span>Máy cũng biết đánh trả. Cẩn thận nhé!</span>`}</div></section><div class="touch-controls" aria-label="Điều khiển cảm ứng"><div><button data-touch="left" aria-label="Đi trái">←</button><button data-touch="right" aria-label="Đi phải">→</button></div><div><button data-touch="jump" aria-label="Nhảy">NHẢY</button><button data-touch="attack" aria-label="Đánh">ĐẤM!</button></div></div></main>`,
  );
  const ticket = session;
  action("back-studio", showStudio);
  action("pause", togglePause);
  try {
    const { Arena } = await import("./arena");
    if (ticket !== session) return;
    const host = document.querySelector<HTMLElement>("#arena-canvas")!;
    const instance = new Arena(
      host,
      structuredClone(fighters),
      mode === "bot",
      {
        update: (hp, seconds) => {
          hp.forEach((value, i) => {
            document.querySelector<HTMLElement>(`#hp-${i}`)!.style.width =
              `${value}%`;
            document.querySelector(`#hp-value-${i}`)!.textContent =
              `${value} / 100`;
          });
          document.querySelector("#clock")!.textContent = String(
            seconds,
          ).padStart(2, "0");
        },
        ended: showOutcome,
        pause: () => {
          if (!paused) togglePause();
        },
      },
    );
    arena = instance;
    await instance.init();
    if (ticket !== session) return;
    host.querySelector(".arena-loading")?.remove();
    bindTouchControls();
  } catch (error) {
    if (ticket !== session) return;
    arena?.destroy();
    arena = null;
    document.querySelector(".arena-loading")?.remove();
    const overlay = document.querySelector<HTMLElement>("#arena-overlay")!;
    overlay.hidden = false;
    overlay.innerHTML = `<div class="result-card"><h2>Chưa mở được sàn.</h2><p>Trình duyệt cần bật WebGL và WebAssembly. Thử tải lại hoặc dùng trình duyệt mới hơn.</p><button class="primary" data-action="back-studio">Về xưởng vẽ</button></div>`;
    action("back-studio", showStudio);
    console.error("Arena initialization failed", error);
  }
}

function togglePause(): void {
  if (!arena || document.querySelector(".result-card")) return;
  paused = !paused;
  arena.setPaused(paused);
  const overlay = document.querySelector<HTMLElement>("#arena-overlay")!;
  overlay.hidden = !paused;
  overlay.innerHTML = paused
    ? `<div class="pause-card"><span class="eyebrow">NGHỈ TAY CHÚT</span><h2>Khoan. Thở cái.</h2><p>Quái của bạn cũng cần nghỉ mà.</p><button class="primary" data-action="resume">${icon("play")}Chiến tiếp</button><button class="text-button" data-action="restart">Chơi lại từ đầu</button></div>`
    : "";
  const button = document.querySelector<HTMLButtonElement>(
    '[data-action="pause"]',
  )!;
  button.innerHTML = `${icon(paused ? "play" : "pause")}${paused ? "Tiếp tục" : "Tạm dừng"}`;
  action("resume", togglePause);
  action("restart", () => void startMatch());
}

function showOutcome(outcome: Outcome): void {
  paused = true;
  arena?.setPaused(true);
  const overlay = document.querySelector<HTMLElement>("#arena-overlay")!;
  overlay.hidden = false;
  const title =
    outcome.winner === null
      ? "Ngang tài. Ngang quái."
      : `${escapeHTML(fighters[outcome.winner].name)} thắng!`;
  overlay.innerHTML = `<div class="result-card"><span class="result-stamp">${outcome.winner === null ? "HÒA RỒI!" : "HẾT NƯỚC CHẤM"}</span><h2>${title}</h2><p>${outcome.reason === "fall" ? "Một pha tiếp đất hơi xa sàn đấu." : outcome.reason === "knockout" ? "Đẹp không quan trọng. Trụ được mới hay." : "Hết 60 giây. Sức bền cũng là một loại tài năng."}</p><button class="primary" data-action="rematch">${icon("arena")}Làm ván nữa!</button><button class="text-button" data-action="back-studio">${icon("pencil")}Về vẽ con mạnh hơn</button></div>`;
  action("rematch", () => void startMatch());
  action("back-studio", showStudio);
}

function bindTouchControls(): void {
  document
    .querySelectorAll<HTMLButtonElement>("[data-touch]")
    .forEach((button) => {
      button.onpointerdown = (event) => {
        event.preventDefault();
        button.setPointerCapture(event.pointerId);
        arena?.setTouch(button.dataset.touch as keyof Controls, true);
        button.classList.add("pressed");
      };
      const release = (): void => {
        arena?.setTouch(button.dataset.touch as keyof Controls, false);
        button.classList.remove("pressed");
      };
      button.onpointerup = release;
      button.onpointercancel = release;
      button.onlostpointercapture = release;
    });
}

showStudio();
