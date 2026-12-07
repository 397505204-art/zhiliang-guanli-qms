# -*- coding: utf-8 -*-
"""待办聚合与全局搜索（单人版，语义固定：本机用户=操作者）。

mine   : 状态属于 actions_for 非空的集合（等我动作）
created: created_by = 本地用户 的单据（全部状态）
handled: op_log 中我执行过 approve/close/delete 的单据去重
         （说明：reject/mrp_done 等动作落库时记为 update，故 handled 以
          approve/close/delete 三类日志为准，单人版语义等价于"我处理过"）
cc     : sys_follow 里登记的单据
"""
import datetime

import db
import repo
import rules

USER = '本地用户'

GROUPS = [
    ('质量问题管理', ['feedback', 'improve', 'd8', 'fmea']),
    ('IQC 来料', ['iqc', 'ncr-i']),
    ('IPQC 工序', ['pqc', 'ncr-p']),
    ('FQC 产品', ['fqc', 'ncr-f']),
    ('OQC 发/退货', ['oqc', 'ncr-o']),
    ('库存', ['stock', 'ncr-s']),
]

_GROUP_MAP = {}
for _g, _ms in GROUPS:
    for _m in _ms:
        _GROUP_MAP[_m] = _g


def _group(module):
    return _GROUP_MAP.get(module, '其他')


def _days(updated_at):
    try:
        d = datetime.datetime.strptime((updated_at or '')[:19], '%Y-%m-%d %H:%M:%S')
        return max((datetime.datetime.now() - d).days, 0)
    except ValueError:
        return 0


def _title(module, r):
    """单据标题：客户/物料 + 问题摘要（展示层已走 __text 装饰）。"""
    kind = db.MODULES[module]['kind']
    if kind == 'inspect':
        t = r.get('material_name') or r.get('product_name') or ''
        if r.get('biz_type'):
            t = (t + '｜' + r['biz_type']) if t else r['biz_type']
        return t or r.get('code') or ''
    if kind == 'ncr':
        return '%s｜%s' % (r.get('material_name') or '—', r.get('disposal') or '待处理')
    if module == 'feedback':
        return (r.get('description') or '')[:40] or r.get('code') or ''
    if module == 'improve':
        return (r.get('problem_summary') or '')[:40] or r.get('code') or ''
    if module == 'd8':
        return '%s｜%s' % (r.get('customer') or '—', r.get('failure_mode') or '—')
    return '%s｜%s' % (r.get('product_name') or '—', r.get('failure_mode') or '—')


def todo_list(scope, flt=None):
    flt = flt or {}
    out = []
    seen = set()
    conn = db.get_conn()
    try:
        # 增补 A5：一次性装载归属映射（单人本地库，全表读可接受）
        assign = {}
        for a in conn.execute('SELECT * FROM sys_assign').fetchall():
            assign[(a['module'], a['row_id'])] = dict(a)
        today = datetime.date.today()
        for module in db.BUSINESS_ORDER:
            m = db.MODULES[module]
            if flt.get('module') and module not in flt['module']:
                continue
            rows = []
            if scope == 'mine':
                acts = [s for s in db.STATUS.get(m['kind'], []) if rules.actions_for(module, s)]
                if not acts:
                    continue
                rows = conn.execute(
                    'SELECT * FROM %s WHERE COALESCE(is_deleted,0)=0 AND status IN (%s)'
                    % (m['table'], ','.join('?' * len(acts))), acts).fetchall()
            elif scope == 'created':
                rows = conn.execute(
                    'SELECT * FROM %s WHERE COALESCE(is_deleted,0)=0 AND created_by=? '
                    'ORDER BY created_at DESC LIMIT 60' % m['table'], (USER,)).fetchall()
            elif scope == 'handled':
                ids = [r['row_id'] for r in conn.execute(
                    "SELECT DISTINCT row_id FROM op_log WHERE table_name=? AND operator=? "
                    "AND action IN ('approve','close','delete') ORDER BY id DESC LIMIT 60",
                    (m['table'], USER))]
                if ids:
                    rows = conn.execute(
                        'SELECT * FROM %s WHERE id IN (%s) AND COALESCE(is_deleted,0)=0'
                        % (m['table'], ','.join('?' * len(ids))), ids).fetchall()
            elif scope == 'cc':
                rows = conn.execute(
                    'SELECT t.* FROM %s t JOIN sys_follow f ON f.row_id=t.id AND f.module=? '
                    'WHERE COALESCE(t.is_deleted,0)=0 ORDER BY t.id DESC' % m['table'],
                    (module,)).fetchall()
            else:
                continue
            for r in rows:
                d = dict(r)
                if (d['id'], module) in seen:
                    continue
                seen.add((d['id'], module))
                repo._decorate(conn, module, d)
                days = _days(d.get('updated_at') or d.get('created_at'))
                a = assign.get((module, d['id'])) or {}
                due = (d.get('due_date') or a.get('due_date') or '')[:10]
                due_late = 0
                if due:
                    try:
                        due_late = max((today - datetime.date(*map(int, due.split('-')))).days, 0)
                    except ValueError:
                        due_late = 0
                item = {
                    'module': module, 'label': m['label'], 'id': d['id'],
                    'code': d.get('code') or '', 'title': _title(module, d),
                    'node': d.get('status') or '', 'days': days,
                    'due': due,
                    'overdue': days >= int(db.get_setting('todo_due_days', '3')),
                    'due_late': due_late,
                    'due_over': due_late > 0,
                    'updated_at': (d.get('updated_at') or d.get('created_at') or '')[:16],
                    'group': _group(module),
                    'assign_dept': a.get('dept') or '',
                    'assign_owner': a.get('owner') or '',
                    'priority': a.get('priority') or 3,
                    'state': a.get('state') or '',
                }
                if flt.get('status') and item['node'] not in flt['status']:
                    continue
                if flt.get('overdue') and not (item['overdue'] or item['due_over']):
                    continue
                dept_f = flt.get('dept')
                if dept_f == '__none__':
                    # 未指派 = 从未产生归属记录（有 assign 行即不算；已结单走「全部」）
                    if item['state']:
                        continue
                elif dept_f:
                    # 部门筛选只看「该部门待办中」：dept 匹配且 state=pending
                    if not (item['assign_dept'] == dept_f and item['state'] == 'pending'):
                        continue
                out.append(item)
    finally:
        conn.close()
    # 顺序死规定：严重度 → 是否超期 → 期限由近到远 → 滞留天数（前端不再二次排序）
    def _due_key(x):
        return x['due'] or '9999-12-31'
    out.sort(key=lambda x: (x['priority'],
                            0 if (x['due_over'] or x['overdue']) else 1,
                            _due_key(x), -x['days']))
    return out


def search(qs):
    """全局搜索：白名单模块 + 元数据 search 列，参数化 LIKE，每模块 ≤8 条。"""
    q = (qs or '').strip()
    if len(q) < 3:
        return []
    conn = db.get_conn()
    out = []
    try:
        for module in db.BUSINESS_ORDER:
            m = db.MODULES[module]
            cols = m.get('search') or ['code']
            where = ' OR '.join(['%s LIKE ?' % c for c in cols])
            rows = conn.execute(
                'SELECT * FROM %s WHERE COALESCE(is_deleted,0)=0 AND (%s) ORDER BY id DESC LIMIT 8'
                % (m['table'], where), ['%' + q + '%'] * len(cols)).fetchall()
            if not rows:
                continue
            items = []
            for r in rows:
                d = dict(r)
                repo._decorate(conn, module, d)
                items.append({'id': d['id'], 'code': d.get('code') or '',
                              'title': _title(module, d), 'sub': d.get('status') or ''})
            out.append({'module': module, 'label': m['label'], 'items': items})
    finally:
        conn.close()
    return out


def badges():
    """侧栏四项角标：mine / created / handled / cc；另附各待办部门 pending 计数。"""
    conn = db.get_conn()
    try:
        mine = 0
        for module in db.BUSINESS_ORDER:
            m = db.MODULES[module]
            acts = [s for s in db.STATUS.get(m['kind'], []) if rules.actions_for(module, s)]
            if acts:
                mine += conn.execute(
                    'SELECT COUNT(*) c FROM %s WHERE COALESCE(is_deleted,0)=0 AND status IN (%s)'
                    % (m['table'], ','.join('?' * len(acts))), acts).fetchone()['c']
        created = conn.execute('SELECT COUNT(*) c FROM (' + ' UNION ALL '.join(
            ['SELECT id FROM %s WHERE created_by=? AND COALESCE(is_deleted,0)=0' % db.MODULES[x]['table']
             for x in db.BUSINESS_ORDER]) + ')',
            [USER] * len(db.BUSINESS_ORDER)).fetchone()['c']
        biz_tables = [db.MODULES[x]['table'] for x in db.BUSINESS_ORDER]
        handled = conn.execute(
            "SELECT COUNT(DISTINCT table_name||'-'||row_id) c FROM op_log WHERE operator=? "
            "AND action IN ('approve','close','delete') AND table_name IN (%s)"
            % ','.join('?' * len(biz_tables)), [USER] + biz_tables).fetchone()['c']
        cc = conn.execute('SELECT COUNT(*) c FROM sys_follow').fetchone()['c']
        dept = {}
        for r in conn.execute("SELECT dept, COUNT(*) c FROM sys_assign "
                              "WHERE state='pending' AND dept<>'' GROUP BY dept").fetchall():
            dept[r['dept']] = r['c']
    finally:
        conn.close()
    return {'mine': mine, 'created': created, 'handled': handled, 'cc': cc, 'dept': dept}


def dept_stats():
    """GET /api/assign/depts 数据：pending / urgent(priority<=2) / overdue(due_date<今天)，
    urgent 多的排前面。"""
    from datetime import date
    today = date.today().strftime('%Y-%m-%d')
    conn = db.get_conn()
    try:
        rows = conn.execute("""SELECT dept,
                                      COUNT(*) pending,
                                      SUM(CASE WHEN priority<=2 THEN 1 ELSE 0 END) urgent,
                                      SUM(CASE WHEN due_date<>'' AND due_date<? THEN 1 ELSE 0 END) overdue
                               FROM sys_assign
                               WHERE state='pending' AND dept<>''
                               GROUP BY dept""", (today,)).fetchall()
        out = [{'dept': r['dept'], 'pending': r['pending'] or 0,
                'urgent': r['urgent'] or 0, 'overdue': r['overdue'] or 0} for r in rows]
        out.sort(key=lambda x: (-x['urgent'], -x['overdue'], -x['pending'], x['dept']))
        return out
    finally:
        conn.close()
