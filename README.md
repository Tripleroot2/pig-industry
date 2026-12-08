# 猪工业

一个**个人向**的小项目：**99% 的代码由 AI 编写，1% 来自人类创意。**

人类负责想做什么、定素材、看效果；AI 负责写代码、查文档、修 bug。
项目怎么协作、踩过哪些坑，都写在 [`AGENTS.md`](AGENTS.md) 里。

---

## 现在能玩到什么

点开始游戏之后，是一个小房间。

房间里有一只小猪，用方向键走动。地上随机撒着一些草和碎石作装饰。
小猪正下方有一格开关，走上去会把开关按下，然后开一局 **21 点**。

牌桌上，你和庄家各发两张牌。你面前有两个按钮：
**加牌**（再要一张）和 **停牌**（不玩了，比点数）。

- A 先算 11 点，爆了就降成 1 点
- 谁超过 21 点谁爆牌
- 庄家 17 点就停，16 点及以下必须继续要牌

一局结束后隔 1 秒自动开下一局。

就这些。这一版没有血量、没有敌人、没有存档。

---

## 怎么跑

双击 `run_game.bat`，或者：

```bash
python -m venv .venv-new
.venv-new\Scripts\python.exe -m pip install -e .
.venv-new\Scripts\python.exe -m zhugongye
```

需要 Python 3.12 和 [Arcade](https://api.arcade.academy)。

---

## 目录

```
zhugongye/        游戏代码
  view.py         游戏主画面：房间、开关、21 点
  blackjack.py    21 点规则与庄家 AI
  camera.py       可拖动的相机
  tiles.py        素材编号
  themes.py       主题九宫格
  menu.py         主菜单与设置界面
  ui.py           调色盘等控件
  config.py       设置存取
  world.py        房间尺寸与坐标
  log.py          日志
assets/player/    主角小猪
kenney_1-bit-pack/  素材包（Kenney 1-Bit Pack, CC0）
docs/atlas/       带编号的素材总表
docs/screens/     各界面截图
tools/            开发用脚本（截图、生成素材总表）
AGENTS.md         给 AI 的协作指导
```

---

## 素材

- [Kenney 1-Bit Pack](https://kenney.nl/assets/1-bit-pack)（CC0）
- 主角小猪 `assets/player/pig.png` 为自制

素材编号对照见 [`docs/atlas/README.md`](docs/atlas/README.md)，
两张带全编号的总表在 [`docs/atlas/sheet-colored.png`](docs/atlas/sheet-colored.png)。
