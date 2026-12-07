# -*- coding: utf-8 -*-
"""首件检验（pqc）与发货检验（oqc）的报告模板定义。

每个模板只描述“这张表长什么样、要填哪些格”，不含业务逻辑。
key 存在 ins_pqc.tpl_key / ins_oqc.tpl_key，填写内容整体存 tpl_json。
"""


def H(n, label, t='text', w=1, req=False, suffix='', options=None, placeholder=''):
    d = {'n': n, 'label': label, 'type': t, 'w': w, 'req': req,
         'suffix': suffix, 'placeholder': placeholder}
    if options:
        d['options'] = options
    return d


def CR(g, item, req='', mode='plain', options=None, fields=None, nores=False, certs=None):
    d = {'g': g, 'item': item, 'req': req, 'mode': mode, 'nores': nores}
    if options:
        d['options'] = options
    if fields:
        d['fields'] = fields
    if certs:
        d['certs'] = certs
    return d


def MR(item, std='', samples=4):
    return {'item': item, 'std': std, 'samples': samples}


def PH(n, label, req=False):
    return {'n': n, 'label': label, 'req': req}


def SG(n, label, date=False, date_only=False):
    return {'n': n, 'label': label, 'date': date, 'date_only': date_only}


def _conclusion(options, disposition=None, extras=None):
    return {'type': 'conclusion', 'options': options,
            'disposition': disposition or [], 'extras': extras or []}


def _sign(roles):
    return {'type': 'sign', 'roles': roles}


# ================================================================ OQC 发货检验
def _oqc(key, label, title, per_label, total_label, items, photos, required):
    return {
        'module': 'oqc', 'key': key, 'label': label, 'title': title, 'form_no': 'FM-OQC-01',
        'header': [
            H('order_no', '销售订单号', w=2),
            H('order_qty', '订单数量', 'number', suffix='PCS'),
            H('inspect_date', '检验日期', 'date', req=True),
            H('product_model', '产品名称/型号', w=2, req=True),
            H('per_qty', per_label, 'number'),
            H('total_qty', total_label, 'number'),
            H('inspect_qty', '送检数量', 'number', suffix='PCS', req=True),
            H('sampling', '抽样方案', 'select', options=['全检', '抽检', '其它'], req=True),
            H('sample_qty', '抽检数量', 'number', suffix='PCS'),
        ],
        'blocks': [
            {'type': 'check', 'title': '检验项目', 'rows': items},
            _conclusion(['合格', '不合格'], extras=[
                {'n': 'corrective', 'label': '不合格纠正预防措施'},
                {'n': 'confirm', 'label': '不合格处理结果确认'},
                {'n': 'remark', 'label': '备注 Remarks'},
            ]),
            _sign([SG('tab', '制表'), SG('inspector', '检验员')]),
            {'type': 'photos', 'title': '', 'slots': photos},
        ],
        'required_photos': required,
    }


_OQC_COMMON_HEAD = None

OQC_TEMPLATES = [
    _oqc('plastic_box', '塑料盒', '塑料盒成品出货检验报告', '每箱 PCS', '共 箱', [
        CR('外观检验', '塑料盒外表', '塑料盒外表 / Plastic Box Exterior', 'defects',
           ['脏污', '胶渍', '刮花', '掉漆', '脱色', '变形', '裂痕破损', '其他']),
        CR('外观检验', '塑料盒内部', '塑料盒内部 / Plastic Box Interior', 'defects',
           ['粘胶', '偏位', '脱落', '掉件', '错装', '其他']),
        CR('外观检验', '塑料盒材质', '塑料盒材质 / Plastic Box Material', 'defects',
           ['无印字', '印字模糊', '其他']),
        CR('装配', '底座、支架', '底座、支架 / Base, Bracket', 'defects',
           ['松动', '对装不到位', '漏螺丝', '少配件', '其他']),
        CR('性能测试', '参数测试', '≤电压 / ≤电流 / ≤最大功率'),
        CR('性能测试', '阻燃测试', '阻燃测试 / Flame Retardant Test'),
        CR('性能测试', '抗跌测试', '抗跌测试 / Impact Resistance Test'),
        CR('包装检验', '称重', '塑料盒 ___ KG，箱 ___ KG', 'fields',
           fields=[{'n': 'net', 'label': '单件 KG'}, {'n': 'box', 'label': '整箱 KG'}]),
        CR('包装检验', '包装方式', '包装方式 / Packaging Method', 'choice',
           ['PE袋', '内箱', '外箱', '木箱', '其他']),
        CR('包装检验', '印刷规范正确清晰', '□不符合订单要求 / □模糊 / □断线 / □重影', 'defects',
           ['不符合订单要求', '模糊', '断线', '重影']),
        CR('包装检验', '包装外观', '□破损 / □变形 / □漏标识 / □脏污 / □其他', 'defects',
           ['破损', '变形', '漏标识', '脏污', '其他']),
    ], [
        PH('p45', '产品45°角 Product 45°Angle', True),
        PH('top', '俯视图 Top View'),
        PH('rear', '背视图 Rear View'),
        PH('inner', '内部刻字图 Internal Engraving'),
        PH('label', '标签图 Label Diagram', True),
        PH('pack', '实装图 Product Packaging', True),
        PH('open', '开箱照 Unboxing Photo', True),
        PH('side', '侧唛 Side Mark'),
        PH('main', '正唛 Main Mark', True),
        PH('carton45', '外箱45°照 Packaging 45°Angle'),
    ], ['p45', 'label', 'pack', 'open', 'main']),

    _oqc('terminal', '浸塑端子', '端子成品出货检验报告', '每箱 PCS', '共 箱', [
        CR('外观检验', '产品外表', '产品外表 / Products Exterior', 'defects',
           ['脏污', '刮花', '变形', '破损', '烧焦', '其他']),
        CR('外观检验', '产品内部', '产品内部 / Products Interior', 'defects',
           ['气泡', '气孔', '厚度', '偏位', '裂痕', '其他']),
        CR('外观检验', '材质', '材质 / Material', 'defects',
           ['生熟度', '切口不整齐', '杂质', '色差', '其他']),
        CR('装配', '螺丝、黄油、防尘盖', '螺丝、黄油、防尘盖 / Screw Grease Dust Cap', 'defects',
           ['漏防尘盖', '漏打黄油', '漏螺丝', '滑丝']),
        CR('性能测试', '参数测试', '≤电压 / ≤电流 / ≤最大功率'),
        CR('性能测试', '阻燃测试', '阻燃测试 / Flame Retardant Test'),
        CR('性能测试', '扭力测试', '扭力测试 / Torque Test'),
        CR('包装检验', '称重', '端子 ___ KG，箱 ___ KG', 'fields',
           fields=[{'n': 'net', 'label': '单件 KG'}, {'n': 'box', 'label': '整箱 KG'}]),
        CR('包装检验', '包装方式', '包装方式 / Packaging Method', 'choice',
           ['内箱', '外箱', '木箱', '其他']),
        CR('包装检验', '印刷规范正确清晰', '□不符合订单要求 / □模糊 / □断线 / □重影', 'defects',
           ['不符合订单要求', '模糊', '断线', '重影']),
        CR('包装检验', '包装外观', '□破损 / □变形 / □漏标识 / □脏污 / □其他', 'defects',
           ['破损', '变形', '漏标识', '脏污', '其他']),
    ], [
        PH('p45', '产品45°角 Product 45°Angle', True),
        PH('top', '俯视图 Top View'),
        PH('rear', '背视图 Rear View'),
        PH('inner', '内部刻字图 Internal Engraving'),
        PH('label', '标签图 Label Diagram', True),
        PH('pack', '实装图 Product Packaging', True),
        PH('open', '开箱照 Unboxing Photo', True),
        PH('side', '侧唛 Side Mark'),
        PH('main', '正唛 Main Mark', True),
        PH('carton45', '外箱45°照 Packaging 45°Angle'),
    ], ['p45', 'label', 'pack', 'open', 'main']),

    _oqc('hose', '塑筋软管', '塑筋管成品出货检验报告', '每捆 PCS', '共 捆', [
        CR('外观检验', '管材外表', '管材外表 / Tube Surface', 'defects',
           ['脏污', '刮花', '变形', '破损', '烧焦', '气泡', '气孔', '偏位', '裂痕', '杂质', '色差']),
        CR('外观检验', '外径', '符合UL1660标准，外径：', 'choice',
           ['3/4" 26.16-26.67', '1/2" 20.83-21.34', '1" 32.77-33.40']),
        CR('外观检验', '内径', '符合UL1660标准，内径：', 'choice',
           ['3/4" 20.83-21.34', '1/2" 15.8-16.31', '1" 26.44-27.08']),
        CR('包装检验', '包装方式', '包装方式 / Packaging Method', 'choice', ['捆', '箱', '其他']),
        CR('包装检验', '印刷规范正确清晰', '□不符合订单要求 / □模糊 / □断线 / □重影', 'defects',
           ['不符合订单要求', '模糊', '断线', '重影']),
        CR('包装检验', '包装外观', '□破损 / □变形 / □漏标识 / □脏污 / □其他', 'defects',
           ['破损', '变形', '漏标识', '脏污', '其他']),
        CR('装配', '管接头', '管接头 / Conduit Connector', 'defects',
           ['松动', '对装不到位', '少配件', '其他']),
        CR('性能测试', '阻燃测试', '符合UL1660阻燃性能要求'),
        CR('性能测试', '拉伸测试', '符合UL1660拉伸与断裂伸长率性能要求'),
    ], [
        PH('p45', '管材45°照 45°Elbow Tube', True),
        PH('mark', '管体印字 Tube Marking'),
        PH('od', '外径照 Outer Diameter', True),
        PH('id', '内径照 Inner Diameter'),
        PH('label', '标签照 Label Photo', True),
        PH('weight', '称重照 Weight Photo', True),
    ], ['p45', 'od', 'label', 'weight']),

    _oqc('corrugated', '波纹管', '波纹管成品出货检验报告', '每捆 PCS', '共 捆', [
        CR('外观检验', '管材外表', '管材外表 / Tube Surface', 'defects',
           ['脏污', '刮花', '变形', '破损', '烧焦', '气泡', '气孔', '偏位', '裂痕', '杂质', '色差']),
        CR('外观检验', '外径', '符合UL1653标准，外径：', 'choice',
           ['3/4" 26.42-26.92', '1/2" 21.13-21.54', '1" 33.15-33.66']),
        CR('外观检验', '内径', '符合UL1653标准，内径：', 'choice',
           ['3/4" 19.66-21.18', '1/2" 14.58-16.00', '1" 25.37-26.90']),
        CR('包装检验', '包装方式', '包装方式 / Packaging Method', 'choice', ['捆', '箱', '其他']),
        CR('包装检验', '印刷规范正确清晰', '□不符合订单要求 / □模糊 / □断线 / □重影', 'defects',
           ['不符合订单要求', '模糊', '断线', '重影']),
        CR('包装检验', '包装外观', '□破损 / □变形 / □漏标识 / □脏污 / □其他', 'defects',
           ['破损', '变形', '漏标识', '脏污', '其他']),
        CR('装配', '管接头', '管接头 / Conduit Connector', 'defects',
           ['松动', '对装不到位', '少配件', '其他']),
        CR('性能测试', '阻燃测试', '符合UL1653阻燃性能要求'),
        CR('性能测试', '抗压与弯曲测试', '符合UL1653抗压测试性能要求'),
    ], [
        PH('p45', '管材45°照 45°Elbow Tube', True),
        PH('mark', '管体印字 Tube Marking'),
        PH('od', '外径照 Outer Diameter', True),
        PH('id', '内径照 Inner Diameter'),
        PH('label', '标签照 Label Photo', True),
        PH('weight', '称重照 Weight Photo', True),
    ], ['p45', 'od', 'label', 'weight']),

    _oqc('pvc_pallet', 'PVC硬管弯管打托', 'PVC硬管成品出货检验报告', '每托 PCS', '共 托', [
        CR('外观检验', '管材外表', '管材外表 / Tube Surface', 'defects',
           ['脏污', '刮花', '变形', '破损', '气泡', '气孔', '裂痕', '杂质', '色差']),
        CR('外观检验', '内外径', '符合UL651标准 / Complies with UL651 standard', 'plain'),
        CR('外观检验', '弯曲角度', '符合UL651标准，公差值 ±2°'),
        CR('包装检验', '包装方式', '包装方式 / Packaging Method', 'choice', ['托', '根', '箱']),
        CR('包装检验', '印刷规范正确清晰', '□不符合订单要求 / □模糊 / □断线 / □重影', 'defects',
           ['不符合订单要求', '模糊', '断线', '重影']),
        CR('包装检验', '包装外观', '□破损 / □变形 / □漏标识 / □脏污 / □其他', 'defects',
           ['破损', '变形', '漏标识', '脏污', '其他']),
        CR('装配', '管接头', '管接头 / Conduit Connector', 'defects',
           ['松动', '对装不到位', '少配件', '其他']),
        CR('性能测试', '阻燃测试', '符合UL651阻燃性能要求'),
        CR('性能测试', '抗压测试', '符合UL651抗压测试性能要求'),
    ], [
        PH('p45', '管材45°照 45°Elbow Tube', True),
        PH('mark', '管体印字 Tube Marking'),
        PH('od', '外径照 Outer Diameter', True),
        PH('id', '内径照 Inner Diameter'),
        PH('label', '标签照 Label Photo', True),
        PH('weight', '称重照 Weight Photo', True),
    ], ['p45', 'od', 'label', 'weight']),

    _oqc('pvc_carton', 'PVC硬管弯管装箱', 'PVC弯管成品出货检验报告', '每箱 PCS', '共 箱', [
        CR('外观检验', '管材外表', '管材外表 / Tube Surface', 'defects',
           ['脏污', '刮花', '变形', '破损', '气泡', '气孔', '裂痕', '杂质', '色差']),
        CR('外观检验', '内外径', '符合UL651标准 / Complies with UL651 standard', 'plain'),
        CR('外观检验', '弯曲角度', '符合UL651标准，公差值 ±2°'),
        CR('包装检验', '包装方式', '包装方式 / Packaging Method', 'choice', ['托', '根', '箱']),
        CR('包装检验', '印刷规范正确清晰', '□不符合订单要求 / □模糊 / □断线 / □重影', 'defects',
           ['不符合订单要求', '模糊', '断线', '重影']),
        CR('包装检验', '包装外观', '□破损 / □变形 / □漏标识 / □脏污 / □其他', 'defects',
           ['破损', '变形', '漏标识', '脏污', '其他']),
        CR('装配', '管接头', '管接头 / Conduit Connector', 'defects',
           ['松动', '对装不到位', '少配件', '其他']),
        CR('性能测试', '阻燃测试', '符合UL651阻燃性能要求'),
        CR('性能测试', '抗压测试', '符合UL651抗压测试性能要求'),
    ], [
        PH('p45', '管材45°照 45°Elbow Tube', True),
        PH('mark', '管体印字 Tube Marking'),
        PH('od', '外径照 Outer Diameter', True),
        PH('id', '内径照 Inner Diameter'),
        PH('label', '标签图 Label Diagram', True),
        PH('weight', '称重照 Weight Photo', True),
        PH('open', '开箱照 Unboxing Photo', True),
        PH('side', '侧唛 Side Mark'),
        PH('main', '正唛 Main Mark', True),
        PH('carton45', '外箱45°照 Packaging 45°Angle'),
    ], ['p45', 'label', 'open', 'main']),
]


# ================================================================ FAI 首件检验
# 首件范本中 注塑 / 装配 / 制管 的认证标识原图（从回收站恢复的 xlsx 中提取）
CERT_ITEMS = [
    {'n': 'cetl', 'label': 'cETL US', 'src': '/assets/certs/cert_cetl.png'},
    {'n': 'etl', 'label': 'ETL US', 'src': '/assets/certs/cert_etl.png'},
    {'n': 'cul', 'label': 'cUL US', 'src': '/assets/certs/cert_cul.png'},
    {'n': 'ul', 'label': 'UL LISTED', 'src': '/assets/certs/cert_ul.png'},
]


def _fai(key, label, title, header, blocks, layout=''):
    d = {'module': 'pqc', 'key': key, 'label': label, 'title': title,
         'form_no': 'FM-QC-09', 'header': header, 'blocks': blocks,
         'required_photos': []}
    if layout:
        d['layout'] = layout      # card = 手机端卡片式版式（编号小节 + 每项一卡）
    return d


_FAI_CONCLUSION = _conclusion(['合格', '不合格'], ['报废', '退修'],
                              [{'n': 'remark', 'label': '备注'}])

FAI_TEMPLATES = [
    _fai('injection', '注塑', '注塑首件检验记录表', [
        H('product_model', '型号', w=3, req=True), H('inspect_date', '检测日期', 'date', req=True),
    ], [
        {'type': 'check', 'title': '检验项目', 'layout': 'card',
         'hint': '逐项填写现场检测结果，并完成判定。', 'badge': '未判定行填合格',
         'rows': [
            CR('标识', '认证标识', '', 'certs', nores=True, certs=CERT_ITEMS),
            CR('标识', '客户LOGO型号', '', 'text', nores=True),
            CR('标识', '灵天型号', '', 'text', nores=True),
            CR('标识', '原料名称', '', 'text', nores=True),
            CR('标识', '认证号', '', 'text', nores=True),
            CR('标识', '月轮', '', 'text', nores=True),
            CR('标识', '单件净重', '', 'text', nores=True),
            CR('标识', '产地', '', 'text', nores=True),
            CR('外观', '产品颜色', '与样品核对是否一致', 'pf'),
            CR('外观', '熔接缝', '无开裂、烧焦、变色等现象', 'pf'),
            CR('外观', '飞边', '无明显飞边', 'pf'),
            CR('外观', '拉伤', '不允许有拉白、拉裂及划伤现象', 'pf'),
            CR('外观', '杂质', '无杂质', 'pf'),
            CR('外观', '收缩', '不允许内外表面有凹凸不平现象', 'pf'),
            CR('外观', '嵌件', '不允许有发黑、生锈、缺口、裂缝等', 'pf'),
            CR('外观', '色差', '不允许有色泽不均、分解变色等缺陷', 'pf'),
            CR('包装', '嵌件', '', 'text', nores=True),
            CR('包装', '钉子型号', '', 'text', nores=True),
            CR('包装', '装配', '', 'pf'),
            CR('包装', '3米跌落测试', '', 'pf'),
            CR('包装', '阻燃测试', '', 'pf'),
        ]},
        {'type': 'measure', 'title': '尺寸项目', 'layout': 'card',
         'hint': '填写标准、公差、1-5 个实测点和判定。', 'badge': '未判定行填合格',
         'rows': [
             MR('外形尺寸（长mm）', '', 5), MR('宽mm', '', 5), MR('高mm', '', 5), MR('壁厚mm', '', 5),
             MR('包装标准尺寸', '', 5), MR('包装实际尺寸', '', 5),
         ]},
        _conclusion(['合格', '不合格'], ['报废', '退修'], [{'n': 'remark', 'label': '备注'}]),
        _sign([SG('operator', '操作员'), SG('leader', '班组长'), SG('qc', '质检')]),
    ], layout='card'),

    _fai('assembly', '装配', '装配首件检验报告', [], [
        {'type': 'check', 'title': '检测项目', 'rows': [
            CR('标识', '认证标识', '', 'certs', nores=True, certs=CERT_ITEMS),
            CR('标识', '认证号', '', 'text', nores=True),
            CR('标识', '客户 / LOGO型号', '', 'text', nores=True),
            CR('标识', '灵天型号', '', 'text', nores=True),
            CR('标识', '原料名称', '原料名称 / 颜色', 'fields',
               fields=[{'n': 'material', 'label': '原料名称'}, {'n': 'color', 'label': '颜色'}], nores=True),
            CR('标识', '装率', '', 'text', nores=True),
            CR('标识', '产地', '', 'text', nores=True),
            CR('标识', '纸箱规格', '', 'text', nores=True),
            CR('外观', '印字信息', '印刷内容与客户信息是否一致；字体清晰、信息完整、无掉色染色', 'pf'),
            CR('外观', '外观', '外观不得出现脏污、刮花、杂质、色差', 'pf'),
            CR('尺寸', '外箱尺寸', '长 / 宽 / 高 mm', 'fields',
               fields=[{'n': 'l', 'label': '长mm'}, {'n': 'w', 'label': '宽mm'}, {'n': 'h', 'label': '高mm'}], nores=True),
            CR('尺寸', '标准尺寸', '', 'text', nores=True),
            CR('尺寸', '实际尺寸', '', 'text', nores=True),
            CR('装配', '嵌件', '', 'pf'),
            CR('装配', '装配', '', 'pf'),
            CR('装配', '钉子型号', '', 'text', nores=True),
            CR('装配', '3米跌落测试', '', 'pf'),
        ]},
        _FAI_CONCLUSION,
        _sign([SG('leader', '组长'), SG('inspector', '检验员'), SG('date', '检验日期', date_only=True)]),
    ]),

    _fai('cnc', 'CNC铝件加工', 'CNC铝件加工首件检验报告', [
        H('product_model', '型号', w=3, req=True), H('inspect_date', '检测日期', 'date', req=True),
    ], [
        {'type': 'check', 'title': '检验项目', 'layout': 'card',
         'hint': '所有项目完成判定后才能提交。', 'badge': '未判定行填合格',
         'rows': [
             CR('', '外观', '无毛刺、无划伤，表面洁净', 'plain'),
             CR('', '结构', '牙孔无明显损伤变形', 'plain'),
             CR('', '牙孔止通规', '', 'plain'),
             CR('', '浸塑夹具适配', '', 'plain'),
             CR('', '螺丝适配', '', 'plain'),
         ]},
        {'type': 'measure', 'title': '尺寸项目', 'layout': 'card',
         'hint': '填写标准、公差、1-5 个实测点和判定。', 'badge': '未判定行填合格',
         'rows': [
             MR('外形尺寸（长mm）', '', 5), MR('宽mm', '', 5), MR('高mm', '', 5), MR('线径mm', '', 5),
         ]},
        _conclusion(['合格', '不合格'], ['报废', '退修'], [{'n': 'remark', 'label': '备注'}]),
        _sign([SG('operator', '操作员'), SG('leader', '班组长'), SG('qc', '质检')]),
    ], layout='card'),

    _fai('tube', '制管', '制管首件检验报告', [
        H('product_model', '型号', w=3, req=True), H('inspect_date', '检测日期', 'date', req=True),
    ], [
        {'type': 'check', 'title': '检测项目', 'rows': [
            CR('标识', '认证标识', '', 'certs', nores=True, certs=CERT_ITEMS),
            CR('标识', '认证号', '', 'text', nores=True),
            CR('标识', '颜色', '', 'text', nores=True),
            CR('标识', '印字信息', '印刷内容与客户信息是否一致；字体清晰、信息完整、无掉色染色', 'pf'),
            CR('外观', '外观', '外观不得出现脏污、刮花、杂质、色差、气泡、气孔', 'pf'),
            CR('外观', '筋条', '螺旋塑筋和管壁基材是否熔合，弯折后筋和管壁是否撕开、分层', 'pf'),
        ]},
        {'type': 'measure', 'title': '外形尺寸', 'rows': [
            MR('外径', 'mm', 1), MR('内径', 'mm', 1), MR('壁厚', 'mm', 1),
        ]},
        {'type': 'check', 'title': '性能', 'rows': [
            CR('性能', '阻燃', '', 'pf'),
            CR('性能', '组装', '', 'pf'),
            CR('性能', '拉伸', '', 'pf'),
        ]},
        _FAI_CONCLUSION,
        _sign([SG('operator', '操机员'), SG('inspector', '检验员')]),
    ]),

    _fai('coating', '浸塑', '浸塑首件检验表', [
        H('product_model', '型号', w=3, req=True), H('inspect_date', '检测日期', 'date', req=True),
    ], [
        {'type': 'check', 'title': '外观', 'rows': [
            CR('外观', '外观', '表面光洁，无流痕、无气孔、包胶无烤焦鼓包', 'pf'),
            CR('外观', '治具与铝件连接', '治具与铝件连接紧密，无漏胶', 'pf'),
            CR('外观', '包胶熟度', '切面光亮，不灰暗', 'pf'),
        ]},
        {'type': 'measure', 'title': '外形尺寸', 'rows': [
            MR('长', 'mm', 4), MR('宽', 'mm', 4), MR('高', 'mm', 4),
            MR('上孔深度', 'mm', 4), MR('上孔直径', 'mm', 4), MR('包胶厚度', 'mm', 4),
        ]},
        {'type': 'check', 'title': '性能', 'rows': [CR('性能', '阻燃', '', 'pf')]},
        _FAI_CONCLUSION,
        _sign([SG('operator', '操机员'), SG('inspector', '检验员')]),
        {'type': 'ref', 'title': '端子尺寸数据（参考）',
         'cols': ['序号', '产品型号', '产品厚度', '产品上孔深度', '上孔直径'],
         'rows': [
             ['1', '4#-（1--12）', '3mm-3.5mm', '9mm-10.5mm', '8.5mm'],
             ['2', '2#-（1--12）', '3.25mm-3.75mm', '11mm-12.5mm', '10.5mm'],
             ['3', '1/0-（1--12）', '3.25mm-3.75mm', '11mm-12.5mm', '13mm'],
             ['4', '2/0-（1--12）', '3.25mm-3.75mm', '11mm-12.5mm', '14mm'],
             ['5', '3/0-（1--12）', '3.25mm-3.75mm', '12mm-13.5mm', '16mm'],
             ['6', '250-（1--12）', '3.75mm-4.25mm', '14mm-16mm', '19mm'],
             ['7', '350-（1--12）', '3.75mm-4.25mm', '17mm-19mm', '22mm'],
             ['8', '500-（1--12）', '4mm-4.5mm', '18mm-20mm', '26mm'],
             ['9', '600-（1--12）', '4.75mm-5.25mm', '20mm-23mm', '29mm'],
             ['10', '750-（2--12）', '5.25mm-5.75mm', '20mm-23mm', '30.5mm'],
             ['11', '750-1', '5.25mm-5.75mm', '18mm-20mm', '25mm'],
         ]},
    ]),

    _fai('cutting', '铝材下料', '铝材下料首件检验报告', [
        H('product_model', '型号', w=3, req=True), H('inspect_date', '检测日期', 'date', req=True),
    ], [
        {'type': 'check', 'title': '检测项目', 'rows': [
            CR('外观', '外观', '切边齐整，表面洁净', 'pf'),
            CR('结构', '结构', '切面垂直正交', 'pf'),
        ]},
        {'type': 'measure', 'title': '外形尺寸', 'rows': [
            MR('长', 'mm', 4), MR('宽', 'mm', 4), MR('高', 'mm', 4), MR('倒角', 'mm', 4),
        ]},
        _FAI_CONCLUSION,
        _sign([SG('operator', '操机员'), SG('inspector', '检验员'), SG('reviewer', '审核')]),
    ]),
]

TEMPLATES = {'pqc': FAI_TEMPLATES, 'oqc': OQC_TEMPLATES}
BY_KEY = {m: {t['key']: t for t in ts} for m, ts in TEMPLATES.items()}


def get(module, key):
    return BY_KEY.get(module, {}).get(key)


def list_for(module):
    return [{'key': t['key'], 'label': t['label'], 'title': t['title'], 'form_no': t['form_no']}
            for t in TEMPLATES.get(module, [])]
