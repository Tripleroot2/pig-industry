"""Electric network: amps, per-block voltage loss, fuses, over-voltage explosions.

Modelled on GregTech Modern's documented rules:
  * one amp at V volts delivers V EU of energy
  * every cable block subtracts its loss from the amp (subtractive, per amp)
  * a cable asked to carry a voltage above its limit burns out (sacrificial fuse)
  * too many amps through a cable heats it up and eventually burns it
  * a machine fed an amp above its tier explodes
"""
from __future__ import annotations

from collections import deque

DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))


class EnergyNet:
    def __init__(self, world):
        self.world = world
        self.load: dict[tuple[int, int], int] = {}
        self.heat: dict[tuple[int, int], float] = {}

    def invalidate(self) -> None:
        self.load.clear()

    # ------------------------------------------------------------------
    def tick(self) -> None:
        w = self.world
        self.load = {}
        generators = [m for m in w.machines.values() if m.role == "generator"]
        storages = [m for m in w.machines.values() if m.role == "storage"]

        for gen in generators:
            gen.pull_steam_from_neighbours(w)
            if gen.can_generate() and gen.consume_steam():
                w.stats["amps"] = w.stats.get("amps", 0) + 1
                self.emit(gen, gen.tier.voltage, gen.tier, from_storage=False)

        for store in storages:
            if store.buffer >= store.tier.voltage:
                before = store.buffer
                delivered = self.emit(store, store.tier.voltage, store.tier, from_storage=True)
                if delivered:
                    store.buffer = max(0.0, before - store.tier.voltage)

        self._update_heat()

    # ------------------------------------------------------------------
    def emit(self, source, voltage: int, tier, from_storage: bool) -> float:
        """Push 1 amp at 'voltage' from source; return EU actually delivered."""
        w = self.world
        origin = source.pos()

        # 1) direct machine-to-machine connection (no cable, no loss)
        for dx, dy in DIRS:
            npos = (origin[0] + dx, origin[1] + dy)
            target = w.machine_at(*npos)
            if target is not None and target is not source and self._wants_power(target):
                return self._deliver(target, voltage, 0, [], source)

        # 2) BFS over the cable graph
        starts = []
        for dx, dy in DIRS:
            npos = (origin[0] + dx, origin[1] + dy)
            if w.cable_at(*npos):
                if w.cable_at(*npos).max_voltage < voltage:
                    self._burn_cable(npos)
                    return 0.0
                starts.append(npos)
        if not starts:
            return 0.0

        visited = set()
        queue = deque()
        best = None
        for p in starts:
            visited.add(p)
            queue.append((p, 0, frozenset([p])))
        while queue:
            pos, loss, path = queue.popleft()
            cable = w.cable_at(*pos)
            if cable is None:
                continue
            if cable.max_voltage < voltage:
                self._burn_cable(pos)
                return 0.0

            # machines touching this cable that want power
            for dx, dy in DIRS:
                npos = (pos[0] + dx, pos[1] + dy)
                target = w.machine_at(*npos)
                if target is not None and target is not source and self._wants_power(target):
                    ratio = target.buffer / max(1.0, target.capacity)
                    # a machine below half buffer gets the amp first (GT asks for a
                    # second amp below 50%); storage only gets the leftovers
                    if target.role == "recipe":
                        hungry = 0 if ratio < 0.5 else 1
                    else:
                        hungry = 2
                    key = (hungry, round(ratio, 3), loss + cable.loss)
                    if best is None or key < best[0]:
                        best = (key, target, loss + cable.loss, path | {pos})

            for dx, dy in DIRS:
                npos = (pos[0] + dx, pos[1] + dy)
                if npos in visited:
                    continue
                nc = w.cable_at(*npos)
                if nc is None:
                    continue
                if nc.max_voltage < voltage:
                    # sacrificial fuse: burn the offending cable, packet dies here
                    self._burn_cable(npos)
                    return 0.0
                visited.add(npos)
                queue.append((npos, loss + cable.loss, path | {npos}))
        if best is not None:
            _key, target, total_loss, path = best
            for c in path:
                self.load[c] = self.load.get(c, 0) + 1
            return self._deliver(target, voltage, total_loss, list(path), source)
        return 0.0

    # ------------------------------------------------------------------
    def _wants_power(self, machine) -> bool:
        if machine.role in ("recipe", "storage", "fueled_recipe"):
            return machine.can_accept_power()
        return False

    def _deliver(self, machine, voltage: int, loss: int, path, source) -> float:
        w = self.world
        delivered = max(0, voltage - loss)
        if machine.tier.index < self._voltage_tier(voltage).index:
            # over-voltage: machine explodes
            w.explode_machine(machine, f"{machine.defn.zh} 收到 {voltage}V 超压爆炸")
            return 0.0
        if delivered <= 0:
            return 0.0
        taken = machine.add_energy(delivered)
        return taken

    def _voltage_tier(self, voltage: int):
        best = self.world.reg.tiers["ULV"]
        for t in self.world.reg.tiers.values():
            if t.voltage == voltage:
                return t
            if t.voltage < voltage:
                best = t
        return best

    # ------------------------------------------------------------------
    def _burn_cable(self, pos: tuple[int, int]) -> None:
        w = self.world
        cable = w.cable_at(*pos)
        if cable is None:
            return
        w.set_tile(pos[0], pos[1], "dirt")
        for item_id in w.reg.items:
            it = w.reg.items[item_id]
            if it.place_tile and w.reg.tiles[it.place_tile].cable == cable.id:
                w.drop_item(pos[0], pos[1], item_id, 1)
                break
        w.toast(f"{cable.zh} 超压熔断！")
        self.load.pop(pos, None)

    def _update_heat(self) -> None:
        w = self.world
        for pos in list(w.cable_positions()):
            cable = w.cable_at(*pos)
            if cable is None:
                continue
            amps = self.load.get(pos, 0)
            h = self.heat.get(pos, 0.0)
            if amps > cable.max_amp:
                h += 18.0
            else:
                h = max(0.0, h - 6.0)
            self.heat[pos] = h
            if h >= 100.0:
                self.heat.pop(pos, None)
                self._burn_cable(pos)
                w.toast(f"{cable.zh} 过载烧毁！")
        for pos in list(self.heat):
            if pos not in self.heat:
                continue
            if w.cable_at(*pos) is None:
                self.heat.pop(pos, None)
