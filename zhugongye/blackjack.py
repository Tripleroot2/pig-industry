"""21 点：牌堆、算点与一个简单的庄家 AI。

规则采用最常见的几版折中：
- 21 点最大，超过即爆牌。
- A 先按 11 算，爆了就按 1 算。
- 庄家（AI）直到 17 点才停，16 点及以下必须继续要牌。
- 玩家可以先手要牌，也可以直接停牌比拼。
"""

from __future__ import annotations

import random

#: 四门花色。
SUITS = ("heart", "diamond", "spade", "club")

#: 点数：下标即「从 A 开始的序号」，0 = A。
RANK_VALUES = (11, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10)
#: 展示用名字。
RANK_NAMES = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")

#: 庄家停牌线。
DEALER_STAND = 17


def card_value(rank: int) -> int:
    """单张牌按最大可能取值（A 先算 11）。"""
    return RANK_VALUES[rank]


def hand_value(ranks) -> int:
    """一手牌的总点数，A 会自动降为 1 以避免爆牌。"""
    total = sum(card_value(r) for r in ranks)
    aces = sum(1 for r in ranks if r == 0)
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total


def is_blackjack(ranks) -> bool:
    """两张牌凑成 21 点。"""
    return len(ranks) == 2 and hand_value(ranks) == 21


class Blackjack:
    """一局 21 点的状态机。"""

    #: 未开始 / 玩家回合 / 已结束。
    BETTING = "betting"
    PLAYER = "player"
    DEALER = "dealer"
    DONE = "done"

    def __init__(self, rng: random.Random | None = None):
        self.rng = rng or random.Random()
        self.deck: list[tuple[str, int]] = []
        self.player: list[tuple[str, int]] = []
        self.dealer: list[tuple[str, int]] = []
        self.phase = self.BETTING
        self.result = ""

    # ------------------------------------------------------------ 牌堆
    def new_deck(self) -> None:
        self.deck = [(s, r) for s in SUITS for r in range(13)]
        self.rng.shuffle(self.deck)

    def draw(self) -> tuple[str, int]:
        if not self.deck:
            self.new_deck()
        return self.deck.pop()

    # ------------------------------------------------------------ 开局
    def start(self) -> None:
        """洗牌发牌，进入玩家回合。"""
        self.new_deck()
        self.player = [self.draw(), self.draw()]
        self.dealer = [self.draw(), self.draw()]
        self.result = ""

        if is_blackjack(self.player_ranks):
            self.phase = self.DONE
            if is_blackjack(self.dealer_ranks):
                self.result = "双方都是 21 点，平局。"
            else:
                self.result = "开局 21 点，你赢了！"
            return

        self.phase = self.PLAYER

    # ------------------------------------------------------------ 查询
    @property
    def player_ranks(self) -> list[int]:
        return [r for _s, r in self.player]

    @property
    def dealer_ranks(self) -> list[int]:
        return [r for _s, r in self.dealer]

    @property
    def player_total(self) -> int:
        return hand_value(self.player_ranks)

    @property
    def dealer_total(self) -> int:
        return hand_value(self.dealer_ranks)

    @property
    def finished(self) -> bool:
        return self.phase == self.DONE

    # ------------------------------------------------------------ 操作
    def hit(self) -> str:
        """玩家要一张牌。"""
        if self.phase != self.PLAYER:
            return ""
        self.player.append(self.draw())
        total = self.player_total
        if total > 21:
            self.phase = self.DONE
            self.result = "爆牌（%d 点），庄家赢。" % total
            return self.result
        if total == 21:
            self.stand()
        return ""

    def stand(self) -> str:
        """玩家停牌，轮到庄家。"""
        if self.phase != self.PLAYER:
            return ""
        self.phase = self.DEALER
        self._play_dealer()
        return self.result

    # ------------------------------------------------------------ 庄家 AI
    def _play_dealer(self) -> None:
        """庄家 17 点停，16 点及以下继续要牌。"""
        while self.dealer_total < DEALER_STAND:
            self.dealer.append(self.draw())

        player = self.player_total
        dealer = self.dealer_total

        if dealer > 21:
            self.result = "庄家爆牌（%d 点），你赢了！" % dealer
        elif dealer > player:
            self.result = "庄家 %d 点，你 %d 点，庄家赢。" % (dealer, player)
        elif dealer < player:
            self.result = "你 %d 点，庄家 %d 点，你赢了！" % (player, dealer)
        else:
            self.result = "双方都是 %d 点，平局。" % dealer

        self.phase = self.DONE
