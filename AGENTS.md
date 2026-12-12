# AGENTS.md —— 给 AI 助手的项目指导

开工前读完这个文件（它每次会话自动加载，务必保持简短）。
更细的内容在引用文档里，**按需再读**，不要一开始全读。

| 要做什么 | 读哪里 |
|---|---|
| 改代码前先了解结构 | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| 动手前扫一眼已知的坑 | [`docs/PITFALLS.md`](docs/PITFALLS.md) |
| 查素材编号 | [`docs/atlas/README.md`](docs/atlas/README.md) |
| 上一轮做到哪了 | [`docs/DEVLOG.md`](docs/DEVLOG.md) |

---

## 一、不要闭门造车

**这个项目不是为了重复造轮子，也不是为了探索「更有特色」的实现方式。**

做 UI、主菜单、按钮、输入框、滑块、弹窗、滚动列表这类**不那么定制化**的需求，
先去查现成的：

1. **先看所引用库的官方文档和自带示例**
   - `arcade.gui` 里有 `UIAnchorLayout` / `UIBoxLayout` / `UITextureButton` / `UIInputText` 等
   - 官方示例就在本地：`.venv-new/Lib/site-packages/arcade/examples/`
   - 文档站被 Cloudflare 挡时，**直接读 site-packages 的源码和 docstring**，比搜网页可靠
2. **再看 GitHub 有没有能照抄的**
   - 抓 GitHub 用 `curl.exe -s --ssl-no-revoke <url>`（`web_fetch` 抓不到，原因见 PITFALLS）
3. **都没有，才自己写**

代价是实测的：手算坐标那版 UI 出了 6 个 bug，跑了七八轮；
换官方 `UIAnchorLayout` + `UITextureButton` 之后一次就对。

**省 token 的做法不是少查，是少返工。**

---

## 二、任务怎么分派

```
用户 ──提需求──► 主会话（拆分 + 派活 + 验收）
                     │
                     ├──► 子 agent A（一个独立小任务）
                     ├──► 子 agent B
                     └──► 主会话自己检查完成情况
                              │
                              ▼
                        用户验收 + 给指导
```

### 主会话负责

- **拆分任务**：一次子 agent 只派**一个**独立任务，能独立验证
- **写清约束**：给子 agent 的 prompt 必须自包含——
  它看不到对话历史，要告诉它：改哪个文件、不许碰什么、验收标准是什么
- **划清写入范围**：多个子 agent 并行时，写文件的路径不能重叠
- **检查完成情况**：子 agent 说「做完了」不算数，主会话要自己跑一遍验证

### 子 agent 负责

- 只做被派的那一件事，不改无关文件
- 做完报告：改了什么、怎么验证的、有什么没验证

### 用户负责

- **最终验收**，判断做得对不对、要不要调方向
- 主会话不要替用户做「这样就行了」的判断

### 给子 agent 的 prompt 模板

```
【背景】猪工业，Arcade 3.x 的 2D 游戏，代码在 zhugongye/。
【任务】<一句话说清要做什么>
【涉及文件】<只改这些>；<不许碰的也写出来>
【约束】<必须遵守的规则，例如"素材编号只能出现在 tiles.py">
【验收】<用什么命令/什么现象证明做对了>
【不许】不要重构无关代码，不要新增依赖，不要改别的界面。
```

---

## 三、视觉问题必须看像素

`visible=False` 只证明「没抛异常」，不证明「画对了」。

```bash
.venv-new\Scripts\python.exe -m tools.screenshot
```

输出到 `docs/screens/`，然后**打开图看**。没看过就别交付。

截图三个坑（`dispatch_event` 无效、`get_image` 要在 flip 前、HiDPI 2 倍尺寸）
见 [`docs/PITFALLS.md`](docs/PITFALLS.md)。

**窗口测试边界**：静默窗口可以适量开（不抢焦点），但验收一轮开 3~5 次就够，
不许几十次反复开关进程。

---

## 四、每轮对话必须写开发日志

**这是硬性要求，不是可选项。**

每轮结束前，往 [`docs/DEVLOG.md`](docs/DEVLOG.md) **追加**一条，格式：

```markdown
## 第 N 轮 · YYYY-MM-DD · <一句话标题>

**改了什么**
- ...

**为什么**
- ...

**验证**
- 跑了什么、结果如何、哪些没验证

**踩的坑**
- ...（有就写，并同步到 PITFALLS.md）

**下一步 / 待确认**
- ...
```

日志是给**下一个会话的自己**看的——那时候这次对话的上下文已经没了。

---

## 五、素材不要猜

猜编号猜错过很多次。

- 全编号总表：`docs/atlas/sheet-colored.png`（Kenney 原图 49×22 排布）
- 编号规则：`row, col = divmod(index, 49)`
- **改素材前，先用编号渲染一张 PNG 给用户看，确认后再写进游戏**

已验证的编号和墙体朝向见 [`docs/PITFALLS.md`](docs/PITFALLS.md)。

---

## 六、不变量

改代码时**必须保持**：

1. `blackjack.py` 不许 import arcade —— 保持可单测
2. 素材编号只出现在 `tiles.py`，别处一律用名字
3. 菜单层不跟随相机，一律用 `default_camera`
4. `TileSet` 构造失败要回亮紫，不许崩
5. `settings.json` 读写失败不许崩

---

## 交付前自检

```bash
.venv-new\Scripts\python.exe -m compileall -q zhugongye tools
.venv-new\Scripts\python.exe -m tools.screenshot
```

然后打开 `docs/screens/` 看一眼，再写 DEVLOG，最后交付。
