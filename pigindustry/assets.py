"""pygame asset cache: 32px sprites, fonts, small drawing helpers."""
from __future__ import annotations

import pathlib

import pygame

from .config import ASSETS, UI_FONT_CANDIDATES


class Assets:
    def __init__(self):
        self._images: dict[str, pygame.Surface] = {}
        self._fonts: dict[tuple[int, bool], pygame.font.Font] = {}
        self._font_path: str | None = None
        self._use_cjk = True

    # -- images --------------------------------------------------------
    def image(self, rel: str) -> pygame.Surface:
        if rel not in self._images:
            path = ASSETS / rel
            img = pygame.image.load(str(path)).convert_alpha()
            self._images[rel] = img
        return self._images[rel]

    def scaled(self, rel: str, size: tuple[int, int]) -> pygame.Surface:
        key = f"{rel}@{size[0]}x{size[1]}"
        if key not in self._images:
            self._images[key] = pygame.transform.scale(self.image(rel), size)
        return self._images[key]

    # -- fonts ---------------------------------------------------------
    def _pick_font(self) -> str | None:
        if self._font_path is None:
            for cand in UI_FONT_CANDIDATES:
                if pathlib.Path(cand).exists():
                    self._font_path = cand
                    break
            else:
                self._font_path = ""
        return self._font_path or None

    def font(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (size, bold)
        if key not in self._fonts:
            path = self._pick_font()
            if path:
                f = pygame.font.Font(path, size)
                if bold:
                    f.set_bold(True)
            else:
                f = pygame.font.SysFont("arial", size, bold=bold)
            self._fonts[key] = f
        return self._fonts[key]

    def uses_cjk(self) -> bool:
        return bool(self._pick_font())

    # -- text ----------------------------------------------------------
    def text(self, surf: pygame.Surface, s: str, pos: tuple[int, int], size: int = 14,
             color=(222, 226, 233), bold: bool = False, align: str = "left",
             shadow: bool = False) -> pygame.Rect:
        f = self.font(size, bold)
        render = f.render(s, True, color)
        rect = render.get_rect()
        if align == "center":
            rect.midtop = pos
        elif align == "right":
            rect.topright = pos
        elif align == "midleft":
            rect.midleft = pos
        else:
            rect.topleft = pos
        if shadow:
            sh = f.render(s, True, (0, 0, 0))
            surf.blit(sh, (rect.x + 1, rect.y + 1))
        surf.blit(render, rect)
        return rect

    def text_width(self, s: str, size: int = 14, bold: bool = False) -> int:
        return self.font(size, bold).size(s)[0]

    def text_wrap(self, s: str, size: int, max_width: int) -> list[str]:
        f = self.font(size)
        out, cur = [], ""
        for ch in s:
            if f.size(cur + ch)[0] > max_width and cur:
                out.append(cur)
                cur = ch
            else:
                cur += ch
        if cur:
            out.append(cur)
        return out


def draw_panel(assets: Assets, surf: pygame.Surface, rect: pygame.Rect, fill=(28, 31, 38, 240)) -> None:
    """9-slice panel from assets/ui/panel.png."""
    panel = assets.image("ui/panel.png")
    border = 8
    w, h = rect.size
    # corners
    surf.blit(panel.subsurface((0, 0, border, border)), rect.topleft)
    surf.blit(panel.subsurface((32 - border, 0, border, border)), (rect.right - border, rect.top))
    surf.blit(panel.subsurface((0, 32 - border, border, border)), (rect.left, rect.bottom - border))
    surf.blit(panel.subsurface((32 - border, 32 - border, border, border)), (rect.right - border, rect.bottom - border))
    # edges
    top = pygame.transform.scale(panel.subsurface((border, 0, 1, border)), (w - 2 * border, border))
    bottom = pygame.transform.scale(panel.subsurface((border, 32 - border, 1, border)), (w - 2 * border, border))
    left = pygame.transform.scale(panel.subsurface((0, border, border, 1)), (border, h - 2 * border))
    right = pygame.transform.scale(panel.subsurface((32 - border, border, border, 1)), (border, h - 2 * border))
    surf.blit(top, (rect.left + border, rect.top))
    surf.blit(bottom, (rect.left + border, rect.bottom - border))
    surf.blit(left, (rect.left, rect.top + border))
    surf.blit(right, (rect.right - border, rect.top + border))
    # centre
    centre = pygame.transform.scale(panel.subsurface((border, border, 1, 1)), (w - 2 * border, h - 2 * border))
    surf.blit(centre, (rect.left + border, rect.top + border))
    if fill and len(fill) == 4 and fill[3] < 255:
        tint = pygame.Surface(rect.size, pygame.SRCALPHA)
        tint.fill(fill)
        surf.blit(tint, rect.topleft)


def draw_slot(assets: Assets, surf: pygame.Surface, rect: pygame.Rect, selected: bool = False) -> None:
    surf.blit(pygame.transform.scale(assets.image("ui/slot.png"), rect.size), rect.topleft)
    if selected:
        pygame.draw.rect(surf, (201, 161, 74), rect, 2)