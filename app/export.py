# -*- coding: utf-8 -*-
"""CSV 导入导出 + 附件落盘。统一 UTF-8 带 BOM，Excel 打开不乱码。"""
import csv
import io
import os
import time
import uuid

import db
import repo
import rules

ALLOW_EXT = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.pdf', '.doc', '.docx',
             '.xls', '.xlsx', '.txt', '.zip', '.mp4'}


def _csv_text(rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\r\n')
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


def _fields_of(m=None, t=None):
    if m:
        return db.MODULES[m]['fields'], db.MODULES[m]
    return db.MASTER_MODULES[t]['fields'], db.MASTER_MODULES[t]


def make_csv(m=None, t=None, ids=None):
    fields, mod = _fields_of(m, t)
    table = mod['table'] if m else t
    conn = db.get_conn()
    try:
        if ids:
            ids = [int(x) for x in ids if str(x).strip().lstrip('-').isdigit()][:500]
            if not ids:
                return _csv_text([[f['l'] for f in fields]])
            rows = conn.execute('SELECT * FROM %s WHERE COALESCE(is_deleted,0)=0 AND id IN (%s) ORDER BY id'
                                % (table, ','.join('?' * len(ids))), ids).fetchall()
        else:
            rows = conn.execute('SELECT * FROM %s WHERE COALESCE(is_deleted,0)=0 ORDER BY id' % table).fetchall()
    finally:
        conn.close()
    head = [f['l'] for f in fields]
    out = [head]
    for r in rows:
        d = dict(r)
        line = []
        for f in fields:
            v = d.get(f['n'], '')
            line.append('' if v is None else v)
        out.append(line)
    return _csv_text(out)


def template_master(t):
    fields = db.MASTER_MODULES[t]['fields']
    head = [f['l'] for f in fields]
    return _csv_text([head])


def template_biz(m):
    if not m or m not in db.MODULES:
        return _csv_text([['单据编号']])
    fields = db.MODULES[m]['fields']
    return _csv_text([[f['l'] for f in fields]])


def save_upload(filename, content):
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOW_EXT:
        return False, '不支持的文件类型：%s（支持 jpg/png/pdf 等）' % ext
    if len(content) > 20 * 1024 * 1024:
        return False, '文件超过 20MB，请压缩后再上传'
    sub = time.strftime('%Y%m')
    d = os.path.join(db.ATTACH_DIR, sub)
    os.makedirs(d, exist_ok=True)
    name = '%s_%s%s' % (time.strftime('%H%M%S'), uuid.uuid4().hex[:8], ext)
    p = os.path.join(d, name)
    with open(p, 'wb') as f:
        f.write(content)
    return True, os.path.join(sub, name)


def import_csv(target, raw):
    """target 为模块代码 m 或基础数据表名 t。"""
    text = None
    for enc in ('utf-8-sig', 'gbk', 'utf-8'):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        return False, '文件编码无法识别，请另存为 UTF-8 或 GBK 的 CSV'
    try:
        rows = list(csv.reader(io.StringIO(text)))
    except Exception as e:
        return False, 'CSV 解析失败：%s' % e
    if not rows:
        return False, '文件内容为空'
    head = [h.strip().replace('\ufeff', '') for h in rows[0]]
    body = [r for r in rows[1:] if any((c or '').strip() for c in r)]
    if not body:
        return False, '没有可导入的数据行'

    if target in db.MASTER_MODULES:
        is_master = True
        fields = db.MASTER_MODULES[target]['fields']
    elif target in db.MODULES:
        is_master = False
        fields = db.MODULES[target]['fields']
    else:
        return False, '未知的导入目标'

    fmap = {f['l']: f for f in fields}
    idx = []
    unknown = []
    for h in head:
        if h in fmap:
            idx.append(fmap[h])
        else:
            idx.append(None)
            if h:
                unknown.append(h)
    if not any(idx):
        return False, '表头与字段中文名不匹配，请先下载模板。模板表头：%s' % '、'.join(f['l'] for f in fields)

    ok = 0
    errs = []
    for ln, r in enumerate(body, start=2):
        data = {}
        for i, f in enumerate(idx):
            if f is None or i >= len(r):
                continue
            v = r[i].strip()
            if v == '':
                continue
            if f['t'] in ('number',):
                try:
                    v = float(v)
                except ValueError:
                    errs.append('第%d行「%s」不是数字' % (ln, f['l']))
                    continue
            elif f['t'] == 'int':
                try:
                    v = int(float(v))
                except ValueError:
                    errs.append('第%d行「%s」不是整数' % (ln, f['l']))
                    continue
            data[f['n']] = v
        try:
            if is_master:
                repo.save_master(target, data)
            else:
                repo.save_row(target, data)
            ok += 1
        except rules.RuleError as e:
            errs.append('第%d行：%s' % (ln, e))
        except Exception as e:
            errs.append('第%d行：%s' % (ln, e))
    msg = '成功导入 %d 条' % ok
    if unknown:
        msg += '（忽略未知列：%s）' % '、'.join(unknown[:6])
    if errs:
        msg += '；失败 %d 条：%s' % (len(errs), '；'.join(errs[:8]))
    return ok > 0, msg
