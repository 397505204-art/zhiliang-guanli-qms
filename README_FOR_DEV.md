# 质量管理 QMS —— 源码交接说明（给开发者）

> 这份文档是给接手开发/做小程序对接的人看的。业务说明另见 `docs/`。

---

## 一、技术栈（先看这条，决定怎么合并）

| 层 | 技术 | 说明 |
|---|---|---|
| 后端 | **Python 3.8+ 标准库** `http.server` | 零框架、零第三方依赖（仅 `vendor/openpyxl` 用于导出 Excel） |
| 数据库 | **SQLite 单文件** `data/qms.db` | 无需安装数据库服务，首次启动自动建表 |
| 前端 | **原生 HTML + CSS + 原生 JS** | 零构建、零 npm、无 React/Vue |
| 图表 | 本地 ECharts（`web/assets/echarts.min.js`） | 无 CDN 依赖 |

**核心特点：整个文件夹复制到任何有 Python 3 的机器上，双击 `启动.bat` 就能跑。** 没有构建步骤，没有依赖安装。

---

## 二、跑起来

```bash
# Windows：双击 启动.bat（自动开浏览器并显示局域网地址）
# 或手动：
python app/server.py                 # 默认 127.0.0.1:8765，被占用则依次试 8766、8767
```

**改端口只能用环境变量，没有 `--port` 参数**：

```bash
# Linux / macOS
PORT=9000 python app/server.py
# Windows CMD
set PORT=9000 && python app/server.py
```

设置 `PORT` 后会自动改为监听 `0.0.0.0:$PORT`（云端模式），本地不设 `PORT` 时只监听 127.0.0.1。

### 首次启动是空库

建表是自动的，但**演示数据不会自动灌**。打开会是空界面，两种方式初始化：

1. 页面：设置 → 数据管理 → 灌入演示数据
2. 接口：`curl -X POST http://127.0.0.1:8765/api/seed`

灌之前库里不能有业务数据，否则会报「已有业务数据」。清空用 `POST /api/seed_clear`（保留主数据）或删掉 `data/qms.db` 重来。

**不要删 `data/` 目录**：数据库、附件、备份都在里面。但它可以整个搬走。

---

## 三、目录结构

```
质量管理工作台/
├── app/                  后端（Python，全部业务逻辑）
│   ├── server.py         入口：路由分发 + 静态文件服务
│   ├── db.py             建表 DDL、模块元数据（字段定义）、连接管理
│   ├── repo.py           增删改查、列表筛选、详情装配
│   ├── rules.py          状态机、权限规则、校验
│   ├── metrics.py        指标计算（KPI、统计）
│   ├── export.py         CSV 导入导出、附件落盘
│   ├── tpl_defs.py       检验报告模板定义（注塑/CNC/装配…）
│   ├── tpl.py            模板渲染数据装配、校验
│   ├── tpl_xlsx.py       Excel 生成（openpyxl）
│   ├── ui_*.py           页面配置（待办、详情抽屉、设置）
│   └── backup*.py        备份
├── web/                  前端（纯静态，直接被 serve）
│   ├── index.html        首页/看板
│   ├── list.html         列表页（所有模块共用，靠 ?m= 区分）
│   ├── form.html         表单页（新建/编辑）
│   ├── tplform.html      检验报告模板填单页（手机端重点）
│   ├── tplprint.html     模板打印页（A4）
│   ├── print.html        普通单据打印页
│   ├── todo.html         待办中心
│   ├── master.html       基础数据
│   └── assets/           app.js（公共库）、ui.js、*.css
├── vendor/               openpyxl + et_xmlfile（纯 Python，随项目分发）
├── data/                 SQLite 库 + 上传附件
├── tools/smoke.py        冒烟测试（25 项）
└── 启动.bat / 停止.bat / 备份.bat
```

---

## 四、数据库

SQLite，单文件。表分三类：

### 1) 业务单据表
`ins_iqc`（来料检验）、`ins_pqc`（首件检验）、`ins_fqc`、`ins_oqc`、`ins_stock`、
`qr_feedback`（问题反馈）、`qi_improve`（改善单）、`ncr_iqc / ncr_pqc / ...`（不良处理）、
`d8_report`（8D）、`fmea_*`

统一字段：`id, code（单据编号）, status（状态）, owner, dept, created_at, updated_at, is_deleted ...`
外加各自的业务字段（见 `db.py` 的 `MODULES` 定义）。

### 2) 明细表
`ins_item`：所有检验单的检验项目明细，`parent_type + parent_id` 关联主表。

### 3) 主数据表（15 张）
`md_material` 物料、`md_product` 产品、`md_process` 工序、`md_workshop` 车间班组、
`md_customer` 客户、`md_supplier` 供应商、`md_inspect_item` 检验项目、
`md_sampling_std` 抽样标准、`md_inspect_plan` 检验计划、`md_defect_reason` 不良原因、
`md_disposal` 处理方式、`md_warehouse` 仓库、`md_complaint_type`、`md_failure_mode`、`md_fault_location`

### 4) 系统表
`sys_assign`（待办归属）、`op_log`（操作日志）、`sys_setting`（配置）、`sys_print_tpl`（打印模板）、`sys_view`（保存的视图）

**字段定义集中在 `app/db.py` 的 `MODULES` / `MASTER_MODULES` 常量里**，改字段先改这里。

---

## 五、API 契约

所有接口返回统一格式：

```json
{ "ok": true, "data": {...} }
{ "ok": false, "msg": "错误原因" }
```

### 读接口
| 接口 | 用途 |
|---|---|
| `GET /api/nav` | 左侧导航（分组 + 徽标数） |
| `GET /api/meta?m=iqc` | 模块元数据（字段、状态、页签） |
| `GET /api/rows?m=iqc&page=1&size=20&q=&status=&from=&to=` | 列表分页 |
| `GET /api/row?m=iqc&id=5` | 单条单据 |
| `GET /api/detail?m=iqc&id=5` | 详情抽屉（row + keyinfo + items + related + flow + actions） |
| `GET /api/todo?scope=mine&dept=` | 待办 |
| `GET /api/metrics` `GET /api/kpi?m=iqc` | 统计指标 |
| `GET /api/master?t=md_material` | 主数据列表 |
| `GET /api/ref?table=md_material&field=material_code` | 下拉候选值 |
| `GET /api/tpl_list?m=pqc` | 检验模板列表（6 个工序） |
| `GET /api/tpl?m=pqc&key=cnc` | 单个模板定义（blocks 结构） |
| `GET /api/tpl_xlsx?m=pqc&id=9` | 导出 Excel（二进制流） |
| `GET /api/export?m=iqc&t=csv` | 导出 CSV |

### 写接口
| 接口 | 用途 |
|---|---|
| `POST /api/save?m=iqc` | 新建/更新（body 带 id 即为更新） |
| `POST /api/action?m=iqc` | 状态流转（submit / confirm / close / reject…） |
| `POST /api/delete?m=iqc` | 删除（软删，受状态限制） |
| `POST /api/tpl_save?m=pqc` | 保存模板单据（body: `tpl_key` + `tpl_json`） |
| `POST /api/import?t=md_material` | CSV 导入（中文表头、UTF-8/GBK） |
| `POST /api/upload` | 附件上传（multipart） |

完整路由见 `app/server.py` 的 `do_GET` / `do_POST`，共 50 个。

---

## 六、和小程序合并：三个硬约束（重点）

### 1. 小程序**不能**直接访问这个后端

微信小程序要求：**HTTPS + 已备案域名**，且不能访问 `localhost` / 内网 IP。

所以 `python app/server.py` 跑在办公室电脑上，小程序**连不上**。必须：

- **方案 A（推荐）**：把 Python 后端部署到一台有公网 IP 的服务器（或云主机），配 Nginx + 备案域名 + SSL 证书，小程序 `request` 合法域名里填这个域名。
- **方案 B**：微信云开发/云托管（CloudBase）。但那是 Node 环境，这套 Python 代码要重写后端，不建议。
- **方案 C**：内网穿透（frp / ngrok）做临时演示。**只能演示，不能上线**——域名不固定、无备案，微信会封。

### 2. 前端**不能复用**，但 API 能复用

现有前端是 HTML/CSS/原生 JS，小程序是 WXML/WXSS/JS，两套不通用。

好消息：**业务逻辑全在后端**，小程序只需要调同样的 API。所以对方的工作量是「重写界面 + 调接口」，不是重写业务。

### 3. 身份体系要打通

现有系统**没有登录**（单机版，操作人固定）。小程序有 `openid`。

合并时必须加一层：`openid` ↔ 操作人（姓名/部门/角色）映射表。否则待办归属、操作日志、签名人都对不上。

建议加一张 `sys_user` 表（openid, 姓名, 部门, 角色），所有写接口从 token/openid 取当前用户，而不是像现在这样用固定值。

---

## 七、别动的地方

| 别动 | 原因 |
|---|---|
| `tpl_json` 的内部结构 | 已存单据全是这个格式，改了历史数据全废 |
| `tpl_defs.py` 里 block 的顺序 | 明细数据用 `block索引-row索引` 做 key，顺序一改历史单据错位 |
| `ins_item.parent_type + parent_id` | 明细关联靠这个，改成外键要写迁移脚本 |
| `op_log` 的写入点 | 审计追溯靠它 |

---

## 八、测试

```bash
python tools/smoke.py                    # 本地全量（25 项，会自建自删测试数据）
python tools/smoke.py <url> --readonly   # 线上只读
```

改完代码先跑这个，别直接发。
