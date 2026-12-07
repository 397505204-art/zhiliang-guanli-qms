# -*- coding: utf-8 -*-
"""看板口径与聚合。所有数字均可下钻到明细，口径见文档 §8。"""
import datetime

import db

INSPECT_MODULES = ['iqc', 'pqc', 'fqc', 'oqc', 'stock']
INSPECT_DASH_LABEL = {
    'iqc': 'IQC来料质量统计', 'pqc': 'IPQC工序质量统计', 'fqc': 'FQC成品质量统计',
    'oqc': 'OQC货品质量统计', 'stock': '库存质量统计',
}


def _q(sql, args=()):
    conn = db.get_conn()
    try:
        return conn.execute(sql, args).fetchall()
    finally:
        conn.close()


def _one(sql, args=()):
    r = _q(sql, args)
    return r[0] if r else None


def pct(a, b):
    try:
        a = float(a or 0)
        b = float(b or 0)
    except (TypeError, ValueError):
        return None
    if b == 0:
        return None
    return round(a / b * 100.0, 2)


def months_back(n, end=None):
    end = end or datetime.date.today()
    out = []
    y, m = end.year, end.month
    for _ in range(n):
        out.append('%04d-%02d' % (y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return list(reversed(out))


def range_months(rng):
    if rng == '6m':
        return months_back(6)
    if rng == '12m':
        return months_back(12)
    if rng == 'year':
        y = datetime.date.today().year
        return ['%04d-%02d' % (y, i) for i in range(1, 13)]
    return []


def month_counts(table, date_field, months, where=''):
    w = 'COALESCE(is_deleted,0)=0' + (' AND ' + where if where else '')
    rows = _q("SELECT substr(%s,1,7) m, COUNT(*) c FROM %s WHERE %s GROUP BY m"
              % (date_field, table, w))
    mp = {r['m']: r['c'] for r in rows}
    return mp


# ---------------------------------------------------------------- 首页
def home():
    d8 = _q("""SELECT severity, status, complaint_time FROM d8_complaint WHERE COALESCE(is_deleted,0)=0""")
    total = len(d8)
    severe = sum(1 for r in d8 if r['severity'] in ('致命', '严重'))
    pending = sum(1 for r in d8 if (r['status'] or '') != '结案(D8)')
    months = months_back(12)
    mc = month_counts('d8_complaint', 'complaint_time', months)
    trend = {'x': months, 'series': [{'name': '客诉数量', 'data': [mc.get(m, 0) for m in months]}]}

    tabs = {}
    for m in INSPECT_MODULES:
        tabs[m] = inspect_summary(m)
    tabs['feedback'] = feedback_summary()
    tabs['d8'] = {
        'kpis': [
            {'label': '客诉数量', 'value': total, 'unit': '单'},
            {'label': '严重问题数量', 'value': severe, 'unit': '单'},
            {'label': '非严重问题数量', 'value': total - severe, 'unit': '单'},
            {'label': '待执行数量', 'value': pending, 'unit': '单'},
        ],
        'trend': trend,
        'tab_label': '客诉反馈',
    }
    recent = [dict(r) for r in _q("""SELECT code, complaint_time, customer, product_name,
                failure_mode, severity, status FROM d8_complaint
                WHERE COALESCE(is_deleted,0)=0 ORDER BY id DESC LIMIT 8""")]
    return {
        'kpi': [
            {'label': '客诉数量', 'value': total, 'unit': '单', 'url': '/list?m=d8'},
            {'label': '严重问题数量', 'value': severe, 'unit': '单', 'url': '/list?m=d8'},
            {'label': '待执行数量', 'value': pending, 'unit': '单', 'url': '/list?m=d8'},
            {'label': '非严重问题数量', 'value': total - severe, 'unit': '单', 'url': '/list?m=d8'},
        ],
        'trend': trend,
        'tabs': tabs,
        'recent': recent,
        'todo': todo_list(),
    }


def todo_list():
    out = []
    for m in INSPECT_MODULES:
        t = db.MODULES[m]['table']
        c = _one("SELECT COUNT(*) c FROM %s WHERE COALESCE(is_deleted,0)=0 AND status='草稿'" % t)['c']
        if c:
            out.append({'label': db.MODULES[m]['label'] + '待提交', 'count': c, 'url': '/list?m=%s&status=草稿' % m})
    for m, st in (('ncr-i', '待处理'), ('ncr-p', '待处理'), ('ncr-f', '待处理'),
                  ('ncr-o', '待处理'), ('ncr-s', '待处理')):
        t = db.MODULES[m]['table']
        c = _one("SELECT COUNT(*) c FROM %s WHERE COALESCE(is_deleted,0)=0 AND status IN ('草稿','处理中')" % t)['c']
        if c:
            out.append({'label': db.MODULES[m]['label'] + '待处理', 'count': c, 'url': '/list?m=%s' % m})
    c = _one("SELECT COUNT(*) c FROM qr_feedback WHERE COALESCE(is_deleted,0)=0 AND status='待确认'")['c']
    if c:
        out.append({'label': '质量问题反馈待确认', 'count': c, 'url': '/list?m=feedback&status=待确认'})
    c = _one("SELECT COUNT(*) c FROM qi_improve WHERE COALESCE(is_deleted,0)=0 AND status IN ('待验证')")['c']
    if c:
        out.append({'label': '质量问题改善待验证', 'count': c, 'url': '/list?m=improve&status=待验证'})
    c = _one("SELECT COUNT(*) c FROM d8_complaint WHERE COALESCE(is_deleted,0)=0 AND status<>'结案(D8)'")['c']
    if c:
        out.append({'label': '8D客诉未结案', 'count': c, 'url': '/list?m=d8'})
    return out


# ---------------------------------------------------------------- 检验类汇总
def inspect_summary(m):
    t = db.MODULES[m]['table']
    r = _one("""SELECT COUNT(*) total,
                       SUM(CASE WHEN result='合格' THEN 1 ELSE 0 END) ok,
                       SUM(CASE WHEN result='不合格' THEN 1 ELSE 0 END) ng,
                       SUM(CASE WHEN result='让步接收' THEN 1 ELSE 0 END) cw,
                       SUM(COALESCE(report_qty,0)) rq,
                       SUM(COALESCE(defect_qty,0)) dq
                FROM %s WHERE COALESCE(is_deleted,0)=0""" % t)
    total = r['total'] or 0
    ok = r['ok'] or 0
    months = months_back(12)
    mc = month_counts(t, 'inspect_date', months)
    return {
        'tab_label': db.MODULES[m]['label'].replace('检验单', '质检'),
        'kpis': [
            {'label': '检验批次', 'value': total, 'unit': '批'},
            {'label': '合格批次', 'value': ok, 'unit': '批'},
            {'label': '批次合格率', 'value': pct(ok, total), 'unit': '%'},
            {'label': '不良率(按数量)', 'value': pct(r['dq'] or 0, r['rq'] or 0), 'unit': '%'},
        ],
        'trend': {'x': months, 'series': [{'name': '检验批次', 'data': [mc.get(x, 0) for x in months]}]},
        'url': '/dashboard?m=%s' % m,
    }


def feedback_summary():
    total = _one("SELECT COUNT(*) c FROM qr_feedback WHERE COALESCE(is_deleted,0)=0")['c']
    valid = _one("SELECT COUNT(*) c FROM qr_feedback WHERE COALESCE(is_deleted,0)=0 AND is_valid='属实'")['c']
    improved = _one("SELECT COUNT(*) c FROM qr_feedback WHERE COALESCE(is_deleted,0)=0 AND status='已转改善'")['c']
    sev = _one("""SELECT COUNT(*) c FROM qr_feedback WHERE COALESCE(is_deleted,0)=0
                  AND severity IN ('致命','严重')""")['c']
    months = months_back(12)
    mc = month_counts('qr_feedback', 'found_time', months)
    return {
        'tab_label': '问题反馈',
        'kpis': [
            {'label': '反馈数量', 'value': total, 'unit': '条'},
            {'label': '属实数量', 'value': valid, 'unit': '条'},
            {'label': '属实率', 'value': pct(valid, total), 'unit': '%'},
            {'label': '已转改善', 'value': improved, 'unit': '条'},
        ],
        'trend': {'x': months, 'series': [{'name': '问题反馈', 'data': [mc.get(x, 0) for x in months]}]},
        'url': '/dashboard?m=feedback',
    }


# ---------------------------------------------------------------- 看板
def dashboard(m, rng='12m'):
    if m in INSPECT_MODULES:
        return inspect_dashboard(m, rng)
    if m == 'feedback':
        return feedback_dashboard(rng)
    if m == 'overview':
        return overview_dashboard(rng)
    return {'title': '看板', 'kpis': [], 'trend': {'x': [], 'series': []},
            'pie': None, 'bar': None, 'detail': {'columns': [], 'rows': []}}


def _trend_block(months, series):
    return {'x': months, 'series': series}


def inspect_dashboard(m, rng):
    t = db.MODULES[m]['table']
    label = db.MODULES[m]['label']
    months = range_months(rng) or months_back(12)
    where = "COALESCE(is_deleted,0)=0"
    if months:
        where += " AND substr(inspect_date,1,7)>='%s'" % months[0]
    rows = _q("""SELECT substr(inspect_date,1,7) mo, COUNT(*) c,
                        SUM(CASE WHEN result='合格' THEN 1 ELSE 0 END) ok,
                        SUM(COALESCE(report_qty,0)) rq, SUM(COALESCE(defect_qty,0)) dq,
                        SUM(COALESCE(sample_qty,0)) sq
                 FROM %s WHERE %s GROUP BY mo ORDER BY mo""" % (t, where))
    det = {r['mo']: r for r in rows}
    cnt = [(det[x]['c'] if x in det else 0) for x in months]
    oks = [(det[x]['ok'] if x in det else 0) for x in months]
    rate_line = []
    for x in months:
        if x in det and (det[x]['sq'] or 0) > 0:
            rate_line.append(round((det[x]['dq'] or 0) / det[x]['sq'] * 100.0, 2))
        else:
            rate_line.append(None)

    agg = _one("""SELECT COUNT(*) total, SUM(CASE WHEN result='合格' THEN 1 ELSE 0 END) ok,
                         SUM(CASE WHEN result='不合格' THEN 1 ELSE 0 END) ng,
                         SUM(CASE WHEN result='让步接收' THEN 1 ELSE 0 END) cw,
                         SUM(COALESCE(report_qty,0)) rq, SUM(COALESCE(defect_qty,0)) dq,
                         SUM(COALESCE(sample_qty,0)) sq
                  FROM %s WHERE COALESCE(is_deleted,0)=0""" % t)
    total = agg['total'] or 0
    ok = agg['ok'] or 0

    biz = _q("""SELECT COALESCE(biz_type,'未填') b, COUNT(*) c FROM %s
                WHERE COALESCE(is_deleted,0)=0 GROUP BY b ORDER BY c DESC""" % t)
    sup = _q("""SELECT COALESCE(NULLIF(supplier,''),'未填') s, COUNT(*) c,
                       SUM(CASE WHEN result='不合格' THEN 1 ELSE 0 END) ng
                FROM %s WHERE COALESCE(is_deleted,0)=0 GROUP BY s ORDER BY ng DESC, c DESC LIMIT 8""" % t)
    detail_rows = [dict(r) for r in _q("""SELECT id, code, inspect_date, biz_type, material_name,
                    supplier, report_qty, sample_qty, defect_qty, defect_rate, result, status
                    FROM %s WHERE COALESCE(is_deleted,0)=0 ORDER BY inspect_date DESC, id DESC LIMIT 100""" % t)]
    return {
        'title': INSPECT_DASH_LABEL.get(m, label),
        'm': m,
        'kpis': [
            {'label': '检验批次', 'value': total, 'unit': '批'},
            {'label': '批次合格率', 'value': pct(ok, total), 'unit': '%'},
            {'label': '报检数量', 'value': round(agg['rq'] or 0, 2), 'unit': '件'},
            {'label': '不良数', 'value': round(agg['dq'] or 0, 2), 'unit': '件'},
            {'label': '合格数', 'value': round(max((agg['sq'] or 0) - (agg['dq'] or 0), 0), 2), 'unit': '件'},
            {'label': '检验合格率(按数量)', 'value': pct((agg['rq'] or 0) - (agg['dq'] or 0), agg['rq'] or 0), 'unit': '%'},
            {'label': '平均不良率', 'value': pct(agg['dq'] or 0, agg['sq'] or 0), 'unit': '%'},
        ],
        'trend': _trend_block(months, [
            {'name': '检验批次', 'data': cnt, 'type': 'bar'},
            {'name': '合格批次', 'data': oks, 'type': 'line'},
        ]),
        'trend2': _trend_block(months, [{'name': '不良率(%)', 'data': rate_line, 'type': 'line'}]),
        'pie': {'name': '检验结果分布', 'data': [
            {'name': '合格', 'value': ok},
            {'name': '不合格', 'value': agg['ng'] or 0},
            {'name': '让步接收', 'value': agg['cw'] or 0}]},
        'bar': {'name': '业务类型批次', 'data': [{'name': r['b'], 'value': r['c']} for r in biz]},
        'bar2': {'name': '供应商不良批次TOP8', 'data': [{'name': r['s'], 'value': r['ng'] or 0} for r in sup]},
        'detail': {'columns': [
            {'key': 'code', 'label': '单据编号'}, {'key': 'inspect_date', 'label': '检验日期'},
            {'key': 'biz_type', 'label': '业务类型'}, {'key': 'material_name', 'label': '物料名称'},
            {'key': 'supplier', 'label': '供应商'}, {'key': 'report_qty', 'label': '报检数量'},
            {'key': 'sample_qty', 'label': '样本量'}, {'key': 'defect_qty', 'label': '不良数'},
            {'key': 'defect_rate', 'label': '不良率(%)'}, {'key': 'result', 'label': '检验结果'},
            {'key': 'status', 'label': '状态'}],
            'rows': detail_rows, 'module': m},
    }


def feedback_dashboard(rng):
    months = range_months(rng) or months_back(12)
    rows = _q("""SELECT substr(found_time,1,7) mo, COUNT(*) c,
                        SUM(CASE WHEN is_valid='属实' THEN 1 ELSE 0 END) ok
                 FROM qr_feedback WHERE COALESCE(is_deleted,0)=0 GROUP BY mo ORDER BY mo""")
    det = {r['mo']: r for r in rows}
    agg = _one("""SELECT COUNT(*) total, SUM(CASE WHEN is_valid='属实' THEN 1 ELSE 0 END) ok,
                         SUM(CASE WHEN status='已转改善' THEN 1 ELSE 0 END) imp,
                         SUM(CASE WHEN severity IN ('致命','严重') AND is_valid='属实' THEN 1 ELSE 0 END) sev
                  FROM qr_feedback WHERE COALESCE(is_deleted,0)=0""")
    total = agg['total'] or 0
    by_type = _q("""SELECT COALESCE(problem_type,'未填') t, COUNT(*) c FROM qr_feedback
                    WHERE COALESCE(is_deleted,0)=0 GROUP BY t ORDER BY c DESC""")
    by_src = _q("""SELECT COALESCE(source,'未填') s, COUNT(*) c FROM qr_feedback
                   WHERE COALESCE(is_deleted,0)=0 GROUP BY s ORDER BY c DESC""")
    by_dept = _q("""SELECT COALESCE(NULLIF(dept,''),'未填') d, COUNT(*) c FROM qr_feedback
                    WHERE COALESCE(is_deleted,0)=0 GROUP BY d ORDER BY c DESC LIMIT 8""")
    rows2 = [dict(r) for r in _q("""SELECT id, code, found_time, source, problem_type, severity,
                    material_name, description, dept, owner, is_valid, improve_code, status
                    FROM qr_feedback WHERE COALESCE(is_deleted,0)=0 ORDER BY found_time DESC, id DESC LIMIT 100""")]
    return {
        'title': '质量反馈统计', 'm': 'feedback',
        'kpis': [
            {'label': '反馈总数', 'value': total, 'unit': '条'},
            {'label': '属实数量', 'value': agg['ok'] or 0, 'unit': '条'},
            {'label': '属实率', 'value': pct(agg['ok'] or 0, total), 'unit': '%'},
            {'label': '已转改善', 'value': agg['imp'] or 0, 'unit': '条'},
            {'label': '严重及以上', 'value': agg['sev'] or 0, 'unit': '条'},
            {'label': '转改善率', 'value': pct(agg['imp'] or 0, total), 'unit': '%'},
        ],
        'trend': _trend_block(months, [
            {'name': '反馈数量', 'data': [(det[x]['c'] if x in det else 0) for x in months], 'type': 'bar'},
            {'name': '属实数量', 'data': [(det[x]['ok'] if x in det else 0) for x in months], 'type': 'line'}]),
        'pie': {'name': '问题类型分布', 'data': [{'name': r['t'], 'value': r['c']} for r in by_type]},
        'bar': {'name': '问题来源分布', 'data': [{'name': r['s'], 'value': r['c']} for r in by_src]},
        'bar2': {'name': '责任部门分布', 'data': [{'name': r['d'], 'value': r['c']} for r in by_dept]},
        'detail': {'columns': [
            {'key': 'code', 'label': '单据编号'}, {'key': 'found_time', 'label': '发现时间'},
            {'key': 'source', 'label': '问题来源'}, {'key': 'problem_type', 'label': '问题类型'},
            {'key': 'severity', 'label': '严重程度'}, {'key': 'material_name', 'label': '物料名称'},
            {'key': 'description', 'label': '问题描述'}, {'key': 'dept', 'label': '责任部门'},
            {'key': 'owner', 'label': '责任人'}, {'key': 'is_valid', 'label': '是否属实'},
            {'key': 'status', 'label': '状态'}],
            'rows': rows2, 'module': 'feedback'},
    }


def overview_dashboard(rng):
    months = range_months(rng) or months_back(12)
    all_months = months_back(24)
    series = []
    for m in INSPECT_MODULES:
        mc = month_counts(db.MODULES[m]['table'], 'inspect_date', months)
        series.append({'name': db.MODULES[m]['label'].replace('检验单', ''),
                       'data': [mc.get(x, 0) for x in months], 'type': 'bar', 'stack': 'qty'})
    fb = month_counts('qr_feedback', 'found_time', months)
    d8 = month_counts('d8_complaint', 'complaint_time', months)
    series.append({'name': '质量问题反馈', 'data': [fb.get(x, 0) for x in months], 'type': 'line'})
    series.append({'name': '8D客诉', 'data': [d8.get(x, 0) for x in months], 'type': 'line'})

    total_ins = 0
    ok_ins = 0
    for m in INSPECT_MODULES:
        r = _one("""SELECT COUNT(*) c, SUM(CASE WHEN result='合格' THEN 1 ELSE 0 END) ok
                    FROM %s WHERE COALESCE(is_deleted,0)=0""" % db.MODULES[m]['table'])
        total_ins += r['c'] or 0
        ok_ins += r['ok'] or 0
    fb_total = _one("SELECT COUNT(*) c FROM qr_feedback WHERE COALESCE(is_deleted,0)=0")['c']
    d8_total = _one("SELECT COUNT(*) c FROM d8_complaint WHERE COALESCE(is_deleted,0)=0")['c']
    d8_open = _one("""SELECT COUNT(*) c FROM d8_complaint WHERE COALESCE(is_deleted,0)=0
                      AND status<>'结案(D8)'""")['c']
    ncr_open = 0
    for m in ('ncr-i', 'ncr-p', 'ncr-f', 'ncr-o', 'ncr-s'):
        ncr_open += _one("""SELECT COUNT(*) c FROM %s WHERE COALESCE(is_deleted,0)=0
                            AND status NOT IN ('已关闭')""" % db.MODULES[m]['table'])['c']

    by_mod = []
    for m in INSPECT_MODULES:
        r = _one("""SELECT COUNT(*) c, SUM(CASE WHEN result='合格' THEN 1 ELSE 0 END) ok
                    FROM %s WHERE COALESCE(is_deleted,0)=0""" % db.MODULES[m]['table'])
        by_mod.append({'name': db.MODULES[m]['label'], 'value': r['c'] or 0,
                       'rate': pct(r['ok'] or 0, r['c'] or 0)})

    detail = [dict(r) for r in _q("""SELECT id, code, complaint_time, customer, product_name,
                 failure_mode, severity, status FROM d8_complaint
                 WHERE COALESCE(is_deleted,0)=0 ORDER BY id DESC LIMIT 100""")]
    return {
        'title': '统计分析', 'm': 'overview',
        'kpis': [
            {'label': '检验总批次', 'value': total_ins, 'unit': '批'},
            {'label': '整体批次合格率', 'value': pct(ok_ins, total_ins), 'unit': '%'},
            {'label': '质量问题反馈', 'value': fb_total, 'unit': '条'},
            {'label': '8D客诉', 'value': d8_total, 'unit': '单'},
            {'label': '未结案客诉', 'value': d8_open, 'unit': '单'},
            {'label': '待处理不良单', 'value': ncr_open, 'unit': '单'},
        ],
        'trend': _trend_block(months, series),
        'pie': {'name': '各检验模块批次占比', 'data': [{'name': x['name'], 'value': x['value']} for x in by_mod]},
        'bar': {'name': '各模块批次合格率(%)', 'data': [{'name': x['name'], 'value': x['rate'] or 0} for x in by_mod]},
        'detail': {'columns': [
            {'key': 'code', 'label': '客诉单编号'}, {'key': 'complaint_time', 'label': '投诉时间'},
            {'key': 'customer', 'label': '客户名称'}, {'key': 'product_name', 'label': '产品名称'},
            {'key': 'failure_mode', 'label': '失效模式'}, {'key': 'severity', 'label': '严重程度'},
            {'key': 'status', 'label': '状态'}], 'rows': detail, 'module': 'd8'},
    }


def basic_stats():
    out = {'master': [], 'biz': []}
    for t in db.MASTER_ORDER:
        c = _one('SELECT COUNT(*) c FROM %s WHERE COALESCE(is_deleted,0)=0' % t)['c']
        out['master'].append({'t': t, 'label': db.MASTER_MODULES[t]['label'], 'count': c})
    for m in db.BUSINESS_ORDER:
        c = _one('SELECT COUNT(*) c FROM %s WHERE COALESCE(is_deleted,0)=0' % db.MODULES[m]['table'])['c']
        out['biz'].append({'m': m, 'label': db.MODULES[m]['label'], 'count': c})
    return out


# ================================================================ P4 指标注册表
# 前端只读 key 与中文名，不允许传 SQL；每个 key 对应 metric_<key .→_> 函数。
# 统一返回结构：kpi/progress → {value, unit, fmt}；line/bar → {x, series}；
# pie → {name, data}；table → {columns, rows}
REGISTRY = {
    # ---- 总览 KPI ----
    'overview.batches':    {'label': '检验总批次', 'type': 'kpi', 'unit': '批'},
    'overview.pass_rate':  {'label': '整体批次合格率', 'type': 'kpi', 'unit': '%', 'fmt': 'pct'},
    'overview.feedback':   {'label': '质量问题反馈', 'type': 'kpi', 'unit': '条'},
    'overview.d8_total':   {'label': '8D 客诉总数', 'type': 'kpi', 'unit': '单'},
    'overview.d8_open':    {'label': '未结案客诉', 'type': 'kpi', 'unit': '单'},
    'overview.ncr_open':   {'label': '待处理不良单', 'type': 'kpi', 'unit': '单'},
    'overview.closed_rate': {'label': '客诉结案率', 'type': 'progress', 'unit': '%', 'fmt': 'pct'},
    # ---- 检验模块 KPI ----
    'iqc.batches':   {'label': 'IQC 检验批次', 'type': 'kpi', 'unit': '批'},
    'iqc.pass_rate': {'label': 'IQC 批次合格率', 'type': 'kpi', 'unit': '%', 'fmt': 'pct'},
    'iqc.defect_rate': {'label': 'IQC 不良率(按数量)', 'type': 'kpi', 'unit': '%', 'fmt': 'pct'},
    'pqc.batches':   {'label': 'IPQC 检验批次', 'type': 'kpi', 'unit': '批'},
    'pqc.pass_rate': {'label': 'IPQC 批次合格率', 'type': 'kpi', 'unit': '%', 'fmt': 'pct'},
    'pqc.defect_rate': {'label': 'IPQC 不良率(按数量)', 'type': 'kpi', 'unit': '%', 'fmt': 'pct'},
    'fqc.batches':   {'label': 'FQC 检验批次', 'type': 'kpi', 'unit': '批'},
    'fqc.pass_rate': {'label': 'FQC 批次合格率', 'type': 'kpi', 'unit': '%', 'fmt': 'pct'},
    'fqc.defect_rate': {'label': 'FQC 不良率(按数量)', 'type': 'kpi', 'unit': '%', 'fmt': 'pct'},
    'oqc.batches':   {'label': 'OQC 检验批次', 'type': 'kpi', 'unit': '批'},
    'oqc.pass_rate': {'label': 'OQC 批次合格率', 'type': 'kpi', 'unit': '%', 'fmt': 'pct'},
    'oqc.defect_rate': {'label': 'OQC 不良率(按数量)', 'type': 'kpi', 'unit': '%', 'fmt': 'pct'},
    'stock.batches':   {'label': '库存检验批次', 'type': 'kpi', 'unit': '批'},
    'stock.pass_rate': {'label': '库存批次合格率', 'type': 'kpi', 'unit': '%', 'fmt': 'pct'},
    'stock.defect_rate': {'label': '库存不良率(按数量)', 'type': 'kpi', 'unit': '%', 'fmt': 'pct'},
    # ---- 反馈 / 客诉 KPI ----
    'fb.total':      {'label': '反馈总数', 'type': 'kpi', 'unit': '条'},
    'fb.valid_rate': {'label': '反馈属实率', 'type': 'kpi', 'unit': '%', 'fmt': 'pct'},
    'fb.improved':   {'label': '已转改善', 'type': 'kpi', 'unit': '条'},
    'd8.total':      {'label': '客诉总数', 'type': 'kpi', 'unit': '单'},
    'd8.open':       {'label': '客诉未结案', 'type': 'kpi', 'unit': '单'},
    # ---- 趋势（line）----
    'overview.batches_trend': {'label': '各模块检验批次趋势', 'type': 'line'},
    'iqc.trend':   {'label': 'IQC 检验批次趋势', 'type': 'line'},
    'pqc.trend':   {'label': 'IPQC 检验批次趋势', 'type': 'line'},
    'fqc.trend':   {'label': 'FQC 检验批次趋势', 'type': 'line'},
    'oqc.trend':   {'label': 'OQC 检验批次趋势', 'type': 'line'},
    'stock.trend': {'label': '库存检验批次趋势', 'type': 'line'},
    'fb.trend':    {'label': '问题反馈趋势', 'type': 'line'},
    'd8.trend':    {'label': '客诉数量趋势', 'type': 'line'},
    # ---- 柱状（bar）----
    'overview.module_rate': {'label': '各模块批次合格率', 'type': 'bar'},
    'iqc.supplier_top':   {'label': 'IQC 供应商不良 TOP', 'type': 'bar'},
    'pqc.process_top':    {'label': 'IPQC 工序不良 TOP', 'type': 'bar'},
    'fb.dept_top':        {'label': '问题责任部门 TOP', 'type': 'bar'},
    'fb.source_bar':      {'label': '问题来源分布', 'type': 'bar'},
    # ---- 饼图（pie）----
    'common.result_pie':  {'label': '检验结果分布', 'type': 'pie', 'arg': 'mod'},
    'fb.type_pie':        {'label': '问题类型分布', 'type': 'pie'},
    'fb.severity_pie':    {'label': '问题严重程度分布', 'type': 'pie'},
    'd8.severity_pie':    {'label': '客诉严重程度分布', 'type': 'pie'},
    'overview.module_pie': {'label': '各模块批次占比', 'type': 'pie'},
    # ---- 明细表（table）----
    'd8.recent':      {'label': '最近客诉明细', 'type': 'table'},
    'common.recent':  {'label': '最近单据明细', 'type': 'table', 'arg': 'mod'},
}

SCOPE_LIST = ['overview'] + INSPECT_MODULES + ['feedback', 'd8']

KPI_INSPECT_MAP = {
    'iqc': ('ins_iqc', 'IQC'), 'pqc': ('ins_pqc', 'IPQC'), 'fqc': ('ins_fqc', 'FQC'),
    'oqc': ('ins_oqc', 'OQC'), 'stock': ('ins_stock', 'STK'),
}


def _mod_agg(mkey):
    """检验模块汇总：total/ok/ng/cw/rq/sq/dq。mkey ∈ iqc/pqc/fqc/oqc/stock。"""
    t = db.MODULES[mkey]['table']
    return _one("""SELECT COUNT(*) total,
                          SUM(CASE WHEN result='合格' THEN 1 ELSE 0 END) ok,
                          SUM(CASE WHEN result='不合格' THEN 1 ELSE 0 END) ng,
                          SUM(CASE WHEN result='让步接收' THEN 1 ELSE 0 END) cw,
                          SUM(COALESCE(report_qty,0)) rq,
                          SUM(COALESCE(sample_qty,0)) sq,
                          SUM(COALESCE(defect_qty,0)) dq
                   FROM %s WHERE COALESCE(is_deleted,0)=0""" % t)


def _mod_trend(mkey, rng):
    t = db.MODULES[mkey]['table']
    months = range_months(rng) or months_back(12)
    mc = month_counts(t, 'inspect_date', months)
    return {'x': months, 'series': [{'name': db.MODULES[mkey]['label'].replace('检验单', ''),
                                     'data': [mc.get(x, 0) for x in months], 'type': 'bar'}]}


def _result_pie(mkey):
    a = _mod_agg(mkey)
    return {'name': '检验结果分布', 'data': [
        {'name': '合格', 'value': a['ok'] or 0},
        {'name': '不合格', 'value': a['ng'] or 0},
        {'name': '让步接收', 'value': a['cw'] or 0}]}


def _recent_table(mkey, limit=10):
    if mkey in INSPECT_MODULES:
        cols = [('code', '单据编号'), ('inspect_date', '检验日期'), ('material_name', '物料名称'),
                ('supplier', '供应商'), ('defect_qty', '不良数'), ('result', '检验结果'), ('status', '状态')]
        table = db.MODULES[mkey]['table']
        fields = ', '.join(c[0] for c in cols)
        rows = [dict(r) for r in _q('SELECT %s FROM %s WHERE COALESCE(is_deleted,0)=0 '
                                    'ORDER BY id DESC LIMIT %d' % (fields, table, limit))]
    elif mkey == 'feedback':
        cols = [('code', '单据编号'), ('found_time', '发现时间'), ('problem_type', '问题类型'),
                ('severity', '严重程度'), ('is_valid', '是否属实'), ('status', '状态')]
        fields = ', '.join(c[0] for c in cols)
        rows = [dict(r) for r in _q('SELECT %s FROM qr_feedback WHERE COALESCE(is_deleted,0)=0 '
                                    'ORDER BY id DESC LIMIT %d' % (fields, limit))]
    else:
        cols = [('code', '客诉单编号'), ('complaint_time', '投诉时间'), ('customer', '客户名称'),
                ('failure_mode', '失效模式'), ('severity', '严重程度'), ('status', '状态')]
        fields = ', '.join(c[0] for c in cols)
        rows = [dict(r) for r in _q('SELECT %s FROM d8_complaint WHERE COALESCE(is_deleted,0)=0 '
                                    'ORDER BY id DESC LIMIT %d' % (fields, limit))]
    return {'columns': [{'key': c[0], 'label': c[1]} for c in cols], 'rows': rows}


def _metric_overview_kpis():
    total_ins = ok_ins = 0
    for m in INSPECT_MODULES:
        a = _mod_agg(m)
        total_ins += a['total'] or 0
        ok_ins += a['ok'] or 0
    fb_total = _one("SELECT COUNT(*) c FROM qr_feedback WHERE COALESCE(is_deleted,0)=0")['c']
    d8_total = _one("SELECT COUNT(*) c FROM d8_complaint WHERE COALESCE(is_deleted,0)=0")['c']
    d8_open = _one("SELECT COUNT(*) c FROM d8_complaint WHERE COALESCE(is_deleted,0)=0 "
                   "AND status<>'结案(D8)'")['c']
    ncr_open = 0
    for m in ('ncr-i', 'ncr-p', 'ncr-f', 'ncr-o', 'ncr-s'):
        ncr_open += _one("SELECT COUNT(*) c FROM %s WHERE COALESCE(is_deleted,0)=0 "
                         "AND status NOT IN ('已关闭')" % db.MODULES[m]['table'])['c']
    return {'total_ins': total_ins, 'ok_ins': ok_ins, 'fb': fb_total,
            'd8': d8_total, 'd8_open': d8_open, 'ncr_open': ncr_open}


# ---- 总览 ----
def metric_overview_batches(rng): return {'value': _metric_overview_kpis()['total_ins'], 'unit': '批'}
def metric_overview_pass_rate(rng):
    k = _metric_overview_kpis()
    return {'value': pct(k['ok_ins'], k['total_ins']), 'unit': '%'}
def metric_overview_feedback(rng): return {'value': _metric_overview_kpis()['fb'], 'unit': '条'}
def metric_overview_d8_total(rng): return {'value': _metric_overview_kpis()['d8'], 'unit': '单'}
def metric_overview_d8_open(rng): return {'value': _metric_overview_kpis()['d8_open'], 'unit': '单'}
def metric_overview_ncr_open(rng): return {'value': _metric_overview_kpis()['ncr_open'], 'unit': '单'}
def metric_overview_closed_rate(rng):
    k = _metric_overview_kpis()
    return {'value': pct(k['d8'] - k['d8_open'], k['d8']), 'unit': '%'}


def metric_overview_batches_trend(rng):
    months = range_months(rng) or months_back(12)
    series = []
    for m in INSPECT_MODULES:
        mc = month_counts(db.MODULES[m]['table'], 'inspect_date', months)
        series.append({'name': db.MODULES[m]['label'].replace('检验单', ''),
                       'data': [mc.get(x, 0) for x in months], 'type': 'bar', 'stack': 'qty'})
    return {'x': months, 'series': series}


def metric_overview_module_rate(rng):
    out = []
    for m in INSPECT_MODULES:
        a = _mod_agg(m)
        out.append({'name': db.MODULES[m]['label'].replace('检验单', ''),
                    'value': pct(a['ok'] or 0, a['total'] or 0) or 0})
    return {'name': '各模块批次合格率(%)', 'data': out}


def metric_overview_module_pie(rng):
    out = []
    for m in INSPECT_MODULES:
        a = _mod_agg(m)
        out.append({'name': db.MODULES[m]['label'].replace('检验单', ''), 'value': a['total'] or 0})
    return {'name': '各模块批次占比', 'data': out}


# ---- 检验模块 ----
def _make_inspect_metrics(mkey):
    def kpi_batches(rng, _m=mkey): return {'value': _mod_agg(_m)['total'] or 0, 'unit': '批'}
    def kpi_pass(rng, _m=mkey):
        a = _mod_agg(_m)
        return {'value': pct(a['ok'] or 0, a['total'] or 0), 'unit': '%'}
    def kpi_defect(rng, _m=mkey):
        a = _mod_agg(_m)
        return {'value': pct(a['dq'] or 0, a['sq'] or 0), 'unit': '%'}
    def trend(rng, _m=mkey): return _mod_trend(_m, rng)
    return kpi_batches, kpi_pass, kpi_defect, trend


for _mk in INSPECT_MODULES:
    (_f1, _f2, _f3, _f4) = _make_inspect_metrics(_mk)
    globals()['metric_%s_batches' % _mk] = _f1
    globals()['metric_%s_pass_rate' % _mk] = _f2
    globals()['metric_%s_defect_rate' % _mk] = _f3
    globals()['metric_%s_trend' % _mk] = _f4


def metric_iqc_supplier_top(rng):
    rows = _q("""SELECT COALESCE(NULLIF(supplier,''),'未填') s,
                        SUM(CASE WHEN result='不合格' THEN 1 ELSE 0 END) ng
                 FROM ins_iqc WHERE COALESCE(is_deleted,0)=0
                 GROUP BY s ORDER BY ng DESC, COUNT(*) DESC LIMIT 8""")
    return {'name': '供应商不良批次TOP8', 'data': [{'name': r['s'], 'value': r['ng'] or 0} for r in rows]}


def metric_pqc_process_top(rng):
    rows = _q("""SELECT COALESCE(NULLIF(process_name,''),'未填') p,
                        SUM(CASE WHEN result='不合格' THEN 1 ELSE 0 END) ng
                 FROM ins_pqc WHERE COALESCE(is_deleted,0)=0
                 GROUP BY p ORDER BY ng DESC, COUNT(*) DESC LIMIT 8""")
    return {'name': '工序不良批次TOP8', 'data': [{'name': r['p'], 'value': r['ng'] or 0} for r in rows]}


# ---- 反馈 / 客诉 ----
def metric_fb_total(rng): return {'value': _one("SELECT COUNT(*) c FROM qr_feedback WHERE COALESCE(is_deleted,0)=0")['c'], 'unit': '条'}
def metric_fb_valid_rate(rng):
    r = _one("""SELECT COUNT(*) total, SUM(CASE WHEN is_valid='属实' THEN 1 ELSE 0 END) ok
                FROM qr_feedback WHERE COALESCE(is_deleted,0)=0""")
    return {'value': pct(r['ok'] or 0, r['total'] or 0), 'unit': '%'}
def metric_fb_improved(rng):
    return {'value': _one("SELECT COUNT(*) c FROM qr_feedback WHERE COALESCE(is_deleted,0)=0 "
                          "AND status='已转改善'")['c'], 'unit': '条'}


def metric_fb_trend(rng):
    months = range_months(rng) or months_back(12)
    mc = month_counts('qr_feedback', 'found_time', months)
    return {'x': months, 'series': [{'name': '问题反馈', 'data': [mc.get(x, 0) for x in months], 'type': 'bar'}]}


def metric_fb_dept_top(rng):
    rows = _q("""SELECT COALESCE(NULLIF(dept,''),'未填') d, COUNT(*) c FROM qr_feedback
                 WHERE COALESCE(is_deleted,0)=0 GROUP BY d ORDER BY c DESC LIMIT 8""")
    return {'name': '责任部门分布', 'data': [{'name': r['d'], 'value': r['c']} for r in rows]}


def metric_fb_source_bar(rng):
    rows = _q("""SELECT COALESCE(source,'未填') s, COUNT(*) c FROM qr_feedback
                 WHERE COALESCE(is_deleted,0)=0 GROUP BY s ORDER BY c DESC""")
    return {'name': '问题来源分布', 'data': [{'name': r['s'], 'value': r['c']} for r in rows]}


def metric_fb_type_pie(rng):
    rows = _q("""SELECT COALESCE(problem_type,'未填') t, COUNT(*) c FROM qr_feedback
                 WHERE COALESCE(is_deleted,0)=0 GROUP BY t ORDER BY c DESC""")
    return {'name': '问题类型分布', 'data': [{'name': r['t'], 'value': r['c']} for r in rows]}


def metric_fb_severity_pie(rng):
    rows = _q("""SELECT COALESCE(severity,'未填') s, COUNT(*) c FROM qr_feedback
                 WHERE COALESCE(is_deleted,0)=0 GROUP BY s ORDER BY c DESC""")
    return {'name': '问题严重程度分布', 'data': [{'name': r['s'], 'value': r['c']} for r in rows]}


def metric_d8_total(rng): return {'value': _one("SELECT COUNT(*) c FROM d8_complaint WHERE COALESCE(is_deleted,0)=0")['c'], 'unit': '单'}
def metric_d8_open(rng):
    return {'value': _one("SELECT COUNT(*) c FROM d8_complaint WHERE COALESCE(is_deleted,0)=0 "
                          "AND status<>'结案(D8)'")['c'], 'unit': '单'}


def metric_d8_trend(rng):
    months = range_months(rng) or months_back(12)
    mc = month_counts('d8_complaint', 'complaint_time', months)
    return {'x': months, 'series': [{'name': '客诉数量', 'data': [mc.get(x, 0) for x in months], 'type': 'bar'}]}


def metric_d8_severity_pie(rng):
    rows = _q("""SELECT COALESCE(severity,'未填') s, COUNT(*) c FROM d8_complaint
                 WHERE COALESCE(is_deleted,0)=0 GROUP BY s ORDER BY c DESC""")
    return {'name': '客诉严重程度分布', 'data': [{'name': r['s'], 'value': r['c']} for r in rows]}


def metric_d8_recent(rng): return _recent_table('d8')


def metric_common_result_pie(rng, mod='iqc'):
    if mod not in INSPECT_MODULES:
        mod = 'iqc'
    return _result_pie(mod)


def metric_common_recent(rng, mod='iqc'):
    if mod not in (INSPECT_MODULES + ['feedback', 'd8']):
        mod = 'iqc'
    return _recent_table(mod)


def metric(key, rng='12m', mod=None):
    """统一指标出口：key 必须在 REGISTRY 中；禁止任何 SQL 透传。"""
    if key not in REGISTRY:
        raise ValueError('未知指标：%s' % key)
    fn = globals().get('metric_' + key.replace('.', '_'))
    if fn is None:
        raise ValueError('指标未实现：%s' % key)
    spec = REGISTRY[key]
    if spec.get('arg') == 'mod' and mod:
        return fn(rng, mod)
    return fn(rng)
