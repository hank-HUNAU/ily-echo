# ily Echo · 现状诊断与 M3E 重构改造计划 v1

日期：2026-11-28　状态：**只诊断与规划，未改代码**
目标规格：M3E Canvas 导出规格（Material 3 Expressive / 听力专项六行为 / 响应式双栏）

---

## 一、现状诊断（基于实读代码）

### 1.1 工程形态

| 项 | 现状 |
|---|---|
| 部署 | GitHub Pages 纯静态，仓库根 `index.html` 单文件应用（2700 行、177KB），无 `package.json`、无构建步骤 |
| 样式 | `<style>` 内联 `:root` 自定义属性（约 14 个令牌），冷灰 `#F5F6F8` + 品牌绿 `#0B8A5F/#10B981`，圆角 12/16px，无 spring 动效 |
| 脚本 | 三段内联 `<script>`：① Supabase 会话 ② 主应用 2700 行 ③ 尾部钩子 |
| 数据 | `data/L01..L96.json`（每课 `sentences[]` 带 `t/t2/en/zh` + `chunks/pat/gp`）、`blind_options.json`（96 课三选一）、`catalog.json`（6 门课） |
| 状态 | `PROG`（localStorage v3/v4 迁移）、`CUR`（课文页）、`PLR`（播放页）、`AU`（单例 `<audio>`）、`STATS`、`LVIEW/LBOOK/PACK_DL` |
| 路由 | hash 路由：`#/home` `#/c/<cid>` `#/lesson/<no>` `#/hard` `#/cards` `#/listen` `#/player` `#/store` `#/me`；统一 `router()` + `$('#app').innerHTML` 整页重绘 |

**结论：没有框架、没有构建、没有组件系统，但有完整可用的数据层和进度层。改造必须"渐进增强"，不能推翻重写。**

### 1.2 屏幕结构对照

| 规格屏 | 现有对应 | 差距 |
|---|---|---|
| 1 今日任务 Home | `#/home` 我的课程 | 有今日任务/课程卡/到期红点；**无搜索栏、无 Chips 筛选（全部/精听/跟读/复习）、无 Snackbar 复习提醒**；点卡片进的是教材页，不是播放页 |
| 2 播放/精听 Player | `#/player` | 有字幕逐句高亮、进度条、收藏/缓存/循环/字幕四操作、更多面板；**缺语速 Slider、AB 复读、单句循环 UI、底部精听控制面板**；返回走 `href="#/listen"` 无 slide 转场 |
| 3 练习 Practice | 无独立页（盲听三选一在 `#/lesson` stage 0） | **整页缺失**：听写输入框、选择题组、提交、Snackbar 反馈 + 查看解析 |
| 4 跟读 Shadowing | `#/lesson` stage 2（跟读段）| 有 7 行窗口/工具条/遍数；**录音段 11-23 已删**，`MediaRecorder` 代码仍是死代码（1755–1773 行）；无波形对比、无评分 |
| 5 反馈/复盘 Review | 学习完成卡 + `#/cards` SRS | 完成卡只显示"已完成三段/复习安排"；**缺正确率/跟读评分卡、错题/弱句列表、再练一次** |
| 6 进度/我的 | `#/me` | 有登录/学习概览/近7天/离线包/数据管理；**无历史/收藏/统计三 Tab**；底部导航是 课程/难句/听单/卡片/我的 五项，规格要求 今日任务/进度/我的 三项 |

### 1.3 听力专项六行为对照（最高优先级）

| 行为 | 现状 | 差距 |
|---|---|---|
| 变速不变调 0.5×–2.0× | **完全缺失**（`AU.playbackRate` 未被设置） | 需实现并验证 pitch preservation。原生 `<audio>.playbackRate` 在 Chrome/Firefox 会变调；需 Web Audio `AudioBufferSourceNode.playbackRate`（同样变调）或 `SoundTouch`/`Maartin` 类变调保持算法。静态站点可用纯前端 `AudioContext` + 自制 phase vocoder 过重；**建议先接 `playbackRate` + `preservesPitch=false`，用 Web Audio 的 `AudioBufferSourceNode` 配合离线重采样，或引入轻量 CDN 库并本地留档** |
| 单句循环 | 有 `playSeg(t,t2)` + `CUR.loops`（1↔3 遍），但只在跟读段 | 播放页缺"以句为单位循环"的 UI 与状态；需把 `PLR.loop` 从 boolean 扩展为 `{mode:'off'|'sentence'|'ab', si, a, b}` |
| AB 复读 | **缺失** | 需在播放页标记 A/B 时间点，区间循环复用 `playSeg` |
| 字幕逐句同步 | 有 `plrSiAt(t)` + rAF + 高亮上滚 | **已达标**，保留 |
| 跨页状态保持 | `PLR` 是全局对象，`plrSave()` 写 `localStorage`，返回播放页会 `renderPlayer()` 恢复 | **基本达标**；但进入尚未存在的 Practice 页后需确认不重置（新增页时共用 `PLR` 即可） |
| 跟读录音波形对比 + 评分 | 录音代码在（死代码），`recSave` IndexedDB 在；无波形/评分 | 需恢复录音入口 + 双波形 Canvas 占位 + 简化相似度评分接口 |

### 1.4 其他约束对照

- **M3E 令牌**：只有扁平色变量，无 M3 色彩角色（primary/onPrimary/primaryContainer/...）、无 shape scale、无 typography scale、无 spring easing。需引入轻量 tokens 层（CSS 变量），不动现有色值语义。
- **响应式**：刚落码平板竖屏 720 居中 / 横屏左右分栏（播放页已分栏）。但规格要求 **≥900px 播放页与练习页并排**——练习页还不存在。
- **转场动画**：代码里无任何 `transition`/`@keyframes`（只有少量 CSS）。需新增 expand/slide/fade 三类，基于 View Transitions API 渐进增强 + CSS fallback。
- **静态部署**：已达标；新增依赖必须纯前端、可本地留档，不能引后端。

---

## 二、改造原则

1. **不推翻**：保留 `PROG/CUR/PLR/AU` 与全部数据加载、SRS、离线包逻辑。
2. **增量加层**：新屏幕以新 hash 路由接入，旧路由保持可用；旧用户进度零迁移。
3. **先行为后视觉**：六个听力行为优先于像素级 M3E 外观，避免"看起来像但不好用"。
4. **音频单例不重建**：所有新行为共用 `AU` 与 `plrSync()` rAF，避免双音频源。
5. **可验证**：每步给出验收脚本判据（复用现有 Playwright 体系）。

---

## 三、改动顺序（按优先级）

### P0 — 音频能力底座（所有行为的前提）

| # | 改动 | 验收 |
|---|---|---|
| P0-1 | `PLR.loop` 从 boolean 扩展为 `{mode, si, a, b}`；新增 `plrLoopMode()` / `plrLoopTick()`，复用 `playSeg` 与 `plrSync` | 单句循环与 AB 复读在播放页可切换、区间内不越界 |
| P0-2 | 变速不变调：AudioContext + `playbackRate` + pitch preservation 方案落地（先本地验证 0.5/1/1.5/2.0 音高） | 播放页 Slider 0.5–2.0 可调，音频无变调（主观 + 频谱快照） |
| P0-3 | 播放页加语速 Slider、单句循环/AB 复读 Icon Button 组、底部精听面板 | 三控件可见可点，状态写入 `PLR` 并在跨页后保持 |

### P1 — 新屏幕（规格 3/4/5）

| # | 改动 | 验收 |
|---|---|---|
| P1-1 | 新增 `#/practice` 练习页：听写输入框（自动聚焦）+ 选择题组 + 提交 + Snackbar 反馈 + 查看解析 | 从播放页进入练习页，`PLR.pos/rate/loop` 不重置；返回后继续播放 |
| P1-2 | 新增 `#/shadow` 跟读页：原句 + 录音键 + 双波形 Canvas 占位 + 评分 Snackbar | 录音后波形与评分出现；复用 `recSave` IndexedDB |
| P1-3 | 新增 `#/review` 反馈页：正确率/评分卡 + 错题弱句列表 + 再练一次 | 数据来自练习/跟读的本地记录，可跳回对应句 |

### P2 — Home 与导航对齐

| # | 改动 |
|---|---|
| P2-1 | Home 加搜索栏 + 4 个 Chips 筛选 + 复习 Snackbar；课程卡点击直连播放页 |
| P2-2 | 底部导航从 5 项调整为 今日任务/进度/我的 3 项（旧入口收进"我的"或保留二级） |
| P2-3 | 我的页加 历史/收藏/统计 三 Tab |

### P3 — M3E 视觉与响应式

| # | 改动 |
|---|---|
| P3-1 | 引入 M3 tokens 层：色彩角色、shape scale、typography scale、spring easing；现有色值映射到角色 |
| P3-2 | ≥900px 播放页与练习页并排（复用已有 `.plr-cols` 思路） |
| P3-3 | 转场：expand（卡片→播放）、slide from left（返回）、fade（Snackbar），用 View Transitions API + CSS fallback |

### P4 — 回归与发布

全量 14 项验收 + 新增音频行为专项脚本；GitHub Pages 重建后线上核对。

---

## 四、风险与边界（需你拍板）

1. **变速不变调**是最大技术风险。纯静态前端若不用外部库，真正 pitch-preserving 需自行实现 phase vocoder（工作量大）。建议三选：
   - A：用原生 `playbackRate`（会变调，但零依赖、最稳）——不满足规格
   - B：本地留档一个轻量变调保持库（如 SoundTouch JS 版），纯前端——推荐
   - C：Web Audio `AudioBufferSourceNode` + 离线重采样近似——折中
2. **练习页与跟读页是新增屏幕**，会改变现有三段流程的入口。建议作为"播放页二级页"，不替换 `#/lesson` 的三段流程，避免破坏已上线进度。
3. **底部导航 5→3** 会隐藏难句/卡片/听单入口，需要决定收纳位置，否则用户找不到。
4. **转场动画**依赖 View Transitions API（Chrome/Edge 支持，Safari 部分支持），需 CSS fallback。

---

## 五、下一步

等你确认：① 改动顺序是否认可 ② 变速方案选 A/B/C ③ 练习/跟读页是否作为播放页二级页（不替换现有三段）④ 底部导航 5→3 的收纳方案。确认后我按 P0→P4 逐步实施，每步给变更说明和验证方式。
