# 版本管理约定（GitHub）

仓库：<https://github.com/Tripleroot2/pig-industry>（Public，默认分支 `main`）

## 本机已配好的东西

| 项 | 状态 |
|---|---|
| git | 2.51.0（`http.sslBackend=schannel`，绕过本机 TLS 中间人证书问题） |
| 凭据 | Git Credential Manager 2.6.1，OAuth 存于 Windows 凭据管理器，push 不再弹窗 |
| gh CLI | `C:\Program Files\GitHub CLI\gh.exe`，已登录 `Tripleroot2`，scope 含 `repo` |
| 身份 | `Tripleroot2 <Tripleroot2@users.noreply.github.com>`（不暴露真实邮箱） |

判断是否还能推送：

```powershell
git ls-remote origin          # 能列出来说明网络与认证都通
git status -sb                # 看本地是否领先/落后
```

## 分支策略

- `main` 始终保持可运行（每个提交都能 `python -m pigindustry`）。
- 小改动直接提交到 `main`；大改（重构、换渲染层）开 `feature/xxx` 分支，完成后 fast-forward 合并。
- 打标签：里程碑版本用 annotated tag（`v0.1.0`、`v0.2.0`…）。

## 提交信息（Conventional Commits）

```
feat(scope): 新功能
fix(scope): 修 bug
docs: 文档
test: 测试
chore: 杂项（依赖、脚本）
refactor: 不改行为的重构
```
正文写清楚"为什么"，中文可以。**每次提交前跑一遍 `python -m unittest discover -s tests -v`。**

## 日常流程

```powershell
git status                     # 看改动
git add -A
git commit -m "feat(machines): 研磨机支持配方进度与断电复位"
git push
```

发布一个版本：

```powershell
git tag -a v0.1.0 -m "v0.1.0：LV→MV 原型可玩"
git push --follow-tags
# 可选：用 gh 建 Release
& 'C:\Program Files\GitHub CLI\gh.exe' release create v0.1.0 --title v0.1.0 --notes "首个可玩原型"
```

## 回滚

- 想撤销**某次已推送的提交**：`git revert <sha>` 再 push（历史保留，最安全）。
- 本地没推送的改动想丢弃：`git restore <file>` / `git reset --hard HEAD`（会丢工作区改动，先确认）。
- 已推送但必须重写历史（极少用）：`git reset --hard <good-sha>` 后 `git push --force-with-lease`，并先通知协作者。

## 不入库的东西（.gitignore）

| 路径 | 原因 |
|---|---|
| `reference/` | GregTech-Modern 浅克隆（约 125MB），仅本机参考，避免污染仓库 |
| `saves/` | 玩家存档，属于运行时数据 |
| `*.zip` | 素材压缩包（已有规则） |
| `*.log`、`__pycache__/`、`*.pyc` | 临时与构建产物 |

## 密钥纪律

- **任何 token、密码都不要出现在对话/提交/文件里**。gh 的 OAuth token 由 GCM/系统凭据管理器托管。
- 需要临时权限时用 PAT（只勾 `repo`），用完在 GitHub → Settings → Applications 撤销。

## 素材许可

Kenney 1-Bit Pack 为 CC0 1.0，可自由使用；仓库 Public 无泄露风险。用户手绘小猪版权归用户。
GregTech-Modern 的代码不复制进本仓库（`reference/` 忽略），只借鉴玩法数值并在文档标注来源。
