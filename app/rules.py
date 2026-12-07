# -*- coding: utf-8 -*-
"""业务规则：编号、状态机、判定、自动联动、AQL 抽样、超期计算。"""
import datetime
import json
import math

import db


class RuleError(Exception):
    """业务校验失败，消息为中文，直接展示给用户。"""
    pass


# ---------------------------------------------------------------- 编号
def next_code(conn, prefix):
    date_key = datetime.date.today().strftime('%y%m%d')
    for _ in range(20):
        row = conn.execute('SELECT seq FROM sys_counter WHERE prefix=? AND date_key=?',
                           (prefix, date_key)).fetchone()
        if row is None:
            try:
                conn.execute('INSERT INTO sys_counter(prefix, date_key, seq) VALUES(?,?,1)',
                             (prefix, date_key))
                return '%s%s%03d' % (prefix, date_key, 1)
            except Exception:
                continue
        else:
            seq = int(row['seq']) + 1
            cur = conn.execute('UPDATE sys_counter SET seq=? WHERE prefix=? AND date_key=? AND seq=?',
                               (seq, prefix, date_key, row['seq']))
            if cur.rowcount == 1:
                return '%s%s%03d' % (prefix, date_key, seq)
    raise RuleError('编号生成失败，请重试')


# ---------------------------------------------------------------- AQL 抽样
def aql_lookup(conn, batch_qty, std_id=None):
    """按批量查抽样标准，返回 (样本量, Ac, Re, AQL, 标准名) 或 None。"""
    try:
        q = float(batch_qty)
    except (TypeError, ValueError):
        return None
    if q <= 0:
        return None
    if std_id:
        row = conn.execute('SELECT * FROM md_sampling_std WHERE id=? AND status=?',
                           (std_id, db.STATUS_ON)).fetchone()
        if row and float(row['batch_min']) <= q <= float(row['batch_max']):
            return {'sample_qty': row['sample_qty'], 'ac': row['ac'], 're': row['re'],
                    'aql': row['aql'], 'std': row['name'], 'std_id': row['id'],
                    'letter': row['letter'] if 'letter' in row.keys() else ''}
    rows = conn.execute("""SELECT * FROM md_sampling_std WHERE status=? AND batch_min<=? AND batch_max>=?
                           ORDER BY batch_min""", (db.STATUS_ON, q, q)).fetchall()
    if not rows:
        return None
    row = rows[0]
    return {'sample_qty': row['sample_qty'], 'ac': row['ac'], 're': row['re'],
            'aql': row['aql'], 'std': row['name'], 'std_id': row['id'],
            'letter': row['letter'] if 'letter' in row.keys() else ''}


# ---------------------------------------------------------------- 判定
def num(v):
    if v is None or v == '':
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def judge_item(method, measured, lower, upper):
    """定量：落在公差区间内合格；定性/无公差：不判定。"""
    if method == '定量':
        m = num(measured)
        lo = num(lower)
        hi = num(upper)
        if m is None:
            return '不判定'
        if lo is not None and m < lo:
            return '不合格'
        if hi is not None and m > hi:
            return '不合格'
        if lo is None and hi is None:
            return '不判定'
        return '合格'
    return '不判定'


def item_defect_qty(it):
    """明细不良数量：未填时，判定不合格记 1，其余记 0。"""
    v = num(it.get('defect_qty'))
    if v is None:
        return 1.0 if it.get('judge') == '不合格' else 0.0
    return v


def sum_defect(items):
    return round(sum(item_defect_qty(x) for x in items), 2)


def calc_ok_qty(sample_qty, defect_qty):
    s = num(sample_qty) or 0
    d = num(defect_qty) or 0
    if s <= 0:
        return None
    return round(max(s - d, 0), 2)


def calc_defect_rate(defect_qty, sample_qty):
    d = num(defect_qty) or 0
    s = num(sample_qty) or 0
    if s <= 0:
        return None
    return round(d / s * 100.0, 2)


# ---------------------------------------------------------------- 校验
INSPECT_REQUIRED = ['biz_type', 'apply_date', 'material_name', 'report_qty',
                    'inspect_method', 'inspector', 'inspect_date']

REQUIRED_EXTRA = {
    'iqc': [('supplier', '供应商')],
    'pqc': [('process_name', '工序名称')],
    'oqc': [('customer', '客户')],
    'fqc': [], 'stock': [],
}


def field_label(module, name):
    m = db.MODULES[module]
    for f in m['fields']:
        if f['n'] == name:
            return f['l']
    return name


def _form_cfg_map(module):
    """P4 表单配置合并：{field: (visible, required)}；无配置返回空。"""
    try:
        conn = db.get_conn()
        try:
            rows = conn.execute('SELECT field, visible, required FROM sys_form_cfg WHERE module=?',
                                (module,)).fetchall()
            return {r['field']: (r['visible'], r['required']) for r in rows}
        finally:
            conn.close()
    except Exception:
        return {}


def validate(module, data, is_submit=True):
    """校验必填、数值、业务约束。返回错误消息列表。
    P4：表单配置优先级高于默认元数据——hidden 字段跳过校验，required 显式覆盖。"""
    m = db.MODULES[module]
    cfg = _form_cfg_map(module)
    errs = []
    tpl_mode = bool(data.get('tpl_key'))
    for f in m['fields']:
        if tpl_mode:
            break             # 模板单由 tpl.validate 按模板表头校验，避免通用字段误拦
        c = cfg.get(f['n'])
        if c is not None:
            if not c[0]:      # 配置为隐藏 → 整体跳过
                continue
            req = bool(c[1])  # 配置显式覆盖必填
        else:
            req = f['r']
        if not req:
            continue
        v = data.get(f['n'])
        if v is None or (isinstance(v, str) and v.strip() == ''):
            errs.append('「%s」为必填项' % f['l'])
    if m['kind'] == 'inspect':
        dq = num(data.get('defect_qty'))
        sq0 = num(data.get('sample_qty'))
        if dq is not None and sq0 and dq > sq0:
            errs.append('「不良数」不能大于样本量')
        rq = num(data.get('report_qty'))
        if rq is not None and rq <= 0:
            errs.append('「报检数量」必须大于 0')
        if data.get('inspect_method') == '抽检':
            sq = num(data.get('sample_qty'))
            if sq is None or sq <= 0:
                errs.append('抽检时「样本量」必须大于 0')
            if rq and sq and sq > rq:
                errs.append('「样本量」不能大于报检数量')
        for k, lbl in REQUIRED_EXTRA.get(module, []):
            if tpl_mode:
                break
            c = cfg.get(k)
            if c is not None and (not c[0] or not c[1]):
                continue          # P4：配置隐藏或关闭必填 → 跳过业务必填
            if not data.get(k):
                errs.append('「%s」为必填项' % lbl)
        if tpl_mode:
            import tpl as tpl_mod
            try:
                errs.extend(tpl_mod.validate(module, data))
            except Exception:
                errs.append('报告模板校验失败，请重新打开单据保存后再提交')
        if data.get('result') == '让步接收' and not (data.get('defect_desc') or '').strip():
            errs.append('判定为让步接收时必须填写「不合格描述」作为理由')
    if m['kind'] == 'ncr':
        if not (data.get('inspect_code') or '').strip():
            errs.append('「关联检验单号」为必填项')
    if m['kind'] == 'd8':
        for k in ('severity', 'customer', 'product_name', 'failure_category', 'failure_mode'):
            if not data.get(k):
                errs.append('「%s」为必填项' % field_label(module, k))
    if m['kind'] == 'fmea':
        for k in ('severity_s', 'occurrence_o', 'detection_d'):
            v = num(data.get(k))
            if v is None or v < 1 or v > 10:
                errs.append('「%s」必须是 1-10 的整数' % field_label(module, k))
    return errs


# ---------------------------------------------------------------- 状态机
ACTIONS = {
    'inspect': {
        '草稿': [('submit', '提交'), ('delete', '删除')],
        '已通过': [('close', '关闭')],
        '已关闭': [],
        # 历史单据兼容
        '待审批': [('close', '关闭')],
        '已驳回': [('submit', '重新提交'), ('delete', '删除')],
    },
    'ncr': {
        '草稿': [('submit', '提交'), ('delete', '删除')],
        '处理中': [('close', '关闭')],
        '已关闭': [],
        # 历史单据兼容
        '待审批': [('close', '关闭')],
        'MRP评审': [('close', '关闭')],
        '已审批': [('close', '关闭')],
    },
    'feedback': {
        '草稿': [('submit', '提交确认'), ('delete', '删除')],
        '待确认': [('confirm_true', '确认属实并转改善'), ('confirm_false', '确认不属实')],
        '已转改善': [('close', '关闭')],
        '不属实': [('close', '关闭')],
        '已关闭': [],
    },
    'improve': {
        '草稿': [('submit', '提交'), ('delete', '删除')],
        '待审批': [('approve', '审批通过'), ('reject', '驳回')],
        '整改中': [('verify', '提交验证')],
        '待验证': [('verify_ok', '验证有效并关闭'), ('verify_no', '验证无效退回整改')],
        '已关闭': [],
    },
    'fmea': {
        '草稿': [('close', '归档'), ('delete', '删除')],
        '已关闭': [],
    },
}


def actions_for(module, status):
    kind = db.MODULES[module]['kind']
    if kind == 'd8':
        return d8_actions(status)
    return ACTIONS.get(kind, {}).get(status or '草稿', [])


def d8_actions(status):
    lst = db.D8_STATUS_LIST
    if status not in lst:
        return [('d8_advance', '进入下一阶段')]
    i = lst.index(status)
    acts = []
    if i < len(lst) - 1:
        acts.append(('d8_advance', '推进到「%s」' % lst[i + 1]))
    if i > 0:
        acts.append(('d8_back', '退回到「%s」' % lst[i - 1]))
    return acts


NEXT_STATUS = {
    'inspect': {'submit': '已通过', 'close': '已关闭'},
    'ncr': {'submit': '处理中', 'close': '已关闭'},
    'feedback': {'submit': '待确认', 'confirm_true': '已转改善', 'confirm_false': '不属实',
                 'close': '已关闭'},
    'improve': {'submit': '待审批', 'approve': '整改中', 'reject': '草稿',
                'verify': '待验证', 'verify_ok': '已关闭', 'verify_no': '整改中'},
}


# ---------------------------------------------------------------- 8D 时效
def d8_overdue(row, settings=None):
    """返回超期节点列表，元素为 (步骤, 中文名)。"""
    s = settings or db.get_settings()

    def hours(k, d):
        try:
            return float(s.get(k, d))
        except (TypeError, ValueError):
            return float(d)

    limits = {'D3': hours('d3_hours', 24), 'D4': hours('d4_hours', 72),
              'D5': hours('d5_days', 7) * 24, 'D8': hours('d8_days', 30) * 24}
    try:
        start = datetime.datetime.strptime((row.get('complaint_time') or '')[:19],
                                           '%Y-%m-%d %H:%M:%S')
    except ValueError:
        return []
    out = []
    now = datetime.datetime.now()
    for step, hours_lim in limits.items():
        done = row.get(step.lower() + '_done_time')
        if done:
            try:
                dt = datetime.datetime.strptime(done[:19], '%Y-%m-%d %H:%M:%S')
            except ValueError:
                continue
            if (dt - start).total_seconds() > hours_lim * 3600:
                out.append(step)
        else:
            if (now - start).total_seconds() > hours_lim * 3600:
                out.append(step)
    return out


def d8_stage_info(row, settings=None):
    """返回 (当前阶段码, 已用天数, 是否超期)。"""
    st = row.get('status') or D8_STATUS_LIST[0]
    code = ''
    if '(' in st and ')' in st:
        code = st[st.find('(') + 1:st.find(')')]
    days = None
    try:
        start = datetime.datetime.strptime((row.get('complaint_time') or '')[:19], '%Y-%m-%d %H:%M:%S')
        end = datetime.datetime.now()
        if row.get('close_date'):
            try:
                end = datetime.datetime.strptime(str(row['close_date'])[:10] + ' 23:59:59',
                                                 '%Y-%m-%d %H:%M:%S')
            except ValueError:
                pass
        days = max((end - start).days, 0)
    except ValueError:
        days = None
    return code, days, bool(d8_overdue(row, settings))


# ---------------------------------------------------------------- 关联查询
def inspect_ncr_module(module):
    return db.MODULES[module].get('ncr_module')


def build_ncr_from_inspect(inspect_module, row):
    """由检验单生成不良处理单的数据字典。"""
    nm = db.MODULES[inspect_module]['ncr_module']
    return {
        'inspect_code': row.get('code'),
        'material_code': row.get('material_code'),
        'material_name': row.get('material_name'),
        'spec': row.get('spec'),
        'batch_no': row.get('batch_no'),
        'defect_qty': row.get('defect_qty') or 0,
        'disposal': '',
        'need_mrp': '否',
        'result_note': '',
        'status': '草稿',
        'supplier': row.get('supplier'),
        'inspector': row.get('inspector'),
        'remark': '由检验单 %s 自动生成' % (row.get('code') or ''),
        '_module': nm,
    }


def build_improve_from_feedback(row):
    return {
        'feedback_code': row.get('code'),
        'problem_summary': (row.get('description') or '')[:500],
        'dept': row.get('dept'),
        'owner': row.get('owner'),
        'due_date': row.get('due_date'),
        'status': '草稿',
        'remark': '由质量反馈单 %s 自动生成' % (row.get('code') or ''),
    }


def build_fmea_from_d8(row):
    return {
        'product_name': row.get('product_name'),
        'process_name': '',
        'failure_mode': row.get('failure_mode'),
        'failure_effect': (row.get('d2_desc') or '')[:500],
        'severity_s': 7, 'occurrence_o': 5, 'detection_d': 5,
        'current_control': (row.get('d5_action') or '')[:500],
        'recommend_action': (row.get('d7_standard_update') or '')[:500],
        'source_d8_code': row.get('code'),
        'status': '草稿',
        'remark': '由 8D 单 %s 结案沉淀生成' % (row.get('code') or ''),
    }


# ---------------------------------------------------------------- 时间工具
def add_hours(s, hours):
    try:
        dt = datetime.datetime.strptime(s[:19], '%Y-%m-%d %H:%M:%S')
    except (TypeError, ValueError):
        return ''
    return (dt + datetime.timedelta(hours=hours)).strftime('%Y-%m-%d %H:%M:%S')


# ---------------------------------------------------------------- 部门流转（增补 A3）
def route_on_save(conn, module, row, priority=None):
    """保存后同步流转归属。有责任部门→写入/更新 assign；无→清理未完结 assign。
    一张单据只留一行（UNIQUE(module,row_id)），历史轨迹走 op_log(action='route')。
    priority：显式指定优先度（如反馈转改善时继承严重程度）；不传则按严重度字段算，
    模块本身没有严重度字段时沿用旧值，避免改善单第二次保存后退回「一般」。"""
    cfg = db.ROUTE_MODULES.get(module)
    if not cfg:
        return None
    dept_f, owner_f, due_f, sev_f = cfg
    dept = (row.get(dept_f) or '').strip()
    rid = row.get('id')
    now = db.now_str()
    # 反馈单界面已隐藏「责任部门」，按车间自动推出所属部门，部门待办照旧可用
    if not dept and module == 'feedback' and (row.get('workshop') or '').strip():
        r2 = conn.execute("SELECT dept FROM md_workshop WHERE workshop=? AND COALESCE(is_deleted,0)=0 "
                          "AND dept IS NOT NULL AND dept<>'' ORDER BY id LIMIT 1",
                          (row['workshop'].strip(),)).fetchone()
        if r2:
            dept = (r2['dept'] or '').strip()
    old = conn.execute('SELECT * FROM sys_assign WHERE module=? AND row_id=?',
                       (module, rid)).fetchone()
    if not dept:
        if old and old['state'] == 'pending':
            conn.execute("UPDATE sys_assign SET state='done', done_at=?, updated_at=? WHERE id=?",
                         (now, now, old['id']))
        return None
    if priority is not None:
        pri = int(priority)
    elif sev_f and row.get(sev_f):
        pri = db.SEVERITY_PRIORITY.get(row.get(sev_f), 3)
    else:
        pri = old['priority'] if old else 3
    from_dept = (old['dept'] or '') if old else ''
    if old:
        conn.execute("""UPDATE sys_assign SET node=?, dept=?, owner=?, priority=?, due_date=?,
                        from_dept=?, state='pending', updated_at=?, done_at=NULL
                        WHERE id=?""",
                     (row.get('status') or '', dept, row.get(owner_f) or '', pri,
                      row.get(due_f) or '',
                      from_dept if dept != (old['dept'] or '') else old['from_dept'],
                      now, old['id']))
    else:
        conn.execute("""INSERT INTO sys_assign(module, row_id, node, dept, owner, priority,
                        due_date, from_dept, state, created_at, updated_at)
                        VALUES(?,?,?,?,?,?,?,'','pending',?,?)""",
                     (module, rid, row.get('status') or '', dept, row.get(owner_f) or '',
                      pri, row.get(due_f) or '', now, now))
    if old is None or dept != (old['dept'] or ''):
        table = (db.MODULES.get(module) or {}).get('table') or ''
        db.log_op(table, rid, 'route', from_dept, dept, conn=conn)
    return dept
