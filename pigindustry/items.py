"""Item stacks and simple slot containers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

MAX_STACK = 64


@dataclass
class ItemStack:
    id: str
    count: int = 1

    def copy(self) -> "ItemStack":
        return ItemStack(self.id, self.count)

    def to_dict(self) -> dict:
        return {"id": self.id, "n": self.count}

    @staticmethod
    def from_dict(d: dict) -> "ItemStack":
        return ItemStack(d["id"], int(d["n"]))


class Inventory:
    """Fixed-size slot container shared by player, chests and machines."""

    def __init__(self, size: int = 45):
        self.slots: list[Optional[ItemStack]] = [None] * size

    def count(self, item_id: str) -> int:
        return sum(s.count for s in self.slots if s is not None and s.id == item_id)

    def has(self, need: dict[str, int]) -> bool:
        return all(self.count(i) >= n for i, n in need.items())

    def free_slot(self) -> Optional[int]:
        for i, s in enumerate(self.slots):
            if s is None:
                return i
        return None

    def add(self, item_id: str, count: int) -> int:
        """Add items; return the amount that did not fit."""
        if count <= 0:
            return 0
        for s in self.slots:
            if s is not None and s.id == item_id and s.count < MAX_STACK:
                take = min(MAX_STACK - s.count, count)
                s.count += take
                count -= take
                if count == 0:
                    return 0
        while count > 0:
            i = self.free_slot()
            if i is None:
                return count
            take = min(MAX_STACK, count)
            self.slots[i] = ItemStack(item_id, take)
            count -= take
        return 0

    def remove(self, item_id: str, count: int) -> bool:
        if self.count(item_id) < count:
            return False
        for s in self.slots:
            if s is None or s.id != item_id:
                continue
            take = min(s.count, count)
            s.count -= take
            count -= take
            if count == 0:
                break
        self.compact()
        return True

    def remove_need(self, need: dict[str, int]) -> bool:
        if not self.has(need):
            return False
        for item_id, n in need.items():
            self.remove(item_id, n)
        return True

    def compact(self) -> None:
        for i, s in enumerate(self.slots):
            if s is not None and s.count <= 0:
                self.slots[i] = None

    def total(self) -> int:
        return sum(s.count for s in self.slots if s is not None)

    def to_list(self) -> list:
        return [s.to_dict() if s else None for s in self.slots]

    @staticmethod
    def from_list(data: list) -> "Inventory":
        inv = Inventory(len(data))
        for i, d in enumerate(data):
            inv.slots[i] = ItemStack.from_dict(d) if d else None
        return inv
