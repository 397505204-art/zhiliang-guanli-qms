# -*- coding: utf-8 -*-
"""配置层读写：保存视图 / 关注。全部模块白名单校验，参数化 SQL。"""
import json

import db

VIEW_KEYS = ('filter_json', 'sort_json', 'columns_json', 'group_by')


def list_views(module):
    if module not in db.MODULES:
        return []
    conn = db.get_conn()
    try:
        rows = conn.execute('SELECT * FROM sys_view WHERE module=? ORDER BY is_default DESC, id DESC',
                            (module,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            for k in ('filter_json', 'sort_json', 'columns_json'):
                short = k[:-5]
                try:
                    d[short] = json.loads(d[k]) if d[k] else None
                except Exception:
                    d[short] = None
            out.append(d)
        return out
    finally:
        conn.close()


def save_view(module, data):
    if module not in db.MODULES:
        raise ValueError('未知模块：%s' % module)
    name = (data.get('name') or '').strip() or '未命名视图'
    conn = db.get_conn()
    try:
        now = db.now_str()
        vals = {
            'module': module, 'name': name,
            'filter_json': json.dumps(data.get('filter'), ensure_ascii=False) if data.get('filter') else '',
            'sort_json': json.dumps(data.get('sort'), ensure_ascii=False) if data.get('sort') else '',
            'columns_json': json.dumps(data.get('columns'), ensure_ascii=False) if data.get('columns') else '',
            'group_by': (data.get('group_by') or '').strip(),
            'updated_at': now,
        }
        if data.get('is_default'):
            conn.execute('UPDATE sys_view SET is_default=0 WHERE module=?', (module,))
            vals['is_default'] = 1
        vid = data.get('id')
        if vid:
            cols = list(vals.keys())
            conn.execute('UPDATE sys_view SET %s WHERE id=?' % ','.join('%s=?' % c for c in cols),
                         [vals[c] for c in cols] + [vid])
        else:
            vals['created_at'] = now
            cols = list(vals.keys())
            cur = conn.execute('INSERT INTO sys_view(%s) VALUES(%s)'
                               % (','.join(cols), ','.join('?' * len(cols))),
                               [vals[c] for c in cols])
            vid = cur.lastrowid
        conn.commit()
        return vid
    finally:
        conn.close()


def delete_view(vid):
    conn = db.get_conn()
    try:
        conn.execute('DELETE FROM sys_view WHERE id=?', (vid,))
        conn.commit()
    finally:
        conn.close()


def follow_state(module, rid):
    conn = db.get_conn()
    try:
        return bool(conn.execute('SELECT id FROM sys_follow WHERE module=? AND row_id=?',
                                 (module, rid)).fetchone())
    finally:
        conn.close()


def follow_save(module, rid):
    conn = db.get_conn()
    try:
        conn.execute('INSERT OR IGNORE INTO sys_follow(module, row_id, created_at) VALUES(?,?,?)',
                     (module, rid, db.now_str()))
        conn.commit()
    finally:
        conn.close()


def follow_delete(module, rid):
    conn = db.get_conn()
    try:
        conn.execute('DELETE FROM sys_follow WHERE module=? AND row_id=?', (module, rid))
        conn.commit()
    finally:
        conn.close()


# ================================================================ P4 可配置层
CFG_TYPES = ('kpi', 'line', 'bar', 'pie', 'table', 'progress')
SIGN_ROLES = ('inspector', 'approver', 'date', 'sign')


def _meta_field_names(module):
    m = db.MODULES[module]
    names = set(f['n'] for f in m['fields'])
    ch = m.get('child') or {}
    for f in (ch.get('fields') or []):
        names.add(f['n'])
    return names


def get_form_cfg(module):
    """{field: {visible, required, seq, grp}}，仅含显式配置过的字段。"""
    if module not in db.MODULES:
        return {}
    conn = db.get_conn()
    try:
        rows = conn.execute('SELECT field, visible, required, seq, grp FROM sys_form_cfg '
                            'WHERE module=?', (module,)).fetchall()
        return {r['field']: {'visible': r['visible'], 'required': r['required'],
                             'seq': r['seq'], 'grp': r['grp']} for r in rows}
    finally:
        conn.close()


def save_form_cfg(module, rows):
    """rows: [{field, visible, required, seq, grp}]，整体替换该模块配置。
    禁止新增字段 / 改字段类型 / 改字段名：field 必须存在于元数据。"""
    if module not in db.MODULES:
        raise ValueError('未知模块：%s' % module)
    names = _meta_field_names(module)
    clean = []
    for r in (rows or [])[:500]:
        if not isinstance(r, dict):
            continue
        f = (r.get('field') or '').strip()
        if f not in names:
            raise ValueError('字段不在元数据中：%s' % f)
        clean.append({
            'field': f,
            'visible': 1 if r.get('visible') in (1, '1', True, None) else 0,
            'required': 1 if r.get('required') in (1, '1', True) else 0,
            'seq': max(0, min(999, int(r.get('seq') or 0))),
            'grp': (str(r.get('grp') or '') or '')[:20],
        })
    conn = db.get_conn()
    try:
        conn.execute('DELETE FROM sys_form_cfg WHERE module=?', (module,))
        for c in clean:
            conn.execute('INSERT INTO sys_form_cfg(module, field, visible, required, seq, grp) '
                         'VALUES(?,?,?,?,?,?)',
                         (module, c['field'], c['visible'], c['required'], c['seq'], c['grp']))
        conn.commit()
        return len(clean)
    finally:
        conn.close()


def get_dash_cfg(scope):
    if scope not in metrics_scope_ok():
        return None
    conn = db.get_conn()
    try:
        r = conn.execute('SELECT layout_json FROM sys_dash WHERE scope=? ORDER BY id DESC LIMIT 1',
                         (scope,)).fetchone()
        if not r or not r['layout_json']:
            return None
        try:
            return json.loads(r['layout_json'])
        except Exception:
            return None
    finally:
        conn.close()


def metrics_scope_ok():
    from metrics import SCOPE_LIST
    return set(SCOPE_LIST)


def save_dash_cfg(scope, layout):
    """layout: [{type, metric, w, title}]。type/metric 全白名单，禁止 SQL。"""
    from metrics import REGISTRY
    if scope not in metrics_scope_ok():
        raise ValueError('未知看板范围：%s' % scope)
    clean = []
    for c in (layout or [])[:24]:
        if not isinstance(c, dict):
            continue
        ctype = c.get('type')
        key = (c.get('metric') or '').strip()
        if ctype not in CFG_TYPES:
            raise ValueError('未知组件类型：%s' % ctype)
        if key not in REGISTRY:
            raise ValueError('未知指标：%s' % key)
        if REGISTRY[key]['type'] != ctype:
            raise ValueError('指标 %s 的类型是 %s，不能用 %s 组件' %
                             (key, REGISTRY[key]['type'], ctype))
        w = c.get('w') in (1, 2, 3, '1', '2', '3') and int(c.get('w')) or 1
        clean.append({'type': ctype, 'metric': key, 'w': w,
                      'title': (str(c.get('title') or '')[:30]) or REGISTRY[key]['label']})
    conn = db.get_conn()
    try:
        conn.execute('DELETE FROM sys_dash WHERE scope=?', (scope,))
        if clean:
            conn.execute('INSERT INTO sys_dash(scope, name, layout_json, created_at, updated_at) '
                         'VALUES(?,?,?,?,?)',
                         (scope, scope, json.dumps(clean, ensure_ascii=False),
                          db.now_str(), db.now_str()))
        conn.commit()
        return len(clean)
    finally:
        conn.close()


def get_print_tpl(module):
    if module not in db.MODULES:
        return None
    conn = db.get_conn()
    try:
        r = conn.execute('SELECT blocks_json FROM sys_print_tpl WHERE module=? '
                         'ORDER BY is_default DESC, id DESC LIMIT 1', (module,)).fetchone()
        if not r or not r['blocks_json']:
            return None
        try:
            return json.loads(r['blocks_json'])
        except Exception:
            return None
    finally:
        conn.close()


def save_print_tpl(module, blocks):
    """blocks: {title, fields[], item_cols[], sign_roles[], footer}。字段全白名单。"""
    if module not in db.MODULES:
        raise ValueError('未知模块：%s' % module)
    names = _meta_field_names(module)
    b = blocks if isinstance(blocks, dict) else {}
    fields = [f for f in (b.get('fields') or [])[:60] if f in names]
    item_cols = [f for f in (b.get('item_cols') or [])[:40] if f in names]
    roles = [r for r in (b.get('sign_roles') or []) if r in SIGN_ROLES]
    clean = {
        'title': (str(b.get('title') or '') or db.MODULES[module]['label'])[:40],
        'fields': fields,
        'item_cols': item_cols,
        'sign_roles': roles,
        'footer': (str(b.get('footer') or '')[:120]),
    }
    conn = db.get_conn()
    try:
        conn.execute('DELETE FROM sys_print_tpl WHERE module=?', (module,))
        conn.execute('INSERT INTO sys_print_tpl(module, name, is_default, blocks_json) '
                     'VALUES(?,?,1,?)', (module, clean['title'], json.dumps(clean, ensure_ascii=False)))
        conn.commit()
        return clean
    finally:
        conn.close()


def view_set_default(module, vid):
    if module not in db.MODULES:
        raise ValueError('未知模块：%s' % module)
    conn = db.get_conn()
    try:
        r = conn.execute('SELECT id FROM sys_view WHERE id=? AND module=?', (vid, module)).fetchone()
        if not r:
            raise ValueError('视图不存在')
        conn.execute('UPDATE sys_view SET is_default=0 WHERE module=?', (module,))
        conn.execute('UPDATE sys_view SET is_default=1 WHERE id=?', (vid,))
        conn.commit()
    finally:
        conn.close()


def view_copy(module, vid):
    """复制视图（含筛选/排序/列设置快照），返回新 id。"""
    if module not in db.MODULES:
        raise ValueError('未知模块：%s' % module)
    conn = db.get_conn()
    try:
        r = conn.execute('SELECT * FROM sys_view WHERE id=? AND module=?', (vid, module)).fetchone()
        if not r:
            raise ValueError('视图不存在')
        d = dict(r)
        cur = conn.execute('INSERT INTO sys_view(module, name, filter_json, sort_json, columns_json, '
                           'group_by, is_default, created_at, updated_at) VALUES(?,?,?,?,?,0,0,?,?)',
                           (module, (d['name'] or '视图') + ' 副本', d['filter_json'], d['sort_json'],
                            d['columns_json'], d['group_by'], db.now_str(), db.now_str()))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()
