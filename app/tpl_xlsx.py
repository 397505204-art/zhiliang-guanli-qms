# -*- coding: utf-8 -*-
"""模板单据导出 Excel：把 tpl_json 回填成一张可编辑、可打印的工作表。

输出是按系统模板生成的新工作簿，不直接改负责人原始 xlsx：
原始范本含 WPS 单元格图片(cellimages.xml)，openpyxl 往返保存会丢图；
这里按同一套表头/项目/结论/签名/照片结构重建，认证标识以小图另行放入照片页。
"""
import io
import os
import re
import urllib.parse

from openpyxl import Workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import db
import tpl
import tpl_defs

THIN = Side(style='thin', color='7F7F7F')
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
TITLE_FONT = Font(name='微软雅黑', size=15, bold=True)
HEAD_FONT = Font(name='微软雅黑', size=9, bold=True)
BODY_FONT = Font(name='微软雅黑', size=9)
SMALL_FONT = Font(name='微软雅黑', size=8)
HEAD_FILL = PatternFill('solid', fgColor='DCE6F1')
SEC_FILL = PatternFill('solid', fgColor='EDF1F7')
CERT_NAMES = ['cETL US', 'ETL US', 'cUL US', 'UL LISTED']


def _v(x):
    if x is None:
        return ''
    if isinstance(x, (list, tuple)):
        return '、'.join(str(i) for i in x if i is not None)
    return str(x)


def _safe_name(s):
    return re.sub(r'[\\/:*?"<>|]+', '_', s or '').strip()[:80]


def _row_key(bi, ri):
    return '%d-%d' % (bi, ri)


def _row_data(st, bi, ri):
    return (st.get('r') or {}).get(_row_key(bi, ri)) or {}


def _row_value(row, data, st):
    mode = row.get('mode') or 'plain'
    if mode == 'defects':
        opts = data.get('opts') or []
        if opts:
            return '、'.join(str(x) for x in opts)
        return '符合' if data.get('result') == '合格' else ''
    if mode == 'fields':
        out = []
        for f in row.get('fields') or []:
            val = (data.get('f') or {}).get(f['n'])
            if _v(val):
                out.append('%s %s' % (f.get('label', ''), _v(val)))
        return ' / '.join(out)
    if mode == 'certs':
        return _v(data.get('v')) or ' / '.join(CERT_NAMES)
    return _v(data.get('v'))


def _style_range(ws, r1, c1, r2, c2, font=None, align=None, fill=None, border=True):
    for r in range(r1, r2 + 1):
        for c in range(c1, c2 + 1):
            cell = ws.cell(row=r, column=c)
            if font:
                cell.font = font
            if fill:
                cell.fill = fill
            if align:
                cell.alignment = align
            if border:
                cell.border = BOX


def _merge(ws, r1, c1, r2, c2):
    if r1 == r2 and c1 == c2:
        return
    ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)
    _style_range(ws, r1, c1, r2, c2)
    top = ws.cell(row=r1, column=c1)
    top.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)


def _section(ws, row, text, cols=6):
    _merge(ws, row, 1, row, cols)
    c = ws.cell(row=row, column=1, value=text)
    c.font = HEAD_FONT
    c.fill = SEC_FILL
    c.alignment = Alignment(horizontal='left', vertical='center')
    ws.row_dimensions[row].height = 22
    return row + 1


def _add_header(ws, row, fields, h):
    """两列字段一组：标签 | 值 | 标签 | 值。"""
    n = len(fields)
    i = 0
    while i < n:
        a = fields[i]
        b = fields[i + 1] if i + 1 < n else None
        la = ws.cell(row=row, column=1, value=a.get('label', ''))
        la.font = HEAD_FONT; la.fill = HEAD_FILL
        _merge(ws, row, 1, row, 1)
        va = ws.cell(row=row, column=2, value=_v((h or {}).get(a.get('n'))))
        va.font = BODY_FONT
        if b:
            _merge(ws, row, 2, row, 3)
            lb = ws.cell(row=row, column=4, value=b.get('label', ''))
            lb.font = HEAD_FONT; lb.fill = HEAD_FILL
            _merge(ws, row, 4, row, 4)
            vb = ws.cell(row=row, column=5, value=_v((h or {}).get(b.get('n'))))
            vb.font = BODY_FONT
            _merge(ws, row, 5, row, 6)
        else:
            _merge(ws, row, 2, row, 6)
        ws.row_dimensions[row].height = 24
        row += 1
        i += 2
    return row


def _check_table(ws, row, block, st, bi):
    if block.get('title'):
        row = _section(ws, row, block.get('title'), 6)
    heads = ['项目', '检验要求', '检验结果', '判定', '备注', '']
    for j, txt in enumerate(heads, 1):
        c = ws.cell(row=row, column=j, value=txt)
        c.font = HEAD_FONT; c.fill = HEAD_FILL
    _merge(ws, row, 5, row, 6)
    _style_range(ws, row, 1, row, 6)
    ws.row_dimensions[row].height = 22
    row += 1

    rows = block.get('rows') or []
    i = 0
    while i < len(rows):
        g = rows[i].get('g')
        j = i
        while j < len(rows) and rows[j].get('g') == g:
            j += 1
        span = j - i
        for k in range(i, j):
            r = rows[k]
            data = _row_data(st, bi, k)
            cert = (r.get('mode') == 'certs')
            ws.cell(row=row, column=1, value=g if k == i else None)
            ws.cell(row=row, column=2, value=r.get('item', ''))
            ws.cell(row=row, column=3, value=r.get('req', ''))
            ws.cell(row=row, column=4, value='' if cert else _row_value(r, data, st))
            ws.cell(row=row, column=5, value=_v(data.get('result')))
            ws.cell(row=row, column=6, value=_v(data.get('note')))
            _style_range(ws, row, 1, row, 6, font=BODY_FONT)
            for c in range(1, 7):
                ws.cell(row=row, column=c).alignment = Alignment(
                    horizontal='left' if c in (1, 2, 3, 4) else 'center',
                    vertical='center', wrap_text=True)
            ws.row_dimensions[row].height = 40 if cert else 28
            if cert:
                img = _cert_strip()
                if img is not None:
                    try:
                        ws.add_image(img, 'D%d' % row)
                    except Exception:
                        ws.cell(row=row, column=4, value=' / '.join(CERT_NAMES))
                else:
                    ws.cell(row=row, column=4, value=' / '.join(CERT_NAMES))
            row += 1
        if span > 1:
            _merge(ws, row - span, 1, row - 1, 1)
            ws.cell(row=row - span, column=1).value = g
            ws.cell(row=row - span, column=1).font = BODY_FONT
        i = j
    return row


def _measure_table(ws, row, block, st, bi):
    # 样品列数按模板实际样本量动态生成（上限 5），并补上判定列
    n = 1
    for r in block.get('rows') or []:
        try:
            n = max(n, int(r.get('samples') or 1))
        except (TypeError, ValueError):
            pass
    n = min(n, 5)
    ncol = 2 + n + 1
    row = _section(ws, row, block.get('title') or '尺寸实测', ncol)
    heads = ['项目', '标准要求'] + ['样品%d' % (i + 1) for i in range(n)] + ['判定']
    for j, txt in enumerate(heads, 1):
        c = ws.cell(row=row, column=j, value=txt)
        c.font = HEAD_FONT; c.fill = HEAD_FILL
    _style_range(ws, row, 1, row, ncol)
    ws.row_dimensions[row].height = 22
    row += 1
    for ri, r in enumerate(block.get('rows') or []):
        data = (st.get('m') or {}).get(_row_key(bi, ri)) or {}
        vals = data.get('v') or []
        ws.cell(row=row, column=1, value=r.get('item', ''))
        ws.cell(row=row, column=2, value=r.get('std', ''))
        for s in range(n):
            ws.cell(row=row, column=3 + s, value=_v(vals[s] if s < len(vals) else ''))
        ws.cell(row=row, column=3 + n, value=data.get('res') or '')
        _style_range(ws, row, 1, row, ncol, font=BODY_FONT)
        for c in range(1, ncol + 1):
            ws.cell(row=row, column=c).alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[row].height = 24
        row += 1
    return row


def _ref_table(ws, row, block):
    row = _section(ws, row, block.get('title') or '参考数据', 6)
    cols = block.get('cols') or []
    for j, txt in enumerate(cols[:6], 1):
        c = ws.cell(row=row, column=j, value=txt)
        c.font = HEAD_FONT; c.fill = HEAD_FILL
    _style_range(ws, row, 1, row, 6)
    row += 1
    for vals in block.get('rows') or []:
        for j in range(6):
            ws.cell(row=row, column=j + 1, value=vals[j] if j < len(vals) else '')
        _style_range(ws, row, 1, row, 6, font=SMALL_FONT)
        row += 1
    return row


def _option_line(options, selected):
    return '    '.join(('☑' if _v(selected) == _v(o) else '□') + _v(o) for o in (options or []))


def _conclusion_block(ws, row, block, st):
    row = _section(ws, row, '结论', 6)
    text = _option_line(block.get('options'), st.get('conclusion'))
    _merge(ws, row, 1, row, 6)
    c = ws.cell(row=row, column=1, value=text)
    c.font = Font(name='微软雅黑', size=11, bold=True)
    c.alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
    ws.row_dimensions[row].height = 28
    row += 1
    if block.get('disposition'):
        _merge(ws, row, 1, row, 6)
        ws.cell(row=row, column=1,
                value='不良处理方式：' + _option_line(block.get('disposition'), st.get('disposition')))
        ws.cell(row=row, column=1).font = BODY_FONT
        ws.row_dimensions[row].height = 24
        row += 1
    for ex in block.get('extras') or []:
        lab = ws.cell(row=row, column=1, value=ex.get('label', ''))
        lab.font = HEAD_FONT; lab.fill = HEAD_FILL
        _merge(ws, row, 1, row, 1)
        c = ws.cell(row=row, column=2, value=_v((st.get('extra') or {}).get(ex.get('n'))))
        c.font = BODY_FONT
        _merge(ws, row, 2, row, 6)
        ws.row_dimensions[row].height = 24
        row += 1
    return row


def _sign_block(ws, row, block, st):
    row = _section(ws, row, '签名', 6)
    for role in block.get('roles') or []:
        lab = ws.cell(row=row, column=1, value=role.get('label', ''))
        lab.font = HEAD_FONT; lab.fill = HEAD_FILL
        _merge(ws, row, 1, row, 1)
        s = (st.get('sign') or {}).get(role.get('n')) or {}
        if role.get('date_only'):
            val = '日期：' + _v(s.get('date'))
            c = ws.cell(row=row, column=2, value=val)
            c.font = BODY_FONT
            _merge(ws, row, 2, row, 6)
        else:
            c = ws.cell(row=row, column=2, value=_v(s.get('name')))
            c.font = BODY_FONT
            _merge(ws, row, 2, row, 4)
            d = ws.cell(row=row, column=5, value=('日期：' + _v(s.get('date'))) if role.get('date') else '')
            d.font = BODY_FONT
            _merge(ws, row, 5, row, 6)
        ws.row_dimensions[row].height = 26
        row += 1
    return row


def _image_path(url):
    if not url:
        return None
    p = urllib.parse.urlparse(str(url)).path
    if not p.startswith('/files/'):
        return None
    rel = p[len('/files/'):].replace('/', os.sep)
    path = os.path.join(db.ATTACH_DIR, rel)
    return path if os.path.isfile(path) else None


_CERT_STRIP_CACHE = None


def _img_size(data):
    """纯 Python 读 PNG / JPEG 宽高（不依赖 Pillow）。"""
    try:
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            import struct
            return struct.unpack('>II', data[16:24])
        if data[:2] == b'\xff\xd8':
            i, n = 2, len(data)
            while i < n - 9:
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                    i += 2
                    continue
                seg = (data[i + 2] << 8) + data[i + 3]
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    h = (data[i + 5] << 8) + data[i + 6]
                    w = (data[i + 7] << 8) + data[i + 8]
                    return w, h
                i += 2 + seg
    except Exception:
        pass
    return None


def _cert_strip():
    """认证小图标横条：构建期已拼成 certs_strip.png，运行时不依赖 Pillow。"""
    global _CERT_STRIP_CACHE
    if _CERT_STRIP_CACHE is not None:
        buf = io.BytesIO(_CERT_STRIP_CACHE)
        buf.seek(0)
        return Image(buf)
    try:
        f = os.path.join(db.WEB_DIR, 'assets', 'certs', 'certs_strip.png')
        if not os.path.isfile(f):
            return None
        with open(f, 'rb') as fh:
            _CERT_STRIP_CACHE = fh.read()
        size = _img_size(_CERT_STRIP_CACHE) or (146, 34)
        buf = io.BytesIO(_CERT_STRIP_CACHE)
        buf.seek(0)
        img = Image(buf)
        img.width, img.height = size
        return img
    except Exception:
        return None


def _fit_image(path, max_w=130, max_h=100):
    try:
        with open(path, 'rb') as fh:
            size = _img_size(fh.read(65536))
        if not size:
            return max_w, max_h
        w, h = size
        if not w or not h:
            return max_w, max_h
        scale = min(max_w / float(w), max_h / float(h), 1.0)
        return max(1, int(w * scale)), max(1, int(h * scale))
    except Exception:
        return max_w, max_h


def _photos_sheet(wb, defn, st):
    ws = wb.create_sheet('照片')
    for i in range(1, 7):
        ws.column_dimensions[get_column_letter(i)].width = 21
    r = 1
    c = ws.cell(row=r, column=1, value='%s · 现场照片' % (defn.get('title') or ''))
    c.font = TITLE_FONT
    c.alignment = Alignment(horizontal='center', vertical='center')
    _merge(ws, r, 1, r, 6)
    ws.row_dimensions[r].height = 32
    r += 2
    last_row = r
    for block in defn.get('blocks') or []:
        if block.get('type') != 'photos':
            continue
        for slot in block.get('slots') or []:
            items = (st.get('photos') or {}).get(slot.get('n')) or []
            c = ws.cell(row=r, column=1,
                        value=slot.get('label', '') + ('  *必填' if slot.get('req') else ''))
            c.font = HEAD_FONT; c.fill = HEAD_FILL
            c.alignment = Alignment(horizontal='left', vertical='center')
            _merge(ws, r, 1, r, 6)
            ws.row_dimensions[r].height = 22
            r += 1
            if not items:
                c = ws.cell(row=r, column=1, value='（无照片）')
                c.font = SMALL_FONT
                _merge(ws, r, 1, r, 6)
                ws.row_dimensions[r].height = 20
                r += 1
                last_row = r - 1
                continue
            img_row = r
            col = 1
            heights = {}
            inserted = 0
            for item in items:
                path = _image_path(item.get('url'))
                if not path:
                    continue
                if col > 3:
                    col = 1
                    img_row += 1
                try:
                    im = Image(path)
                    im.width, im.height = _fit_image(path)
                    ws.add_image(im, '%s%d' % (get_column_letter(col), img_row))
                    heights[img_row] = max(heights.get(img_row, 0), im.height)
                    inserted += 1
                except Exception:
                    pass
                col += 2
            if not inserted:
                c = ws.cell(row=r, column=1, value='（照片文件缺失）')
                c.font = SMALL_FONT
                _merge(ws, r, 1, r, 6)
                ws.row_dimensions[r].height = 20
                r += 1
                last_row = r - 1
                continue
            rows_used = (len(items) + 1) // 2
            for rr in range(r, r + max(rows_used, 1)):
                ws.row_dimensions[rr].height = max(48, heights.get(rr, 60) + 8)
            r += max(rows_used, 1)
            last_row = r - 1
    ws.print_area = 'A1:F%d' % max(last_row, 1)
    ws.page_setup.orientation = 'portrait'
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.sheet_view.showGridLines = False
    return ws


def build(module, data):
    """module: pqc/oqc；data: repo.get_row 返回的单据。返回 (bytes, filename)。"""
    defn = tpl_defs.get(module, data.get('tpl_key'))
    if not defn:
        raise ValueError('模板不存在')
    st = tpl.normalize(defn, data.get('tpl_json'))
    wb = Workbook()
    ws = wb.active
    ws.title = _safe_name(defn.get('title') or '检验报告')[:31] or '检验报告'
    for i, w in enumerate([13, 20, 20, 16, 14, 14, 14, 12], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.page_setup.orientation = 'portrait'
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1 if module == 'pqc' else 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    # 标题区
    if module == 'pqc':
        logo = os.path.join(db.WEB_DIR, 'assets', 'tpl_logo.png')
        if os.path.isfile(logo):
            try:
                im = Image(logo)
                im.width, im.height = 118, 36
                ws.add_image(im, 'A1')
            except Exception:
                pass
            _merge(ws, 1, 2, 1, 6)
        else:
            _merge(ws, 1, 1, 1, 6)
    else:
        _merge(ws, 1, 1, 1, 6)
    c = ws.cell(row=1, column=1 if module != 'pqc' else 2, value=defn.get('title', ''))
    c.font = TITLE_FONT
    c.alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[1].height = 42

    company = 'Latido Electrical Co.,Ltd.' if module == 'oqc' else 'USLINSKY 灵天电气'
    _merge(ws, 2, 1, 2, 6)
    c = ws.cell(row=2, column=1, value=company)
    c.font = Font(name='微软雅黑', size=10, bold=True)
    c.alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[2].height = 22

    _merge(ws, 3, 1, 3, 6)
    c = ws.cell(row=3, column=1,
                value='表单编号：%s        单据编号：%s        状态：%s' %
                      (defn.get('form_no', ''), data.get('code', ''), data.get('status', '')))
    c.font = SMALL_FONT
    c.alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[3].height = 20

    row = 5
    if defn.get('header'):
        row = _add_header(ws, row, defn['header'], st.get('h') or {})

    for bi, block in enumerate(defn.get('blocks') or []):
        typ = block.get('type')
        if typ == 'check':
            row = _check_table(ws, row, block, st, bi)
        elif typ == 'measure':
            row = _measure_table(ws, row, block, st, bi)
        elif typ == 'ref':
            row = _ref_table(ws, row, block)
        elif typ == 'conclusion':
            row = _conclusion_block(ws, row, block, st)
        elif typ == 'sign':
            row = _sign_block(ws, row, block, st)
        # photos 放单独“照片”页

    _photos_sheet(wb, defn, st)
    ws.print_area = 'A1:H%d' % max(row - 1, 1)
    ws.sheet_view.showGridLines = False

    buf = io.BytesIO()
    wb.save(buf)
    name = '%s_%s_%s.xlsx' % (_safe_name(data.get('code') or 'tpl'),
                              _safe_name(defn.get('label') or module), db.today_str())
    return buf.getvalue(), name
