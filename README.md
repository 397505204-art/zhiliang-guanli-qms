# 质量管理 QMS 工作台

一套面向中小制造企业的质量管理系统，覆盖 **IQC 来料 → IPQC 工序 → FQC 成品 → OQC 发货 → 库存** 全流程检验，配套不良处理、问题反馈、改善、8D 客诉与 FMEA。

后端只用 **Python 标准库**，数据库是 **单个 SQLite 文件**，前端是 **原生 HTML/CSS/JS**，没有构建步骤、没有 npm、没有外部服务。整个目录复制到任意装了 Python 3 的电脑，双击就能跑。

## 界面预览

**首页：KPI、快捷办理、待办提醒**

<img src="screenshots/01-home.png" width="900">

**统计分析**

<img src="screenshots/02-dashboard.png" width="900">

**12 套报告模板，按工序 / 产品选择**

<img src="screenshots/03-tpl-picker.png" width="900">

**首件录入：认证标识、产品档案自动带出、逐项判定**

<img src="screenshots/04-fai-form.png" width="900">

**发货录入（浸塑端子模板）**

<img src="screenshots/05-oqc-form.png" width="900">

**A4 打印 / 另存为 PDF**

<img src="screenshots/06-print.png" width="780">

**检验单列表**

<img src="screenshots/07-list.png" width="900">

**手机端录入入口 `/m`**

<img src="screenshots/08-mobile.png" width="320">

## 功能

**检验业务**

- 来料、首件、成品、发货、库存五类检验单，统一编号、状态流转、审批与驳回
- 检验项目明细、抽样标准、检验计划、AQL 抽样
- 不良处理单与检验单自动关联（来料 / 工序 / 成品 / 发货 / 库存）
- 质量问题反馈 → 改善单 → 验证关闭
- 8D 客诉流程（D1–D8 分步流转、超期提醒、步骤日志）
- FMEA 库（S/O/D 评分、RPN 自动计算）

**12 套检验报告模板**

- 首件检验 6 套：注塑、装配、CNC 铝件加工、制管、浸塑、铝材下料
- 发货检验 6 套：塑料盒、浸塑端子、塑筋软管、波纹管、PVC 硬管弯管打托、PVC 硬管弯管装箱
- 首件按工序选择，发货按产品选择；每套模板字段、检验项、照片槽独立
- 认证标识（ETL / cETL / cUL / UL）随模板显示在录入页与 A4 打印页
- A4 打印 / 浏览器导出 PDF
- 模板单可导出可编辑 Excel（主表 + 照片页 + 认证图标）
- 产品档案自动带出型号、原料、颜色、认证号、净重、装率、纸箱规格等

**其他**

- 首页看板、KPI、按模块统计分析（ECharts 本地引入，无 CDN）
- 待办中心（我发起 / 我处理 / 抄送）
- 基础数据维护（物料、产品、工序、客户、供应商、检验项、抽样标准等 15 张主数据表）
- CSV 导入导出、附件上传、操作日志、数据库备份
- 手机端录入入口 `/m`，与电脑端共用同一套接口

## 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.8+ 标准库 `http.server`，零 Web 框架 |
| 数据库 | SQLite 单文件，首次启动自动建表 |
| 前端 | 原生 HTML + CSS + JS，零构建 |
| 图表 | ECharts（本地文件） |
| Excel | openpyxl + Pillow（`requirements.txt`） |

## 快速开始

```bash
# 1. 安装导出 Excel 需要的两个包
pip install -r requirements.txt

# 2. 启动（Windows 可直接双击 启动.bat）
python app/server.py
```

默认访问 `http://127.0.0.1:8765`，端口被占用会依次尝试 8766、8767。

首次启动是空库，需要初始化演示数据：

```bash
curl -X POST http://127.0.0.1:8765/api/seed
```

清空演示数据：`POST /api/seed_clear`（保留主数据），或直接删掉 `data/qms.db` 重新建库。

**改端口**只能用环境变量：

```bash
# Linux / macOS
PORT=9000 python app/server.py
# Windows
set PORT=9000 && python app/server.py
```

设置 `PORT` 后监听 `0.0.0.0:$PORT`，适合放进容器或云主机；不设时只监听本机。

## 目录结构

```
质量管理工作台/
├── app/
│   ├── server.py       入口：路由分发 + 静态文件服务
│   ├── db.py           建表 DDL、模块字段定义、迁移
│   ├── repo.py         增删改查、列表筛选、详情装配
│   ├── rules.py        状态机、校验、流转规则
│   ├── metrics.py      KPI 与统计
│   ├── tpl_defs.py     12 套检验模板定义
│   ├── tpl.py          模板数据归一、保存、提交校验
│   ├── tpl_xlsx.py     Excel 导出
│   ├── export.py       CSV 导入导出、附件
│   ├── ui_*.py         待办 / 详情抽屉 / 配置
│   └── backup.py       数据库备份
├── web/                前端页面与静态资源
├── tools/smoke.py      冒烟测试
├── docs/               设计与验收记录
├── requirements.txt
└── 启动.bat / 停止.bat / 备份.bat
```

## 主要接口

统一返回 `{"ok": true, "data": ...}` 或 `{"ok": false, "msg": "..."}`。

| 接口 | 说明 |
|---|---|
| `GET /api/nav` | 导航与角标 |
| `GET /api/meta?m=iqc` | 模块字段与状态定义 |
| `GET /api/rows?m=iqc&page=1&size=20` | 列表分页 |
| `GET /api/detail?m=iqc&id=1` | 详情（明细、关联、流转、可执行动作） |
| `POST /api/save?m=iqc` | 新建 / 更新 |
| `POST /api/action?m=iqc` | 状态流转 |
| `GET /api/tpl_list?m=pqc` | 模板列表 |
| `POST /api/tpl_save?m=pqc` | 保存模板单据 |
| `GET /api/tpl_xlsx?m=pqc&id=1` | 导出 Excel |
| `POST /api/upload` | 附件上传 |

完整路由见 `app/server.py`。

## 数据说明

- `data/`、`backup/`、`logs/`、`dist/`、`runtime/`、`vendor/` 均不进版本库（见 `.gitignore`）
- 仓库不含任何真实业务数据；演示数据由 `/api/seed` 生成
- 数据库、附件、备份都在 `data/` 下，可整体迁移

## 已知限制

- **没有登录与权限体系**：操作人是固定值，只适合内网单机 / 局域网使用
- 要放到公网，需要自行补账号、角色权限、HTTPS、附件访问控制
- 单进程 SQLite，适合几十人规模；更高并发建议换 PostgreSQL

## 说明

项目中的检验报告版式、认证标识与商标仅用于功能演示，版权归各自权利人所有。
