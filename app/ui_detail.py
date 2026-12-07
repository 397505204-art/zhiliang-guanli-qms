# -*- coding: utf-8 -*-
"""抽屉详情聚合：一次请求返回 row/keyinfo/items/related/attachments/timeline/flow/actions。

禁止逐项拉多个接口（指令 §10.4）。所有表名来自 db.MODULES 注册表，参数化查询。
"""
import json
import os

import db
import repo
import rules
import ui_config

OP_CN = {'create': '新建', 'update': '编辑', 'approve': '审批', 'delete': '删除'}

_OPINION_KEYS = ('approve_opinion', 'mrp_opinion', 'verify_opinion', 'confirm_opinion',
                 'result_note', 'd8_close_opinion')


def _kind_image(ext):
    if ext in ('png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'):
        return 'image'
    if ext == 'pdf':
        return 'pdf'
    return 'other'


def _related(conn, module, row):
    """关联单据链：检验单 → 不良处理单 → 改善/8D → FMEA。"""
    out = []

    def add(mod, code):
        if not code or mod not in db.MODULES:
            return
        m2 = db.MODULES[mod]
        r = conn.execute('SELECT id, status FROM %s WHERE code=?' % m2['table'], (code,)).fetchone()
        if r:
            out.append({'module': mod, 'label': m2['label'], 'code': code,
                        'id': r['id'], 'status': r['status']})

    m = db.MODULES[module]
    if m['kind'] == 'inspect' and row.get('ncr_code'):
        add(m['ncr_module'], row['ncr_code'])
    if module.startswith('ncr-') and row.get('inspect_code'):
        add(m['inspect_module'], row['inspect_code'])
    if module == 'feedback' and row.get('improve_code'):
        add('improve', row['improve_code'])
    if module == 'improve' and row.get('feedback_code'):
        add('feedback', row['feedback_code'])
    if module == 'd8' and row.get('d7_fmea_code'):
        add('fmea', row['d7_fmea_code'])
    if module == 'fmea' and row.get('source_d8_code'):
        add('d8', row['source_d8_code'])
    return out


def _timeline(conn, table, rid, limit=20):
    rows = conn.execute(
        'SELECT * FROM op_log WHERE table_name=? AND row_id=? ORDER BY id DESC LIMIT ?',
        (table, rid, limit)).fetchall()
    out = []
    for r in rows:
        note = ''
        try:
            after = json.loads(r['after_json'] or '{}')
            for k in _OPINION_KEYS:
                if after.get(k):
                    note = str(after[k])[:120]
                    break
        except Exception:
            pass
        out.append({'at': (r['created_at'] or '')[5:16], 'who': r['operator'] or '',
                    'action': OP_CN.get(r['action'], r['action']), 'note': note})
    return out


def _flow(module, row):
    """流程节点链（P1 基础版：节点状态 done/current/pending/overdue；P2 扩展 SVG 流转图）。"""
    m = db.MODULES[module]
    kind = m['kind']
    nodes = []

    def nd(key, label, state, owner='', time=''):
        nodes.append({'key': key, 'label': label, 'state': state,
                      'owner': owner or '', 'time': (time or '')[:16]})

    if kind == 'd8':
        lst = db.D8_STATUS_LIST
        st = row.get('status') or lst[0]
        idx = lst.index(st) if st in lst else 0
        late = set(rules.d8_overdue(row) or [])
        for i, (code, name) in enumerate(m['steps']):
            sl = code.lower()
            owner = row.get(sl + '_owner') or ''
            time = (row.get(sl + '_done_time') or '')[:16]
            if i < idx:
                state = 'done'
            elif i == idx:
                state = 'overdue' if code in late else 'current'
            else:
                state = 'overdue' if code in late else 'pending'
            nd(code, '%s %s' % (code, name), state, owner, time)
        return nodes

    chains = {
        'inspect': ['草稿', '已通过', '已关闭'],
        'ncr': None,
        'feedback': ['草稿', '已转改善', '已关闭'],
        'improve': ['草稿', '待审批', '整改中', '待验证', '已关闭'],
        'fmea': ['草稿', '已关闭'],
    }
    if kind == 'ncr':
        chain = ['草稿', '处理中', '已关闭']
    else:
        chain = list(chains.get(kind) or ['草稿'])
    if kind == 'feedback' and row.get('is_valid') == '不属实':
        chain[2] = '不属实'

    st = row.get('status') or chain[0]
    idx = chain.index(st) if st in chain else 0
    owner_map = {'草稿': row.get('created_by') or row.get('inspector') or row.get('found_by') or '',
                 '已通过': row.get('approver') or '', '已审批': row.get('approver') or '',
                 'MRP评审': 'MRP', '待验证': row.get('verifier') or ''}
    time_map = {'草稿': (row.get('created_at') or '')[:10], '已通过': row.get('approve_date') or '',
                '已审批': row.get('approve_date') or '', '已关闭': row.get('handle_date') or ''}
    for i, s in enumerate(chain):
        label = s
        state = 'done' if i < idx else ('current' if i == idx else 'pending')
        if kind == 'inspect' and s == '待审批' and st == '已驳回':
            state = 'overdue'
            label = '待审批（已驳回）'
        nd(s, label, state, owner_map.get(s, ''), time_map.get(s, ''))
    return nodes


def detail(module, rid):
    if module not in db.MODULES:
        return None
    m = db.MODULES[module]
    row = repo.get_row(module, int(rid))
    if not row:
        return None
    conn = db.get_conn()
    try:
        keyinfo = []
        hide_g = set(db.HIDE_GROUPS.get(module, []))
        for f in m['fields']:
            if f['t'] == 'attach' or f['n'] in ('tpl_json',):
                continue
            if f.get('g') in hide_g:
                continue
            v = row.get(f['n'])
            if f['t'] == 'ref' and row.get(f['n'] + '__text'):
                v = row[f['n'] + '__text']
            if v in (None, '', 'None'):
                continue
            keyinfo.append({'n': f['n'], 'l': f['l'], 'v': str(v)[:200]})
        rel = _related(conn, module, row)
        tl = _timeline(conn, m['table'], row['id'])
        step_log = []
        if module == 'd8':
            rows2 = conn.execute('SELECT * FROM d8_step_log WHERE d8_id=? ORDER BY id DESC LIMIT 100',
                                 (row['id'],)).fetchall()
            step_log = [{'step': x['step'], 'step_name': x['step_name'],
                         'from': x['form_status'], 'to': x['to_status'],
                         'action': x['action'], 'operator': x['operator'],
                         'at': (x['created_at'] or '')[5:16]} for x in rows2]
    finally:
        conn.close()
    atts = []
    seen_att = set()
    for a in row.get('_attachments', []):
        ext = (a.get('file_name') or '').rsplit('.', 1)[-1].lower()
        url = '/files/' + (a.get('rel_path') or '').replace(os.sep, '/')
        atts.append({'id': a['id'], 'name': a['file_name'], 'url': url,
                     'kind': _kind_image(ext)})
        seen_att.add(url)
    # 兜底：早期上传时 biz_id=0 未回挂，图片只存在字段 JSON 里，这里补出来
    for f in m['fields']:
        if f['t'] != 'attach':
            continue
        try:
            lst = json.loads(row.get(f['n']) or '[]')
        except (TypeError, ValueError):
            continue
        for x in (lst if isinstance(lst, list) else []):
            if not isinstance(x, dict) or not x.get('url') or x['url'] in seen_att:
                continue
            ext = (x.get('name') or '').rsplit('.', 1)[-1].lower()
            atts.append({'id': x.get('id'), 'name': x.get('name') or '附件',
                         'url': x['url'], 'kind': _kind_image(ext)})
            seen_att.add(x['url'])
    ch = m.get('child') or {}
    return {
        'row': row,
        'label': m['label'],
        'keyinfo': keyinfo,
        'items': row.get('_items') or [],
        'item_label': ch.get('label', ''),
        'item_fields': [{'n': x['n'], 'l': x['l'], 't': x['t']} for x in (ch.get('fields') or [])],
        'related': rel,
        'attachments': atts,
        'timeline': tl,
        'flow': _flow(module, row),
        'step_log': step_log,
        'actions': rules.actions_for(module, row.get('status') or ''),
        'followed': ui_config.follow_state(module, row['id']),
    }
