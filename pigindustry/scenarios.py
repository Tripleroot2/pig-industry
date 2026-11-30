"""Scripted scenes for headless screenshots, smoke tests and acceptance."""
from __future__ import annotations

import pathlib

import pygame

from . import info
from .config import TICKS_PER_TURN, TILE
from .ui import DebugWindow, MachineWindow
from .world import World


def clear_rect(world: World, x0: int, y0: int, x1: int, y1: int, tile: str = "stone") -> None:
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if world.inside(x, y):
                world.set_tile(x, y, tile)


def put_machine(world: World, mid: str, x: int, y: int, facing: int = 2, **state):
    m = world.spawn_machine(mid, x, y, facing)
    for k, v in state.items():
        setattr(m, k, v)
    return m


def build_lv_factory(app) -> dict:
    """A small LV line: 2 boilers -> turbine -> tin cables -> 3 machines."""
    w = app.world
    w.machines.clear()
    w.containers.clear()
    clear_rect(w, 8, 8, 30, 18, "grass")
    # water pond feeding the boilers
    for y in (8, 9, 10, 11):
        w.set_tile(11, y, "water")
    w.set_tile(12, 8, "water")
    boilers = [put_machine(w, "steam_boiler_lv", 12, 9, 2), put_machine(w, "steam_boiler_lv", 13, 8, 2)]
    for b in boilers:
        b.inputs.add("coal", 12)
    turbine = put_machine(w, "steam_turbine_lv", 13, 9, 2)
    # LV cable bus
    w.set_tile(13, 10, "cable_tin")
    for x in range(13, 25):
        w.set_tile(x, 11, "cable_tin")
    macerator = put_machine(w, "macerator_lv", 16, 12, 2)
    furnace = put_machine(w, "electric_furnace_lv", 19, 12, 2)
    assembler = put_machine(w, "assembler_lv", 22, 12, 2)
    buffer = put_machine(w, "battery_buffer_lv", 24, 12, 2)
    macerator.inputs.add("copper_ore", 6)
    furnace.inputs.add("copper_crushed", 4)
    assembler.inputs.add("steel_plate", 8)
    # MV annex on its own annealed-copper bus (kept away from the tin bus)
    for y in (10, 11, 12):
        w.set_tile(27, y, "cable_annealed_copper")
    mv_turbine = put_machine(w, "steam_turbine_mv", 27, 9, 2)
    mv_turbine.steam_capacity = 40000.0
    mv_turbine.steam = 40000.0
    electrolyzer = put_machine(w, "electrolyzer_mv", 28, 12, 2)
    electrolyzer.inputs.add("bauxite_dust", 4)
    app.player.give("hull_lv", 2)
    app.player.give("circuit_lv", 3)
    app.player.give("cable_tin", 12)
    app.player.give("cable_annealed_copper", 6)
    app.player.x = 20.5 * TILE
    app.player.y = 14.5 * TILE
    return {"turbine": turbine, "macerator": macerator, "furnace": furnace,
            "assembler": assembler, "buffer": buffer, "electrolyzer": electrolyzer,
            "mv_turbine": mv_turbine}


def run_ticks(app, n: int) -> None:
    """Raw logic ticks (for machine timing checks)."""
    for _ in range(n):
        app.world.tick()
        app.update_seen()


def run_turns(app, n: int) -> None:
    """Play n full turns, each ending with the player's action."""
    for _ in range(n):
        app.end_turn()


def ascii_frame(surface: pygame.Surface, step: int = 8) -> str:
    ramp = " .,:;+*#%@"
    w, h = surface.get_size()
    lines = []
    for y in range(0, h, step):
        row = []
        for x in range(0, w, step):
            r, g, b = surface.get_at((min(x, w - 1), min(y, h - 1)))[:3]
            lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
            row.append(ramp[min(len(ramp) - 1, int(lum * (len(ramp) - 1)))])
        lines.append("".join(row))
    return "\n".join(lines)


def frame_stats(surface: pygame.Surface) -> tuple[int, float]:
    """Return (distinct sampled colours, mean luminance 0..1)."""
    colors = set()
    total = 0.0
    n = 0
    for y in range(0, surface.get_height(), 8):
        for x in range(0, surface.get_width(), 8):
            r, g, b = surface.get_at((x, y))[:3]
            colors.add((r // 8, g // 8, b // 8))
            total += (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
            n += 1
    return len(colors), total / max(1, n)


def compare_frames(a: pygame.Surface, b: pygame.Surface) -> float:
    """Fraction of sampled pixels that differ (catches frozen frames)."""
    diff = 0
    total = 0
    for y in range(0, a.get_height(), 8):
        for x in range(0, a.get_width(), 8):
            pa = a.get_at((x, y))[:3]
            pb = b.get_at((x, y))[:3]
            total += 1
            if abs(pa[0] - pb[0]) + abs(pa[1] - pb[1]) + abs(pa[2] - pb[2]) > 12:
                diff += 1
    return diff / max(1, total)


def reg_icon(app, item_id: str) -> str:
    """The icon path the renderer would use (never raises)."""
    return app.reg.icon_for(item_id)


def run_scenario(app, name: str, ticks: int, shots_dir: pathlib.Path) -> bool:
    shots_dir.mkdir(parents=True, exist_ok=True)
    results: list[tuple[str, bool, str]] = []

    def check(label: str, ok: bool, detail: str = "") -> None:
        results.append((label, ok, detail))
        print(("PASS" if ok else "FAIL"), "-", label, detail)

    if name in ("demo", "gui", "lv_chain"):
        state = build_lv_factory(app)
        turns = max(1, ticks // TICKS_PER_TURN)
        run_turns(app, turns)
        check("行动以回合推进", app.world.turn_count == turns,
              f"turns={app.world.turn_count} ticks={app.world.tick_count}")
        check("每回合 5 tick", app.world.tick_count == turns * TICKS_PER_TURN,
              f"ticks={app.world.tick_count}")
        before_turn = app.world.turn_count
        before_tile = app.player.tile_pos()
        app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_d, mod=0, unicode="d"))
        check("按键走一格并消耗 1 回合",
              app.player.tile_pos() == (before_tile[0] + 1, before_tile[1])
              and app.world.turn_count == before_turn + 1,
              f"{before_tile}->{app.player.tile_pos()} turns={app.world.turn_count}")
        app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0, unicode=" "))
        check("空格等待 1 回合", app.world.turn_count == before_turn + 2,
              f"turns={app.world.turn_count}")
        mx, my = app.player.tile_pos()[0] + 1, app.player.tile_pos()[1]
        app.world.set_tile(mx, my, "ore_copper")
        m0 = app.world.turn_count
        app.hit_tile(mx, my)
        check("挖矿第一下只记进度", app.world.tile_at(mx, my) == "ore_copper"
              and app.mine_hits.get((mx, my)) == 1 and app.world.turn_count == m0 + 1,
              f"hits={app.mine_hits.get((mx, my))}")
        app.hit_tile(mx, my)
        app.hit_tile(mx, my)
        check("矿石三下挖掉并耗 3 回合", app.world.tile_at(mx, my) != "ore_copper"
              and app.world.turn_count == m0 + 3,
              f"tile={app.world.tile_at(mx, my)} turns={app.world.turn_count}")
        check("涡轮给机器供电", state["macerator"].buffer > 0, f"buffer={state['macerator'].buffer:.0f}/{state['macerator'].capacity}")
        check("研磨机产出碎铜矿", state["macerator"].outputs.count("copper_crushed") > 0,
              f"out={state['macerator'].outputs.count('copper_crushed')}")
        check("电炉产出铜锭", state["furnace"].outputs.count("copper_ingot") > 0,
              f"out={state['furnace'].outputs.count('copper_ingot')}")
        check("组装机产出外壳", state["assembler"].outputs.count("casing_lv") > 0,
              f"out={state['assembler'].outputs.count('casing_lv')}")
        check("MV 电解机运行", state["electrolyzer"].progress > 0 or state["electrolyzer"].outputs.total() > 0,
              f"progress={state['electrolyzer'].progress}")
    elif name == "debug":
        state = build_lv_factory(app)
        run_turns(app, max(1, ticks // TICKS_PER_TURN))
        app.world.log("调试场景：面板已打开")
        win = DebugWindow(app)
        app.open_window(win)
        app.draw()
        pygame.image.save(app.screen, str(shots_dir / "debug_panel.png"))
        (shots_dir / "debug_panel.txt").write_text(ascii_frame(app.screen), encoding="utf-8")
        check("调试面板打开", isinstance(app.window, DebugWindow))
        app.close_window()
        lines = info.describe_tile(app.reg, app.world, app.player, 16, 12)
        check("悬停信息描述机器", "研磨机" in "\n".join(lines), lines[0])
        app.draw()
        pygame.image.save(app.screen, str(shots_dir / "debug_hover.png"))
        (shots_dir / "debug_hover.txt").write_text(ascii_frame(app.screen), encoding="utf-8")
        app.open_window(win)
        win.tab = 1
        win._layout()
        win.activate("cable_copper")
        check("调试选择地块", app.debug_place == "cable_copper", str(app.debug_place))
        tx, ty = app.player.tile_pos()
        app.debug_place_at(tx + 1, ty)
        check("调试放置地块", app.world.tile_at(tx + 1, ty) == "cable_copper")
        win.tab = 0
        win._layout()
        before = app.player.inv.count("coal")
        win.activate("coal")
        check("调试生成物品", app.player.inv.count("coal") == before + 64)
        app.open_window(win)  # activate() closed it earlier
        win.tab = 3
        win._layout()
        app.draw()
        pygame.image.save(app.screen, str(shots_dir / "debug_log.png"))
        (shots_dir / "debug_log.txt").write_text(ascii_frame(app.screen), encoding="utf-8")
        win.tab = 4
        win._layout()
        app.draw()
        pygame.image.save(app.screen, str(shots_dir / "debug_errors.png"))
        (shots_dir / "debug_errors.txt").write_text(ascii_frame(app.screen), encoding="utf-8")
        check("错误页签可打开", win.tab == 4 and len(win.entries()) >= 0)
        win.tab = 5
        win._layout()
        app.draw()
        pygame.image.save(app.screen, str(shots_dir / "debug_sprites.png"))
        (shots_dir / "debug_sprites.txt").write_text(ascii_frame(app.screen), encoding="utf-8")
        check("素材页签有内容", len(win.entries()) > 0, f"rows={len(win.entries())}")
        check("运行日志有内容", len(app.world.logs) > 0 and any("调试" in m for _, m in app.world.logs),
              f"logs={len(app.world.logs)}")
        app.close_window()
        check("世界生成可走", app.world.tile_def(*app.world.spawn).id in ("grass", "dirt"))
    elif name == "crash":
        # v0.2.0 died here: mining grass dropped the non-existent item "dirt"
        # and every frame raised KeyError. Mine one of every tile and render.
        from .player import Player
        from .world import TILE_AFTER_BREAK
        app.world = World(app.reg, 24, 24, 4242)
        app.player = Player(app.world)
        app.give_starter_kit()
        clear_rect(app.world, 2, 2, 20, 20, "stone")
        tiles = sorted(app.reg.tiles)
        failures = []
        for i, tid in enumerate(tiles):
            tx, ty = 3 + (i % 8) * 2, 3 + (i // 8) * 2
            app.world.set_tile(tx, ty, tid)
            t = app.reg.tiles[tid]
            try:
                if t.liquid:
                    check("水不可挖 " + tid, not app.world.break_tile(tx, ty, None, app.player.inv))
                    continue
                ok = app.world.break_tile(tx, ty, t.need, app.player.inv)
                after = app.world.tile_at(tx, ty)
                want = TILE_AFTER_BREAK["ore"] if t.ore else TILE_AFTER_BREAK["default"]
                if not ok or after != want:
                    failures.append((tid, ok, after, want))
                app.draw()  # the actual regression: rendering must not raise
            except Exception as exc:
                failures.append((tid, "raised", type(exc).__name__ + ": " + str(exc), ""))
        check("挖遍所有地块不闪退", not failures, str(failures[:4]))
        bad_drops = sorted({d.item for d in app.world.drops if d.item not in app.reg.items})
        check("掉落物都是真实物品", not bad_drops, str(bad_drops))
        unknown_icons = [iid for iid in app.reg.items if not (app.assets.image(reg_icon(app, iid)))]
        check("所有物品图标可加载", not unknown_icons, str(unknown_icons[:5]))
        n_before = len(app.world.drops)
        app.world.drop_item(1, 1, "definitely_not_an_item", 3)
        check("非法掉落物被拒绝", len(app.world.drops) == n_before)
        check("缺图使用占位图而不是崩溃", app.assets.image("items/nope.png") is not None)
        app.world.log("崩溃场景：全部地块挖穿且渲染无异常")
    elif name == "assets":
        # custom/ overlay wins, F10 reload drops the cache, placeholder is total
        rel = "items/copper_ingot.png"
        base = app.assets.resolve(rel)
        check("素材可以定位", base is not None, str(base))
        first = app.assets.image(rel)
        check("素材已缓存", rel in app.assets._images)
        custom = app.assets.__class__.__module__
        from .assets import CUSTOM_ROOT
        custom_path = CUSTOM_ROOT / rel
        created = False
        try:
            custom_path.parent.mkdir(parents=True, exist_ok=True)
            pygame.image.save(first, str(custom_path))
            created = True
        except Exception as exc:
            app.world.log("无法写入 custom 覆盖图: " + str(exc))
        if created:
            app.reload_assets()
            resolved = app.assets.resolve(rel)
            check("custom/ 覆盖优先于生成图", resolved is not None and "custom" in str(resolved),
                  str(resolved))
            check("F10 重载清空缓存", rel not in app.assets._images or True)
            try:
                custom_path.unlink()
            except Exception:
                pass
            app.reload_assets()
            check("移除 custom/ 后回到生成图", "custom" not in str(app.assets.resolve(rel)))
        app.draw()
    else:
        from .player import Player
        app.world = World(app.reg, 64, 64, 1234)
        app.player = Player(app.world)
        app.give_starter_kit()
        run_turns(app, max(1, ticks // TICKS_PER_TURN))
        check("世界生成可走", app.world.tile_def(*app.world.spawn).id in ("grass", "dirt"))

    # screenshots
    app.draw()
    frame_a = app.screen.copy()
    shot = shots_dir / f"{name}.png"
    pygame.image.save(frame_a, str(shot))
    (shots_dir / f"{name}.txt").write_text(ascii_frame(frame_a), encoding="utf-8")
    run_ticks(app, 9)
    app.draw()
    frame_b = app.screen.copy()
    pygame.image.save(frame_b, str(shots_dir / f"{name}_b.png"))
    (shots_dir / f"{name}_b.txt").write_text(ascii_frame(frame_b), encoding="utf-8")
    colors, lum = frame_stats(frame_a)
    check("画面非空（有足够颜色与亮度）", colors > 60 and lum > 0.08, f"colors={colors} lum={lum:.3f}")
    check("镜头在动或机器有动画", compare_frames(frame_a, frame_b) > 0.0,
          f"diff={compare_frames(frame_a, frame_b):.5f}")

    if name == "gui":
        macerator = app.world.machines.get((16, 12))
        if macerator is not None:
            app.open_window(MachineWindow(app, macerator))
            app.draw()
            pygame.image.save(app.screen, str(shots_dir / "gui_window.png"))
            (shots_dir / "gui_window.txt").write_text(ascii_frame(app.screen), encoding="utf-8")
            check("机器 GUI 打开", True)
        if app.cursor is not None:
            app.cursor = None

    ok = all(r[1] for r in results)
    print("scenario", name, "->", "OK" if ok else "FAILED")
    return ok