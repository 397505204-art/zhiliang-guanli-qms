# -*- coding: utf-8 -*-
"""演示数据（默认不灌入，设置页可一键灌入/清空）。打包给上司时必须是空库。"""
import datetime
import random

import db
import repo
import rules

random.seed(20261125)

SUPPLIERS = [
    ('SUP001', '东莞恒力五金制品厂', '李文强', '13800138001', '广东省东莞市长安镇', '五金件'),
    ('SUP002', '深圳精工电子有限公司', '陈慧', '13900139002', '广东省深圳市宝安区', '电子元件'),
    ('SUP003', '佛山塑达注塑科技', '黄志明', '13700137003', '广东省佛山市顺德区', '塑胶件'),
    ('SUP004', '苏州华锐精密机械', '王芳', '13600136004', '江苏省苏州市吴中区', '机加工件'),
    ('SUP005', '宁波恒信包装材料', '张伟', '13500135005', '浙江省宁波市鄞州区', '包装材料'),
    ('SUP006', '广州泰昌线材厂', '刘洋', '13400134006', '广东省广州市白云区', '线材'),
    ('SUP007', '昆山瑞达表面处理', '赵敏', '13300133007', '江苏省昆山市开发区', '表面处理'),
    ('SUP008', '惠州新元电子科技', '孙磊', '13200132008', '广东省惠州市仲恺区', '电子元件'),
]

CUSTOMERS = [
    ('CUS001', '广州美的生活电器', '周晓东', '020-88880001', '广州市番禺区'),
    ('CUS002', '珠海格力电器股份', '吴敏', '0756-8880002', '珠海市香洲区'),
    ('CUS003', '深圳创维数字技术', '郑凯', '0755-8880003', '深圳市南山区'),
    ('CUS004', '中山华帝燃具', '何丽', '0760-8880004', '中山市小榄镇'),
    ('CUS005', '佛山顺德海信家电', '陈刚', '0757-8880005', '佛山市顺德区'),
]

MATERIALS = [
    ('M-1001', '冷轧钢板 SPCC', '1.2×1219×2438', '张', '金属材料', 'SUP001'),
    ('M-1002', '不锈钢板 SUS304', '1.0×1219×2438', '张', '金属材料', 'SUP001'),
    ('M-2001', '贴片电阻 0805', '10KΩ ±1%', '个', '电子元件', 'SUP002'),
    ('M-2002', '贴片电容 0603', '100nF 50V', '个', '电子元件', 'SUP002'),
    ('M-2003', 'PCB 主控板', 'FR-4 双面板', '块', '电子元件', 'SUP008'),
    ('M-3001', 'ABS 塑料粒子', '757K 本色', 'kg', '塑胶原料', 'SUP003'),
    ('M-3002', 'PC 透明料', 'PC-110', 'kg', '塑胶原料', 'SUP003'),
    ('M-4001', '铝型材 6063', '40×40×6000', '根', '金属材料', 'SUP004'),
    ('M-4002', '精密轴销', 'Φ8×45', '个', '机加工件', 'SUP004'),
    ('M-4003', '轴承 6202', 'ZZ 密封', '个', '标准件', 'SUP004'),
    ('M-5001', '瓦楞纸箱', '五层 400×300×250', '个', '包装材料', 'SUP005'),
    ('M-5002', '珍珠棉内衬', 'EPE 20mm', '张', '包装材料', 'SUP005'),
    ('M-5003', '打包胶带', '48mm×100m', '卷', '包装材料', 'SUP005'),
    ('M-6001', '电源线', '3×0.75mm² 1.5m', '条', '线材', 'SUP006'),
    ('M-6002', '信号线束', '4P 300mm', '条', '线材', 'SUP006'),
    ('M-7001', '镀锌螺栓 M6', 'M6×20 8.8级', '个', '标准件', 'SUP007'),
    ('M-7002', '弹簧垫圈', 'M6', '个', '标准件', 'SUP007'),
    ('M-8001', 'LED 灯珠', '2835 白光', '个', '电子元件', 'SUP008'),
    ('M-8002', '驱动 IC', 'BP2832A', '个', '电子元件', 'SUP008'),
    ('M-8003', '散热铝基板', '1.0mm 单面', '块', '电子元件', 'SUP008'),
]

PRODUCTS = [
    ('P-2001', '家用净水器 RO-400G', '400G 白色', '台', '小家电'),
    ('P-2002', '空气炸锅 AF-5L', '5L 黑色', '台', '小家电'),
    ('P-2003', '智能电饭煲 RC-4L', '4L 香槟金', '台', '小家电'),
    ('P-2004', '直流无刷电机', 'BLDC-24V', '台', '电机'),
    ('P-2005', 'LED 面板灯', '36W 600×600', '套', '照明'),
    ('P-2006', '控制主板组件', 'PCBA-V3', '块', '电子组件'),
]

INSPECT_ITEMS = [
    ('QC-001', '外观检查', '定性', '', '无划伤、无变形、无色差', None, None, '目视全检，无上述缺陷判合格'),
    ('QC-002', '长度尺寸', '定量', 'mm', '100.0', 99.5, 100.5, '实测值在 99.5~100.5 判合格'),
    ('QC-003', '厚度', '定量', 'mm', '1.2', 1.10, 1.30, '实测值在 1.10~1.30 判合格'),
    ('QC-004', '硬度', '定量', 'HRB', '75', 70, 80, '实测值在 70~80 判合格'),
    ('QC-005', '电阻值', '定量', 'Ω', '10000', 9900, 10100, '实测值在 9900~10100 判合格'),
    ('QC-006', '电容值', '定量', 'nF', '100', 95, 105, '实测值在 95~105 判合格'),
    ('QC-007', '焊点质量', '定性', '', '饱满光亮无虚焊', None, None, '目视确认，无虚焊判合格'),
    ('QC-008', '装配间隙', '定量', 'mm', '0.5', 0.2, 0.8, '实测值在 0.2~0.8 判合格'),
    ('QC-009', '通电测试', '定性', '', '功能正常无异常', None, None, '通电 30 秒，功能正常判合格'),
    ('QC-010', '包装完整性', '定性', '', '无破损、标识清晰', None, None, '目视确认'),
    ('QC-011', '含水率', '定量', '%', '0.2', 0.0, 0.5, '实测值在 0~0.5 判合格'),
    ('QC-012', '色差 ΔE', '定量', '', '1.0', 0.0, 2.0, 'ΔE≤2.0 判合格'),
]

DEFECT_REASONS = [
    ('DR-01', '来料尺寸超差', '来料'), ('DR-02', '外观划伤', '制程'),
    ('DR-03', '焊接虚焊', '制程'), ('DR-04', '装配错位', '制程'),
    ('DR-05', '材料杂质', '来料'), ('DR-06', '包装破损', '物流'),
]

FAILURE_MODES = [
    ('FM-01', '外观', '表面划伤'), ('FM-02', '外观', '色差超标'),
    ('FM-03', '功能', '不通电'), ('FM-04', '功能', '异响'),
    ('FM-05', '尺寸', '尺寸超差'), ('FM-06', '性能', '漏水'),
]

COMPLAINT_TYPES = [
    ('CT-01', '品质异常', '产品功能或外观不符合规格要求'),
    ('CT-02', '交付异常', '交期延误或数量短缺'),
    ('CT-03', '包装破损', '运输过程中包装损坏'),
    ('CT-04', '文件缺失', '随货文件不齐全'),
    ('CT-05', '服务投诉', '售后响应不及时'),
]

FAULT_LOCATIONS = [
    ('下料', '尺寸偏差'), ('冲压', '模具磨损'), ('注塑', '缩水变形'),
    ('焊接', '虚焊漏焊'), ('装配', '漏装错装'), ('包装', '标签错误'),
]

WORKSHOPS = [('一号车间', '甲班', '刘建国', '生产部'), ('一号车间', '乙班', '王海涛', '生产部'),
             ('二号车间', '甲班', '李国强', '生产部'), ('二号车间', '丙班', '周文斌', '生产部'),
             ('品质检验区', 'IQC 检验组', '陈静', '品质部'), ('品质检验区', '制程检验组', '赵敏', '品质部'),
             ('工艺技术区', '工艺组', '孙杰', '技术部')]

PROCESSES = [('GY-01', '下料', '一号车间', 10), ('GY-02', '冲压', '一号车间', 20),
             ('GY-03', '注塑', '二号车间', 30), ('GY-04', '焊接', '二号车间', 40),
             ('GY-05', '装配', '二号车间', 50), ('GY-06', '包装', '二号车间', 60)]

WAREHOUSES = [('WH-01', '原料仓', 'A区1-10架', '张明'), ('WH-02', '半成品仓', 'B区1-8架', '李红'),
              ('WH-03', '成品仓', 'C区1-12架', '王强')]

DISPOSALS = [('DP-01', '退货'), ('DP-02', '让步接收'), ('DP-03', '返工'),
             ('DP-04', '返修'), ('DP-05', '报废'), ('DP-06', '挑选'), ('DP-07', '特采')]


def _d(days_ago):
    return (datetime.date.today() - datetime.timedelta(days=days_ago)).strftime('%Y-%m-%d')


def _dt(days_ago, hour=9):
    return '%s %02d:%02d:00' % (_d(days_ago), hour, random.choice([5, 15, 30, 45]))


def load_demo():
    repo._REF_CACHE.clear()
    conn0 = db.get_conn()
    try:
        cnt = conn0.execute('SELECT COUNT(*) c FROM ins_iqc').fetchone()['c']
        cnt2 = conn0.execute('SELECT COUNT(*) c FROM d8_complaint').fetchone()['c']
    finally:
        conn0.close()
    if cnt or cnt2:
        raise rules.RuleError('已有业务数据，请先在设置页「清空业务数据」再灌入演示数据')

    def addm(t, d):
        """基础数据幂等写入：已存在则跳过。"""
        try:
            return repo.save_master(t, d)
        except Exception as e:
            if '已存在' in str(e):
                return None
            raise

    # ---------------- 基础数据
    for code, name, contact, phone, addr, cat in SUPPLIERS:
        addm('md_supplier', {'code': code, 'name': name, 'contact': contact,
                                         'phone': phone, 'address': addr, 'supply_category': cat})
    for code, name, contact, phone, addr in CUSTOMERS:
        addm('md_customer', {'code': code, 'name': name, 'contact': contact,
                                         'phone': phone, 'address': addr})
    for code, name, spec, unit, cat, sup in MATERIALS:
        addm('md_material', {'code': code, 'name': name, 'spec': spec, 'unit': unit,
                                         'category': cat, 'default_supplier': sup})
    for code, name, spec, unit, cat in PRODUCTS:
        addm('md_product', {'code': code, 'name': name, 'spec': spec, 'unit': unit,
                                        'category': cat})
    for code, name, loc, owner in WAREHOUSES:
        addm('md_warehouse', {'code': code, 'name': name, 'location': loc, 'owner': owner})
    for ws, team, leader, dept in WORKSHOPS:
        addm('md_workshop', {'workshop': ws, 'team': team, 'leader': leader, 'dept': dept})
    for code, name, ws, seq in PROCESSES:
        addm('md_process', {'code': code, 'name': name, 'workshop': ws, 'seq': seq})
    for code, name, method, unit, std, lo, hi, rule in INSPECT_ITEMS:
        addm('md_inspect_item', {'code': code, 'name': name, 'method': method, 'unit': unit,
                                             'standard_value': std, 'lower_limit': lo,
                                             'upper_limit': hi, 'judge_rule': rule})
    for code, name, cat in DEFECT_REASONS:
        addm('md_defect_reason', {'code': code, 'name': name, 'category': cat})
    for code, name in DISPOSALS:
        addm('md_disposal', {'code': code, 'name': name,
                                         'note': '按公司不良品处理规定执行'})
    for code, cat, mode in FAILURE_MODES:
        addm('md_failure_mode', {'code': code, 'category': cat, 'mode': mode})
    for code, name, dfn in COMPLAINT_TYPES:
        addm('md_complaint_type', {'code': code, 'name': name, 'definition': dfn})
    for proc, name in FAULT_LOCATIONS:
        addm('md_fault_location', {'process': proc, 'name': name, 'note': ''})

    conn = db.get_conn()
    try:
        item_ids = [r['id'] for r in conn.execute('SELECT id FROM md_inspect_item ORDER BY id')]
        std_ids = [r['id'] for r in conn.execute('SELECT id FROM md_sampling_std ORDER BY batch_min')]
    finally:
        conn.close()

    plans = [('PL-01', '来料常规检验方案', '物料', [0, 1, 2, 3]),
             ('PL-02', '制程巡检方案', '工序', [0, 1, 3, 7]),
             ('PL-03', '成品出厂检验方案', '产品', [0, 1, 8, 9])]
    plan_ids = []
    for code, name, obj, idxs in plans:
        pid = addm('md_inspect_plan', {
            'code': code, 'name': name, 'apply_object': obj, 'sampling_std_id': std_ids[3],
            'status': db.STATUS_ON,
            '_items': [{'item_id': item_ids[i]} for i in idxs]})
        if pid is None:
            conn2 = db.get_conn()
            try:
                r = conn2.execute('SELECT id FROM md_inspect_plan WHERE code=?', (code,)).fetchone()
                pid = r['id'] if r else plan_ids[0]
            finally:
                conn2.close()
        plan_ids.append(pid)

    # ---------------- 检验单
    def make_inspect(m, idx, days, bad=False, status='已通过'):
        mat = random.choice(MATERIALS)
        plan_id = plan_ids[idx % len(plan_ids)]
        conn = db.get_conn()
        try:
            its = conn.execute("""SELECT i.* FROM md_inspect_plan_item pi JOIN md_inspect_item i
                                  ON i.id=pi.item_id WHERE pi.plan_id=? ORDER BY pi.seq""",
                               (plan_id,)).fetchall()
        finally:
            conn.close()
        report_qty = random.choice([200, 500, 800, 1200, 2000])
        sample_qty = 20 if report_qty <= 150 else (32 if report_qty <= 280 else 50)
        items = []
        bad_rows = 0
        for k, it in enumerate(its):
            it = dict(it)
            is_bad = bad and k == 0
            if it['method'] == '定量' and it['lower_limit'] is not None:
                v = (float(it['lower_limit']) + float(it['upper_limit'])) / 2
                if is_bad:
                    v = float(it['upper_limit']) + 2
                measured = ('%.2f' % v)
            else:
                measured = ''
            items.append({'item_id': it['id'], 'item_name': it['name'], 'method': it['method'],
                          'unit': it['unit'], 'standard_value': it['standard_value'],
                          'lower_limit': it['lower_limit'], 'upper_limit': it['upper_limit'],
                          'measured_value': measured,
                          'judge': ('不合格' if is_bad else ('合格' if it['method'] == '定量' else '合格'))})
            if is_bad:
                bad_rows += 1
        data = {
            'biz_type': db.BIZ_TYPES[m][i % len(db.BIZ_TYPES[m])], 'apply_date': _d(days), 'submitter': '张伟',
            'dept': '品质部', 'workshop': '一号车间', 'team': '甲班',
            'process_name': '冲压', 'supplier': mat[5] and SUPPLIERS[int(mat[5][-1]) - 1][1],
            'customer': CUSTOMERS[0][1], 'contract_no': 'SO%s%03d' % (_d(days).replace('-', '')[2:8], idx),
            'material_code': mat[0], 'material_name': mat[1], 'spec': mat[2], 'unit': mat[3],
            'product_code': PRODUCTS[0][0], 'product_name': PRODUCTS[0][1],
            'batch_no': 'B%s%02d' % (_d(days).replace('-', '')[2:8], idx),
            'report_qty': report_qty, 'inspect_method': '抽检',
            'sampling_std_id': std_ids[3], 'sample_qty': sample_qty,
            'aql': '1.0', 'ac': 1, 're': 2, 'plan_id': plan_id,
            'defect_qty': bad_rows, 'result': '不合格' if bad_rows else '合格',
            'defect_desc': '首项尺寸超差，已判定不合格' if bad_rows else '',
            'inspector': random.choice(['李梅', '王强', '陈静', '赵磊']),
            'inspect_date': _d(days), 'approver': '刘主管', 'approve_date': _d(max(days - 1, 0)),
            'approve_opinion': '同意',
            'status': status, '_items': items,
        }
        return repo.save_row(m, data)

    n = 0
    for m in ['iqc', 'pqc', 'fqc', 'oqc', 'stock']:
        for i in range(5):
            days = 10 + i * 35 + random.randint(0, 8)
            bad = i in (1, 2, 4)
            st = '已通过' if i < 4 else '待审批'
            make_inspect(m, i, days, bad, st)
            n += 1

    # ---------------- 不良处理单
    for m in ['ncr-i', 'ncr-p', 'ncr-f', 'ncr-o', 'ncr-s']:
        ins_m = db.MODULES[m]['inspect_module']
        conn = db.get_conn()
        try:
            ins = conn.execute("""SELECT * FROM %s WHERE result='不合格' AND COALESCE(is_deleted,0)=0
                                  ORDER BY id LIMIT 3""" % db.MODULES[ins_m]['table']).fetchall()
        finally:
            conn.close()
        for i, r in enumerate(ins):
            r = dict(r)
            data = {
                'inspect_code': r['code'], 'material_code': r['material_code'],
                'material_name': r['material_name'], 'spec': r['spec'], 'batch_no': r['batch_no'],
                'defect_qty': r['defect_qty'] or 1,
                'defect_reason': random.choice([d[1] for d in DEFECT_REASONS]),
                'disposal': random.choice(['返工', '挑选', '退货', '让步接收']),
                'need_mrp': '是' if i == 0 else '否',
                'mrp_opinion': '同意按返工处理，不影响交付' if i == 0 else '',
                'owner': '王强', 'handle_date': _d(5), 'handle_opinion': '已按处理方式执行完毕',
                'result_note': '不良品已隔离处理，合格品放行',
                'status': ['已关闭', '已审批', '待审批'][i % 3],
                '_items': [{'defect_desc': '尺寸超差', 'defect_qty': 1, 'disposal': '返工'}],
            }
            repo.save_row(m, data)
            n += 1

    # ---------------- 质量问题反馈
    for i in range(6):
        mat = MATERIALS[i]
        st = ['待确认', '已转改善', '已关闭'][i % 3]
        data = {
            'source': ['来料', '制程', '成品', '客诉', '库存', '其他'][i],
            'workshop': '一号车间', 'process_name': '冲压', 'material_code': mat[0],
            'material_name': mat[1], 'product_name': PRODUCTS[0][1],
            'batch_no': 'B%02d' % (i + 1),
            'problem_type': ['外观', '尺寸', '功能', '材质', '包装', '其他'][i],
            'severity': ['一般', '严重', '轻微', '致命', '一般', '严重'][i],
            'description': '发现%s问题，影响装配与客户验收，需现场确认' % ['外观划伤', '尺寸超差', '功能异常', '材质不符', '包装破损', '标签错误'][i],
            'found_time': _dt(10 + i * 20), 'found_by': '李梅', 'dept': '品质部',
            'owner': '王强', 'due_date': _d(-3), 'is_valid': '属实' if st != '待确认' else '待确认',
            'confirm_opinion': '现场确认属实' if st != '待确认' else '',
            'status': st,
        }
        rid = repo.save_row('feedback', data)
        if st == '已转改善':
            pass
        n += 1

    # ---------------- 质量问题改善
    for i in range(3):
        data = {
            'feedback_code': 'QR%s001' % _d(30).replace('-', '')[2:],
            'problem_summary': '来料尺寸超差导致装配困难',
            'dept': '品质部', 'owner': '王强', 'due_date': _d(-7),
            'cause_analysis': '1. 供应商模具磨损未及时保养\n2. 来料检验抽样比例偏低\n3. 供应商首件确认流于形式',
            'temp_action': '对在库批次全检挑选，隔离不良品',
            'long_action': '要求供应商增加模具保养频次，来料检验改为加严抽样',
            'done_date': _d(5),
            'verify_result': ['有效', '无效', '继续观察'][i],
            'verify_opinion': '连续三批来料合格，改善有效' if i == 0 else '仍有少量超差，需继续整改',
            'verify_date': _d(3), 'verifier': '刘主管',
            'status': ['已关闭', '整改中', '待验证'][i],
        }
        repo.save_row('improve', data)
        n += 1

    # ---------------- 8D 客诉
    d8_rows = [
        (0, '结案(D8)', CUSTOMERS[0], PRODUCTS[0], '漏水', '性能', '严重', 60, True),
        (1, '围堵(D3)', CUSTOMERS[1], PRODUCTS[1], '不通电', '功能', '致命', 40, False),
        (2, '根因(D4)', CUSTOMERS[2], PRODUCTS[2], '异响', '功能', '一般', 20, False),
        (3, '标准化(D7)', CUSTOMERS[3], PRODUCTS[4], '色差超标', '外观', '一般', 90, False),
    ]
    for i, st, cus, prod, mode, cat, sev, days, closed in d8_rows:
        data = {
            'complaint_time': _dt(days, 10),
            'customer': cus[1], 'customer_contact': cus[2], 'customer_title': '品质经理',
            'customer_phone': cus[3], 'contract_no': 'SO2026%04d' % (1000 + i),
            'product_name': prod[1], 'failure_category': cat, 'failure_mode': mode,
            'complaint_type': '品质异常', 'severity': sev,
            'd0_response': '24 小时内响应，成立专项小组', 'd0_time': _dt(days - 1, 9), 'd0_owner': '刘主管',
            'd1_members': '刘主管/组长；王强/品质；李梅/工程', 'd1_leader': '刘主管',
            'd1_time': _dt(days - 1, 14),
            'd2_desc': '客户反馈产品%s，批量使用中出现异常' % mode, 'd2_qty': 35,
            'd2_impact': '影响客户产线停线 4 小时', 'd2_time': _dt(days - 2, 10),
            'd3_action': '对库存与在途批次全检，暂停发货', 'd3_owner': '王强',
            'd3_due': _d(days - 3), 'd3_verify': '已完成全检，未再发现异常',
            'd4_why1': '为什么出现%s？→ 装配工序参数漂移' % mode,
            'd4_why2': '为什么参数漂移？→ 设备未按期点检',
            'd4_why3': '为什么未点检？→ 点检表未纳入班组考核',
            'd4_why4': '为什么未纳入考核？→ 制度未更新',
            'd4_why5': '为什么制度未更新？→ 缺少变更评审机制',
            'd4_cause_occur': '设备点检制度缺失，参数漂移未被发现',
            'd4_out_why1': '为什么未检出？→ 终检未覆盖该项目',
            'd4_out_why2': '为什么未覆盖？→ 检验方案未随设计变更更新',
            'd4_out_why3': '为什么未更新？→ 变更未同步品质部',
            'd4_out_why4': '为什么未同步？→ 无变更通知流程',
            'd4_out_why5': '为什么无流程？→ ECN 流程执行不到位',
            'd4_cause_outflow': 'ECN 变更未同步至检验方案，导致漏检',
            'd4_summary': '产生原因：点检缺失；流出原因：ECN 未同步检验方案',
            'd5_action': '增加设备点检项并纳入考核；ECN 变更强制同步品质部',
            'd5_owner': '李梅', 'd5_due': _d(days - 10), 'd5_cost': 12000,
            'd6_verify_method': '连续 3 批 100% 检验 + 客户试用', 'd6_verify_result': '未再发生同类问题',
            'd6_data': '连续 3 批合格率 100%', 'd6_date': _d(days - 20),
            'd7_standard_update': '更新《设备点检规范》《ECN 管理流程》', 'd7_fmea_code': '',
            'd7_train': '对班组长与检验员培训 2 场，共 18 人',
            'd8_cost_total': 26000, 'd8_saving': 86000,
            'd8_lessons': '变更管理是质量风险的源头，必须流程化闭环',
            'd8_close_opinion': '改善有效，同意结案',
            'close_date': _d(days - 30) if closed else None,
            'status': st,
            'd0_done_time': _dt(days - 1, 9), 'd0_owner_mark': '',
        }
        data.pop('d0_owner_mark', None)
        base_dt = datetime.datetime.now() - datetime.timedelta(days=days)
        step_hours = {'d0': 1, 'd1': 4, 'd2': 8, 'd3': 20, 'd4': 60, 'd5': 120,
                      'd6': 360, 'd7': 480, 'd8': 670}
        cur_idx = db.D8_STATUS_LIST.index(st) if st in db.D8_STATUS_LIST else 0
        for si, sk in enumerate(['d0', 'd1', 'd2', 'd3', 'd4', 'd5', 'd6', 'd7', 'd8']):
            if si > cur_idx:
                continue
            dt2 = base_dt + datetime.timedelta(hours=step_hours[sk])
            if dt2 > datetime.datetime.now():
                dt2 = datetime.datetime.now()
            data[sk + '_done_time'] = dt2.strftime('%Y-%m-%d %H:%M:%S')
            if sk in ('d0', 'd1', 'd3', 'd5'):
                data[sk + '_owner'] = {'d0': '刘主管', 'd1': '刘主管',
                                       'd3': '王强', 'd5': '李梅'}[sk]
        rid = repo.save_row('d8', data)
        if closed and not data['d7_fmea_code']:
            pass
        n += 1

    # ---------------- FMEA
    for i in range(5):
        s = [8, 7, 6, 9, 5][i]
        o = [4, 5, 3, 6, 2][i]
        d = [3, 4, 5, 2, 4][i]
        data = {
            'product_name': PRODUCTS[i % len(PRODUCTS)][1],
            'process_name': PROCESSES[i % len(PROCESSES)][1],
            'failure_mode': FAILURE_MODES[i % len(FAILURE_MODES)][2],
            'failure_effect': '客户使用时功能异常，导致退货',
            'severity_s': s, 'occurrence_o': o, 'detection_d': d,
            'current_control': '终检 100% 通电测试',
            'recommend_action': '增加过程参数监控与首件确认',
            'owner': '李梅', 'due_date': _d(-10),
            'source_d8_code': '8D%s001' % _d(d8_rows[0][7]).replace('-', '')[2:] if i == 0 else '',
            'status': '已关闭' if i < 2 else '草稿',
        }
        repo.save_row('fmea', data)
        n += 1
    return n


TABLES_BIZ = [db.MODULES[m]['table'] for m in db.BUSINESS_ORDER]


def clear_all():
    conn = db.get_conn()
    try:
        for t in TABLES_BIZ:
            conn.execute('DELETE FROM %s' % t)
        conn.execute('DELETE FROM ins_item')
        conn.execute('DELETE FROM ncr_detail')
        conn.execute('DELETE FROM sys_attachment')
        conn.execute('DELETE FROM sys_counter')
        conn.execute("DELETE FROM sqlite_sequence WHERE name IN (%s)"
                     % ','.join(["'%s'" % t for t in TABLES_BIZ + ['ins_item', 'ncr_detail']]))
        conn.commit()
    finally:
        conn.close()
    repo._REF_CACHE.clear()


if __name__ == '__main__':
    db.init_db()
    print('演示数据导入：', load_demo())
