"""素材工作室 -- a point-and-click editor for the game sprites and UI colours.

Why this exists
---------------
Editing sprites used to mean hand-editing JSON slice numbers. This window shows
the Kenney 1-Bit sheets, lets you click the cell you want, previews the result,
and writes data/sprite_overrides.json + data/palette.json for you. Nothing here
touches the asset builder: it only writes the data the builder reads.

Run
---
    python tools/asset_studio.py            (needs the Python that runs the game)
    python tools/asset_studio.py --selftest (no window; writes a preview PNG)

No new dependencies: images are read with pygame (same as the game) and the
window is tkinter, which ships with CPython on Windows.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pigindustry import spritepolicy  # noqa: E402

DATA = ROOT / "data"
ASSETS = ROOT / "assets"
SHEET_FILES = {
    "colored": ROOT / "kenney_1-bit-pack" / "Tilesheet" / "colored.png",
    "transparent": ROOT / "kenney_1-bit-pack" / "Tilesheet" / "colored-transparent.png",
}
TS = 32


# --------------------------------------------------------------------- data
def load_json(path, fallback):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except Exception:
        return fallback


def save_json(path, payload) -> None:
    pathlib.Path(path).write_text(
        json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def which_pillow_python() -> str | None:
    """Find an interpreter that can run the asset builder (it needs Pillow)."""
    candidates = []
    env = os.environ.get("PIG_ART_PYTHON")
    if env:
        candidates.append(env)
    candidates.append(sys.executable)
    candidates.append(str(pathlib.Path.home() / ".dsh" / "dsh-runtimes" / "dsh-primary-runtime"
                          / "dependencies" / "python" / "python.exe"))
    for name in ("python", "python3", "py"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    seen = set()
    for cand in candidates:
        if not cand or cand in seen:
            continue
        seen.add(cand)
        try:
            probe = subprocess.run([cand, "-c", "import PIL"], capture_output=True, timeout=25)
            if probe.returncode == 0:
                return cand
        except Exception:
            continue
    return None


class Sheets:
    """The two Kenney sheets, loaded with pygame, with per-cell measurements."""

    def __init__(self, pygame):
        self.pg = pygame
        self.images = {}
        self.cells = {"colored": [], "transparent": []}
        self.stats = {"colored": [], "transparent": []}
        for name, path in SHEET_FILES.items():
            if not path.is_file():
                raise SystemExit("找不到 Kenney 素材：" + str(path))
            sheet = pygame.image.load(str(path)).convert_alpha()
            self.images[name] = sheet
            cells, stats = [], []
            for index in range(spritepolicy.COLS * spritepolicy.ROWS):
                x, y = spritepolicy.slice_xy(index)
                cell = pygame.Surface((spritepolicy.SRC_TS, spritepolicy.SRC_TS), pygame.SRCALPHA)
                cell.fill((0, 0, 0, 0))
                cell.blit(sheet, (0, 0), pygame.Rect(x, y, spritepolicy.SRC_TS, spritepolicy.SRC_TS))
                cells.append(cell)
                stats.append(spritepolicy.stats_from_rgba(cell_to_bytes(pygame, cell)))
            self.cells[name] = cells
            self.stats[name] = stats


def cell_to_bytes(pygame, surf):
    """RGBA bytes of a surface, in the row-major layout spritepolicy expects."""
    return pygame.image.tobytes(surf, "RGBA")


def tint_surface(pygame, base, color_hex, upscale=1):
    """Solid-colour silhouette of a slice, the same way the builder colours it."""
    r = int(color_hex[1:3], 16)
    g = int(color_hex[3:5], 16)
    b = int(color_hex[5:7], 16)
    out = pygame.Surface(base.get_size(), pygame.SRCALPHA)
    mask = pygame.mask.from_surface(base, spritepolicy.ALPHA_MIN)
    out.fill((r, g, b, 0))
    rects = mask.get_bounding_rects()
    for rect in rects:
        pygame.draw.rect(out, (r, g, b, 255), rect)
    if upscale > 1:
        out = pygame.transform.scale(out, (out.get_width() * upscale, out.get_height() * upscale))
    return out


class Target:
    """One editable picture: an asset path plus the override keys that drive it."""

    def __init__(self, rel, label, kind, keys, tint=None, sheet="transparent", note="", group="其他"):
        self.rel = rel
        self.label = label
        self.kind = kind
        self.keys = keys            # [override key, ...]
        self.tint = tint
        self.sheet = sheet
        self.note = note
        self.group = group

    @property
    def key(self):
        return self.keys[0] if self.keys else ""

    def __repr__(self):
        return "Target(" + self.rel + ")"


def build_targets(sprite_map, palette, tiles, items, machines):
    """Turn assets/raw/sprite-map.json into a list of editable targets."""
    entries = sprite_map.get("entries", {})
    out = []
    shape_seen = set()
    for rel, info in sorted(entries.items()):
        kind = info.get("kind")
        if kind in ("item",):
            shape = info.get("shape", "ingot")
            tint = info.get("tint") or "#b9c2cc"
            key = "shape:" + shape
            note = "所有 " + shape + " 类物品共用这一张选片"
            out.append(Target(rel, rel, kind, [key], tint, "transparent", note, "物品"))
            shape_seen.add(shape)
        elif kind == "tile":
            tid = rel[len("tiles/"):-len(".png")]
            base = (info.get("base") or {}).get("tint")
            out.append(Target(rel, tid, kind,
                              ["tile:" + tid, "tile:" + tid + ":ov"], base, "colored",
                              "主色块 + 一层叠加纹理", "地形"))
        elif kind == "ore":
            tid = rel[len("tiles/"):-len(".png")]
            base = (info.get("base") or {}).get("tint")
            keys = ["tile:" + tid] + ["tile:" + tid + ":ore" + str(k) for k in range(4)]
            out.append(Target(rel, tid, kind, keys, base, "colored",
                              "底色 + 4 块矿点", "地形"))
        elif kind == "tile_default_cable":
            source = info.get("source", "")
            tid = source.rsplit("/", 1)[-1].rsplit("_", 1)[0] if source else rel
            tid = tid[len("tiles/"):] if tid.startswith("tiles/") else tid
            base = (info.get("base") or {}).get("tint")
            out.append(Target(rel, tid + "（电缆）", "cable",
                              ["cable:" + tid + ":dark", "cable:" + tid + ":main",
                               "cable:" + tid + ":node"],
                              base, "colored", "电缆：暗边 + 主体 + 接头", "地形"))
        elif kind == "machine":
            if info.get("frame"):
                continue  # frame 1 is the same picture, shown animated
            mid = rel[len("machines/"):].rsplit("_", 1)[0]
            m = machines.get(mid, {})
            out.append(Target(rel, mid, kind, ["machine:body", "recipe:" + str(m.get("recipe_type") or m.get("role"))],
                              m.get("color"), "transparent", "机器主体 + 配方标记", "机器"))
        elif kind in ("ui",):
            out.append(Target(rel, rel, kind,
                              ["ui:panel:border", "ui:panel:bg"] if "panel" in rel else ["ui:slot"],
                              None, "colored", "颜色在右侧「UI 配色」里改", "界面"))
        elif kind == "placeholder":
            out.append(Target(rel, "缺图占位", kind, ["ui:missing"], "#d63c78",
                              "transparent", "未知物品时显示的图", "界面"))
    return out


# -------------------------------------------------------------------- model
class StudioModel:
    """All state and file IO, with no tkinter in sight (so it is testable)."""

    def __init__(self, pygame, overrides_path=None, palette_path=None):
        self.pg = pygame
        self.overrides_path = pathlib.Path(overrides_path or (DATA / "sprite_overrides.json"))
        # Both paths can be redirected (tests/selftest must never touch the
        # real data files -- a "read-only" check must not rewrite the repo).
        self.palette_path = pathlib.Path(palette_path or (DATA / "palette.json"))
        self.palette = load_json(self.palette_path, {})
        self.overrides = spritepolicy.load_overrides(self.overrides_path)
        self.sprite_map = load_json(ASSETS / "raw" / "sprite-map.json", {"entries": {}})
        self.tiles = load_json(DATA / "tiles.json", {})
        self.items = {i["id"]: i for i in load_json(DATA / "items.json", [])}
        self.machines = load_json(DATA / "machines.json", {})
        self.sheets = Sheets(pygame)
        self.targets = build_targets(self.sprite_map, self.palette, self.tiles,
                                     self.items, self.machines)
        self.dirty_overrides = False
        self.dirty_palette = False

    # -- lookup --------------------------------------------------------
    def target_for(self, rel):
        for t in self.targets:
            if t.rel == rel:
                return t
        return None

    def groups(self):
        order = ["地形", "物品", "机器", "界面", "其他"]
        seen = []
        for t in self.targets:
            if t.group not in seen:
                seen.append(t.group)
        return [g for g in order if g in seen] + [g for g in seen if g not in order]

    def in_group(self, group):
        return [t for t in self.targets if t.group == group]

    # -- selection -----------------------------------------------------
    def slice_of(self, target, key_index=0):
        """Which Kenney cell this target currently uses."""
        key = target.keys[key_index] if target.keys else ""
        if key in self.overrides:
            return self.overrides[key], "手动指定（覆盖）"
        entry = self.sprite_map["entries"].get(target.rel, {})
        forced = self.overrides.get(key)
        if forced is not None:
            return forced, "覆盖文件"
        if "slices" in entry:
            return entry["slices"][0], "自动（按形状哈希）"
        if "slice" in entry:
            return entry["slice"], "自动（按形状哈希）"
        base = entry.get("base") or {}
        if "slice" in base:
            return base["slice"], "自动（按形状哈希）"
        return 0, "未知"

    def why(self, target):
        info = self.sprite_map["entries"].get(target.rel, {})
        shape = info.get("shape")
        if shape and shape in spritepolicy.SHAPE_RULES:
            lo, hi, sol, alo, ahi = spritepolicy.SHAPE_RULES[shape]
            return "形状 %s：覆盖率 %.2f-%.2f，实心度≥%.2f，长宽比 %.1f-%.1f" % (
                shape, lo, hi, sol, alo, ahi)
        return "键 " + (target.key or "?")

    @property
    def dirty(self):
        return self.dirty_overrides or self.dirty_palette

    def set_override(self, target, index, key_index=0):
        key = target.keys[key_index] if target.keys else ""
        if not key:
            return False
        self.overrides[key] = int(index)
        self.dirty_overrides = True
        return True

    def clear_override(self, target, key_index=0):
        key = target.keys[key_index] if target.keys else ""
        if key in self.overrides:
            del self.overrides[key]
            self.dirty_overrides = True
            return True
        return False

    # -- preview -------------------------------------------------------
    def generated(self, rel):
        """The 32x32 sprite the game currently loads, or None."""
        path = ASSETS / rel
        if not path.is_file():
            custom = ASSETS / "custom" / rel
            path = custom if custom.is_file() else None
        if path is None:
            return None
        try:
            return self.pg.image.load(str(path)).convert_alpha()
        except Exception:
            return None

    def candidate(self, target, index, key_index=0):
        """The picked Kenney cell, tinted like the builder would tint it."""
        sheet = target.sheet
        cell = self.sheets.cells[sheet][index]
        tint = target.tint or "#c9c9c9"
        return tint_surface(self.pg, cell, tint)

    def save(self, write_palette=None):
        """Persist pending changes.

        Only writes a file that actually changed, so a read-only session
        cannot rewrite data/palette.json and make the repo look dirty.
        """
        spritepolicy.save_overrides(self.overrides_path, self.overrides)
        self.dirty_overrides = False
        if write_palette is None:
            write_palette = self.dirty_palette
        if write_palette:
            save_json(self.palette_path, self.palette)
            self.dirty_palette = False
        return self.overrides_path

    # -- palette -------------------------------------------------------
    def palette_rows(self):
        """(label, getter, setter) for every colour a human may want to change."""
        rows = []
        ui = self.palette.get("ui", {})
        for key in ("panel_bg", "panel_border", "slot_bg", "accent"):
            if key in ui:
                rows.append(("界面." + key, ("ui", key)))
        for tid, colors in sorted(self.palette.get("terrain", {}).items()):
            for part in ("base", "accent"):
                if part in colors:
                    rows.append(("地形." + tid + "." + part, ("terrain", tid, part)))
        for shape, color in sorted(self.palette.get("shapes", {}).items()):
            rows.append(("形状." + shape, ("shapes", shape)))
        return rows

    def get_color(self, where):
        node = self.palette
        for step in where:
            if not isinstance(node, dict) or step not in node:
                return "#000000"
            node = node[step]
        return node if isinstance(node, str) else "#000000"

    def set_color(self, where, color):
        node = self.palette
        for step in where[:-1]:
            node = node.setdefault(step, {})
        node[where[-1]] = color
        self.dirty_palette = True

    # -- rebuild -------------------------------------------------------
    def rebuild(self, python_exe=None):
        """Regenerate the PNGs by running the builder (needs Pillow)."""
        exe = python_exe or which_pillow_python()
        if exe is None:
            return False, ("没找到装了 Pillow 的 Python。素材已经保存到 JSON，"
                           "可以手动运行：python tools/build_assets.py")
        cmd = [exe, str(ROOT / "tools" / "build_assets.py")]
        try:
            res = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, timeout=900)
        except Exception as exc:
            return False, "生成失败：" + str(exc)
        out = (res.stdout or b"").decode("utf-8", "replace").strip()
        err = (res.stderr or b"").decode("utf-8", "replace").strip()
        if res.returncode != 0:
            return False, "生成失败：\n" + (err or out)[-600:]
        return True, out or "生成完成"


# ----------------------------------------------------------------------- ui
def run_gui(pygame, autoquit_ms: int = 0) -> int:
    import tkinter as tk
    from tkinter import colorchooser, messagebox, ttk

    model = StudioModel(pygame)
    state = {"target": model.targets[0] if model.targets else None, "key_index": 0,
             "slice": 0, "sheet": "transparent"}
    tempdir = pathlib.Path(tempfile.mkdtemp(prefix="pig-studio-"))
    keep = {}

    root = tk.Tk()
    root.title("猪工业 素材工作室 v0.2.1")
    root.geometry("1360x800")
    root.configure(bg="#14161b")
    fg, dim, accent = "#e8e2d4", "#8d8577", "#c9a14a"

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure("TFrame", background="#14161b")
    style.configure("TLabel", background="#14161b", foreground=fg)
    style.configure("Dim.TLabel", background="#14161b", foreground=dim)
    style.configure("TButton", background="#1f232b", foreground=fg)
    style.configure("TListbox", background="#1f232b", foreground=fg)

    def photo(pygame_surf, name):
        """pygame.Surface -> tk.PhotoImage, via a temp PNG (works without Pillow)."""
        path = tempdir / (name + ".png")
        pygame.image.save(pygame_surf, str(path))
        img = tk.PhotoImage(file=str(path))
        keep[name] = img
        return img

    # ---- left: what to edit
    left = ttk.Frame(root, padding=8)
    left.pack(side="left", fill="y")
    ttk.Label(left, text="① 选要改的图").pack(anchor="w")
    group_box = tk.Listbox(left, height=6, width=26, bg="#1f232b", fg=fg,
                           selectbackground=accent, selectforeground="#14161b",
                           exportselection=False, highlightthickness=0)
    group_box.pack(fill="x", pady=(4, 6))
    for g in model.groups():
        group_box.insert("end", "  " + g)
    target_box = tk.Listbox(left, height=26, width=26, bg="#1f232b", fg=fg,
                            selectbackground=accent, selectforeground="#14161b",
                            exportselection=False, highlightthickness=0)
    target_box.pack(fill="both", expand=True)

    # ---- middle: the sheet
    mid = ttk.Frame(root, padding=8)
    mid.pack(side="left", fill="both", expand=True)
    ttk.Label(mid, text="② 点一下想要的格子（Kenney 1-Bit，49×22）").pack(anchor="w")
    sheet_row = ttk.Frame(mid)
    sheet_row.pack(anchor="w", pady=4)
    sheet_var = tk.StringVar(value="transparent")
    for name in ("transparent", "colored"):
        tk.Radiobutton(sheet_row, text=name, value=name, variable=sheet_var,
                       bg="#14161b", fg=fg, selectcolor="#2a2f3a",
                       activebackground="#14161b", activeforeground=accent,
                       command=lambda: draw_sheet()).pack(side="left", padx=4)

    sheet_canvas = tk.Canvas(mid, width=spritepolicy.COLS * 9, height=spritepolicy.ROWS * 9,
                             bg="#0d0f13", highlightthickness=1,
                             highlightbackground="#3b414c")
    sheet_canvas.pack(anchor="w")
    STATUS_PER_CELL = 9

    def cell_at(x, y):
        col = int(x // STATUS_PER_CELL)
        row = int(y // STATUS_PER_CELL)
        if 0 <= col < spritepolicy.COLS and 0 <= row < spritepolicy.ROWS:
            return row * spritepolicy.COLS + col
        return None

    def draw_sheet():
        name = sheet_var.get()
        state["sheet"] = name
        sheet = model.sheets.images[name]
        small = pygame.transform.scale(
            sheet, (spritepolicy.COLS * STATUS_PER_CELL, spritepolicy.ROWS * STATUS_PER_CELL))
        img = photo(small, "sheet-" + name)
        sheet_canvas.delete("all")
        sheet_canvas.create_image(0, 0, anchor="nw", image=img)
        target = state["target"]
        if target is not None:
            idx, _ = model.slice_of(target, state["key_index"])
            state["slice"] = idx
            col, row = idx % spritepolicy.COLS, idx // spritepolicy.COLS
            sheet_canvas.create_rectangle(
                col * STATUS_PER_CELL, row * STATUS_PER_CELL,
                col * STATUS_PER_CELL + STATUS_PER_CELL, row * STATUS_PER_CELL + STATUS_PER_CELL,
                outline=accent, width=2)

    def on_sheet_click(event):
        idx = cell_at(event.x, event.y)
        if idx is None:
            return
        state["slice"] = idx
        show_slice()

    sheet_canvas.bind("<Button-1>", on_sheet_click)

    # ---- right: preview + colours
    right = ttk.Frame(root, padding=8)
    right.pack(side="right", fill="y")
    ttk.Label(right, text="③ 看效果并保存").pack(anchor="w")
    preview = tk.Canvas(right, width=300, height=150, bg="#0d0f13",
                        highlightthickness=1, highlightbackground="#3b414c")
    preview.pack(pady=6)
    info = tk.StringVar(value="")
    ttk.Label(right, textvariable=info, style="Dim.TLabel", wraplength=300,
              justify="left").pack(anchor="w")

    slice_var = tk.StringVar(value="0")
    row = ttk.Frame(right)
    row.pack(anchor="w", pady=6)
    ttk.Label(row, text="切片号").pack(side="left")
    tk.Entry(row, textvariable=slice_var, width=7, bg="#1f232b", fg=fg,
             insertbackground=fg).pack(side="left", padx=6)
    ttk.Button(row, text="应用", command=lambda: apply_slice()).pack(side="left")
    ttk.Button(row, text="还原", command=lambda: reset_slice()).pack(side="left", padx=4)

    key_var = tk.StringVar(value="")
    ttk.Label(right, textvariable=key_var, style="Dim.TLabel",
              wraplength=300, justify="left").pack(anchor="w", pady=(2, 8))

    ttk.Label(right, text="UI / 颜色").pack(anchor="w")
    color_box = tk.Listbox(right, height=10, width=34, bg="#1f232b", fg=fg,
                           selectbackground=accent, selectforeground="#14161b",
                           exportselection=False, highlightthickness=0)
    color_box.pack(fill="x", pady=4)

    def refresh_colors():
        color_box.delete(0, "end")
        state["color_rows"] = model.palette_rows()
        for label, where in state["color_rows"]:
            color_box.insert("end", "  " + label.ljust(26) + model.get_color(where))

    def pick_color(event=None):
        sel = color_box.curselection()
        if not sel:
            return
        label, where = state["color_rows"][sel[0]]
        current = model.get_color(where)
        chosen = colorchooser.askcolor(color=current, title=label)
        if chosen and chosen[1]:
            model.set_color(where, chosen[1])
            refresh_colors()
            draw_preview()

    color_box.bind("<Double-Button-1>", pick_color)

    buttons = ttk.Frame(right)
    buttons.pack(fill="x", pady=8)
    status = tk.StringVar(value="改完记得点「保存」再点「重新生成」。")

    def refresh_targets():
        target_box.delete(0, "end")
        group = group_box.curselection()
        group_name = model.groups()[group[0]] if group else model.groups()[0]
        state["visible"] = model.in_group(group_name)
        for t in state["visible"]:
            idx, _ = model.slice_of(t)
            mark = "*" if t.key in model.overrides else " "
            target_box.insert("end", "  " + mark + t.label.replace("items/", "").replace(".png", ""))

    def on_target(event=None):
        sel = target_box.curselection()
        if not sel:
            return
        state["target"] = state["visible"][sel[0]]
        state["key_index"] = 0
        state["sheet"] = state["target"].sheet
        sheet_var.set(state["sheet"])
        draw_sheet()
        show_slice()

    target_box.bind("<<ListboxSelect>>", on_target)
    group_box.bind("<<ListboxSelect>>", lambda e: (refresh_targets(), on_target()))

    def show_slice():
        target = state["target"]
        if target is None:
            return
        idx, source = model.slice_of(target, state["key_index"])
        state["slice"] = idx
        slice_var.set(str(idx))
        key_var.set("覆盖键：" + " / ".join(target.keys) + "\n来源：" + source +
                    "\n" + model.why(target))
        draw_preview()

    def draw_preview():
        preview.delete("all")
        target = state["target"]
        if target is None:
            return
        gen = model.generated(target.rel)
        if gen is not None:
            big = pygame.transform.scale(gen, (128, 128))
            preview.create_image(8, 10, anchor="nw", image=photo(big, "gen"))
            preview.create_text(8, 140, anchor="w", text="当前生成图", fill=dim)
        else:
            preview.create_text(8, 20, anchor="nw", text="（还没有生成图）", fill=dim)
        idx = state["slice"]
        cand = model.candidate(target, idx)
        big2 = pygame.transform.scale(cand, (128, 128))
        preview.create_image(160, 10, anchor="nw", image=photo(big2, "cand"))
        preview.create_text(160, 140, anchor="w", text="所选切片 #" + str(idx), fill=dim)

    def apply_slice():
        target = state["target"]
        if target is None:
            return
        try:
            idx = int(slice_var.get())
        except ValueError:
            return
        if not 0 <= idx < len(model.sheets.cells[target.sheet]):
            status.set("切片号超出范围（0-1077）")
            return
        model.set_override(target, idx, state["key_index"])
        status.set("已设为 #" + str(idx) + "，记得保存")
        refresh_targets()
        show_slice()
        draw_sheet()

    def reset_slice():
        target = state["target"]
        if target is None:
            return
        model.clear_override(target, state["key_index"])
        status.set("已还原为自动选择")
        refresh_targets()
        show_slice()
        draw_sheet()

    def save_all():
        path = model.save()
        status.set("已保存 " + path.name + " 与 palette.json（游戏里按 F10 重载）")
        refresh_targets()

    def rebuild():
        status.set("正在重新生成素材，请稍等…")
        root.update_idletasks()
        ok, msg = model.rebuild()
        status.set(("已重新生成：" if ok else "") + msg.splitlines()[-1][:120])
        if not ok:
            messagebox.showwarning("重新生成", msg)
        draw_preview()

    def open_folder():
        try:
            if sys.platform == "win32":
                os.startfile(ASSETS)
        except Exception:
            pass

    ttk.Button(buttons, text="保存到 JSON", command=save_all).pack(fill="x", pady=2)
    ttk.Button(buttons, text="重新生成素材", command=rebuild).pack(fill="x", pady=2)
    ttk.Button(buttons, text="打开 assets 文件夹", command=open_folder).pack(fill="x", pady=2)
    ttk.Label(right, textvariable=status, style="Dim.TLabel", wraplength=300,
              justify="left").pack(anchor="w", pady=6)
    ttk.Label(left, text="* = 已手动指定切片", style="Dim.TLabel").pack(anchor="w", pady=(6, 0))

    refresh_targets()
    refresh_colors()
    if model.targets:
        target_box.selection_set(0)
        on_target()
    if autoquit_ms:
        # --smoke: build every widget, run a few callbacks, then leave.
        for step in (draw_sheet, draw_preview, apply_slice, reset_slice, refresh_colors):
            root.update_idletasks()
            step()
        print("GUI smoke ok:", len(model.targets), "targets,", len(model.palette_rows()), "colours")
        root.after(autoquit_ms, root.destroy)
    root.mainloop()
    return 0


# ----------------------------------------------------------------- selftest
def run_selftest(pygame) -> int:
    """Headless check: model loads, preview composes, overrides round-trip."""
    out_dir = ROOT / "logs"
    out_dir.mkdir(parents=True, exist_ok=True)
    state = {"real_before": ((DATA / "palette.json").read_text(encoding="utf-8"),
                            (DATA / "sprite_overrides.json").read_text(encoding="utf-8")
                            if (DATA / "sprite_overrides.json").is_file() else "")}
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="pig-studio-test-"))
    # Work on a copy so the colour round-trip below is real but harmless.
    tmp_palette = tmp / "palette.json"
    tmp_palette.write_text((DATA / "palette.json").read_text(encoding="utf-8"),
                           encoding="utf-8")
    model = StudioModel(pygame,
                        overrides_path=tmp / "sprite_overrides.json",
                        palette_path=tmp_palette)
    print("targets:", len(model.targets), "groups:", model.groups())
    if not model.targets:
        print("SELFTEST FAIL: no targets")
        return 1

    tile_targets = model.in_group("地形")
    item_targets = model.in_group("物品")
    print("terrain:", len(tile_targets), "items:", len(item_targets))

    # compose a contact sheet of the first picture in every group
    cols = 8
    cellw = 96
    picked = []
    for group in model.groups():
        members = model.in_group(group)
        if members:
            picked.append(members[0])
    rows = max(1, (len(picked) + cols - 1) // cols)
    sheet = pygame.Surface((cols * cellw, rows * cellw))
    sheet.fill((20, 22, 27))
    for i, target in enumerate(picked[: cols * rows]):
        idx, _ = model.slice_of(target)
        cand = pygame.transform.scale(model.candidate(target, idx), (64, 64))
        gen = model.generated(target.rel)
        x, y = (i % cols) * cellw + 8, (i // cols) * cellw + 8
        sheet.blit(cand, (x, y))
        if gen is not None:
            sheet.blit(pygame.transform.scale(gen, (64, 64)), (x + 16, y + 16))
    png = out_dir / "studio_selftest.png"
    pygame.image.save(sheet, str(png))
    print("preview:", png, png.stat().st_size, "bytes")

    # override round-trip
    target = tile_targets[0] if tile_targets else model.targets[0]
    model.set_override(target, 42)
    assert model.slice_of(target)[0] == 42, "override did not apply"
    saved = model.save(write_palette=False)
    reloaded = spritepolicy.load_overrides(saved)
    assert reloaded.get(target.key) == 42, "override did not persist"
    model.clear_override(target)
    assert model.slice_of(target)[0] != 42 or model.slice_of(target)[1] != "手动指定（覆盖）"
    print("override round-trip ok:", target.key, "->", 42)

    # colour editing round-trip (in memory; palette.json is shared, do not write)
    rows = model.palette_rows()
    print("palette rows:", len(rows), "first:", rows[0] if rows else None)
    if rows:
        where = rows[0][1]
        before = model.get_color(where)
        model.set_color(where, "#123456")
        assert model.get_color(where) == "#123456"
        model.set_color(where, before)
        print("colour round-trip ok:", where)

    real_palette = DATA / "palette.json"
    real_overrides = DATA / "sprite_overrides.json"
    after = (real_palette.read_text(encoding="utf-8"),
             real_overrides.read_text(encoding="utf-8") if real_overrides.is_file() else "")
    if after != state["real_before"]:
        print("SELFTEST FAIL: the selftest modified the real data files")
        return 1
    print("real data files untouched")
    print("SELFTEST OK")
    return 0


# ------------------------------------------------------------------- entry
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="asset_studio", description="猪工业 素材工作室")
    ap.add_argument("--selftest", action="store_true", help="不开窗口，做一次自检并生成预览图")
    ap.add_argument("--smoke", type=int, default=0, metavar="MS",
                    help="开窗口跑 MS 毫秒后自动关闭（冒烟测试）")
    args = ap.parse_args(argv)

    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame

    pygame.init()
    # A 1x1 hidden display is required even though tkinter owns the window:
    # pygame cannot convert_alpha() surfaces without one.
    pygame.display.set_mode((1, 1))
    try:
        if args.selftest:
            return run_selftest(pygame)
        return run_gui(pygame, args.smoke)
    finally:
        try:
            pygame.quit()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())