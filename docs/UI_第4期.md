# UI 复刻 · 第 4 期（P4 可配置层）

日期：2026-11-25　｜　结论：**完成，双击 启动.bat 实测通过**

## 1. 改了什么

| 项 | 说明 |
|---|---|
| 8.5 指标注册表 | `app/metrics.py` 追加 `REGISTRY`（**47 个指标**：总览/五检验模块/反馈/客诉的 KPI、趋势 line、柱状 bar、饼图 pie、明细表 table、进度条 progress）+ 统一出口 `metric(key, rng, mod)`——前端只读 key 与中文名（`GET /api/metrics`），**不允许传 SQL**；每个 key 对应 `metric_<key>` 函数，返回统一结构 `{value,unit}` / `{x,series}` / `{name,data}` / `{columns,rows}` |
| 8.1 表单配置 `/settings/form` | 左侧字段树按分组、每行：上移/下移（顺序）、显示/必填开关、分组名输入；保存进 `sys_form_cfg`；**禁止新增字段/改类型/改名**（字段必须存在于元数据，否则拒绝）；恢复默认 = 清空该模块配置 |
| 8.2 视图管理 `/settings/views` | 列表：名称、默认、条件摘要（且/或表达式）、隐藏列数、创建时间；操作：设为默认 / 复制（含筛选/排序/列设置快照）/ 打开（`/list?m=&view=ID` 直达）/ 删除；新建视图沿用列表页「保存为视图」 |
| 8.3 看板配置 `/settings/dash` | 组件库（KPI 卡/折线/柱状/饼图/明细表/进度条 6 类）+ 三列栅格画布：组件上下移、宽度 1/2/3、删除、改标题、选预置指标；指标类型与组件类型强制匹配（kpi 指标进不了饼图组件）；保存进 `sys_dash.layout_json`；**无配置时看板走原默认版式** |
| 8.4 打印模板 `/settings/print` | 标题、单据字段勾选、明细列勾选、签核角色（检验员/主管审批/日期/手写签名）、页脚；右侧 **A4 实时预览**（210×297mm 等比、示例数据、勾选即刷新）；保存进 `sys_print_tpl`（字段全白名单校验）；打印页按模板渲染，无模板走默认版式 |
| 渲染合并（配置 > 默认） | ① `web/form.html`：buildForm 前合并配置——隐藏字段不渲染、必填覆盖默认（红星联动）、顺序/分组名按配置；② `app/rules.py` validate 与 `app/repo.py` save_row：隐藏字段**跳过必填校验**、required 显式覆盖（含 `REQUIRED_EXTRA` 业务必填项）；③ `web/dashboard.html`：有配置 → 按组件逐个 `GET /api/metric` 取数渲染（KPI 卡/进度条/折线/柱状/饼/明细表），底部提示「自定义配置版式」；④ `web/print.html`：有模板 → 标题/字段/明细列/签核角色/页脚全按模板（sign_roles 不含 sign 时签名图也不渲染） |
| 服务端路由（只新增） | GET `/api/metrics` `/api/metric` `/api/form_cfg` `/api/dash_cfg` `/api/print_cfg`；POST `/api/form_cfg/save` `/api/dash/save` `/api/print/save` `/api/view/default` `/api/view/copy`；PAGES 新增 `/settings/form|views|dash|print`（共用 `web/cfg.html`，按路径切四种模式） |
| 入口 | 设置页新增「可配置层」卡片（表单配置/视图管理/看板配置/打印模板四入口） |

改动文件：`app/metrics.py`、`app/ui_config.py`、`app/rules.py`、`app/repo.py`（必填校验合并 6 行）、`app/server.py`（只加路由与页面映射）、`web/cfg.html`（新）、`web/form.html`、`web/dashboard.html`、`web/print.html`、`web/list.html`（?view= 直达）、`web/settings.html`、`web/assets/ui.css`。

## 2. 怎么验的（API 实测 + CDP 驱动 headless Chrome 实点实测）

| 验收项（指令 §11 P4） | 方法 | 结果 |
|---|---|---|
| 14 关掉 2 个字段必填后保存不再拦截 | `/api/form_cfg/save?m=iqc` 关 supplier+inspector 必填 → 新建单（两字段留空）+ 提交动作 → **通过**；恢复 inspector 必填 → 提交**被拦**（「检验员」为必填项）；supplier 设隐藏（必填开）→ 提交**跳过校验通过**；错误字段名保存 → 拒绝 | ✅ |
| 16 看板加「不良率」KPI、删一个饼图 | 保存 iqc 看板配置 = [IQC 批次 KPI, **不良率 KPI**, 供应商不良 TOP 柱状]（**无饼图**）→ `/dashboard?m=iqc` 渲染 3 组件（断言标题数组）、无默认饼图、刷新无报错；指标 key 注入（`bad.key!! OR 1=1`）→ 拒绝；类型不匹配（kpi 指标进 pie 组件）→ 拒绝 | ✅ |
| 17 打印模板改标题与勾选字段 | 模板：标题「来料检验单（自定义模板）」、仅勾 6 字段、签核角色去掉主管审批与签名、自定义页脚 → `/print?m=iqc&id=5` 实测：标题/字段集/签核栏（无主管审批、无签名图）/页脚全部按模板；A4 内容减少不跨页错位 | ✅ |
| 指标注册表 | `GET /api/metrics` 返回 **47** 项；47 个指标全量冒烟（kpi 断言 value、line/bar 断言 x/name、pie 断言 data、table 断言 columns+rows）零失败 | ✅ |
| 四个配置页 UI | CDP 实测：看板配置页组件库 6 按钮 + 画布加 2 组件保存（toast「看板配置已保存」）；表单配置页 40 行字段带显隐/必填开关；表单页 supplier 无红星、biz_type 有红星（配置 > 默认）；视图管理页列表渲染；打印模板页 A4 预览含勾选字段/签核栏/自定义标题 | ✅ |

回归：14 模块 detail、列表、抽屉、待办均正常（复跑 P1 断言 PASS）。

## 3. 截图（docs/screenshots/）

- `ui_p4_dash_cfg.png` 看板配置页：组件库 + 三列画布（组件卡片：标题/指标下拉/宽度/排序）
- `ui_p4_dashboard_cfg.png` 配置化看板渲染：不良率 KPI + 批次 KPI + 供应商不良柱状（无饼图）
- `ui_p4_form_cfg.png` 表单配置页：40 字段显隐/必填/顺序/分组名
- `ui_p4_views.png` 视图管理页
- `ui_p4_print_cfg.png` 打印模板页：左侧配置 + 右侧 A4 实时预览
- `ui_p4_print_tpl.png` 模板化打印页：自定义标题/字段集/签核栏/页脚

## 4. 演示配置（保留在库中，可在界面恢复默认）

- IQC 表单配置：供应商/检验员必填已关（验收 14 演示态，`/settings/form` 一键恢复默认）
- IQC 看板配置：批次 KPI + 不良率 KPI + 供应商不良 TOP（验收 16 演示态，清空即回默认版式）
- IQC 打印模板：自定义标题/6 字段/双角色/自定义页脚（验收 17 演示态，「恢复默认版式」一键回退）

## 5. 遗留问题

1. 看板组件「明细表/进度条」指标为预置两种（d8.recent / common.recent、overview.closed_rate）；如需更多口径在 `metrics.REGISTRY` 加 key + 函数即可，前端无需改动。
2. 表单顺序配置只影响表单页渲染分组内排序；列表列顺序仍由列设置（P1）管理，二者独立。
3. 打印模板暂不支持拖拽排序字段，勾选顺序即元数据顺序；如需自定义顺序可在后续版本加排序。
