# -*- coding: utf-8 -*-
"""发布前冒烟测试：页面 / 接口 / 业务流程 / 前端报错 / 手机端。只读 + 自建自删测试数据。"""
import json
import os
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8765'
LOCAL = '127.0.0.1' in BASE
DB = r'F:\质量管理\质量管理工作台\data\qms.db'
TOKEN = '2HVXWT2KXW'
READONLY = '--readonly' in sys.argv      # 线上只跑只读用例，避免污染演示库
TBL = {'iqc': 'ins_iqc', 'pqc': 'ins_pqc', 'feedback': 'qr_feedback', 'improve': 'qi_improve'}
PASS, FAIL = [], []


def ok(name, detail=''):
    PASS.append((name, detail))


def bad(name, detail=''):
    FAIL.append((name, detail))


def url(p):
    if LOCAL:
        return BASE + p
    return BASE + p + ('&' if '?' in p else '?') + 'sharecode=' + TOKEN


def get(p, timeout=30):
    return urllib.request.urlopen(url(p), timeout=timeout)


def getj(p, timeout=30):
    return json.loads(get(p, timeout).read())


def hard_delete(module, rid):
    """本地库直删：业务规则不允许删已通过/已转改善单据，冒烟产物必须从库里清掉。"""
    if not LOCAL or not rid:
        return
    tbl = TBL.get(module)
    if not tbl:
        return
    conn = sqlite3.connect(DB)
    conn.execute('DELETE FROM %s WHERE id=?' % tbl, (rid,))
    conn.execute('DELETE FROM op_log WHERE table_name=? AND row_id=?', (tbl, rid))
    conn.execute('DELETE FROM sys_assign WHERE row_id=? AND module=?', (rid, module))
    if module in ('iqc', 'pqc'):
        conn.execute('DELETE FROM ins_item WHERE parent_type=? AND parent_id=?', (module, rid))
    conn.commit()
    conn.close()


def post(p, body, timeout=30):
    req = urllib.request.Request(url(p), data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json'})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except urllib.error.HTTPError as e:
        return {'ok': False, 'msg': e.read().decode('utf-8', 'replace')[:200]}


# ---------------------------------------------------------------- 1. 页面
def t_pages():
    pages = ['/', '/index', '/todo?scope=mine', '/todo?scope=created', '/logs',
             '/list?m=iqc', '/list?m=pqc', '/list?m=feedback', '/list?m=ncr-i',
             '/form?m=iqc&new=1', '/form?m=feedback&new=1', '/form?m=d8&new=1',
             '/tplform?m=pqc', '/tplprint?m=pqc', '/m',
             '/dashboard?m=iqc', '/dashboard?m=overview',
             '/master', '/settings', '/settings/form', '/settings/dash', '/settings/print',
             '/print?m=stock&id=1', '/about']
    fails = []
    for p in pages:
        try:
            code = get(p, 60).getcode()
            if code != 200:
                fails.append('%s=%s' % (p, code))
        except Exception as e:
            fails.append('%s=%s' % (p, str(e)[:30]))
    if fails:
        bad('页面可访问（%d 个）' % len(pages), '; '.join(fails[:6]))
    else:
        ok('页面可访问（%d 个）' % len(pages))


# ---------------------------------------------------------------- 2. 接口
def t_apis():
    checks = [
        ('/api/nav', lambda d: len(d['nav']) > 0),
        ('/api/meta?m=iqc', lambda d: d['m'] == 'iqc'),
        ('/api/meta?m=feedback', lambda d: d['m'] == 'feedback'),
        ('/api/rows?m=iqc&page=1&size=5', lambda d: 'items' in d),
        ('/api/rows?m=feedback&page=1&size=5', lambda d: 'items' in d),
        ('/api/detail?m=iqc&id=1', lambda d: all(k in d for k in ('row', 'keyinfo', 'items', 'flow', 'actions'))),
        ('/api/todo?scope=mine', lambda d: isinstance(d, list) and len(d) > 0),
        ('/api/todo?scope=mine&dept=__none__', lambda d: isinstance(d, list)),
        ('/api/assign/depts', lambda d: isinstance(d, list)),
        ('/api/metrics', lambda d: len(d) > 5),
        ('/api/form_cfg?m=iqc', lambda d: bool(d)),
        ('/api/dash_cfg?scope=iqc', lambda d: bool(d)),
        ('/api/print_cfg?m=iqc', lambda d: bool(d)),
        ('/api/ref?table=md_material&field=material_code', lambda d: len(d) > 0),
        ('/api/ref?table=__dept&field=dept', lambda d: len(d) > 0),
        ('/api/tpl_list?m=pqc', lambda d: len(d) == 6),
        ('/api/tpl?m=pqc&key=cnc', lambda d: d['layout'] == 'card'),
        ('/api/tpl?m=pqc&key=injection', lambda d: d['layout'] == 'card'),
        ('/api/tpl?m=pqc&key=assembly', lambda d: 'layout' not in d),
    ]
    fails = []
    for path, fn in checks:
        try:
            r = getj(path)
            if not r.get('ok') or not fn(r['data']):
                fails.append(path)
        except Exception as e:
            fails.append('%s(%s)' % (path, str(e)[:20]))
    if fails:
        bad('接口契约（%d 个）' % len(checks), '; '.join(fails))
    else:
        ok('接口契约（%d 个）' % len(checks))


# ---------------------------------------------------------------- 3. 业务链
def t_iqc_flow():
    body = {'biz_type': '退货入库', 'apply_date': '2026-12-01', 'material_code': 'M-1001',
            'material_name': '冒烟物料', 'report_qty': 10, 'inspect_method': '全检',
            'inspect_date': '2026-12-01', 'dept': '品质部',
            '_items': [{'seq': 1, 'item_name': '外观', 'method': '定性', 'judge': '合格'}]}
    r = post('/api/save?m=iqc', body)
    if not r.get('ok'):
        return bad('来料检验：新建', r.get('msg', '')[:80])
    rid = r['data']['id']
    try:
        a = post('/api/action?m=iqc', {'id': rid, 'action': 'submit'})
        st = getj('/api/row?m=iqc&id=%d' % rid)['data']['status']
        if st != '已通过':
            bad('来料检验：提交', '状态=%s' % st)
        else:
            ok('来料检验：新建→提交→已通过')
        # 明细落库
        d = getj('/api/detail?m=iqc&id=%d' % rid)['data']
        if not d.get('items'):
            bad('来料检验：明细落库', 'items 为空')
        else:
            ok('来料检验：明细落库 %d 行' % len(d['items']))
        # 打印
        code = get('/print?m=iqc&id=%d' % rid).getcode()
        (ok if code == 200 else bad)('来料检验：打印页', 'HTTP %s' % code)
    finally:
        post('/api/delete?m=iqc', {'id': rid})
        hard_delete('iqc', rid)


def t_tpl_flow():
    payload = {'tpl_key': 'cnc',
               'tpl_json': {'h': {'product_model': 'SMOKE-CNC', 'inspect_date': '2026-12-01'},
                            'r': {'0-0': {'v': '外观正常', 'result': '合格'},
                                  '0-1': {'v': '结构正常', 'result': '合格'}},
                            'm': {'1-0': {'v': ['10', '11', '12', '13', '14'], 'res': '合格'}},
                            'conclusion': '合格', 'remark': '冒烟'}}
    r = post('/api/tpl_save?m=pqc', payload)
    if not r.get('ok'):
        return bad('模板单：保存', r.get('msg', '')[:80])
    rid = r['data']['id']
    try:
        row = getj('/api/row?m=pqc&id=%d' % rid)['data']
        st = json.loads(row.get('tpl_json') or '{}')
        (ok if st.get('conclusion') == '合格' and st.get('m', {}).get('1-0', {}).get('res') == '合格'
         else bad)('模板单：tpl_json 完整回写')
        # xlsx
        resp = get('/api/tpl_xlsx?m=pqc&id=%d' % rid, 120)
        data = resp.read()
        (ok if data[:2] == b'PK' and len(data) > 50000 else bad)(
            '模板单：Excel 导出', '%d bytes' % len(data))
        # 打印
        code = get('/tplprint?m=pqc&id=%d' % rid).getcode()
        (ok if code == 200 else bad)('模板单：打印页', 'HTTP %s' % code)
    finally:
        post('/api/delete?m=pqc', {'id': rid})
        hard_delete('pqc', rid)


def t_feedback_flow():
    body = {'source': '来料', 'problem_type': '外观', 'severity': '一般',
            'description': '冒烟测试反馈', 'found_time': '2026-12-01 10:00:00',
            'dept': '技术部', 'owner': '冒烟', 'due_date': '2026-12-05'}
    r = post('/api/save?m=feedback', body)
    if not r.get('ok'):
        return bad('反馈：新建', r.get('msg', '')[:80])
    rid = r['data']['id']
    imp_id = None
    try:
        a = post('/api/action?m=feedback', {'id': rid, 'action': 'submit'})
        b = post('/api/action?m=feedback', {'id': rid, 'action': 'confirm_true', 'opinion': '冒烟'})
        if not b.get('ok'):
            bad('反馈：确认转改善', b.get('msg', '')[:80])
        row = getj('/api/row?m=feedback&id=%d' % rid)['data']
        if row.get('status') == '已转改善' and row.get('improve_code'):
            ok('反馈：提交→确认→已转改善（%s）' % row['improve_code'])
        else:
            bad('反馈：状态流转', row.get('status'))
        conn = sqlite3.connect(DB)
        r2 = conn.execute('SELECT id FROM qi_improve WHERE feedback_code=?', (row.get('code'),)).fetchone()
        conn.close()
        imp_id = r2[0] if r2 else None
        (ok if imp_id else bad)('反馈：改善单已生成')
    finally:
        post('/api/delete?m=feedback', {'id': rid})
        hard_delete('feedback', rid)
        if imp_id:
            post('/api/delete?m=improve', {'id': imp_id})
            hard_delete('improve', imp_id)


def t_import_export():
    # 导出
    r = get('/api/export?m=iqc&t=csv')
    txt = r.read().decode('utf-8-sig', 'replace')
    (ok if '单据编号' in txt or '单号' in txt else bad)('导出 CSV', '%d 字节' % len(txt))
    # 导入（造一行，立刻删）
    csv_text = '物料编码,物料名称\nSMOKE-001,冒烟物料\n'
    req = urllib.request.Request(url('/api/import?t=md_material'),
                                 data=csv_text.encode('utf-8-sig'),
                                 headers={'Content-Type': 'text/csv'})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=30).read())
        (ok if r.get('ok') else bad)('导入 CSV（主数据）', str(r.get('msg'))[:60])
    except urllib.error.HTTPError as e:
        bad('导入 CSV（主数据）', 'HTTP %s' % e.code)
    conn = sqlite3.connect(DB)
    conn.execute("DELETE FROM md_material WHERE code='SMOKE-001'")
    conn.commit()
    conn.close()


# ---------------------------------------------------------------- 4. 数据一致性
def t_integrity():
    if not LOCAL:          # 线上库不在本机，跳过库级一致性检查（由页面/接口用例覆盖）
        return ok('数据一致性：线上跳过（库不在本机）')
    conn = sqlite3.connect(DB)
    orphan = conn.execute("""
        SELECT COUNT(*) FROM ins_item i
        WHERE (i.parent_type='iqc' AND i.parent_id NOT IN (SELECT id FROM ins_iqc))
           OR (i.parent_type='pqc' AND i.parent_id NOT IN (SELECT id FROM ins_pqc))""").fetchone()[0]
    dangling = conn.execute("""SELECT COUNT(*) FROM sys_assign a
        WHERE (a.module='feedback' AND a.row_id NOT IN (SELECT id FROM qr_feedback))
           OR (a.module='improve' AND a.row_id NOT IN (SELECT id FROM qi_improve))
           OR (a.module='iqc' AND a.row_id NOT IN (SELECT id FROM ins_iqc))""").fetchone()[0]
    conn.close()
    (ok if orphan == 0 else bad)('数据一致性：无孤儿明细', '孤儿 %d' % orphan)
    (ok if dangling == 0 else bad)('数据一致性：无悬空归属', '悬空 %d' % dangling)


# ---------------------------------------------------------------- 5. 前端
def t_frontend():
    sys.path.insert(0, r'F:\质量管理')
    from _cdp import CDP
    c = CDP(9400, os.path.join(os.environ.get('TEMP', '/tmp'), 'smoke_cdp'))
    c.open(url('/'))
    c.cmd('Page.addScriptToEvaluateOnNewDocument', {
        'source': 'window.__errs=[];window.addEventListener("error",function(e){window.__errs.push(String(e.message))});'
                  'window.addEventListener("unhandledrejection",function(e){window.__errs.push("REJ:"+String(e.reason))});'})
    VP = {'width': 390, 'height': 844, 'deviceScaleFactor': 2, 'mobile': True,
          'screenWidth': 390, 'screenHeight': 844}
    cases = [('/', 'desktop', '首页', "document.querySelectorAll('.kpi,.kpis').length>0"),
             ('/todo?scope=mine', 'desktop', '待办', "document.querySelectorAll('.tg-row').length>0"),
             ('/list?m=iqc', 'desktop', '列表', "document.querySelectorAll('#tbl tbody tr').length>0"),
             ('/tplform?m=pqc', 'desktop', '模板页', "document.querySelectorAll('.tp-pick').length===6"),
             ('/form?m=iqc&new=1', 'desktop', '表单页', "document.querySelectorAll('.fitem').length>5"),
             ('/list?m=pqc', 'mobile', '列表(手机)', "document.querySelectorAll('#tbl tbody tr').length>0"),
             ('/todo?scope=mine', 'mobile', '待办(手机)', "document.querySelectorAll('.tg-row').length>0")]
    for path, mode, label, expr in cases:
        try:
            c.open(url(path))
            if mode == 'mobile':
                c.cmd('Emulation.setDeviceMetricsOverride', VP)
            else:
                c.cmd('Emulation.clearDeviceMetricsOverride')
            c.wait(2000)
            errs = c.eval('JSON.stringify(window.__errs || [])')
            rendered = bool(c.eval(expr))
            overflow = c.eval('document.documentElement.scrollWidth > window.innerWidth + 1')
            problems = []
            if errs and json.loads(errs):
                problems.append('JS错误%s' % errs[:80])
            if not rendered:
                problems.append('关键内容未渲染')
            if mode == 'mobile' and overflow:
                problems.append('横向溢出')
            (ok if not problems else bad)('前端渲染：%s' % label, '; '.join(problems))
        except Exception as e:
            bad('前端渲染：%s' % label, str(e)[:50])
    c.close()


def t_tpl_flow_readonly():
    """线上只读：校验模板定义与导出能力，不建单。"""
    for key in ('cnc', 'injection'):
        try:
            d = getj('/api/tpl?m=pqc&key=%s' % key)['data']
            if d.get('layout') != 'card':
                bad('模板定义：%s' % key, 'layout=%s' % d.get('layout'))
            elif not [b for b in d['blocks'] if b['type'] == 'measure']:
                bad('模板定义：%s' % key, '缺尺寸块')
            else:
                ok('模板定义：%s（card，%d 块）' % (key, len(d['blocks'])))
        except Exception as e:
            bad('模板定义：%s' % key, str(e)[:60])


def main():
    t0 = time.time()
    print('冒烟目标：%s\n' % BASE)
    cases = [t_pages, t_apis, t_iqc_flow, t_tpl_flow, t_feedback_flow,
             t_import_export, t_integrity, t_frontend]
    if READONLY:
        cases = [t_pages, t_apis, t_tpl_flow_readonly, t_integrity, t_frontend]
    for fn in cases:
        try:
            fn()
        except Exception as e:
            bad(fn.__name__, '异常：%s' % str(e)[:100])
    print('通过 %d 项：' % len(PASS))
    for n, d in PASS:
        print('  ✓ %-32s %s' % (n, d))
    if FAIL:
        print('\n失败 %d 项：' % len(FAIL))
        for n, d in FAIL:
            print('  ✗ %-32s %s' % (n, d))
    print('\n用时 %.1fs　结论：%s' % (time.time() - t0, 'PASS' if not FAIL else 'FAIL'))
    return 0 if not FAIL else 1


if __name__ == '__main__':
    sys.exit(main())
