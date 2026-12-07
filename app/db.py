# -*- coding: utf-8 -*-
"""数据库层：元数据(META)、建表、连接、中文标签字典、系统设置。

零第三方依赖，仅用标准库。
所有中文表名/字段中文名集中在本文件的 META 中定义，写入 sys_dict_label，
前端一律通过 /api/meta 获取中文名，禁止前端硬编码。
"""
import os
import sqlite3
import datetime

# ---------------------------------------------------------------- 路径
APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(APP_DIR)                 # 质量管理工作台\
DATA_DIR = os.path.join(ROOT_DIR, 'data')
ATTACH_DIR = os.path.join(DATA_DIR, 'attachments')
BACKUP_DIR = os.path.join(ROOT_DIR, 'backup')
LOG_DIR = os.path.join(ROOT_DIR, 'logs')
DOCS_DIR = os.path.join(ROOT_DIR, 'docs')
WEB_DIR = os.path.join(ROOT_DIR, 'web')
DB_PATH = os.path.join(DATA_DIR, 'qms.db')

for _d in (DATA_DIR, ATTACH_DIR, BACKUP_DIR, LOG_DIR):
    if not os.path.isdir(_d):
        os.makedirs(_d, exist_ok=True)


def now_str():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def today_str():
    return datetime.date.today().strftime('%Y-%m-%d')


def month_str():
    return datetime.date.today().strftime('%Y-%m')


# ---------------------------------------------------------------- 字段定义助手
def F(name, label, typ='text', req=0, group='基本信息', options=None, default=None,
      ro=0, hint='', width=0, ref=None, cb=0):
    """定义一个字段。typ: text/textarea/date/datetime/number/int/select/ref/attach/status
    cb: ref 字段是否改为「可手填+可下拉」（1=combobox，0=纯下拉）"""
    return {
        'n': name, 'l': label, 't': typ, 'r': req, 'g': group,
        'o': options or [], 'ref': ref, 'd': default, 'ro': ro,
        'hint': hint, 'w': width, 'cb': cb,
    }


SQL_TYPE = {
    'text': 'TEXT', 'textarea': 'TEXT', 'date': 'TEXT', 'datetime': 'TEXT',
    'select': 'TEXT', 'ref': 'TEXT', 'attach': 'TEXT', 'status': 'TEXT',
    'number': 'REAL', 'int': 'INTEGER', 'json': 'TEXT',
}

STATUS_ON = '启用'
STATUS_OFF = '停用'

# ---------------------------------------------------------------- 15 张基础数据
MASTER_MODULES = {
    'md_warehouse': {
        'label': '仓库', 'fields': [
            F('code', '仓库编码', req=1, ro=0),
            F('name', '仓库名称', req=1),
            F('location', '仓位'),
            F('owner', '负责人'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
            F('remark', '备注', 'textarea'),
        ], 'uniq': 'code', 'search': ['code', 'name', 'owner'],
    },
    'md_workshop': {
        'label': '车间班组', 'fields': [
            F('workshop', '车间', req=1),
            F('team', '班组', req=1),
            F('leader', '班组长'),
            F('dept', '所属部门'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
            F('remark', '备注', 'textarea'),
        ], 'uniq': None, 'search': ['workshop', 'team', 'leader'],
    },
    'md_process': {
        'label': '工序名称', 'fields': [
            F('code', '工序编码', req=1),
            F('name', '工序名称', req=1),
            F('workshop', '所属车间', 'ref', ref='md_workshop'),
            F('seq', '工序顺序', 'int'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
        ], 'uniq': 'code', 'search': ['code', 'name'],
    },
    'md_material': {
        'label': '物料信息', 'fields': [
            F('code', '物料编码', req=1),
            F('name', '物料名称', req=1),
            F('spec', '规格型号'),
            F('unit', '单位'),
            F('category', '物料类别'),
            F('default_supplier', '默认供应商', 'ref', ref='md_supplier'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
        ], 'uniq': 'code', 'search': ['code', 'name', 'spec'],
    },
    'md_product': {
        'label': '产品信息', 'fields': [
            F('code', '产品编码', req=1),
            F('name', '产品名称', req=1),
            F('spec', '规格型号'),
            F('unit', '单位'),
            F('category', '产品类别'),
            F('cert_mark', '认证标识', hint='如：cETL US / cUL US / UL LISTED'),
            F('customer_model', '客户/LOGO型号'),
            F('lingtian_model', '灵天型号'),
            F('material_name', '原料名称'),
            F('color', '颜色'),
            F('cert_no', '认证号'),
            F('net_weight', '单件净重'),
            F('origin', '产地'),
            F('pack_rate', '装率'),
            F('carton_spec', '纸箱规格'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
        ], 'uniq': 'code', 'search': ['code', 'name', 'spec', 'lingtian_model', 'customer_model'],
    },
    'md_customer': {
        'label': '客户信息', 'fields': [
            F('code', '客户编码', req=1),
            F('name', '客户名称', req=1),
            F('contact', '联系人'),
            F('phone', '联系电话'),
            F('address', '地址'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
        ], 'uniq': 'code', 'search': ['code', 'name', 'contact'],
    },
    'md_supplier': {
        'label': '供应商信息', 'fields': [
            F('code', '供应商编码', req=1),
            F('name', '供应商名称', req=1),
            F('contact', '联系人'),
            F('phone', '联系电话'),
            F('address', '地址'),
            F('supply_category', '供货类别'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
        ], 'uniq': 'code', 'search': ['code', 'name', 'contact'],
    },
    'md_defect_reason': {
        'label': '不良原因', 'fields': [
            F('code', '原因编码', req=1),
            F('name', '不良原因', req=1),
            F('category', '原因类别'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
        ], 'uniq': 'code', 'search': ['code', 'name', 'category'],
    },
    'md_disposal': {
        'label': '不良品处理方式', 'fields': [
            F('code', '方式编码', req=1),
            F('name', '处理方式', 'select', 1,
              options=['退货', '让步接收', '返工', '返修', '报废', '挑选', '特采']),
            F('note', '说明', 'textarea'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
        ], 'uniq': 'code', 'search': ['code', 'name'],
    },
    'md_inspect_item': {
        'label': '检验项目', 'fields': [
            F('code', '项目编码', req=1),
            F('name', '项目名称', req=1),
            F('method', '检验方法', 'select', 1, options=['定量', '定性']),
            F('unit', '单位'),
            F('standard_value', '标准值'),
            F('lower_limit', '公差下限', 'number'),
            F('upper_limit', '公差上限', 'number'),
            F('judge_rule', '判定规则', 'textarea'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
        ], 'uniq': 'code', 'search': ['code', 'name'],
    },
    'md_inspect_plan': {
        'label': '质检方案', 'fields': [
            F('code', '方案编码', req=1),
            F('name', '方案名称', req=1),
            F('apply_object', '适用对象', 'select', 1, options=['物料', '产品', '工序']),
            F('apply_target', '适用对象名称', ref=None, hint='物料/产品/工序名称，可手填'),
            F('sampling_std_id', '抽样标准', 'ref', ref='md_sampling_std'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
            F('remark', '备注', 'textarea'),
        ], 'uniq': 'code', 'search': ['code', 'name'],
        'child': {
            'table': 'md_inspect_plan_item',
            'label': '关联检验项目',
            'fk': 'plan_id',
            'fields': [
                F('seq', '序号', 'int', 1, '关联检验项目', default=1),
                F('item_id', '检验项目', 'ref', 1, '关联检验项目', ref='md_inspect_item'),
            ],
        },
    },
    'md_sampling_std': {
        'label': '抽样标准', 'fields': [
            F('code', '标准编码', req=1, hint='标准名称+批量档，如 GB2828-II-2-8'),
            F('name', '标准名称', 'select', 1, options=['GB/T2828.1-2012']),
            F('letter', '字码', 'select', 0, options=['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'J', 'K']),
            F('batch_min', '批量下限', 'number', 1),
            F('batch_max', '批量上限', 'number', 1),
            F('level', '检验水平', 'select', 0, options=['一般I', '一般II', '一般III']),
            F('aql', 'AQL', req=1),
            F('sample_qty', '样本量', 'number', 1),
            F('ac', 'Ac', 'int', 1),
            F('re', 'Re', 'int', 1),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
        ], 'uniq': 'code', 'search': ['code', 'name'],
    },
    'md_complaint_type': {
        'label': '客诉类型', 'fields': [
            F('code', '类型编码', req=1),
            F('name', '类型名称', req=1),
            F('definition', '定义说明', 'textarea'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
        ], 'uniq': 'code', 'search': ['code', 'name'],
    },
    'md_failure_mode': {
        'label': '失效模式', 'fields': [
            F('code', '编码', req=1),
            F('category', '失效类别', req=1),
            F('mode', '失效模式', req=1),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
        ], 'uniq': 'code', 'search': ['code', 'category', 'mode'],
    },
    'md_fault_location': {
        'label': '故障定位', 'fields': [
            F('process', '工序', 'ref', 1, ref='md_process'),
            F('name', '故障名称', req=1),
            F('note', '说明', 'textarea'),
            F('status', '状态', 'select', 1, options=[STATUS_ON, STATUS_OFF], default=STATUS_ON),
        ], 'uniq': None, 'search': ['process', 'name'],
    },
}

MASTER_ORDER = ['md_warehouse', 'md_workshop', 'md_process', 'md_material', 'md_product',
                'md_customer', 'md_supplier', 'md_defect_reason', 'md_disposal',
                'md_inspect_item', 'md_inspect_plan', 'md_sampling_std',
                'md_complaint_type', 'md_failure_mode', 'md_fault_location']

# ---------------------------------------------------------------- 检验单公共字段
BIZ_TYPES = {
    'iqc': ['外购入库', '委外入库', '退货入库'],
    'pqc': ['首件检验'],
    'fqc': ['终检', '成品入库'],
    'oqc': ['销售出库', '客户退货'],
    'stock': ['库存盘点'],
}

# module -> (部门字段, 责任人字段, 期限字段, 严重度字段)
ROUTE_MODULES = {
    'feedback': ('dept', 'owner', 'due_date', 'severity'),
    'improve':  ('dept', 'owner', 'due_date', None),
}
SEVERITY_PRIORITY = {'致命': 1, '严重': 2, '一般': 3, '轻微': 4}

# module -> {业务类型: 应隐藏的字段}
BIZ_HIDE = {
    'iqc': {
        '外购入库': ['dept', 'workshop', 'team', 'process_name', 'customer'],
        '委外入库': ['dept', 'workshop', 'team', 'process_name', 'customer'],
        '退货入库': ['workshop', 'team', 'process_name', 'customer'],
    },
    'pqc': {
        '生产报工': ['supplier', 'customer'],
        '首件检验': ['supplier', 'customer'],
        '巡检':     ['supplier', 'customer'],
    },
    'fqc': {
        '终检':     ['supplier'],
        '成品入库': ['supplier', 'customer'],
    },
    'oqc': {
        '销售出库': ['supplier', 'workshop', 'team', 'process_name'],
        '客户退货': ['supplier', 'workshop', 'team', 'process_name'],
    },
    'stock': {
        '库存盘点': ['supplier', 'customer', 'workshop', 'team', 'process_name'],
    },
}

# 单据表单固定不显示的字段（只影响界面，表结构/联动/打印都不变）
# 来料检验只保留「物料编码 + 物料名称」，规格/单位/产品编码/产品名称/批次号 由物料带出或不再录入
ALWAYS_HIDE = {
    'iqc': ['spec', 'unit', 'product_code', 'product_name', 'batch_no',
            'aql', 'ac', 're', 'plan_id', 'attachments'],
    # 首件/发货走独立模板页，通用表单不再显示模板字段
    'pqc': ['tpl_key', 'tpl_json'],
    'oqc': ['tpl_key', 'tpl_json'],
}

# 整块不显示的字段分组（界面隐藏，库字段/联动/流转照旧）
HIDE_GROUPS = {
    'feedback': ['责任与期限', '确认'],
    # 模板字段只在独立模板页使用，旧表单/旧打印/详情不显示
    'pqc': ['模板信息'],
    'oqc': ['模板信息'],
}

INSPECT_FIELDS = [
    F('code', '单据编号', 'text', 0, '基本信息', ro=1, hint='保存后自动生成'),
    F('tpl_key', '报告模板', 'text', 0, '模板信息', ro=1),
    F('tpl_json', '模板数据', 'textarea', 0, '模板信息'),
    F('biz_type', '业务类型', 'select', 1, '基本信息'),
    F('apply_date', '申请日期', 'date', 1, '基本信息'),
    F('submitter', '送检员', 'text', 0, '基本信息'),
    F('dept', '部门', 'text', 0, '基本信息'),
    F('workshop', '车间', 'ref', 0, '基本信息', ref='md_workshop'),
    F('team', '班组', 'ref', 0, '基本信息', ref='md_workshop', hint='按所选车间过滤'),
    F('process_name', '工序名称', 'ref', 0, '基本信息', ref='md_process'),
    F('supplier', '供应商', 'ref', 0, '基本信息', ref='md_supplier', cb=1),
    F('customer', '客户', 'ref', 0, '基本信息', ref='md_customer'),
    F('contract_no', '合同订单编号', 'text', 0, '基本信息'),
    F('material_code', '物料编码', 'ref', 1, '检验信息', ref='md_material', cb=1,
      hint='选物料库编码自动带出名称，也可手填'),
    F('material_name', '物料名称', 'text', 1, '检验信息'),
    F('spec', '规格型号', 'text', 0, '检验信息'),
    F('unit', '单位', 'text', 0, '检验信息'),
    F('product_code', '产品编码', 'ref', 0, '检验信息', ref='md_product', cb=1),
    F('product_name', '产品名称', 'text', 0, '检验信息'),
    F('batch_no', '批次号', 'text', 0, '检验信息'),
    F('report_qty', '报检数量', 'number', 1, '检验信息'),
    F('inspect_method', '检验方式', 'select', 1, '检验信息', options=['全检', '抽检']),
    F('sampling_std_id', '抽样标准', 'ref', 0, '检验信息', ref='md_sampling_std'),
    F('sample_qty', '样本量', 'number', 0, '检验信息'),
    F('aql', 'AQL', 'text', 0, '检验信息', ro=1),
    F('ac', 'Ac', 'text', 0, '检验信息', ro=1),
    F('re', 'Re', 'text', 0, '检验信息', ro=1),
    F('plan_id', '质检方案', 'ref', 0, '检验信息', ref='md_inspect_plan'),
    F('defect_qty', '不良数', 'number', 0, '检验信息', hint='默认按明细「不良数量」汇总，可手工修改'),
    F('ok_qty', '合格数', 'number', 0, '检验信息', ro=1, hint='= 样本量 − 不良数'),
    F('defect_qty_lock', '锁定不良数', 'select', 0, '检验信息', options=['是', '否'], default='否',
      hint='选「是」后不再按明细自动汇总'),
    F('defect_rate', '不良率(%)', 'number', 0, '检验信息', ro=1),
    F('result', '检验结果', 'select', 0, '检验结果', options=['合格', '不合格', '让步接收']),
    F('defect_desc', '不合格描述', 'textarea', 0, '检验结果'),
    F('inspector', '检验员', 'text', 1, '检验结果'),
    F('inspect_date', '检验日期', 'date', 1, '检验结果'),
    F('attachments', '附件', 'attach', 0, '检验结果'),
    F('ncr_code', '关联不良单号', 'text', 0, '检验结果', ro=1),
    F('remark', '备注', 'textarea', 0, '检验结果'),
]

INSPECT_ITEM_FIELDS = [
    F('seq', '序号', 'int', 1, '检验项目明细', default=1),
    F('item_id', '检验项目', 'ref', 1, '检验项目明细', ref='md_inspect_item'),
    F('item_name', '项目名称', 'text', 1, '检验项目明细'),
    F('method', '检验方法', 'select', 0, '检验项目明细', options=['定量', '定性']),
    F('unit', '单位', 'text', 0, '检验项目明细'),
    F('standard_value', '标准值', 'text', 0, '检验项目明细'),
    F('lower_limit', '公差下限', 'number', 0, '检验项目明细'),
    F('upper_limit', '公差上限', 'number', 0, '检验项目明细'),
    F('measured_value', '实测值', 'text', 0, '检验项目明细'),
    F('defect_qty', '不良数量', 'number', 0, '检验项目明细', default=1, hint='判定不合格时的不良件数'),
    F('judge', '判定', 'select', 0, '检验项目明细', options=['合格', '不合格', '不判定']),
    F('attachments', '附件', 'attach', 0, '检验项目明细'),
    F('remark', '备注', 'text', 0, '检验项目明细'),
]

NCR_FIELDS = [
    F('code', '处理单编号', 'text', 0, '基本信息', ro=1),
    F('inspect_code', '关联检验单号', 'ref', 1, '基本信息', ref='__ins_iqc',
      hint='选已提交的检验单，物料与数量自动带出'),
    F('material_code', '物料编码', 'text', 0, '基本信息'),
    F('material_name', '物料名称', 'text', 0, '基本信息'),
    F('spec', '规格型号', 'text', 0, '基本信息'),
    F('batch_no', '批次号', 'text', 0, '基本信息'),
    F('defect_qty', '不良数量', 'number', 1, '处理信息'),
    F('defect_reason', '不良原因', 'text', 0, '处理信息', hint='可多选，逗号分隔'),
    F('disposal', '处理方式', 'ref', 0, '处理信息', ref='md_disposal'),
    F('inspector', '检验人', 'text', 0, '处理信息'),
    F('handler', '处理人', 'text', 0, '处理信息'),
    F('supplier', '供应商', 'ref', 0, '处理信息', ref='md_supplier', cb=1),
    F('handle_date', '处理日期', 'date', 0, '处理信息'),
    F('handle_opinion', '处理意见', 'textarea', 0, '处理信息'),
    F('result_note', '处理结果说明', 'textarea', 0, '处理信息'),
    F('attachments', '附件', 'attach', 0, '处理信息'),
    F('remark', '备注', 'textarea', 0, '处理信息'),
]

NCR_DETAIL_FIELDS = [
    F('seq', '序号', 'int', 1, '不良明细', default=1),
    F('defect_desc', '不良描述', 'text', 1, '不良明细'),
    F('defect_qty', '不良数量', 'number', 1, '不良明细'),
    F('disposal', '处理方式', 'text', 0, '不良明细'),
    F('attachments', '附件', 'attach', 0, '不良明细'),
    F('remark', '备注', 'text', 0, '不良明细'),
]

# ---------------------------------------------------------------- 业务模块注册
MODULES = {}

_INSPECT_META = [
    ('iqc', 'ins_iqc', '来料检验单', 'IQC', '来料不良处理单', 'ncr-i', 'ncr_iqc', 'NCR-I'),
    ('pqc', 'ins_pqc', '首件检验单', 'FAI', '首件不良处理单', 'ncr-p', 'ncr_pqc', 'NCR-P'),
    ('fqc', 'ins_fqc', '产品检验单', 'FQC', '产品不良处理单', 'ncr-f', 'ncr_fqc', 'NCR-F'),
    ('oqc', 'ins_oqc', '发/退货检验单', 'OQC', '发/退货不良处理单', 'ncr-o', 'ncr_oqc', 'NCR-O'),
    ('stock', 'ins_stock', '库存检验单', 'STK', '库存不良处理单', 'ncr-s', 'ncr_stock', 'NCR-S'),
]

INSPECT_REQUIRED_EXTRA = {
    'iqc': ['supplier'], 'pqc': ['process_name'], 'oqc': ['customer'], 'fqc': [], 'stock': [],
}

for _m, _t, _lbl, _pfx, _nlbl, _nm, _nt, _npfx in _INSPECT_META:
    _flds = []
    for _f in INSPECT_FIELDS:
        _f2 = dict(_f)
        if _f2['n'] == 'biz_type':
            _f2['o'] = BIZ_TYPES[_m]
        if _f2['n'] == 'material_code' and _m in ('fqc', 'oqc', 'stock'):
            _f2['r'] = 0
        if _f2['n'] == 'material_name' and _m in ('fqc', 'oqc', 'stock'):
            _f2['r'] = 0
        if _f2['n'] in INSPECT_REQUIRED_EXTRA[_m]:
            _f2['r'] = 1
        if _f2['n'] == 'sample_qty' and _m in INSPECT_REQUIRED_EXTRA:
            pass
        _flds.append(_f2)
    MODULES[_m] = {
        'table': _t, 'label': _lbl, 'prefix': _pfx, 'kind': 'inspect',
        'fields': _flds, 'child': {'table': 'ins_item', 'label': '检验项目明细',
                                   'fk': 'parent_id', 'parent_type': _m,
                                   'fields': INSPECT_ITEM_FIELDS},
        'ncr_module': _nm, 'search': ['code', 'material_name', 'supplier', 'batch_no', 'inspector'],
        'tabs': [('全部检验单', ''), ('检验合格', 'result:合格'), ('检验不合格', 'result:不合格')],
    }
    _nflds = []
    for _f in NCR_FIELDS:
        _f2 = dict(_f)
        if _f2['n'] == 'inspect_code':
            _f2['ref'] = '__ins_%s' % _m
        _nflds.append(_f2)
    MODULES[_nm] = {
        'table': _nt, 'label': _nlbl, 'prefix': _npfx, 'kind': 'ncr',
        'fields': _nflds,
        'child': {'table': 'ncr_detail', 'label': '不良明细', 'fk': 'ncr_id',
                  'parent_type': _m, 'fields': NCR_DETAIL_FIELDS},
        'inspect_module': _m,
        'search': ['code', 'inspect_code', 'material_name', 'batch_no'],
        'tabs': [('全部', ''), ('待处理', '草稿|处理中'), ('已关闭', '已关闭')],
    }

MODULES['feedback'] = {
    'table': 'qr_feedback', 'label': '质量问题反馈', 'prefix': 'QR', 'kind': 'feedback',
    'fields': [
        F('code', '单据编号', 'text', 0, '基本信息', ro=1),
        F('source', '问题来源', 'select', 1, '基本信息',
          options=['来料', '制程', '成品', '客诉', '库存', '其他']),
        F('workshop', '车间', 'ref', 0, '基本信息', ref='md_workshop'),
        F('process_name', '工序名称', 'ref', 0, '基本信息', ref='md_process'),
        F('material_code', '物料编码', 'ref', 0, '基本信息', ref='md_material', cb=1),
        F('material_name', '物料名称', 'text', 0, '基本信息'),
        F('product_name', '产品名称', 'ref', 0, '基本信息', ref='md_product', cb=1),
        F('batch_no', '派工单号', 'text', 0, '基本信息', hint='工单/派工单编号，手填'),
        F('problem_type', '问题类型', 'select', 1, '问题描述',
          options=['外观', '尺寸', '功能', '材质', '包装', '其他']),
        F('severity', '严重程度', 'select', 1, '问题描述', options=['致命', '严重', '一般', '轻微']),
        F('description', '问题描述', 'textarea', 1, '问题描述'),
        F('photos', '问题照片', 'attach', 0, '问题描述'),
        F('found_time', '发现时间', 'datetime', 1, '问题描述'),
        F('found_by', '发现人', 'text', 0, '问题描述'),
        F('dept', '责任部门', 'ref', 0, '责任与期限', ref='__dept', cb=1,
          hint='保存后自动流转至该部门待办，紧急单会置顶'),
        F('owner', '责任人', 'text', 0, '责任与期限'),
        F('due_date', '处理期限', 'date', 0, '责任与期限'),
        F('is_valid', '是否属实', 'select', 0, '确认', options=['待确认', '属实', '不属实'], default='待确认'),
        F('confirm_opinion', '确认意见', 'textarea', 0, '确认'),
        F('improve_code', '转改善单号', 'text', 0, '确认', ro=1),
        F('remark', '备注', 'textarea', 0, '确认'),
    ],
    'search': ['code', 'description', 'material_name', 'owner'],
    'tabs': [('全部', ''), ('待确认', '待确认'), ('已转改善', '已转改善'), ('已关闭', '已关闭')],
}

MODULES['improve'] = {
    'table': 'qi_improve', 'label': '质量问题改善', 'prefix': 'QI', 'kind': 'improve',
    'fields': [
        F('code', '单据编号', 'text', 0, '基本信息', ro=1),
        F('feedback_code', '关联反馈单号', 'text', 0, '基本信息'),
        F('problem_summary', '问题概述', 'textarea', 1, '基本信息'),
        F('dept', '责任部门', 'ref', 0, '基本信息', ref='__dept', cb=1,
          hint='保存后自动流转至该部门待办'),
        F('owner', '责任人', 'text', 0, '基本信息'),
        F('due_date', '完成期限', 'date', 0, '基本信息'),
        F('cause_analysis', '原因分析(5Why)', 'textarea', 1, '原因与措施',
          hint='每行一条，可用 1. 2. 3. 形式'),
        F('temp_action', '临时措施', 'textarea', 0, '原因与措施'),
        F('long_action', '长期措施', 'textarea', 0, '原因与措施'),
        F('done_date', '完成日期', 'date', 0, '原因与措施'),
        F('photos', '整改照片', 'attach', 0, '原因与措施'),
        F('verify_result', '验证结果', 'select', 0, '验证', options=['有效', '无效', '继续观察']),
        F('verify_opinion', '验证意见', 'textarea', 0, '验证'),
        F('verify_date', '验证日期', 'date', 0, '验证'),
        F('verifier', '验证人', 'text', 0, '验证'),
        F('remark', '备注', 'textarea', 0, '验证'),
    ],
    'search': ['code', 'problem_summary', 'owner'],
    'tabs': [('全部', ''), ('进行中', '待审批|整改中|待验证'), ('已关闭', '已关闭')],
}

_D8_STEPS = [
    ('D0', '紧急响应', [('d0_response', '应急响应措施', 'textarea', 1),
                    ('d0_time', '响应时间', 'datetime', 0),
                    ('d0_owner', '响应责任人', 'text', 0)]),
    ('D1', '组建小组', [('d1_members', '小组成员', 'textarea', 0),
                    ('d1_leader', '小组组长', 'text', 0),
                    ('d1_time', '组建时间', 'datetime', 0)]),
    ('D2', '问题描述', [('d2_desc', '问题描述', 'textarea', 1),
                    ('d2_qty', '不良数量', 'number', 0),
                    ('d2_impact', '影响范围', 'textarea', 0),
                    ('d2_time', '完成时间', 'datetime', 0)]),
    ('D3', '临时对策', [('d3_action', '围堵措施', 'textarea', 0),
                    ('d3_owner', '责任人', 'text', 0),
                    ('d3_due', '完成期限', 'date', 0),
                    ('d3_verify', '验证结果', 'textarea', 0)]),
    ('D4', '根因分析', [('d4_why1', '产生原因 Why1', 'text', 0),
                    ('d4_why2', '产生原因 Why2', 'text', 0),
                    ('d4_why3', '产生原因 Why3', 'text', 0),
                    ('d4_why4', '产生原因 Why4', 'text', 0),
                    ('d4_why5', '产生原因 Why5', 'text', 0),
                    ('d4_cause_occur', '产生原因结论', 'textarea', 0),
                    ('d4_out_why1', '流出原因 Why1', 'text', 0),
                    ('d4_out_why2', '流出原因 Why2', 'text', 0),
                    ('d4_out_why3', '流出原因 Why3', 'text', 0),
                    ('d4_out_why4', '流出原因 Why4', 'text', 0),
                    ('d4_out_why5', '流出原因 Why5', 'text', 0),
                    ('d4_cause_outflow', '流出原因结论', 'textarea', 0),
                    ('d4_summary', '根因小结', 'textarea', 0)]),
    ('D5', '永久对策', [('d5_action', '永久对策', 'textarea', 0),
                    ('d5_owner', '责任人', 'text', 0),
                    ('d5_due', '完成期限', 'date', 0),
                    ('d5_cost', '投入成本', 'number', 0)]),
    ('D6', '效果验证', [('d6_verify_method', '验证方法', 'textarea', 0),
                    ('d6_verify_result', '验证结果', 'textarea', 0),
                    ('d6_data', '验证数据', 'textarea', 0),
                    ('d6_date', '验证日期', 'date', 0)]),
    ('D7', '预防再发生', [('d7_standard_update', '标准/文件更新', 'textarea', 0),
                      ('d7_fmea_code', 'FMEA单号', 'text', 0),
                      ('d7_train', '培训情况', 'textarea', 0)]),
    ('D8', '结案复盘', [('d8_cost_total', '质量失败成本', 'number', 0),
                    ('d8_saving', '年节余', 'number', 0),
                    ('d8_lessons', '经验教训', 'textarea', 0),
                    ('d8_close_opinion', '结案意见', 'textarea', 0)]),
]

D8_STATUS_LIST = ['受理(D0)', '小组(D1)', '描述(D2)', '围堵(D3)', '根因(D4)',
                  '永久对策(D5)', '验证(D6)', '标准化(D7)', '结案(D8)']

_d8_fields = [
    F('code', '客诉单编号', 'text', 0, '客诉信息', ro=1),
    F('complaint_time', '投诉时间', 'datetime', 1, '客诉信息'),
    F('customer', '客户名称', 'ref', 1, '客诉信息', ref='md_customer'),
    F('customer_contact', '客户反馈人姓名', 'text', 0, '客诉信息'),
    F('customer_title', '客户反馈人职位', 'text', 0, '客诉信息'),
    F('customer_phone', '客户反馈人联系方式', 'text', 0, '客诉信息'),
    F('contract_no', '合同订单编号', 'text', 0, '客诉信息'),
    F('product_name', '产品名称', 'ref', 1, '客诉信息', ref='md_product'),
    F('failure_category', '失效类别', 'ref', 1, '客诉信息', ref='md_failure_mode'),
    F('failure_mode', '失效模式', 'ref', 1, '客诉信息', ref='md_failure_mode'),
    F('complaint_type', '客诉类型', 'ref', 0, '客诉信息', ref='md_complaint_type'),
    F('severity', '严重程度', 'select', 1, '客诉信息', options=['致命', '严重', '一般', '轻微']),
    F('photos', '问题照片', 'attach', 0, '客诉信息'),
]
for _s, _sn, _fs in _D8_STEPS:
    for _n, _l, _t, _r in _fs:
        _d8_fields.append(F(_n, _l, _t, _r, '%s %s' % (_s, _sn)))
_d8_names = set(f['n'] for f in _d8_fields)
for _s, _sn, _fs in _D8_STEPS:
    _t = _s.lower() + '_done_time'
    if _t not in _d8_names:
        _d8_fields.append(F(_t, '%s 完成时间' % _s, 'datetime', 0, '%s %s' % (_s, _sn)))
        _d8_names.add(_t)
    _o = _s.lower() + '_owner'
    if _o not in _d8_names:
        _d8_fields.append(F(_o, '%s 责任人' % _s, 'text', 0, '%s %s' % (_s, _sn)))
        _d8_names.add(_o)
_d8_fields.append(F('close_date', '结案日期', 'date', 0, 'D8 结案复盘'))
_d8_fields.append(F('remark', '备注', 'textarea', 0, 'D8 结案复盘'))

MODULES['d8'] = {
    'table': 'd8_complaint', 'label': '8D客诉流程', 'prefix': '8D', 'kind': 'd8',
    'fields': _d8_fields,
    'steps': [(s, sn) for s, sn, _ in _D8_STEPS],
    'status_list': D8_STATUS_LIST,
    'search': ['code', 'customer', 'product_name', 'failure_mode', 'contract_no'],
    'tabs': [('全部', ''), ('进行中', '受理(D0)|小组(D1)|描述(D2)|围堵(D3)|根因(D4)|永久对策(D5)|验证(D6)|标准化(D7)'),
             ('已结案', '结案(D8)')],
}

MODULES['fmea'] = {
    'table': 'fmea_lib', 'label': 'FMEA库', 'prefix': 'FMEA', 'kind': 'fmea',
    'fields': [
        F('code', 'FMEA编号', 'text', 0, '基本信息', ro=1),
        F('product_name', '产品名称', 'ref', 0, '基本信息', ref='md_product'),
        F('process_name', '工序名称', 'ref', 0, '基本信息', ref='md_process'),
        F('failure_mode', '失效模式', 'ref', 1, '失效分析', ref='md_failure_mode'),
        F('failure_effect', '失效后果', 'textarea', 0, '失效分析'),
        F('severity_s', '严重度S', 'int', 1, '风险评分', hint='1-10'),
        F('occurrence_o', '发生度O', 'int', 1, '风险评分', hint='1-10'),
        F('detection_d', '探测度D', 'int', 1, '风险评分', hint='1-10'),
        F('rpn', 'RPN', 'int', 0, '风险评分', ro=1, hint='S×O×D 自动计算'),
        F('current_control', '现行控制', 'textarea', 0, '风险评分'),
        F('recommend_action', '建议措施', 'textarea', 0, '措施'),
        F('owner', '责任人', 'text', 0, '措施'),
        F('due_date', '完成期限', 'date', 0, '措施'),
        F('source_d8_code', '来源8D单号', 'text', 0, '措施', ro=1),
        F('remark', '备注', 'textarea', 0, '措施'),
    ],
    'search': ['code', 'product_name', 'process_name', 'failure_mode'],
    'tabs': [('全部', ''), ('高风险', 'rpn>=100'), ('已关闭', '已关闭')],
}

BUSINESS_ORDER = ['iqc', 'ncr-i', 'pqc', 'ncr-p', 'fqc', 'ncr-f', 'oqc', 'ncr-o',
                  'stock', 'ncr-s', 'feedback', 'improve', 'd8', 'fmea']

# 状态机
STATUS = {
    'inspect': ['草稿', '已通过', '已关闭', '已驳回'],
    'ncr': ['草稿', '处理中', '已关闭', '待审批', 'MRP评审', '已审批'],
    'feedback': ['草稿', '待确认', '已转改善', '已关闭', '不属实'],
    'improve': ['草稿', '待审批', '整改中', '待验证', '已关闭'],
    'd8': D8_STATUS_LIST,
    'fmea': ['草稿', '已关闭'],
}


def all_status():
    s = []
    for v in STATUS.values():
        for x in v:
            if x not in s:
                s.append(x)
    return s


# ---------------------------------------------------------------- 系统表 DDL
SYS_DDL = [
    """CREATE TABLE IF NOT EXISTS sys_attachment(
        id INTEGER PRIMARY KEY AUTOINCREMENT, biz_type TEXT, biz_id INTEGER,
        file_name TEXT, rel_path TEXT, size INTEGER, mime TEXT, uploaded_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS op_log(
        id INTEGER PRIMARY KEY AUTOINCREMENT, table_name TEXT, row_id INTEGER,
        action TEXT, before_json TEXT, after_json TEXT,
        operator TEXT, created_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS sys_counter(
        prefix TEXT, date_key TEXT, seq INTEGER, PRIMARY KEY(prefix, date_key))""",
    """CREATE TABLE IF NOT EXISTS sys_dict_label(
        id INTEGER PRIMARY KEY AUTOINCREMENT, table_name TEXT, field_name TEXT,
        label_cn TEXT, sort_no INTEGER)""",
    """CREATE TABLE IF NOT EXISTS sys_setting(
        key TEXT PRIMARY KEY, value TEXT)""",
    """CREATE TABLE IF NOT EXISTS sys_view(
        id INTEGER PRIMARY KEY AUTOINCREMENT, module TEXT NOT NULL, name TEXT NOT NULL,
        is_default INTEGER DEFAULT 0, filter_json TEXT, sort_json TEXT, columns_json TEXT,
        group_by TEXT DEFAULT '', created_at TEXT, updated_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS sys_follow(
        id INTEGER PRIMARY KEY AUTOINCREMENT, module TEXT, row_id INTEGER, created_at TEXT,
        UNIQUE(module, row_id))""",
    """CREATE TABLE IF NOT EXISTS sys_form_cfg(
        id INTEGER PRIMARY KEY AUTOINCREMENT, module TEXT, field TEXT,
        visible INTEGER DEFAULT 1, required INTEGER, seq INTEGER, grp TEXT)""",
    """CREATE TABLE IF NOT EXISTS sys_dash(
        id INTEGER PRIMARY KEY AUTOINCREMENT, scope TEXT, name TEXT,
        layout_json TEXT, created_at TEXT, updated_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS sys_print_tpl(
        id INTEGER PRIMARY KEY AUTOINCREMENT, module TEXT, name TEXT, is_default INTEGER,
        blocks_json TEXT)""",
    """CREATE TABLE IF NOT EXISTS sys_assign(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module TEXT NOT NULL, row_id INTEGER NOT NULL,
        node TEXT,                 -- 流转时单据状态快照
        dept TEXT, owner TEXT,     -- 目标部门 / 责任人
        priority INTEGER DEFAULT 3,-- 1致命 2严重 3一般 4轻微
        due_date TEXT,
        from_dept TEXT,            -- 上一手部门，用于回退
        state TEXT DEFAULT 'pending',   -- pending / done
        created_at TEXT, updated_at TEXT, done_at TEXT,
        UNIQUE(module, row_id))""",
]

DEFAULT_SETTINGS = {
    'company_name': '示例制造有限公司',
    'auto_link': '1',
    'd3_hours': '24',
    'd4_hours': '72',
    'd5_days': '7',
    'd8_days': '30',
    'list_page_size': '20',
    'backup_keep': '30',
    'todo_due_days': '3',
}


def _common_ddl(table, has_code=False, code_uniq=False):
    cols = [
        'id INTEGER PRIMARY KEY AUTOINCREMENT',
        'created_at TEXT', 'updated_at TEXT',
        'created_by TEXT', 'updated_by TEXT',
        'is_deleted INTEGER DEFAULT 0',
    ]
    return cols


def create_table_sql(table, fields, kind):
    cols = ['id INTEGER PRIMARY KEY AUTOINCREMENT']
    seen = set(['id'])
    code_uniq = False
    for f in fields:
        if f['n'] in seen:
            continue
        seen.add(f['n'])
        sql_t = SQL_TYPE.get(f['t'], 'TEXT')
        piece = '%s %s' % (f['n'], sql_t)
        if f['n'] == 'code':
            piece += ' UNIQUE'
            code_uniq = True
        cols.append(piece)
    if kind in ('inspect', 'ncr', 'feedback', 'improve', 'd8', 'fmea'):
        if 'status' not in seen:
            cols.append('status TEXT')
    cols += ['created_at TEXT', 'updated_at TEXT', 'created_by TEXT',
             'updated_by TEXT', 'is_deleted INTEGER DEFAULT 0']
    return 'CREATE TABLE IF NOT EXISTS %s(\n  %s\n)' % (table, ',\n  '.join(cols))


STEP_LOG_DDL = '''CREATE TABLE IF NOT EXISTS d8_step_log(
    id INTEGER PRIMARY KEY AUTOINCREMENT, d8_id INTEGER, step TEXT, step_name TEXT,
    form_status TEXT, to_status TEXT, action TEXT, operator TEXT, note TEXT, created_at TEXT)'''

CHILD_DDL = {
    'ins_item': """CREATE TABLE IF NOT EXISTS ins_item(
        id INTEGER PRIMARY KEY AUTOINCREMENT, parent_type TEXT, parent_id INTEGER,
        seq INTEGER, item_id INTEGER, item_name TEXT, method TEXT, unit TEXT,
        standard_value TEXT, lower_limit REAL, upper_limit REAL,
        measured_value TEXT, judge TEXT, remark TEXT)""",
    'ncr_detail': """CREATE TABLE IF NOT EXISTS ncr_detail(
        id INTEGER PRIMARY KEY AUTOINCREMENT, ncr_type TEXT, ncr_id INTEGER,
        seq INTEGER, defect_desc TEXT, defect_qty REAL, disposal TEXT, remark TEXT)""",
    'md_inspect_plan_item': """CREATE TABLE IF NOT EXISTS md_inspect_plan_item(
        id INTEGER PRIMARY KEY AUTOINCREMENT, plan_id INTEGER, seq INTEGER, item_id INTEGER)""",
}

INDEX_COLS = {
    'ins_iqc': ['code', 'status', 'inspect_date', 'result'],
    'ins_pqc': ['code', 'status', 'inspect_date', 'result'],
    'ins_fqc': ['code', 'status', 'inspect_date', 'result'],
    'ins_oqc': ['code', 'status', 'inspect_date', 'result'],
    'ins_stock': ['code', 'status', 'inspect_date', 'result'],
    'ncr_iqc': ['code', 'status', 'inspect_code'],
    'ncr_pqc': ['code', 'status', 'inspect_code'],
    'ncr_fqc': ['code', 'status', 'inspect_code'],
    'ncr_oqc': ['code', 'status', 'inspect_code'],
    'ncr_stock': ['code', 'status', 'inspect_code'],
    'qr_feedback': ['code', 'status', 'found_time'],
    'qi_improve': ['code', 'status', 'feedback_code'],
    'd8_complaint': ['code', 'status', 'complaint_time', 'close_date'],
    'fmea_lib': ['code', 'status', 'source_d8_code'],
}


def migrate(conn):
    """轻量迁移：给已存在的表补新列（幂等），并为抽样标准建复合唯一索引。"""
    cur = conn.cursor()
    def cols_of(table):
        try:
            return set(r[1] for r in cur.execute('PRAGMA table_info(%s)' % table))
        except sqlite3.Error:
            return set()

    def add_cols(table, fields):
        have = cols_of(table)
        if not have:
            return
        for f in fields:
            if f['n'] in have:
                continue
            cur.execute('ALTER TABLE %s ADD COLUMN %s %s' % (table, f['n'], SQL_TYPE.get(f['t'], 'TEXT')))

    for t in MASTER_ORDER:
        add_cols(t, MASTER_MODULES[t]['fields'])
    for m in MODULES.values():
        add_cols(m['table'], m['fields'])
        if m.get('child'):
            add_cols(m['child']['table'], m['child']['fields'])
    add_cols('ins_item', INSPECT_ITEM_FIELDS)
    # 取消审批环节：历史「待审批」检验单直接视为已通过，「已驳回」回到草稿
    for _m in ('iqc', 'pqc', 'fqc', 'oqc', 'stock'):
        cur.execute("UPDATE %s SET status='已通过' WHERE status='待审批'" % MODULES[_m]['table'])
        cur.execute("UPDATE %s SET status='草稿' WHERE status='已驳回'" % MODULES[_m]['table'])
    # 不良处理单：审批/评审状态统一并入「处理中」
    for _m in ('ncr-i', 'ncr-p', 'ncr-f', 'ncr-o', 'ncr-s'):
        cur.execute("UPDATE %s SET status='处理中' WHERE status IN ('待审批','MRP评审','已审批')"
                    % MODULES[_m]['table'])
    cur.execute(STEP_LOG_DDL)
    cur.execute('''CREATE UNIQUE INDEX IF NOT EXISTS ux_sampling_std
                   ON md_sampling_std(name, batch_min, batch_max, level, aql)''')


def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA foreign_keys=OFF')
    return conn


def init_db(verbose=False):
    """建表 + 字典标签 + 默认设置 + 默认抽样标准。可重复执行（幂等）。"""
    conn = get_conn()
    try:
        cur = conn.cursor()
        for sql in SYS_DDL:
            cur.execute(sql)
        for name, m in MODULES.items():
            cur.execute(create_table_sql(m['table'], m['fields'], m['kind']))
        for name, m in MASTER_MODULES.items():
            cur.execute(create_table_sql(name, m['fields'], 'master'))
        for ddl in CHILD_DDL.values():
            cur.execute(ddl)
        for tbl, cols in INDEX_COLS.items():
            for c in cols:
                cur.execute('CREATE INDEX IF NOT EXISTS ix_%s_%s ON %s(%s)' % (tbl, c, tbl, c))
        cur.execute('CREATE INDEX IF NOT EXISTS ix_ins_item_parent ON ins_item(parent_type, parent_id)')
        cur.execute('CREATE INDEX IF NOT EXISTS ix_ncr_detail_parent ON ncr_detail(ncr_type, ncr_id)')
        cur.execute('CREATE INDEX IF NOT EXISTS ix_oplog_row ON op_log(table_name, row_id)')
        cur.execute('CREATE INDEX IF NOT EXISTS ix_att ON sys_attachment(biz_type, biz_id)')
        cur.execute('CREATE INDEX IF NOT EXISTS ix_sys_view ON sys_view(module)')
        cur.execute('CREATE INDEX IF NOT EXISTS ix_sys_follow ON sys_follow(module, row_id)')
        cur.execute('CREATE INDEX IF NOT EXISTS ix_sys_form_cfg ON sys_form_cfg(module)')
        cur.execute('CREATE INDEX IF NOT EXISTS ix_sys_dash ON sys_dash(scope)')
        cur.execute('CREATE INDEX IF NOT EXISTS ix_sys_print_tpl ON sys_print_tpl(module)')
        cur.execute('CREATE INDEX IF NOT EXISTS ix_sys_assign ON sys_assign(dept, state)')
        migrate(conn)

        # 中文标签
        cur.execute('DELETE FROM sys_dict_label')
        for name, m in MASTER_MODULES.items():
            cur.execute('INSERT INTO sys_dict_label(table_name, field_name, label_cn, sort_no) VALUES(?,?,?,?)',
                        (name, '__table__', m['label'], 0))
            for i, f in enumerate(m['fields']):
                cur.execute('INSERT INTO sys_dict_label(table_name, field_name, label_cn, sort_no) VALUES(?,?,?,?)',
                            (name, f['n'], f['l'], i + 1))
        for name, m in MODULES.items():
            cur.execute('INSERT INTO sys_dict_label(table_name, field_name, label_cn, sort_no) VALUES(?,?,?,?)',
                        (m['table'], '__table__', m['label'], 0))
            for i, f in enumerate(m['fields']):
                cur.execute('INSERT INTO sys_dict_label(table_name, field_name, label_cn, sort_no) VALUES(?,?,?,?)',
                            (m['table'], f['n'], f['l'], i + 1))
            ch = m.get('child')
            if ch:
                cur.execute('INSERT INTO sys_dict_label(table_name, field_name, label_cn, sort_no) VALUES(?,?,?,?)',
                            (ch['table'], '__table__', ch['label'], 0))
                for i, f in enumerate(ch['fields']):
                    cur.execute('INSERT INTO sys_dict_label(table_name, field_name, label_cn, sort_no) VALUES(?,?,?,?)',
                                (ch['table'], f['n'], f['l'], i + 1))

        # 默认设置
        for k, v in DEFAULT_SETTINGS.items():
            cur.execute('INSERT OR IGNORE INTO sys_setting(key, value) VALUES(?,?)', (k, v))

        # 默认抽样标准（GB/T2828.1-2012 一般II，AQL 1.0）
        cur.execute("SELECT COUNT(*) c FROM md_sampling_std")
        if cur.fetchone()['c'] == 0:
            tiers = [(2, 8, 'A', 2, 0, 1), (9, 15, 'B', 3, 0, 1), (16, 25, 'C', 5, 0, 1),
                     (26, 50, 'D', 8, 0, 1), (51, 90, 'E', 13, 0, 1), (91, 150, 'F', 20, 0, 1),
                     (151, 280, 'G', 32, 1, 2), (281, 500, 'H', 50, 1, 2),
                     (501, 1200, 'J', 80, 2, 3), (1201, 3200, 'K', 125, 3, 4)]
            for lo, hi, letter, n, ac, re in tiers:
                cur.execute("""INSERT INTO md_sampling_std
                    (code, name, letter, batch_min, batch_max, level, aql, sample_qty, ac, re, status,
                     created_at, updated_at, created_by, updated_by)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                            ('GB2828-II-%d-%d' % (lo, hi), 'GB/T2828.1-2012', letter, lo, hi,
                             '一般II', '1.0', n, ac, re, STATUS_ON, now_str(), now_str(),
                             '本地用户', '本地用户'))
        conn.commit()
        if verbose:
            print('数据库初始化完成:', DB_PATH)
    finally:
        conn.close()


# ---------------------------------------------------------------- 设置读写
def get_setting(key, default=''):
    conn = get_conn()
    try:
        row = conn.execute('SELECT value FROM sys_setting WHERE key=?', (key,)).fetchone()
        return row['value'] if row else default
    finally:
        conn.close()


def set_setting(key, value):
    conn = get_conn()
    try:
        conn.execute('INSERT OR REPLACE INTO sys_setting(key, value) VALUES(?,?)', (key, str(value)))
        conn.commit()
    finally:
        conn.close()


def get_settings():
    conn = get_conn()
    try:
        return {r['key']: r['value'] for r in conn.execute('SELECT key, value FROM sys_setting')}
    finally:
        conn.close()


def table_label(table):
    conn = get_conn()
    try:
        r = conn.execute("SELECT label_cn FROM sys_dict_label WHERE table_name=? AND field_name='__table__'",
                         (table,)).fetchone()
        return r['label_cn'] if r else table
    finally:
        conn.close()


def log_op(table_name, row_id, action, before_json='', after_json='', operator='本地用户', conn=None):
    own = conn is None
    if own:
        conn = get_conn()
    try:
        conn.execute("""INSERT INTO op_log(table_name, row_id, action, before_json, after_json, operator, created_at)
                        VALUES(?,?,?,?,?,?,?)""",
                     (table_name, row_id, action, before_json, after_json, operator, now_str()))
        if own:
            conn.commit()
    finally:
        if own:
            conn.close()


if __name__ == '__main__':
    init_db(verbose=True)
