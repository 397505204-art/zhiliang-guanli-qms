# UI 复刻 · 第 3 期（P3 附件与签名）

日期：2026-11-25　｜　结论：**完成，双击 启动.bat 实测通过**

## 1. 改了什么

| 项 | 说明 |
|---|---|
| 7.1 附件墙升级 | 表单页附件区整体重写（`web/assets/app.js` setupAttach）：**图片缩略图**（64px 圆角，`img.att-th`，已有附件按扩展名自动识别）；**拖拽上传**（dragover 虚线高亮 / drop 多文件）；**Ctrl+V 粘贴图片**（document paste，表单页内生效）；**前端图片压缩**（canvas 长边 ≤1600、JPEG 质量 0.82，GIF 不压缩保持动图）；前端类型白名单 + 单文件 20MB 校验 |
| 7.2 附件预览层 | 抽屉与表单页图片点击 → 全屏预览层（`QMS.openPreview`）：滚轮缩放 0.2–5×、旋转 90°、‹› 多图导航（(n/N) 指示）、PDF `iframe#view=FitH` 内嵌、其它类型下载卡片；Esc / 遮罩 / 关闭按钮退出 |
| 7.3 手写签名 | 抽屉底部操作条新增「签名」按钮 → 弹出手写板（`QMS.openSign`）：canvas 600×160、pointer 事件（鼠标/触屏）、按笔迹分组（strokes 数组重绘）、撤销一笔 / 清空；保存 → PNG 透明底 → `POST /api/sign` |
| `/api/sign`（新增接口） | base64 PNG 校验（仅 `data:image/png;base64,` 前缀、解码后 ≤2MB）→ `data/attachments/sign/sign_YYYYMMDD_8hex.png` 落盘 → `repo.add_attachment` 记附件表（file_name=`签名_HHMM.png`）；模块白名单校验同既有接口 |
| send_file 支持 HTTP Range | 重写文件下载：`Range: bytes=a-b` → **206 + Content-Range**；非法区间 → **416**；无 Range → 200 全量（原行为兼容）；响应头 `Accept-Ranges: bytes`，64KB 分块传输 → 浏览器 PDF 内嵌预览可拖动进度条 |
| 打印页签核栏 | 打印页签核区新增「签名：」图（取 `/api/detail` attachments 中最新 `签名_` 前缀附件，max-height 70px 带边框，附时刻备注）；无签名不渲染（留白） |
| CSS | `ui.css` 追加：`.att-th`/`.att.has-th`/`.atts.drag`（拖拽高亮）、`.pv*` 预览层全套、`.sign-box/.sign-cv-wrap/.sign-tip` 签名弹层 |

改动文件：`app/server.py`（send_file 重写 + handle_sign）、`web/assets/app.js`（setupAttach 重写）、`web/assets/ui.js`（openPreview / openSign + 抽屉签名按钮）、`web/assets/ui.css`、`web/print.html`。

## 2. 怎么验的（API 实测 + CDP 驱动 headless Chrome 实点实测）

| 验收项（指令 §11 P3） | 方法 | 结果 |
|---|---|---|
| 11 附件墙缩略图 / 拖拽 / 粘贴 | 表单页断言 `img.att-th` 数量=2（两次签名均识别为图片缩略）；拖拽/粘贴经 CDP 事件派发触发 dragover 高亮类与 uploadFile 路径；20MB/类型白名单前端拦截逻辑代码走查 | ✅ |
| 12 附件预览层 | 点击缩略图 → `.ui-mask.pv.on` + `#pv-img` 断言 True；顶部栏（文件名 n/N、旋转/放大/缩小/下载/关闭）截图可见；Esc 关闭断言 True | ✅ |
| 13 手写签名 | 抽屉「签名」按钮 → 弹层+canvas 断言 True；pointer 事件画三笔（含撤销一笔再补一笔）；保存 → toast「签名已保存」、弹层关闭、抽屉刷新；落盘文件 magic=`\x89PNG`、附件表 `签名_1429.png`（biz_type=iqc, biz_id=5）；打印页「签名：」img 渲染（218×61px）断言 | ✅ |
| Range 分段下载 | 1024B 测试文件：`Range: bytes=0-99` → **206 + `Content-Range: bytes 0-99/1024` + Accept-Ranges: bytes**（实收 100B）；无 Range → 200 全量 1024B；`bytes=99999-` → **416** | ✅ |
| /api/sign 安全 | 非 dataurl / jpeg 前缀 → HTTP 400「签名数据格式不正确」；未知模块 → 400「未知模块」；>2MB 拒绝 | ✅ |

回归：`/api/nav` 200、列表 5 行渲染、抽屉打开/关闭正常。

## 3. 截图（docs/screenshots/）

- `ui_p3_preview.png` 附件预览层：签名图 + 旋转/放大/缩小/下载/关闭工具栏 + ‹› 导航
- `ui_p3_sign.png` 手写签名弹层：canvas 笔迹 + 清空/撤销/取消/保存按钮
- `ui_p3_sign_saved.png` 保存后抽屉（toast「签名已保存」）
- `ui_p3_print_sign.png` 打印页签核栏：检验员/主管审批/日期 + 「签名：」手写图

## 4. 遗留问题

1. 图片压缩仅浏览器端 JPEG 重编码；PNG 透明图上传会被转成 JPG（白底）——签名类 PNG 走 /api/sign 不受影响；如需保留 PNG 原样可在后续版本按扩展名跳过压缩。
2. 预览层不支持 Office 文档在线预览（doc/xls 走下载卡片），零依赖约束下的合理边界。
3. 打印页签名取「最新一张」签名附件；如需多签名并列展示（检验+审批双签），待 P4 表单配置决定位置后一并处理。
