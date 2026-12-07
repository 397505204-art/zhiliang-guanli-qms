# -*- coding: utf-8 -*-
"""模板单据：状态归一、保存数据组装、提交校验。"""
import datetime
import json

import db
import tpl_defs


def _today():
    return datetime.date.today().strftime('%Y-%m-%d')


def _as_dict(v):
    if isinstance(v, dict):
        return v
    if isinstance(v, str) and v.strip():
        try:
            x = json.loads(v)
            return x if isinstance(x, dict) else {}
        except (TypeError, ValueError):
            return {}
    return {}


def normalize(defn, raw):
    st = _as_dict(raw)
    st['h'] = st.get('h') if isinstance(st.get('h'), dict) else {}
    st['r'] = st.get('r') if isinstance(st.get('r'), dict) else {}
    st['m'] = st.get('m') if isinstance(st.get('m'), dict) else {}
    st['photos'] = st.get('photos') if isinstance(st.get('photos'), dict) else {}
    st['sign'] = st.get('sign') if isinstance(st.get('sign'), dict) else {}
    st['extra'] = st.get('extra') if isinstance(st.get('extra'), dict) else {}
    st.setdefault('conclusion', '')
    st.setdefault('disposition', '')
    st.setdefault('remark', '')
    return st


def _check_rows(defn):
    out = []
    for bi, b in enumerate(defn.get('blocks') or []):
        if b.get('type') != 'check':
            continue
        for ri, row in enumerate(b.get('rows') or []):
            out.append((bi, ri, row))
    return out


def _measure_rows(defn):
    out = []
    for bi, b in enumerate(defn.get('blocks') or []):
        if b.get('type') != 'measure':
            continue
        for ri, row in enumerate(b.get('rows') or []):
            out.append((bi, ri, row))
    return out


def _row_key(bi, ri):
    return '%d-%d' % (bi, ri)


def _row_value(row, data):
    mode = row.get('mode') or 'plain'
    if mode == 'defects':
        return '、'.join(data.get('opts') or [])
    if mode == 'fields':
        fv = data.get('f') or {}
        parts = []
        for f in row.get('fields') or []:
            v = fv.get(f['n'])
            if v not in (None, ''):
                parts.append('%s %s' % (f['label'], v))
        return ' / '.join(parts)
    return data.get('v') or ''


def _model(defn, st):
    h = st.get('h') or {}
    if h.get('product_model'):
        return str(h['product_model']).strip()
    for _bi, _ri, row in _check_rows(defn):
        if row.get('item') in ('灵天型号', '客户 / LOGO型号', '客户LOGO型号'):
            data = (st.get('r') or {}).get(_row_key(_bi, _ri)) or {}
            v = _row_value(row, data)
            if v:
                return str(v).strip()
    return ''


def _sign_name(st, labels):
    sign = st.get('sign') or {}
    for role in sign.values():
        if not isinstance(role, dict):
            continue
        if role.get('label') in labels and role.get('name'):
            return str(role['name']).strip()
    return ''


def _all_photos(st):
    out = []
    photos = st.get('photos') or {}
    for slot, items in photos.items():
        if not isinstance(items, list):
            continue
        for p in items:
            if isinstance(p, dict) and p.get('url'):
                out.append(p)
    return out


def to_items(defn, st):
    """把模板里的检验项压成明细行，提交流转仍按原检验单逻辑走。"""
    items = []
    seq = 1
    failed = []
    for bi, ri, row in _check_rows(defn):
        data = (st.get('r') or {}).get(_row_key(bi, ri)) or {}
        val = _row_value(row, data)
        res = data.get('result') or ''
        if row.get('nores') and not val:
            continue
        if not row.get('nores') and not res:
            res = '合格'
        if res == '不合格':
            failed.append(row.get('item') or '')
        items.append({
            'seq': seq, 'item_name': row.get('item') or '',
            'method': '定性', 'standard_value': row.get('req') or '',
            'measured_value': val, 'defect_qty': 1 if res == '不合格' else 0,
            'judge': res or '合格', 'remark': data.get('note') or '',
        })
        seq += 1
    for bi, ri, row in _measure_rows(defn):
        data = (st.get('m') or {}).get(_row_key(bi, ri)) or {}
        vals = [str(v) for v in (data.get('v') or []) if str(v).strip() != '']
        if not vals:
            continue
        items.append({
            'seq': seq, 'item_name': row.get('item') or '',
            'method': '定量', 'standard_value': row.get('std') or '',
            'measured_value': ' / '.join(vals), 'defect_qty': 0,
            'judge': '合格', 'remark': '',
        })
        seq += 1
    return items, failed


def build_save_data(module, key, state, existing=None):
    defn = tpl_defs.get(module, key)
    if not defn:
        raise ValueError('模板不存在')
    st = normalize(defn, state)
    model = _model(defn, st) or (existing or {}).get('material_name') or defn['label']
    h = st.get('h') or {}
    conclusion = (st.get('conclusion') or '').strip()
    if '不合格' in conclusion:
        result = '不合格'
    elif '让步' in conclusion:
        result = '让步接收'
    else:
        result = '合格'
    items, failed = to_items(defn, st)

    sign_insp = _sign_name(st, ('检验员', '质检'))
    if not sign_insp:
        sign_insp = _sign_name(st, ('组长', '操机员', '调试员'))
    inspector = sign_insp or '待签'

    def _num(name, default=None):
        try:
            v = float(h.get(name))
            return v if v > 0 else default
        except (TypeError, ValueError):
            return default

    if module == 'pqc':
        report_qty = 1
        sample_qty = 1
        method = '全检'
        biz_type = '首件检验'
        date = h.get('inspect_date') or _today()
        remark = st.get('remark') or (st.get('extra') or {}).get('remark') or ''
        process_name = defn['label']
        customer = ''
    else:
        report_qty = _num('inspect_qty') or _num('order_qty') or 1
        sample_qty = _num('sample_qty') or report_qty
        method = '抽检' if (h.get('sampling') or '') == '抽检' else '全检'
        biz_type = '销售出库'
        date = h.get('inspect_date') or _today()
        remark = (st.get('extra') or {}).get('remark') or st.get('remark') or ''
        process_name = ''
        customer = ''

    photos = _all_photos(st)
    atts = [{'id': p.get('id'), 'url': p['url'], 'name': p.get('name') or '照片'} for p in photos]
    desc = ''
    if result != '合格':
        if failed:
            desc = '不合格项：' + '、'.join([x for x in failed if x])
        else:
            desc = conclusion

    data = {
        'tpl_key': key,
        'tpl_json': json.dumps(st, ensure_ascii=False),
        'biz_type': biz_type,
        'apply_date': date,
        'inspect_date': date,
        'material_code': model,
        'material_name': model,
        'product_name': model,
        'report_qty': report_qty,
        'sample_qty': sample_qty,
        'inspect_method': method,
        'defect_qty': 1 if result == '不合格' else 0,
        'defect_qty_lock': '是',
        'result': result,
        'inspector': inspector,
        'remark': remark,
        'defect_desc': desc,
        'contract_no': h.get('order_no') or '',
        'process_name': process_name,
        'customer': customer,
        'attachments': json.dumps(atts, ensure_ascii=False),
        '_items': items,
    }
    if existing and existing.get('code'):
        data.pop('code', None)
    return data, defn, st


def validate(module, data):
    """提交时校验模板必填项；data 为库里整行（含 tpl_json）。"""
    key = data.get('tpl_key') or ''
    if not key:
        return []
    defn = tpl_defs.get(module, key)
    if not defn:
        return ['报告模板无效，请重新选择']
    st = normalize(defn, data.get('tpl_json'))
    errs = []
    for f in defn.get('header') or []:
        if f.get('req'):
            v = (st.get('h') or {}).get(f['n'])
            if v in (None, '', 'None'):
                errs.append('「%s」为必填项' % f['label'])
    for slot in defn.get('required_photos') or []:
        lst = (st.get('photos') or {}).get(slot) or []
        if not [x for x in lst if isinstance(x, dict) and x.get('url')]:
            label = slot
            for p in _photo_slots(defn):
                if p['n'] == slot:
                    label = p['label']
                    break
            errs.append('「%s」至少上传 1 张照片' % label)
    if not (st.get('conclusion') or '').strip():
        errs.append('请选择结论')
    sign_names = []
    for role in (st.get('sign') or {}).values():
        if isinstance(role, dict) and (role.get('name') or '').strip():
            sign_names.append(role['name'].strip())
    if not sign_names:
        errs.append('请填写检验员 / 质检姓名')
    return errs


def _photo_slots(defn):
    for b in defn.get('blocks') or []:
        if b.get('type') == 'photos':
            return b.get('slots') or []
    return []
