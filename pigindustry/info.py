"""Hover information: describe the tile under the cursor as plain text.

Pure module (no pygame) so tests and the headless scenario can use it.
"""
from __future__ import annotations

ROLE_ZH = {
    "recipe": "加工机",
    "fueled_recipe": "燃烧加工机",
    "generator": "发电机",
    "boiler": "蒸汽锅炉",
    "storage": "储电箱",
}

DIR_NAMES = ("上", "右", "下", "左")


def _item_name(reg, item_id: str) -> str:
    item = reg.items.get(item_id)
    return item.zh if item else item_id


def describe_tile(reg, world, player, tx: int, ty: int) -> list[str]:
    """Return short text lines describing (tx, ty), most specific first."""
    if not world.inside(tx, ty):
        return ["界外", "这里没有地块"]
    lines: list[str] = []
    px, py = player.tile_pos()
    if (tx, ty) == (px, py):
        lines.append("你正站在这里")
    machine = world.machine_at(tx, ty)
    cable = world.cable_at(tx, ty)
    if machine is not None:
        lines.extend(describe_machine(reg, world, machine))
    else:
        lines.extend(describe_terrain(reg, world, tx, ty))
    if cable is not None:
        lines.extend(describe_cable(reg, world, tx, ty, cable))
    drops = [d for d in world.drops if int(d.x) == tx and int(d.y) == ty]
    for d in drops[:3]:
        lines.append(f"掉落物：{_item_name(reg, d.item)} ×{d.count}")
    held = player.held()
    if held is not None:
        lines.append(f"手持：{_item_name(reg, held.id)} ×{held.count}")
    lines.append(f"坐标 ({tx}, {ty})")
    return lines


def describe_machine(reg, world, machine) -> list[str]:
    d = machine.defn
    lines = [f"机器：{d.zh}", f"id: {d.mid if hasattr(d, 'mid') else machine.mid}",
             f"等级：{machine.tier.id}  朝向：{DIR_NAMES[machine.facing % 4]}"]
    role = ROLE_ZH.get(machine.role, machine.role)
    lines.append(f"类型：{role}  状态：{machine.status}")
    if machine.role in ("recipe", "storage"):
        pct = 0 if not machine.capacity else machine.buffer / machine.capacity * 100
        lines.append(f"电量：{machine.buffer:.0f}/{machine.capacity:.0f} EU（{pct:.0f}%）")
    if machine.recipe is not None:
        eu, ticks = machine.effective_recipe(machine.recipe)
        pct = 0 if not ticks else machine.progress / ticks * 100
        lines.append(f"配方：{machine.recipe.id} {eu:g} EU/t × {ticks}t（{pct:.0f}%）")
    if machine.inputs.total():
        parts = []
        for s in machine.inputs.slots:
            if s is not None:
                parts.append(f"{_item_name(reg, s.id)}×{s.count}")
        lines.append("输入：" + " ".join(parts))
    if machine.outputs.total():
        parts = []
        for s in machine.outputs.slots:
            if s is not None:
                parts.append(f"{_item_name(reg, s.id)}×{s.count}")
        lines.append("输出：" + " ".join(parts))
    return lines


def describe_terrain(reg, world, tx: int, ty: int) -> list[str]:
    t = world.tile_def(tx, ty)
    lines = [f"地块：{t.zh}", f"id: {t.id}"]
    tags = []
    if t.solid:
        tags.append("实心")
    if t.liquid:
        tags.append("液体")
    if t.ore:
        tags.append("矿石")
    if t.cable:
        tags.append("线缆")
    if t.need:
        tags.append(f"需要{t.need}")
    if tags:
        lines.append("属性：" + " ".join(tags))
    if t.drops:
        parts = []
        for d in t.drops[:4]:
            n = d["n"]
            chance = d.get("chance")
            label = f"{_item_name(reg, d['item'])}×{n}"
            if chance is not None:
                label += f"（{chance * 100:.0f}%）"
            parts.append(label)
        lines.append("掉落：" + " ".join(parts))
    if t.gui:
        extra = {"chest": "箱子", "crafting": "工作台", "furnace": "石炉"}.get(t.gui, t.gui)
        lines.append(f"可交互：{extra}（右键）")
    if world.has_water_near(tx, ty):
        lines.append("旁边有水源")
    return lines


def describe_cable(reg, world, tx: int, ty: int, cable) -> list[str]:
    lines = [f"线缆：{cable.zh if hasattr(cable, 'zh') else cable.id}",
             f"id: {cable.id}",
             f"额定：{cable.max_voltage} V / {cable.max_amp} A  压降 {cable.loss} V/格"]
    mask = 0
    for bit, (dx, dy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
        if world.cable_at(tx + dx, ty + dy) is not None:
            mask |= 1 << bit
    sides = [DIR_NAMES[i] for i in range(4) if mask & (1 << i)]
    lines.append("连接：" + ("".join(sides) if sides else "孤立"))
    return lines


def cable_mask(world, tx: int, ty: int) -> int:
    mask = 0
    for bit, (dx, dy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
        if world.cable_at(tx + dx, ty + dy) is not None:
            mask |= 1 << bit
    return mask