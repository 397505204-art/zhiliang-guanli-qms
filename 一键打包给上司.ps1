#requires -version 5.1
<#
  一键打包给上司
  ------------------------------------------------------------
  作用：把程序 + 绿色运行时 + 空数据库 + 说明文档 打到 dist\质量管理工作台\
        再压成 dist\质量管理工作台_v1.zip
  原则：zip 内必须是空库（不含任何个人/演示数据），打包完会自动校验。
  用法：右键「使用 PowerShell 运行」，或 powershell -ExecutionPolicy Bypass -File .\一键打包给上司.ps1
#>

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root  = if ($PSScriptRoot) { $PSScriptRoot } else { Split-Path -Parent $MyInvocation.MyCommand.Definition }
$dist  = Join-Path $root 'dist'
$stage = Join-Path $dist '质量管理工作台'
$zipPath = Join-Path $dist '质量管理工作台_v1.zip'
$py = Join-Path $root 'runtime\python-3.12-embed-amd64\python.exe'

Write-Host ''
Write-Host '=== 质量管理工作台 · 打包 ===' -ForegroundColor Cyan

if (-not (Test-Path $py)) {
    Write-Host "找不到绿色运行时：$py" -ForegroundColor Red
    Write-Host '请确认 runtime\python-3.12-embed-amd64\ 已就位（或把系统 Python 换成 3.12 后手动打包含运行时）。' -ForegroundColor Red
    exit 1
}

# ---------- 1. 清理旧产物 ----------
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
New-Item -ItemType Directory -Path $stage -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $stage 'data') -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $stage 'data\attachments') -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $stage 'backup') -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $stage 'logs') -Force | Out-Null

# ---------- 2. 复制程序与脚本 ----------
Write-Host '[1/5] 复制程序文件...'
$items = @('app', 'web', 'docs', 'runtime', '启动.bat', '停止.bat', '备份.bat')
foreach ($it in $items) {
    $src = Join-Path $root $it
    if (-not (Test-Path $src)) { throw "缺少必要文件：$it" }
    Copy-Item $src -Destination $stage -Recurse -Force
}

# 去掉开发期垃圾
Get-ChildItem $stage -Recurse -Force -Directory -Filter '__pycache__' |
    ForEach-Object { Remove-Item $_.FullName -Recurse -Force }
Get-ChildItem $stage -Recurse -Force -Include '*.pyc', '*.log', '*.tmp' |
    ForEach-Object { Remove-Item $_.FullName -Force }
$stageData = Join-Path $stage 'data'
Get-ChildItem $stageData -Force -Recurse | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path (Join-Path $stage 'data\attachments') -Force | Out-Null

# ---------- 3. 生成空库 ----------
Write-Host '[2/5] 生成空数据库（不含任何业务数据）...'
Push-Location $stage
& $py -c "import sys,os;sys.path.insert(0,os.path.join(os.getcwd(),'app'));import db;db.init_db()"
if ($LASTEXITCODE -ne 0) { Pop-Location; throw '空库初始化失败' }

# 校验：业务表必须全为 0
$check = & $py -c "import sqlite3;c=sqlite3.connect(r'data\qms.db');n=0;`nfor t in ['ins_iqc','ins_pqc','ins_fqc','ins_oqc','ins_stock','ncr_iqc','ncr_pqc','ncr_fqc','ncr_oqc','ncr_stock','qr_feedback','qi_improve','d8_complaint','fmea_lib','op_log']:`n    n+=c.execute('select count(*) from '+t).fetchone()[0]`nprint(n)"
Pop-Location
Write-Host "      业务数据条数：$check（必须为 0）"
if ([int]$check -ne 0) { throw '空库校验失败：数据库内仍有业务数据，已中止打包' }

# ---------- 4. 写使用说明.txt ----------
Write-Host '[3/5] 生成 使用说明.txt ...'
$readme = @'
质量管理工作台 v1（单机绿色版）使用说明
========================================

一、怎么启动
  1. 把「质量管理工作台」文件夹整个复制到电脑任意位置（可放 U 盘）。
  2. 双击文件夹里的「启动.bat」，会弹出一个黑色窗口，请不要关闭它。
  3. 约 3-5 秒后浏览器自动打开首页；若没有自动打开，请手动访问：
     http://127.0.0.1:8765/
  4. 用完关闭黑色窗口即可（或双击「停止.bat」）。数据已随时保存，不会丢失。

二、不需要安装任何东西
  已内置 Python 运行时（runtime 文件夹），无需安装 Python、无需联网、无需注册。

三、数据在哪里
  数据库：data\qms.db
  附件：  data\attachments\年月\
  日志：  logs\app.log
  备份：  backup\

四、备份与恢复
  备份：双击「备份.bat」，或在「设置」页点「立即备份」。默认保留 30 份。
  恢复：设置页备份列表点「恢复」，系统会先把当前库再备份一次再覆盖。

五、换电脑
  关掉黑窗口 -> 复制整个文件夹 -> 在新电脑双击「启动.bat」。

六、首次使用
  本包内是空库（没有任何业务数据），可直接开始录入。
  15 张基础数据（供应商、物料、产品、检验项目等）已预置少量示例，请按公司实际情况修改或停用。
  想先看效果，可在「设置」页点「灌入演示数据」，正式使用前再点「清空业务数据」。

七、详细说明
  打开程序后，左侧菜单「应用说明」有完整操作指引；
  也可直接双击 docs\使用说明.html 用浏览器查看（含截图）。

八、注意
  本程序只监听本机 127.0.0.1，其他人无法通过网络访问。
  请勿删除 data 文件夹，否则数据会丢失。
'@
Set-Content -Path (Join-Path $stage '使用说明.txt') -Value $readme -Encoding UTF8

# ---------- 5. 压缩 + 校验 ----------
Write-Host '[4/5] 压缩为 zip ...'
Compress-Archive -Path $stage -DestinationPath $zipPath -CompressionLevel Optimal

Write-Host '[5/5] 校验 zip 内容...'
$verify = @'
import os, sys, zipfile
stage, zpath = sys.argv[1], sys.argv[2]
parent = os.path.dirname(stage)
exp = set()
for dp, dn, fn in os.walk(stage):
    for f in fn:
        rel = os.path.relpath(os.path.join(dp, f), parent).replace(os.sep, '/')
        exp.add(rel)
z = zipfile.ZipFile(zpath)
got = set(z.namelist())
missing = sorted(exp - got)
bad = []
for n in got:
    if n.endswith('.log') or n.endswith('.pyc') or '__pycache__' in n:
        bad.append(n)
    elif '/attachments/' in n and not n.endswith('/'):
        bad.append(n)
    elif '/backup/' in n and n.endswith('.db'):
        bad.append(n)
must = [n for n in exp if n.endswith('/app/server.py') or n.endswith('/web/index.html')
        or n.endswith('/data/qms.db') or n.endswith('/python.exe') or n.endswith('.bat')]
print('FILES=%d MUST=%d MISSING=%d BAD=%d' % (len(got), len(must), len(missing), len(bad)))
for m in missing[:10]:
    print('MISSING ' + m)
for b in bad[:10]:
    print('BAD ' + b)
sys.exit(1 if (missing or bad) else 0)
'@
$out = $verify | & $py - $stage $zipPath
$out | ForEach-Object { Write-Host ('      ' + $_) }
if ($LASTEXITCODE -ne 0) { throw 'zip 内容校验失败（见上方 MISSING/BAD 列表）' }

$size = [math]::Round((Get-Item $zipPath).Length / 1MB, 1)
Write-Host ''
Write-Host "打包完成：$zipPath" -ForegroundColor Green
Write-Host "大小：$size MB" -ForegroundColor Green
Write-Host '下一步：把 zip 解压到另一个目录，双击 启动.bat 实测。' -ForegroundColor Yellow
