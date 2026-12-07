# -*- coding: utf-8 -*-
"""数据访问层：通用 CRUD、查询分页、状态流转、基础数据引用校验。"""
import json
import os

import db
import rules

USER = '本地用户'

# 关联字段取值规则：id 型 / 文本型
ID_REF_TABLES = {'md_inspect_item', 'md_inspect_plan', 'md_sampling_std'}

REF_VALUE_COL = {
    'md_warehouse': 'name', 'md_workshop': 'workshop', 'md_process': 'name',
    'md_material': 'code', 'md_product': 'code', 'md_customer': 'name',
    'md_supplier': 'name', 'md_defect_reason': 'name', 'md_disposal': 'name',
    'md_complaint_type': 'name',
}

# 虚拟 ref：把「已提交的检验单」作为不良处理单关联检验单号的下拉源
INSPECT_REF = {
    '__ins_iqc': 'iqc', '__ins_pqc': 'pqc', '__ins_fqc': 'fqc',
    '__ins_oqc': 'oqc', '__ins_stock': 'stock',
}


def _display(table, row):
    t = table
    if t == 'md_material':
        return '%s ｜ %s' % (row['code'], row['name'])
    if t == 'md_product':
        return '%s ｜ %s' % (row['code'], row['name'])
    if t == 'md_inspect_item':
        return '%s ｜ %s' % (row['code'], row['name'])
    if t == 'md_inspect_plan':
        return '%s ｜ %s' % (row['code'], row['name'])
    if t == 'md_sampling_std':
        return '%s（%g~%g，n=%g，Ac%g/Re%g，AQL%s）' % (
            row['code'], row['batch_min'], row['batch_max'], row['sample_qty'],
            row['ac'], row['re'], row['aql'])
    if t == 'md_workshop':
        return '%s / %s' % (row['workshop'], row['team'])
    if t == 'md_failure_mode':
        return '%s ｜ %s' % (row['category'], row['mode'])
    if t == 'md_fault_location':
        return '%s ｜ %s' % (row['process'], row['name'])
    for k in ('name', 'code'):
        if k in row.keys() and row[k]:
            return row[k]
    return str(row['id'])


def ref_options(table, field=None, parent=None):
    """下拉选项：id 型返回 value=id，文本型返回 value=显示值。"""
    conn = db.get_conn()
    try:
        if table in INSPECT_REF:
            m = db.MODULES[INSPECT_REF[table]]
            rows = conn.execute("SELECT * FROM %s WHERE COALESCE(is_deleted,0)=0 "
                                "AND status NOT IN ('草稿','已驳回') ORDER BY id DESC LIMIT 300"
                                % m['table']).fetchall()
            out = []
            for r in rows:
                if not r['code']:
                    continue
                raw = {k: r[k] for k in ('material_code', 'material_name', 'spec', 'unit',
                                         'batch_no', 'report_qty', 'defect_qty', 'supplier',
                                         'workshop', 'team', 'process_name', 'customer')
                       if k in r.keys()}
                out.append({'value': r['code'],
                            'label': '%s ｜ %s' % (r['code'], r['material_name'] or ''),
                            'raw': raw})
            return out
        # 表名白名单：仅 15 张基础数据 + 虚拟 __dept，杜绝表名注入
        if table != '__dept' and table not in db.MASTER_MODULES:
            return []
        if table == '__dept':
            # 虚拟 ref：部门清单从 md_workshop.dept 去重（不新增第 16 张基础数据表）
            rows = conn.execute("SELECT DISTINCT dept FROM md_workshop WHERE COALESCE(is_deleted,0)=0 "
                                "AND dept IS NOT NULL AND dept<>'' AND status=? ORDER BY dept",
                                (db.STATUS_ON,)).fetchall()
            return [{'value': r['dept'], 'label': r['dept'], 'raw': None} for r in rows]
        rows = conn.execute("SELECT * FROM %s WHERE COALESCE(is_deleted,0)=0 AND COALESCE(status,'启用')='启用' ORDER BY id" % table).fetchall()
        out = []
        if table == 'md_workshop' and field == 'workshop':
            seen0 = []
            for r in rows:
                v = r['workshop']
                if v and v not in seen0:
                    seen0.append(v)
                    out.append({'value': v, 'label': v, 'raw': {'workshop': v}})
            return out
        if table == 'md_workshop' and field == 'team':
            seen1 = []
            for r in rows:
                if parent and r['workshop'] != parent:
                    continue
                v = r['team']
                if v and v not in seen1:
                    seen1.append(v)
                    out.append({'value': v, 'label': v, 'raw': {'workshop': r['workshop'], 'team': v}})
            return out
        if table == 'md_failure_mode' and field in ('failure_category', 'complaint_type'):
            seen = []
            for r in rows:
                v = r['category']
                if v and v not in seen:
                    seen.append(v)
                    out.append({'value': v, 'label': v})
            return out
        for r in rows:
            if table in ID_REF_TABLES:
                out.append({'value': r['id'], 'label': _display(table, r), 'raw': dict(r)})
            else:
                col = REF_VALUE_COL.get(table, 'name')
                if table == 'md_failure_mode':
                    col = 'mode'
                val = r[col] if col in r.keys() else r['id']
                out.append({'value': val, 'label': _display(table, r), 'raw': dict(r)})
        return out
    finally:
        conn.close()


def _ref_text_map(conn, table):
    if table == '__dept':
        return {}          # 虚拟部门表：值即文本，显示原值
    if table in INSPECT_REF:
        m2 = db.MODULES[INSPECT_REF[table]]
        rows = conn.execute('SELECT code, material_name FROM %s' % m2['table']).fetchall()
        return {r['code']: ('%s ｜ %s' % (r['code'], r['material_name'] or '')).rstrip(' ｜')
                for r in rows if r['code']}
    rows = conn.execute("SELECT * FROM %s" % table).fetchall()
    m = {}
    for r in rows:
        if table in ID_REF_TABLES:
            m[str(r['id'])] = _display(table, r)
            m[str(r['id']) + '.0'] = _display(table, r)
        else:
            col = 'mode' if table == 'md_failure_mode' else REF_VALUE_COL.get(table, 'name')
            if col in r.keys() and r[col] is not None:
                m[str(r[col])] = _display(table, r)
    return m


def _decorate(conn, module, d):
    """给行补充 ref 文本、8D 超期标记、RPN 等派生显示字段。"""
    m = db.MODULES[module]
    for f in m['fields']:
        if f['t'] == 'ref' and f['ref']:
            mp = _REF_CACHE.setdefault(f['ref'], _ref_text_map(conn, f['ref']))
            v = d.get(f['n'])
            d[f['n'] + '__text'] = mp.get(str(v), '' if v in (None, '') else str(v))
    if m['kind'] == 'fmea':
        d['rpn'] = (rules.num(d.get('severity_s')) or 0) * (rules.num(d.get('occurrence_o')) or 0) * (rules.num(d.get('detection_d')) or 0)
        d['rpn'] = int(d['rpn'])
    if m['kind'] == 'd8':
        d['_overdue'] = rules.d8_overdue(d)
        st_code, st_days, st_late = rules.d8_stage_info(d)
        d['_stage'] = st_code
        d['_days'] = st_days
        d['_late'] = st_late
    return d


_REF_CACHE = {}


def clear_ref_cache():
    _REF_CACHE.clear()


# ---------------------------------------------------------------- 列表
def list_rows(module, page=1, size=20, q='', status='', date_from='', date_to='',
              sort='', direction='desc', extra=None, result='', conds=None, logic='and'):
    m = db.MODULES[module]
    table = m['table']
    conn = db.get_conn()
    try:
        where = ['COALESCE(is_deleted,0)=0']
        args = []
        if status:
            parts = [s for s in status.split('|') if s]
            if parts:
                where.append('status IN (%s)' % ','.join(['?'] * len(parts)))
                args += parts
        if result:
            where.append('result=?')
            args.append(result)
        if q:
            cols = m.get('search') or ['code']
            where.append('(' + ' OR '.join(['%s LIKE ?' % c for c in cols]) + ')')
            args += ['%' + q + '%'] * len(cols)
        dfield = 'inspect_date' if m['kind'] == 'inspect' else (
            'found_time' if module == 'feedback' else (
                'complaint_time' if module == 'd8' else 'created_at'))
        if date_from:
            where.append('substr(%s,1,10) >= ?' % dfield)
            args.append(date_from)
        if date_to:
            where.append('substr(%s,1,10) <= ?' % dfield)
            args.append(date_to)
        # 筛选器条件（白名单：字段必须在本模块元数据内，运算符固定四种，值全参数化）
        _OPS = ('eq', 'like', 'in', 'range')
        _valid_f = set(f['n'] for f in m['fields']) | {'status', 'result', 'created_at', 'updated_at'}
        cond_sql = []
        cond_args = []
        for c in (conds or []):
            if not isinstance(c, dict):
                continue
            f, op, v = c.get('f'), c.get('op'), c.get('v')
            if f not in _valid_f or op not in _OPS or v in (None, '', []):
                continue
            if op == 'eq':
                cond_sql.append('%s=?' % f)
                cond_args.append(v)
            elif op == 'like':
                cond_sql.append('%s LIKE ?' % f)
                cond_args.append('%' + str(v) + '%')
            elif op == 'in':
                vs = [x for x in (v if isinstance(v, list) else [v]) if x not in ('', None)]
                if vs:
                    cond_sql.append('%s IN (%s)' % (f, ','.join('?' * len(vs))))
                    cond_args += vs
            elif op == 'range':
                vs = v if isinstance(v, list) else ['', '']
                if len(vs) == 2 and vs[0] not in ('', None) and vs[1] not in ('', None):
                    cond_sql.append('(%s >= ? AND %s <= ?)' % (f, f))
                    cond_args += [vs[0], vs[1]]
                elif len(vs) == 2 and vs[0] not in ('', None):
                    cond_sql.append('%s >= ?' % f)
                    cond_args.append(vs[0])
                elif len(vs) == 2 and vs[1] not in ('', None):
                    cond_sql.append('%s <= ?' % f)
                    cond_args.append(vs[1])
        if cond_sql:
            joiner = ' OR ' if str(logic).lower() == 'or' else ' AND '
            where.append('(' + joiner.join(cond_sql) + ')')
            args += cond_args
        for k, v in (extra or {}).items():
            if v:
                where.append('%s=?' % k)
                args.append(v)
        wsql = ' WHERE ' + ' AND '.join(where)
        total = conn.execute('SELECT COUNT(*) c FROM %s%s' % (table, wsql), args).fetchone()['c']
        size = max(1, min(int(size or 20), 200))
        pages = max(1, (total + size - 1) // size)
        page = max(1, min(int(page or 1), pages))
        ob = ''
        if sort:
            valid = [f['n'] for f in m['fields']] + ['id', 'created_at', 'updated_at']
            if sort in valid:
                ob = ' ORDER BY %s %s' % (sort, 'ASC' if str(direction).lower() == 'asc' else 'DESC')
        if not ob:
            ob = ' ORDER BY id DESC'
        rows = conn.execute('SELECT * FROM %s%s%s LIMIT ? OFFSET ?' % (table, wsql, ob),
                            args + [size, (page - 1) * size]).fetchall()
        items = []
        for r in rows:
            d = dict(r)
            items.append(_decorate(conn, module, d))
        counts = {}
        for r in conn.execute('SELECT status, COUNT(*) c FROM %s%s GROUP BY status' % (table, wsql), args):
            counts[r['status'] or ''] = r['c']
        rcounts = {}
        if m['kind'] == 'inspect':
            for r in conn.execute('SELECT result, COUNT(*) c FROM %s%s GROUP BY result' % (table, wsql), args):
                rcounts[r['result'] or ''] = r['c']
        return {'items': items, 'total': total, 'page': page, 'pages': pages, 'size': size,
                'status_counts': counts, 'result_counts': rcounts}
    finally:
        conn.close()


def inspect_fill(module, code):
    """关联检验单号 → 带出基本信息（不良处理单自动填充用）。"""
    m = db.MODULES.get(module) or {}
    if not m or not code:
        return {}
    conn = db.get_conn()
    try:
        r = conn.execute('SELECT * FROM %s WHERE code=? AND COALESCE(is_deleted,0)=0' % m['table'],
                         (code,)).fetchone()
        if not r:
            return {}
        keys = ('material_code', 'material_name', 'spec', 'unit', 'batch_no', 'supplier',
                'workshop', 'team', 'process_name', 'customer', 'report_qty', 'defect_qty',
                'inspect_method', 'biz_type', 'apply_date', 'inspector')
        return {k: (r[k] if r[k] is not None else '') for k in keys if k in r.keys()}
    finally:
        conn.close()


def get_row(module, rid):
    m = db.MODULES[module]
    conn = db.get_conn()
    try:
        r = conn.execute('SELECT * FROM %s WHERE id=?' % m['table'], (rid,)).fetchone()
        if not r:
            return None
        d = dict(r)
        ch = m.get('child')
        if ch:
            if ch['table'] == 'ins_item':
                rows = conn.execute('SELECT * FROM ins_item WHERE parent_type=? AND parent_id=? '
                                    'ORDER BY seq, id', (ch['parent_type'], rid)).fetchall()
            elif ch['table'] == 'ncr_detail':
                rows = conn.execute('SELECT * FROM ncr_detail WHERE ncr_type=? AND ncr_id=? '
                                    'ORDER BY seq, id', (ch['parent_type'], rid)).fetchall()
            else:
                rows = conn.execute('SELECT * FROM %s WHERE %s=? ORDER BY seq, id' % (ch['table'], ch['fk']),
                                    (rid,)).fetchall()
            d['_items'] = [dict(x) for x in rows]
        else:
            d['_items'] = []
        atts = conn.execute('SELECT * FROM sys_attachment WHERE biz_type=? AND biz_id=? ORDER BY id',
                            (module, rid)).fetchall()
        d['_attachments'] = [dict(a) for a in atts]
        return _decorate(conn, module, d)
    finally:
        conn.close()


# ---------------------------------------------------------------- 保存
def _prepare_values(module, data, existing=None):
    m = db.MODULES[module]
    out = {}
    for f in m['fields']:
        n = f['n']
        if n in data:
            v = data[n]
            if isinstance(v, (list, dict)):
                v = json.dumps(v, ensure_ascii=False)
            if isinstance(v, str):
                v = v.strip()
            out[n] = v
    if data.get('status'):
        out['status'] = data['status']
    return out


def _compute_children(module, items):
    m = db.MODULES[module]
    if m['kind'] != 'inspect':
        return items, None
    out = []
    for i, it in enumerate(items):
        it = dict(it)
        it['seq'] = i + 1
        j = rules.judge_item(it.get('method'), it.get('measured_value'),
                             it.get('lower_limit'), it.get('upper_limit'))
        if it.get('judge') and it.get('judge') != j and it.get('judge') in ('合格', '不合格'):
            j = it.get('judge')
        if it.get('method') == '定性':
            j = it.get('judge') or '不判定'
        it['judge'] = j
        if it.get('defect_qty') in ('', None):
            it['defect_qty'] = 1 if j == '不合格' else 0
        out.append(it)
    return out, rules.sum_defect(out)


def save_row(module, data, rid=None):
    m = db.MODULES[module]
    table = m['table']
    conn = db.get_conn()
    try:
        is_new = not rid
        before = None
        if rid:
            r = conn.execute('SELECT * FROM %s WHERE id=?' % table, (rid,)).fetchone()
            if not r:
                raise rules.RuleError('记录不存在或已被删除')
            before = dict(r)
        # 增补 B4：业务类型驱动隐藏字段，服务端兜底清空（防手改请求绕过前端）
        if module in db.BIZ_HIDE:
            _bt = data.get('biz_type') or (before or {}).get('biz_type') or ''
            for _fn in db.BIZ_HIDE[module].get(_bt, []):
                data[_fn] = ''

        vals = _prepare_values(module, data)

        items = data.get('_items') or []
        if m.get('child') and (is_new or '_items' in data):
            items, bad = _compute_children(module, items)
            if m['kind'] == 'inspect':
                locked = (vals.get('defect_qty_lock') or (before or {}).get('defect_qty_lock')) == '是'
                if not locked and bad is not None:
                    vals['defect_qty'] = bad
                if not vals.get('result') and items:
                    vals['result'] = '不合格' if (rules.num(vals.get('defect_qty')) or 0) > 0 else '合格'
        mv = dict(before or {})
        mv.update(vals)
        if m['kind'] == 'inspect':
            vals['ok_qty'] = rules.calc_ok_qty(mv.get('sample_qty'), mv.get('defect_qty'))
            vals['defect_rate'] = rules.calc_defect_rate(mv.get('defect_qty'), mv.get('sample_qty'))
        if m['kind'] == 'fmea':
            vals['rpn'] = int((rules.num(mv.get('severity_s')) or 0) *
                              (rules.num(mv.get('occurrence_o')) or 0) *
                              (rules.num(mv.get('detection_d')) or 0))

        now = db.now_str()
        if is_new:
            vals.setdefault('status', '草稿')
            if 'status' not in vals or not vals['status']:
                vals['status'] = '草稿'
            vals['created_at'] = now
            vals['updated_at'] = now
            vals['created_by'] = USER
            vals['updated_by'] = USER
            if not vals.get('code'):
                vals['code'] = rules.next_code(conn, m['prefix'])
            cols = list(vals.keys())
            sql = 'INSERT INTO %s(%s) VALUES(%s)' % (table, ','.join(cols), ','.join(['?'] * len(cols)))
            cur = conn.execute(sql, [vals[c] for c in cols])
            rid = cur.lastrowid
        else:
            vals.pop('code', None)
            vals['updated_at'] = now
            vals['updated_by'] = USER
            if vals:
                cols = list(vals.keys())
                sql = 'UPDATE %s SET %s WHERE id=?' % (table, ','.join(['%s=?' % c for c in cols]))
                conn.execute(sql, [vals[c] for c in cols] + [rid])

        ch = m.get('child')
        if ch and '_items' in data:
            if ch['table'] == 'ins_item':
                conn.execute('DELETE FROM ins_item WHERE parent_type=? AND parent_id=?',
                             (ch['parent_type'], rid))
            elif ch['table'] == 'ncr_detail':
                conn.execute('DELETE FROM ncr_detail WHERE ncr_type=? AND ncr_id=?',
                             (ch['parent_type'], rid))
            else:
                conn.execute('DELETE FROM %s WHERE %s=?' % (ch['table'], ch['fk']), (rid,))
            for i, it in enumerate(items):
                cols = []
                args = []
                if ch['table'] == 'ins_item':
                    base = {'parent_type': ch['parent_type'], 'parent_id': rid}
                elif ch['table'] == 'ncr_detail':
                    base = {'ncr_type': ch['parent_type'], 'ncr_id': rid}
                elif ch['table'] == 'md_inspect_plan_item':
                    base = {'plan_id': rid}
                else:
                    base = {ch['fk']: rid}
                for k, v in base.items():
                    cols.append(k)
                    args.append(v)
                for f in ch['fields']:
                    if f['n'] in it:
                        cols.append(f['n'])
                        args.append(it[f['n']] if it[f['n']] != '' else None)
                conn.execute('INSERT INTO %s(%s) VALUES(%s)' % (
                    ch['table'], ','.join(cols), ','.join(['?'] * len(cols))), args)

        after = dict(conn.execute('SELECT * FROM %s WHERE id=?' % table, (rid,)).fetchone())
        _relink_attachments(conn, module, rid, after)
        # 增补 A4：保存即流转（责任部门 → 该部门待办），与落库同一事务
        rules.route_on_save(conn, module, after)
        conn.commit()
        db.log_op(table, rid, 'create' if is_new else 'update',
                  json.dumps(before, ensure_ascii=False, default=str) if before else '',
                  json.dumps(after, ensure_ascii=False, default=str))
        _REF_CACHE.clear()
        return rid
    finally:
        conn.close()


def delete_row(module, rid, hard=False):
    m = db.MODULES[module]
    conn = db.get_conn()
    try:
        r = conn.execute('SELECT * FROM %s WHERE id=?' % m['table'], (rid,)).fetchone()
        if not r:
            raise rules.RuleError('记录不存在')
        st = r['status']
        if st and st not in ('草稿', '已驳回', '不属实') and m['kind'] != 'fmea':
            raise rules.RuleError('当前状态为「%s」，不允许删除，请先关闭或走完流程' % st)
        conn.execute('UPDATE %s SET is_deleted=1, updated_at=?, updated_by=? WHERE id=?' % m['table'],
                     (db.now_str(), USER, rid))
        conn.commit()
        db.log_op(m['table'], rid, 'delete', json.dumps(dict(r), ensure_ascii=False, default=str), '')
        return True
    finally:
        conn.close()


# ---------------------------------------------------------------- 状态流转
def apply_action(module, rid, action, payload=None):
    payload = payload or {}
    m = db.MODULES[module]
    kind = m['kind']
    table = m['table']
    conn = db.get_conn()
    try:
        r = conn.execute('SELECT * FROM %s WHERE id=?' % table, (rid,)).fetchone()
        if not r:
            raise rules.RuleError('记录不存在')
        row = dict(r)
        cur_status = row.get('status') or '草稿'

        if kind == 'd8':
            return _d8_action(module, rid, row, action, payload, conn)

        nxt = rules.NEXT_STATUS.get(kind, {}).get(action)
        if not nxt:
            raise rules.RuleError('不支持的操作：%s' % action)

        extra = {'updated_at': db.now_str(), 'updated_by': USER}
        msg = ''

        if kind == 'inspect':
            if action in ('submit',):
                items = conn.execute('SELECT * FROM ins_item WHERE parent_type=? AND parent_id=?',
                                     (module, rid)).fetchall()
                if not items:
                    raise rules.RuleError('请先填写至少 1 行检验项目明细')
                data = dict(row)
                errs = rules.validate(module, data)
                if errs:
                    raise rules.RuleError('；'.join(errs))
                extra['result'] = row.get('result') or '合格'
                if (row.get('defect_qty_lock') or '否') != '是':
                    its = [dict(x) for x in items]
                    total = rules.sum_defect(its)
                    extra['defect_qty'] = total
                    extra['ok_qty'] = rules.calc_ok_qty(row.get('sample_qty'), total)
                    extra['defect_rate'] = rules.calc_defect_rate(total, row.get('sample_qty'))
                    if (total or 0) > 0:
                        extra['result'] = '不合格' if (row.get('result') or '合格') != '让步接收' else '让步接收'
            if action == 'approve':
                extra['approver'] = payload.get('approver') or USER
                extra['approve_date'] = payload.get('approve_date') or db.today_str()
                extra['approve_opinion'] = payload.get('approve_opinion', '')
            if action == 'reject':
                extra['approve_opinion'] = payload.get('approve_opinion', '驳回')
            if action == 'close':
                pass

        if kind == 'ncr':
            if action in ('close',):
                if not (row.get('disposal') or '').strip():
                    raise rules.RuleError('关闭前必须填写「处理方式」')
                if not (row.get('handle_opinion') or '').strip():
                    raise rules.RuleError('关闭前必须填写「处理意见」')
                extra['handle_date'] = row.get('handle_date') or db.today_str()
            if action == 'mrp' and (row.get('need_mrp') or '否') != '是':
                raise rules.RuleError('该处理单未勾选「需要 MRP 评审」，无需走 MRP 节点')
            if action == 'approve' and (row.get('need_mrp') or '否') == '是' and cur_status == '待审批':
                raise rules.RuleError('该处理单需要 MRP 评审，请先执行「提交MRP评审」')
            if action == 'mrp_done':
                op = (payload.get('mrp_opinion') or row.get('mrp_opinion') or '').strip()
                if not op:
                    raise rules.RuleError('MRP 评审意见为必填项')
                extra['mrp_opinion'] = op

        if kind == 'improve':
            if action == 'verify':
                extra['done_date'] = row.get('done_date') or db.today_str()
            if action == 'verify_ok':
                extra['verify_result'] = '有效'
                extra['verify_date'] = payload.get('verify_date') or db.today_str()
                extra['verify_opinion'] = payload.get('verify_opinion', '')
                extra['verifier'] = payload.get('verifier') or USER
                if not (row.get('long_action') or '').strip():
                    raise rules.RuleError('验证有效前必须填写「长期措施」')
            if action == 'verify_no':
                extra['verify_result'] = '无效'
                extra['verify_opinion'] = payload.get('verify_opinion', '验证无效，退回整改')
                extra['verify_date'] = db.today_str()

        if kind == 'feedback':
            if action in ('confirm_true', 'confirm_false'):
                extra['confirm_opinion'] = payload.get('confirm_opinion', '')
            if action == 'confirm_true':
                extra['is_valid'] = '属实'
            if action == 'confirm_false':
                extra['is_valid'] = '不属实'

        extra['status'] = nxt
        cols = list(extra.keys())
        conn.execute('UPDATE %s SET %s WHERE id=?' % (table, ','.join(['%s=?' % c for c in cols])),
                     [extra[c] for c in cols] + [rid])

        # ---- 联动
        if kind == 'inspect' and action == 'submit':
            res = extra.get('result') or row.get('result')
            if res == '不合格' and db.get_setting('auto_link', '1') == '1' and not row.get('ncr_code'):
                nm = m['ncr_module']
                merged = dict(row)
                merged.update(extra)
                payload_data = rules.build_ncr_from_inspect(module, merged)
                new_id = _insert_simple(conn, nm, payload_data)
                ncode = conn.execute('SELECT code FROM %s WHERE id=?' % db.MODULES[nm]['table'],
                                     (new_id,)).fetchone()['code']
                conn.execute('UPDATE %s SET ncr_code=? WHERE id=?' % table, (ncode, rid))
                msg = '已自动生成不良处理单 %s' % ncode

        if kind == 'feedback' and action == 'confirm_true':
            new_id = _insert_simple(conn, 'improve', rules.build_improve_from_feedback(row))
            icode = conn.execute('SELECT code FROM qi_improve WHERE id=?', (new_id,)).fetchone()['code']
            conn.execute('UPDATE qr_feedback SET improve_code=? WHERE id=?', (icode, rid))
            # 增补 A4：改善单继承同部门归属；原反馈待办结束
            _imp = dict(conn.execute('SELECT * FROM qi_improve WHERE id=?', (new_id,)).fetchone())
            if not (_imp.get('dept') or '').strip():
                _imp['dept'] = row.get('dept') or ''
                if not _imp['dept']:
                    a = conn.execute("SELECT dept FROM sys_assign WHERE module='feedback' AND row_id=? "
                                     "AND state='pending'", (rid,)).fetchone()
                    if a:
                        _imp['dept'] = a['dept'] or ''
                conn.execute('UPDATE qi_improve SET dept=? WHERE id=?', (_imp['dept'], new_id))
            rules.route_on_save(conn, 'improve', _imp,
                                priority=db.SEVERITY_PRIORITY.get(row.get('severity') or '', 3))
            conn.execute("UPDATE sys_assign SET state='done', done_at=? "
                         "WHERE module='feedback' AND row_id=? AND state='pending'",
                         (db.now_str(), rid))
            msg = '已生成质量问题改善单 %s' % icode

        if kind == 'ncr' and action == 'close':
            ins_mod = m.get('inspect_module')
            if ins_mod and row.get('inspect_code'):
                ins = conn.execute('SELECT id, defect_desc FROM %s WHERE code=?' % db.MODULES[ins_mod]['table'],
                                   (row['inspect_code'],)).fetchone()
                if ins:
                    note = ('；处理单%s：%s（%s）' % (row['code'], row.get('result_note') or row.get('handle_opinion') or '',
                                                  row.get('disposal') or ''))
                    desc = (ins['defect_desc'] or '').strip()
                    desc = (desc + note) if desc else note.lstrip('；')
                    conn.execute('UPDATE %s SET ncr_code=?, defect_desc=?, updated_at=? WHERE id=?'
                                 % db.MODULES[ins_mod]['table'],
                                 (row['code'], desc[:2000], db.now_str(), ins['id']))
                    msg = '已回写检验单 %s 的处理结果' % row['inspect_code']

        # 增补 A4：动作驱动归属变化（结单→done；退回→回上一手部门）
        if action in ('close', 'confirm_false'):
            conn.execute("UPDATE sys_assign SET state='done', done_at=? "
                         "WHERE module=? AND row_id=? AND state='pending'",
                         (db.now_str(), module, rid))
        elif action in ('reject', 'verify_no') and module in db.ROUTE_MODULES:
            _a = conn.execute('SELECT * FROM sys_assign WHERE module=? AND row_id=?',
                              (module, rid)).fetchone()
            if _a and _a['from_dept']:
                conn.execute("UPDATE sys_assign SET dept=?, state='pending', updated_at=? WHERE id=?",
                             (_a['from_dept'], db.now_str(), _a['id']))
                # 单据责任部门同步回上一手，否则界面与待办不一致、下次保存又把归属抢回去
                if module in db.ROUTE_MODULES:
                    conn.execute('UPDATE %s SET dept=? WHERE id=?' % table, (_a['from_dept'], rid))
                db.log_op(table, rid, 'route', _a['dept'] or '', _a['from_dept'], conn=conn)

        conn.commit()
        db.log_op(table, rid, 'approve' if action in ('approve', 'confirm_true', 'verify_ok', 'close') else 'update',
                  json.dumps(row, ensure_ascii=False, default=str),
                  json.dumps(dict(conn.execute('SELECT * FROM %s WHERE id=?' % table, (rid,)).fetchone()),
                             ensure_ascii=False, default=str))
        _REF_CACHE.clear()
        return {'status': nxt, 'msg': msg}
    finally:
        conn.close()


def _insert_simple(conn, module, data):
    """在同一事务内插入一条单据（不含子表），用于自动联动。"""
    m = db.MODULES[module]
    vals = {}
    for f in m['fields']:
        if f['n'] in data:
            vals[f['n']] = data[f['n']]
    now = db.now_str()
    vals['code'] = rules.next_code(conn, m['prefix'])
    vals['status'] = data.get('status') or '草稿'
    vals['created_at'] = now
    vals['updated_at'] = now
    vals['created_by'] = USER
    vals['updated_by'] = USER
    cols = list(vals.keys())
    cur = conn.execute('INSERT INTO %s(%s) VALUES(%s)' % (
        m['table'], ','.join(cols), ','.join(['?'] * len(cols))), [vals[c] for c in cols])
    db.log_op(m['table'], cur.lastrowid, 'create', '', json.dumps(vals, ensure_ascii=False, default=str), conn=conn)
    return cur.lastrowid


def _d8_action(module, rid, row, action, payload, conn):
    lst = db.D8_STATUS_LIST
    cur = row.get('status') or lst[0]
    if cur not in lst:
        cur = lst[0]
    i = lst.index(cur)
    extra = {'updated_at': db.now_str(), 'updated_by': USER}
    if action == 'd8_advance':
        if i >= len(lst) - 1:
            raise rules.RuleError('已到 D8 结案阶段，无法继续推进')
        target = lst[i + 1]
        if target == '结案(D8)' and not (row.get('d8_lessons') or '').strip():
            raise rules.RuleError('结案前必须填写 D8「经验教训」')
        extra['status'] = target
        src = lst[i]
        step = src[src.find('(') + 1:src.find(')')].lower() if '(' in src else src[:2].lower()
        extra[step + '_done_time'] = row.get(step + '_done_time') or db.now_str()
        msg = '已推进至 %s' % target
    elif action == 'd8_back':
        if i <= 0:
            raise rules.RuleError('已是第一阶段，无法退回')
        target = lst[i - 1]
        extra['status'] = target
        msg = '已退回至 %s' % target
    else:
        raise rules.RuleError('不支持的 8D 操作')
    cols = list(extra.keys())
    conn.execute('UPDATE d8_complaint SET %s WHERE id=?' % ','.join(['%s=?' % c for c in cols]),
                 [extra[c] for c in cols] + [rid])
    try:
        conn.execute('''INSERT INTO d8_step_log(d8_id, step, step_name, form_status, to_status,
                        action, operator, note, created_at) VALUES(?,?,?,?,?,?,?,?,?)''',
                     (rid, target[target.find('(') + 1:target.find(')')] if '(' in target else '',
                      target, cur, target, action, USER, '', db.now_str()))
    except Exception:
        pass
    conn.commit()
    db.log_op('d8_complaint', rid, 'update', json.dumps(row, ensure_ascii=False, default=str),
              json.dumps(extra, ensure_ascii=False, default=str))
    return {'status': extra['status'], 'msg': msg}


# ---------------------------------------------------------------- 基础数据
def product_info(key):
    """按产品编码 / 名称 / 规格 / 灵天型号 / 客户型号查产品档案，供模板自动带出。"""
    key = (key or '').strip()
    if not key:
        return None
    conn = db.get_conn()
    try:
        base = ("SELECT * FROM md_product WHERE COALESCE(is_deleted,0)=0 "
                "AND (status='启用' OR status IS NULL OR status='') ")
        exact = conn.execute(base + "AND (code=? OR name=? OR spec=? OR lingtian_model=? OR customer_model=?) "
                            "ORDER BY CASE WHEN code=? THEN 0 WHEN lingtian_model=? THEN 1 ELSE 2 END LIMIT 1",
                            (key, key, key, key, key, key, key)).fetchone()
        if exact:
            return dict(exact)
        like = '%' + key + '%'
        row = conn.execute(base + "AND (code LIKE ? OR name LIKE ? OR spec LIKE ? OR lingtian_model LIKE ? OR customer_model LIKE ?) "
                            "ORDER BY id LIMIT 1",
                            (like, like, like, like, like)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_master(table, q='', status='', page=1, size=50):
    m = db.MASTER_MODULES[table]
    conn = db.get_conn()
    try:
        where = ['COALESCE(is_deleted,0)=0']
        args = []
        if status:
            where.append('status=?')
            args.append(status)
        if q:
            cols = m.get('search') or ['id']
            where.append('(' + ' OR '.join(['%s LIKE ?' % c for c in cols]) + ')')
            args += ['%' + q + '%'] * len(cols)
        w = ' WHERE ' + ' AND '.join(where)
        total = conn.execute('SELECT COUNT(*) c FROM %s%s' % (table, w), args).fetchone()['c']
        size = max(1, min(int(size or 50), 500))
        pages = max(1, (total + size - 1) // size)
        page = max(1, min(int(page or 1), pages))
        rows = conn.execute('SELECT * FROM %s%s ORDER BY id DESC LIMIT ? OFFSET ?' % (table, w),
                            args + [size, (page - 1) * size]).fetchall()
        return {'items': [dict(r) for r in rows], 'total': total, 'page': page,
                'pages': pages, 'size': size}
    finally:
        conn.close()


def save_master(table, data, rid=None):
    m = db.MASTER_MODULES[table]
    conn = db.get_conn()
    try:
        vals = {}
        base = {}
        if rid:
            cur = conn.execute('SELECT * FROM %s WHERE id=?' % table, (rid,)).fetchone()
            if not cur:
                raise rules.RuleError('记录不存在或已被删除')
            base = dict(cur)
        for f in m['fields']:
            if f['n'] in data:
                v = data[f['n']]
                vals[f['n']] = v.strip() if isinstance(v, str) else v
        merged = dict(base)
        for f in m['fields']:
            if f['d'] is not None and not merged.get(f['n']):
                merged[f['n']] = f['d']
            if f['n'] == 'status' and not merged.get('status'):
                merged['status'] = db.STATUS_ON
        merged.update(vals)
        for f in m['fields']:
            if f['r'] and (merged.get(f['n']) in (None, '')):
                raise rules.RuleError('「%s」为必填项' % f['l'])
        if m.get('uniq'):
            uq = merged.get(m['uniq'])
            if uq:
                sql = 'SELECT id FROM %s WHERE %s=? AND COALESCE(is_deleted,0)=0' % (table, m['uniq'])
                args = [uq]
                if rid:
                    sql += ' AND id<>?'
                    args.append(rid)
                if conn.execute(sql, args).fetchone():
                    _lbl = next((f['l'] for f in m['fields'] if f['n'] == m['uniq']), m['uniq'])
                    raise rules.RuleError('「%s」已存在，不能重复' % _lbl)
        for f in m['fields']:
            if f['n'] not in vals and merged.get(f['n']) not in (None, ''):
                if f['d'] is not None or f['n'] == 'status':
                    vals[f['n']] = merged[f['n']]
        now = db.now_str()
        if rid:
            vals['updated_at'] = now
            vals['updated_by'] = USER
            cols = list(vals.keys())
            conn.execute('UPDATE %s SET %s WHERE id=?' % (table, ','.join(['%s=?' % c for c in cols])),
                         [vals[c] for c in cols] + [rid])
        else:
            vals.setdefault('status', db.STATUS_ON)
            vals['created_at'] = now
            vals['updated_at'] = now
            vals['created_by'] = USER
            vals['updated_by'] = USER
            cols = list(vals.keys())
            cur = conn.execute('INSERT INTO %s(%s) VALUES(%s)' % (
                table, ','.join(cols), ','.join(['?'] * len(cols))), [vals[c] for c in cols])
            rid = cur.lastrowid
        # 质检方案子表
        if table == 'md_inspect_plan' and '_items' in data:
            conn.execute('DELETE FROM md_inspect_plan_item WHERE plan_id=?', (rid,))
            for i, it in enumerate(data['_items'] or []):
                conn.execute('INSERT INTO md_inspect_plan_item(plan_id, seq, item_id) VALUES(?,?,?)',
                             (rid, i + 1, it.get('item_id')))
        conn.commit()
        db.log_op(table, rid, 'update' if data.get('_is_edit') else 'create',
                  '', json.dumps(vals, ensure_ascii=False, default=str))
        _REF_CACHE.clear()
        return rid
    finally:
        conn.close()


def master_refs(table, rid):
    """找出引用某条基础数据的业务记录，返回 [(中文表名, 单号)]。"""
    conn = db.get_conn()
    try:
        row = conn.execute('SELECT * FROM %s WHERE id=?' % table, (rid,)).fetchone()
        if not row:
            return []
        row = dict(row)
        if table in ID_REF_TABLES:
            key = row['id']
        elif table == 'md_failure_mode':
            key = row['mode']
        else:
            key = row.get(REF_VALUE_COL.get(table, 'name'))
        used = []
        # 业务表
        for mod, m in db.MODULES.items():
            for f in m['fields']:
                if f.get('ref') != table:
                    continue
                if table == 'md_failure_mode' and f['n'] == 'failure_category':
                    k = row['category']
                else:
                    k = key
                c = conn.execute("SELECT COUNT(*) c FROM %s WHERE %s=? AND COALESCE(is_deleted,0)=0"
                                 % (m['table'], f['n']), (k,)).fetchone()['c']
                if c:
                    used.append((m['label'], c))
        # 子表
        if table == 'md_inspect_item':
            c = conn.execute('SELECT COUNT(*) c FROM ins_item WHERE item_id=?', (rid,)).fetchone()['c']
            if c:
                used.append(('检验项目明细', c))
            c = conn.execute('SELECT COUNT(*) c FROM md_inspect_plan_item WHERE item_id=?', (rid,)).fetchone()['c']
            if c:
                used.append(('质检方案明细', c))
        if table == 'md_inspect_plan':
            c = conn.execute('SELECT COUNT(*) c FROM ins_item WHERE 0').fetchone()['c']
        if table == 'md_sampling_std':
            c = conn.execute("""SELECT COUNT(*) c FROM (
                SELECT sampling_std_id FROM ins_iqc UNION ALL SELECT sampling_std_id FROM ins_pqc
                UNION ALL SELECT sampling_std_id FROM ins_fqc UNION ALL SELECT sampling_std_id FROM ins_oqc
                UNION ALL SELECT sampling_std_id FROM ins_stock) WHERE sampling_std_id=?""", (rid,)).fetchone()['c']
            if c:
                used.append(('检验单', c))
        # 基础数据之间
        for mt, mm in db.MASTER_MODULES.items():
            for f in mm['fields']:
                if f.get('ref') != table:
                    continue
                c = conn.execute('SELECT COUNT(*) c FROM %s WHERE %s=? AND COALESCE(is_deleted,0)=0'
                                 % (mt, f['n']), (key,)).fetchone()['c']
                if c:
                    used.append((mm['label'], c))
        return used
    finally:
        conn.close()


def delete_master(table, rid):
    used = master_refs(table, rid)
    if used:
        names = '、'.join(['%s(%d条)' % (a, b) for a, b in used])
        raise rules.RuleError('该记录已被引用：%s，不能删除。请改为「停用」。' % names)
    conn = db.get_conn()
    try:
        conn.execute('UPDATE %s SET is_deleted=1, updated_at=? WHERE id=?' % table, (db.now_str(), rid))
        conn.commit()
        db.log_op(table, rid, 'delete', '', '')
        _REF_CACHE.clear()
        return True
    finally:
        conn.close()


# ---------------------------------------------------------------- 附件
def _relink_attachments(conn, module, rid, row):
    """新建单据时先上传的附件 biz_id=0，保存后回挂到这张单，详情抽屉才看得到。"""
    for f in db.MODULES[module]['fields']:
        if f['t'] != 'attach':
            continue
        raw = row.get(f['n'])
        if not raw:
            continue
        try:
            lst = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            continue
        if not isinstance(lst, list):
            continue
        for it in lst:
            if not isinstance(it, dict):
                continue
            try:
                aid = int(it.get('id') or 0)
            except (TypeError, ValueError):
                continue
            if aid:
                conn.execute('UPDATE sys_attachment SET biz_type=?, biz_id=? '
                             'WHERE id=? AND COALESCE(biz_id,0)=0', (module, rid, aid))


def add_attachment(biz_type, biz_id, file_name, rel_path, size, mime):
    conn = db.get_conn()
    try:
        cur = conn.execute("""INSERT INTO sys_attachment(biz_type, biz_id, file_name, rel_path, size, mime, uploaded_at)
                              VALUES(?,?,?,?,?,?,?)""",
                           (biz_type, biz_id, file_name, rel_path, size, mime, db.now_str()))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def attach_pending(att_id, biz_type, biz_id):
    conn = db.get_conn()
    try:
        conn.execute('UPDATE sys_attachment SET biz_type=?, biz_id=? WHERE id=?', (biz_type, biz_id, att_id))
        conn.commit()
    finally:
        conn.close()
