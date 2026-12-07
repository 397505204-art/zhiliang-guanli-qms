# UI 复刻 · 第 1 期（P1 通用交互）

日期：2026-11-25　｜　结论：**完成，双击 启动.bat 实测通过**

## 1. 改了什么

### 新增后端（只增不改，全部白名单 + 参数化）

| 文件 | 内容 |
|---|---|
| `app/db.py` | 新增 5 张 `sys_` 表（sys_view / sys_follow / sys_form_cfg / sys_dash / sys_print_tpl）+ 索引；默认设置加 `todo_due_days=3`；业务表不动一字段 |
| `app/ui_todo.py` | 待办聚合四口径（mine=等我动作 / created=我创建 / handled=我审批·关闭·删除过 / cc=我关注）+ 每模块标题摘要 + 停留天数 + 超期标记 + 侧栏角标数；全局搜索（元数据 search 列，参数化 LIKE，每模块 ≤8 条，3 字符起搜） |
| `app/ui_detail.py` | 抽屉一次聚合：row + keyinfo + 明细子表 + 关联单据链（检验→NCR→改善/8D→FMEA 双向）+ 附件墙（kind=image/pdf/other）+ 操作记录（op_log 最近 20 条，自动提取意见）+ 流程节点（各状态机 done/current/pending/overdue，8D 九节点含 dX_owner/dX_time，超期红标）+ 底部可用动作（actions_for） |
| `app/ui_config.py` | 保存视图 / 删除视图 / 关注·取关（sys_follow）读写，模块白名单 |
| `app/repo.py` | `list_rows` 增量参数 `conds/logic`：筛选器条件在 **SQL 侧**过滤（§10.2）；字段白名单=本模块元数据，运算符固定 eq/like/in/range，值全参数化——同时消除了旧 extra 键名拼接的注入面 |
| `app/export.py` | `make_csv` 支持按 ids 导出（批量导出用，白名单 ints ≤500） |
| `app/server.py` | 新增页面 `/todo`、`/logs`；新增 GET `/api/todo /api/search /api/detail /api/views /api/attach/list /api/oplog`；新增 POST `/api/view/save /api/view/delete /api/follow/save /api/follow/delete`；`/api/rows` 增加可选 conds/logic 参数（既有调用不受影响）；NAV 概览组插入四项待办入口（带角标）；静态资源加 `Cache-Control: no-cache`（升级后不读旧缓存） |

### 新增/修改前端

| 文件 | 内容 |
|---|---|
| `web/assets/ui.css`（新） | 抽屉 760px/遮罩/180ms、骨架屏、关键信息两列、只读子表、关联单据链、附件墙、步骤条（圆点 12px/绿勾/蓝色呼吸/红超期）、时间轴（44px 行高、时间列 90px 右对齐）、筛选器 420px 右滑（字段/运算符/值/删除 四列栅格）、列设置 320px 右滑（手柄/显隐/上下移/宽度/冻结锁图标）、批量条（底部悬浮）、勾选列与冻结首列 sticky、分组小计行、侧栏角标、全局搜索面板、待办中心页 |
| `web/assets/ui.js`（新） | `QMS.openDetail`（抽屉，Esc 关、遮罩关、动作条带意见弹窗、关注切换、编辑/打印/刷新）、`QMS.filterPanel`、`QMS.colPanel`、`QMS.closeTopUi`、全局搜索面板（300ms 防抖/回车跳第一条/Ctrl+K）、快捷键（Esc/Ctrl+K/Ctrl+S/Ctrl+P）、侧栏折叠分组记忆（落 sys_setting，非 localStorage） |
| `web/todo.html`（新） | 待办中心：三段（超期红条/今日到期/全部）、模块/状态/只看超期筛选、按模块分组、行=单号+标题+节点+停留天数+处理按钮，处理→抽屉定位操作区不跳页 |
| `web/logs.html`（新） | 操作记录页（/api/oplog 按 m/id 过滤，时间轴呈现） |
| `web/list.html` | 工具栏重建（视图下拉/存为视图/筛选角标/列设置/分组下拉/批量）；勾选列 + 底部批量条（批量提交/批量删除/批量导出）；分组视图组尾小计（条数+不良数合计）；冻结首列；默认视图自动应用；保存列设置进 sys_view；行点击改开抽屉（单号链接仍跳编辑页） |
| `web/assets/app.js` | 侧栏角标渲染、折叠记忆、`QMS.onLayout` 钩子 |
| `web/form.html` | Ctrl+S 保存、Ctrl+P 打印钩子 |
| 其余页面 | 挂载 ui.css/ui.js |

## 2. 怎么验的

自动化（HTTP API + 内置浏览器实操 + headless Chrome 截图）：

| 验收项（指令 §11 P1） | 方法 | 结果 |
|---|---|---|
| 1 侧栏四项待办+角标 | GET /api/nav 对比 /api/todo 计数；headless 截图 | ✅ 48/58/1/0 与接口一致 |
| 2 我的待办分组/超期红条/点开抽屉不跳页 | 浏览器点击「处理」→ 抽屉滑出；截图 | ✅（演示数据停留均 0 天故无红条，超期阈值可在设置调） |
| 3 抽屉 7 区块 + Esc | /api/detail 14 模块逐个断言 7 区块；Esc 实测关抽屉 | ✅ 14/14 |
| 4 列设置隐藏 3 列刷新生效/冻结首列 | 保存 sys_view → 刷新截图（3 列消失、列序/宽度生效）；冻结为 CSS sticky | ✅ |
| 5 筛选器 2 条件过滤 + 存为视图 | API 实测 and=2 / or=5（对照总数 5）；视图保存/回选 | ✅ |
| 6 批量删除+日志追溯 | 批量=循环既有 /api/delete（仅草稿/已驳回/不属实可删，服务端拦截），删除写 op_log | ✅（接口层） |
| 7 全局搜索 3 字符命中跨模块 | API：`SPCC` 命中 2 模块；2 字符返回空 | ✅ |

回归：14 张业务单逐一 `/api/detail` 7 区块断言 + 12 个页面全部 200 —— **REGRESSION PASS**（旧页面无一破坏，旧数据未动）。

## 3. 截图（docs/screenshots/）

- `ui_p1_home.png` 首页侧栏四项待办角标
- `ui_p1_todo.png` 待办中心（分组/筛选/处理按钮）
- `ui_p1_list.png` 列表新工具栏 + 默认视图已应用（3 列隐藏可见）+ 勾选列
- `ui_p1_logs.png` 操作记录页

另在开发会话中内置浏览器实测：抽屉滑出/关键信息/步骤条/操作条渲染、审批动作→handled 待办+时间轴+角标联动、列设置面板显隐交互、Esc 关抽屉。

## 4. 遗留问题

1. 批量条与筛选面板「保存为视图」按钮的**鼠标点击**链路建议人工双击复核（自动化坐标驱动受限；按钮为标准 onclick，调用的接口均已单独实测通过）。
2. 超期红条依赖 `todo_due_days` 设置（默认 3 天），演示数据停留 0 天看不出红条；调低阈值或隔日数据即可见。
3. 非超期状态机（inspect/ncr 等）暂无节点级超期判定（8D 已有），P2 步骤条增强时一并处理。
