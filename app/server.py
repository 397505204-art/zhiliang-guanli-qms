# -*- coding: utf-8 -*-
"""HTTP 服务入口：路由、静态资源、API、单实例锁。仅标准库。"""
import io
import json
import mimetypes
import os
import socket
import sys
import threading
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import db
import repo
import rules

# 第三方依赖（openpyxl / et_xmlfile）已随项目 vendor，无需联网安装
_VENDOR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'vendor')
if os.path.isdir(_VENDOR) and _VENDOR not in sys.path:
    sys.path.insert(0, _VENDOR)
import metrics
import export as export_mod
import ui_todo
import ui_detail
import ui_config
import tpl as tpl_mod
import tpl_defs
try:                     # 导出组件依赖 openpyxl / Pillow；缺失时主程序仍可启动
    import tpl_xlsx
except Exception:        # noqa: BLE001
    tpl_xlsx = None

# 云端部署：环境变量 PORT 存在时监听 0.0.0.0:$PORT；本地默认 127.0.0.1:8765-8767
CLOUD_MODE = bool(os.environ.get('PORT'))
HOST = '0.0.0.0' if CLOUD_MODE else '127.0.0.1'
BIND_HOST = '0.0.0.0'
PORTS = [int(os.environ['PORT'])] if CLOUD_MODE else [8765, 8766, 8767]
PID_FILE = os.path.join(db.DATA_DIR, 'server.pid')
LOG_FILE = os.path.join(db.LOG_DIR, 'app.log')

PAGES = {
    '/': 'index.html',
    '/index': 'index.html',
    '/todo': 'todo.html',
    '/logs': 'logs.html',
    '/list': 'list.html',
    '/form': 'form.html',
    '/tplform': 'tplform.html',
    '/tplprint': 'tplprint.html',
    '/m': 'mobile.html',
    '/dashboard': 'dashboard.html',
    '/master': 'master.html',
    '/settings': 'settings.html',
    '/settings/form': 'cfg.html',
    '/settings/views': 'cfg.html',
    '/settings/dash': 'cfg.html',
    '/settings/print': 'cfg.html',
    '/print': 'print.html',
    '/about': 'about.html',
}


def log(msg):
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write('[%s] %s\n' % (db.now_str(), msg))
    except Exception:
        pass


def lan_ip():
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip and not ip.startswith('127.') and not ip.startswith('169.254.'):
                return ip
    except Exception:
        pass
    return ''


def parse_multipart(ctype, raw):
    """用标准库 email 解析 multipart/form-data，避免依赖已废弃的 cgi 模块。"""
    from email.parser import BytesParser
    import email.policy
    try:
        msg = BytesParser(policy=email.policy.default).parsebytes(
            b'Content-Type: ' + ctype.encode('utf-8', 'ignore') + b'\r\nMIME-Version: 1.0\r\n\r\n' + raw)
    except Exception as e:
        log('multipart 解析失败: %s' % e)
        return []
    out = []
    if msg.is_multipart():
        for part in msg.iter_parts():
            fn = part.get_filename()
            if not fn:
                continue
            payload = part.get_payload(decode=True) or b''
            out.append((fn, payload, part.get_content_type()))
    return out


def parse_qs(path):
    if '?' not in path:
        return path, {}
    p, q = path.split('?', 1)
    return p, {k: v[0] for k, v in urllib.parse.parse_qs(q, keep_blank_values=True).items()}


class QMSServer(ThreadingHTTPServer):
    """Windows 下必须关掉 SO_REUSEADDR，否则同一端口能被两个进程同时绑定。"""
    allow_reuse_address = False
    daemon_threads = True


class Handler(BaseHTTPRequestHandler):
    server_version = 'QMSLocal/1.0'
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        pass

    # ------------------------------------------------------------ 输出
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False, default=str).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def send_bytes(self, body, ctype, download_name=None):
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        if download_name:
            self.send_header('Content-Disposition',
                             "attachment; filename*=UTF-8''%s" % urllib.parse.quote(download_name))
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path, ctype=None, download_name=None):
        """支持 Range 分段请求（PDF 内嵌预览需要），无 Range 头时行为与原来一致。"""
        try:
            size = os.path.getsize(path)
        except OSError:
            self.send_json({'ok': False, 'msg': '文件不存在'}, 404)
            return
        ctype = ctype or mimetypes.guess_type(path)[0] or 'application/octet-stream'
        if path.endswith('.js'):
            ctype = 'application/javascript; charset=utf-8'
        elif path.endswith('.css'):
            ctype = 'text/css; charset=utf-8'
        elif path.endswith('.html'):
            ctype = 'text/html; charset=utf-8'
        rng = self.headers.get('Range') or ''
        start, end = 0, size - 1
        partial = False
        if rng.startswith('bytes=') and '-' in rng:
            try:
                a, b = rng[6:].split('-', 1)
                if a:
                    start = int(a)
                    end = int(b) if b else size - 1
                elif b:                       # bytes=-N 后缀
                    start = max(size - int(b), 0)
                    end = size - 1
                if start >= size or start < 0 or end < start:
                    self.send_response(416)
                    self.send_header('Content-Range', 'bytes */%d' % size)
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                end = min(end, size - 1)
                partial = True
            except ValueError:
                start, end, partial = 0, size - 1, False
        length = end - start + 1
        self.send_response(206 if partial else 200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(length))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Cache-Control', 'no-cache')
        if partial:
            self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, size))
        if download_name:
            self.send_header('Content-Disposition',
                             "attachment; filename*=UTF-8''%s" % urllib.parse.quote(download_name))
        self.end_headers()
        if length:
            with open(path, 'rb') as f:
                f.seek(start)
                remain = length
                while remain > 0:
                    chunk = f.read(min(65536, remain))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remain -= len(chunk)

    def fail(self, msg, code=400):
        self.send_json({'ok': False, 'msg': msg}, code)

    # ------------------------------------------------------------ GET
    def do_GET(self):
        try:
            path, q = parse_qs(self.path)
            # 首件/发货：新单和模板单走独立模板页；历史无模板单仍走旧表单/旧打印
            # 用「内部转发」而不是 302：云端网关会剥掉查询串里的 sharecode，
            # 重定向后的地址失去鉴权参数会 403，所以这里直接返回目标页文件、URL 保持不变。
            if path in ('/form', '/print') and q.get('m') in ('pqc', 'oqc'):
                rid = int(q.get('id') or 0)
                if rid:
                    row = repo.get_row(q['m'], rid)
                    if row and row.get('tpl_key'):
                        target = '/tplprint' if path == '/print' else '/tplform'
                        self.send_file(os.path.join(db.WEB_DIR, PAGES[target]))
                        return
                elif path == '/form':
                    self.send_file(os.path.join(db.WEB_DIR, PAGES['/tplform']))
                    return
            if path == '/tplform' and q.get('id') and q.get('m') in ('pqc', 'oqc'):
                row = repo.get_row(q['m'], int(q['id']))
                if row and not row.get('tpl_key'):
                    self.send_file(os.path.join(db.WEB_DIR, PAGES['/form']))
                    return
            if path in PAGES:
                f = os.path.join(db.WEB_DIR, PAGES[path])
                self.send_file(f)
                return
            if path.startswith('/assets/') or path.startswith('/icons/'):
                rel = path.lstrip('/').replace('/', os.sep)
                full = os.path.normpath(os.path.join(db.WEB_DIR, rel))
                if not full.startswith(db.WEB_DIR):
                    self.fail('非法路径', 403)
                    return
                self.send_file(full)
                return
            if path.startswith('/files/'):
                rel = urllib.parse.unquote(path[len('/files/'):]).replace('/', os.sep)
                full = os.path.normpath(os.path.join(db.ATTACH_DIR, rel))
                if not full.startswith(db.ATTACH_DIR):
                    self.fail('非法路径', 403)
                    return
                self.send_file(full)
                return
            if path.startswith('/api/'):
                self.handle_api_get(path, q)
                return
            self.fail('页面不存在', 404)
        except Exception as e:
            log('GET %s 出错: %s\n%s' % (self.path, e, traceback.format_exc()))
            self.fail('服务异常：%s' % e, 500)

    def handle_api_get(self, path, q):
        if path == '/api/tpl_list':
            self.send_json({'ok': True, 'data': tpl_defs.list_for(q.get('m', ''))})
        elif path == '/api/tpl':
            d = tpl_defs.get(q.get('m', ''), q.get('key', ''))
            if not d:
                self.fail('模板不存在', 404)
            else:
                self.send_json({'ok': True, 'data': d})
        elif path == '/api/meta':
            self.send_json({'ok': True, 'data': meta_of(q.get('m', ''))})
        elif path == '/api/meta/master':
            self.send_json({'ok': True, 'data': master_meta(q.get('t', ''))})
        elif path == '/api/nav':
            self.send_json({'ok': True, 'data': nav_data()})
        elif path == '/api/ref':
            self.send_json({'ok': True, 'data': repo.ref_options(q.get('table'), q.get('field'),
                                                                q.get('parent'))})
        elif path == '/api/product_info':
            d = repo.product_info(q.get('key', ''))
            self.send_json({'ok': True, 'data': d})
        elif path == '/api/tpl_xlsx':
            if tpl_xlsx is None:
                self.fail('导出组件未就绪：服务端缺少 openpyxl / Pillow', 500)
                return
            m = q.get('m', '')
            if m not in ('pqc', 'oqc'):
                self.fail('模块不存在', 404); return
            try:
                rid = int(q.get('id', '0'))
            except ValueError:
                self.fail('单据不存在', 404); return
            data = repo.get_row(m, rid)
            if not data or not data.get('tpl_key'):
                self.fail('该单据没有模板数据', 404); return
            body, name = tpl_xlsx.build(m, data)
            self.send_bytes(body, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', name)
        elif path == '/api/inspect_fill':
            self.send_json({'ok': True, 'data': repo.inspect_fill(q.get('m', ''), q.get('code', ''))})
        elif path == '/api/rows':
            page = int(q.get('page') or 1)
            size = int(q.get('size') or db.get_setting('list_page_size', '20'))
            data = repo.list_rows(q.get('m'), page=page, size=size, q=q.get('q', ''),
                                  status=q.get('status', ''), date_from=q.get('from', ''),
                                  date_to=q.get('to', ''), sort=q.get('sort', ''),
                                  direction=q.get('dir', 'desc'), result=q.get('result', ''),
                                  extra=json.loads(q['extra']) if q.get('extra') else None,
                                  conds=json.loads(q['conds']) if q.get('conds') else None,
                                  logic=q.get('logic', 'and'))
            self.send_json({'ok': True, 'data': data})
        elif path == '/api/row':
            d = repo.get_row(q.get('m'), int(q.get('id') or 0))
            if d is None:
                self.fail('记录不存在', 404)
            else:
                self.send_json({'ok': True, 'data': d})
        elif path == '/api/master/rows':
            self.send_json({'ok': True, 'data': repo.list_master(
                q.get('t'), q.get('q', ''), q.get('status', ''),
                int(q.get('page') or 1), int(q.get('size') or 50))})
        elif path == '/api/master/get':
            conn = db.get_conn()
            try:
                r = conn.execute('SELECT * FROM %s WHERE id=?' % q.get('t'), (q.get('id'),)).fetchone()
            finally:
                conn.close()
            if r is None:
                self.fail('记录不存在', 404)
            else:
                self.send_json({'ok': True, 'data': dict(r)})
        elif path == '/api/master/refs':
            self.send_json({'ok': True, 'data': repo.master_refs(q.get('t'), int(q.get('id') or 0))})
        elif path == '/api/kpi':
            self.send_json({'ok': True, 'data': metrics.dashboard(q.get('m', 'overview'),
                                                                  q.get('range', '12m'))})
        elif path == '/api/home':
            self.send_json({'ok': True, 'data': metrics.home()})
        elif path == '/api/aql':
            conn = db.get_conn()
            try:
                r = rules.aql_lookup(conn, q.get('qty'), q.get('std_id') or None)
            finally:
                conn.close()
            if r is None:
                self.send_json({'ok': False, 'msg': '该批量超出抽样标准范围'})
            else:
                self.send_json({'ok': True, 'data': r})
        elif path == '/api/plan_items':
            conn = db.get_conn()
            try:
                rows = conn.execute("""SELECT pi.item_id, i.code, i.name, i.method, i.unit,
                                       i.standard_value, i.lower_limit, i.upper_limit
                                       FROM md_inspect_plan_item pi LEFT JOIN md_inspect_item i ON i.id=pi.item_id
                                       WHERE pi.plan_id=? ORDER BY pi.seq""", (q.get('id'),)).fetchall()
            finally:
                conn.close()
            self.send_json({'ok': True, 'data': [dict(r) for r in rows]})
        elif path == '/api/settings':
            self.send_json({'ok': True, 'data': db.get_settings()})
        elif path == '/api/backup_list':
            import backup as bk
            self.send_json({'ok': True, 'data': bk.list_backups()})
        elif path == '/api/export':
            self.handle_export(q)
        elif path == '/api/template':
            self.handle_template(q)
        elif path == '/api/dict':
            conn = db.get_conn()
            try:
                rows = conn.execute('SELECT table_name, field_name, label_cn FROM sys_dict_label').fetchall()
            finally:
                conn.close()
            self.send_json({'ok': True, 'data': [dict(r) for r in rows]})
        elif path == '/api/logs':
            conn = db.get_conn()
            try:
                rows = conn.execute('SELECT * FROM op_log ORDER BY id DESC LIMIT 200').fetchall()
            finally:
                conn.close()
            self.send_json({'ok': True, 'data': [dict(r) for r in rows]})
        elif path == '/api/oplog':
            m = q.get('m', '')
            if m not in db.MODULES:
                self.fail('未知模块')
                return
            mid = q.get('id', '')
            sql = 'SELECT * FROM op_log WHERE table_name=?'
            args = [db.MODULES[m]['table']]
            if mid:
                sql += ' AND row_id=?'
                args.append(mid)
            sql += ' ORDER BY id DESC LIMIT 500'
            conn = db.get_conn()
            try:
                rows = conn.execute(sql, args).fetchall()
            finally:
                conn.close()
            self.send_json({'ok': True, 'data': [dict(r) for r in rows]})
        elif path == '/api/todo':
            flt = {}
            if q.get('modules'):
                flt['module'] = [x for x in q['modules'].split(',') if x in db.MODULES]
            if q.get('status'):
                flt['status'] = q['status'].split(',')
            if q.get('overdue') == '1':
                flt['overdue'] = True
            if q.get('dept'):
                flt['dept'] = q['dept']      # 增补 A5：部门过滤（__none__ = 未指派）
            self.send_json({'ok': True, 'data': ui_todo.todo_list(q.get('scope', 'mine'), flt)})
        elif path == '/api/assign/depts':
            self.send_json({'ok': True, 'data': ui_todo.dept_stats()})
        elif path == '/api/search':
            self.send_json({'ok': True, 'data': ui_todo.search(q.get('q', ''))})
        elif path == '/api/detail':
            try:
                d = ui_detail.detail(q.get('m', ''), int(q.get('id') or 0))
            except KeyError:
                d = None
            if d is None:
                self.fail('记录不存在', 404)
            else:
                self.send_json({'ok': True, 'data': d})
        elif path == '/api/views':
            self.send_json({'ok': True, 'data': ui_config.list_views(q.get('m', ''))})
        elif path == '/api/attach/list':
            m = q.get('m', '')
            if m not in db.MODULES:
                self.fail('未知模块')
                return
            conn = db.get_conn()
            try:
                rows = conn.execute('SELECT * FROM sys_attachment WHERE biz_type=? AND biz_id=? ORDER BY id',
                                    (m, int(q.get('id') or 0))).fetchall()
            finally:
                conn.close()
            out = []
            for a in rows:
                ext = (a['file_name'] or '').rsplit('.', 1)[-1].lower()
                kind = 'image' if ext in ('png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp') else \
                    ('pdf' if ext == 'pdf' else 'other')
                out.append({'id': a['id'], 'name': a['file_name'], 'kind': kind, 'size': a['size'],
                            'url': '/files/' + (a['rel_path'] or '').replace(os.sep, '/')})
            self.send_json({'ok': True, 'data': out})
        elif path == '/api/stats':
            self.send_json({'ok': True, 'data': metrics.basic_stats()})
        elif path == '/api/metrics':
            self.send_json({'ok': True, 'data': [
                {'key': k, 'label': v['label'], 'type': v['type'], 'unit': v.get('unit', '')}
                for k, v in metrics.REGISTRY.items()]})
        elif path == '/api/metric':
            try:
                r = metrics.metric(q.get('key', ''), q.get('rng') or '12m', q.get('mod'))
                self.send_json({'ok': True, 'data': r})
            except ValueError as e:
                self.fail(str(e))
        elif path == '/api/form_cfg':
            self.send_json({'ok': True, 'data': ui_config.get_form_cfg(q.get('m', ''))})
        elif path == '/api/dash_cfg':
            self.send_json({'ok': True, 'data': ui_config.get_dash_cfg(q.get('scope', ''))})
        elif path == '/api/print_cfg':
            self.send_json({'ok': True, 'data': ui_config.get_print_tpl(q.get('m', ''))})
        else:
            self.fail('接口不存在', 404)

    def handle_export(self, q):
        m = q.get('m')
        data = export_mod.make_csv(m, q.get('t'), ids=q.get('ids').split(',') if q.get('ids') else None)
        name = '%s_%s.csv' % (db.MODULES[m]['label'] if m in db.MODULES else
                              db.MASTER_MODULES[q.get('t')]['label'], db.today_str())
        body = data.encode('utf-8-sig')
        self.send_response(200)
        self.send_header('Content-Type', 'text/csv; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Content-Disposition', "attachment; filename*=UTF-8''%s"
                         % urllib.parse.quote(name))
        self.end_headers()
        self.wfile.write(body)

    def handle_template(self, q):
        t = q.get('t')
        if t and t in db.MASTER_MODULES:
            data = export_mod.template_master(t)
        else:
            data = export_mod.template_biz(q.get('m'))
        body = data.encode('utf-8-sig')
        self.send_response(200)
        self.send_header('Content-Type', 'text/csv; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Content-Disposition', "attachment; filename*=UTF-8''%s"
                         % urllib.parse.quote('导入模板.csv'))
        self.end_headers()
        self.wfile.write(body)

    # ------------------------------------------------------------ POST
    def do_POST(self):
        try:
            path, q = parse_qs(self.path)
            length = int(self.headers.get('Content-Length') or 0)
            raw = self.rfile.read(length) if length else b''
            ctype = self.headers.get('Content-Type', '')

            if path == '/api/upload':
                self.handle_upload(ctype, raw, q)
                return
            if path == '/api/import':
                self.handle_import(ctype, raw, q)
                return

            data = json.loads(raw.decode('utf-8')) if raw else {}
            if path == '/api/tpl_save':
                m = q.get('m', '')
                key = data.get('tpl_key') or ''
                rid = int(data.get('id') or 0)
                existing = repo.get_row(m, rid) if rid else None
                state = data.get('tpl_json')
                if isinstance(state, str):
                    try:
                        state = json.loads(state) if state else {}
                    except (TypeError, ValueError):
                        self.fail('模板数据格式不正确')
                        return
                if m not in ('pqc', 'oqc') or not tpl_defs.get(m, key):
                    self.fail('报告模板无效')
                    return
                payload, defn, st = tpl_mod.build_save_data(m, key, state, existing)
                new_id = repo.save_row(m, payload, rid or None)
                row = repo.get_row(m, new_id)
                self.send_json({'ok': True, 'data': {'id': new_id, 'code': row.get('code') if row else '',
                                                     'status': row.get('status') if row else '草稿',
                                                     'tpl_key': key}, 'msg': '保存成功'})
            elif path == '/api/save':
                rid = data.get('id')
                new_id = repo.save_row(q.get('m'), data, int(rid) if rid else None)
                self.send_json({'ok': True, 'data': {'id': new_id}, 'msg': '保存成功'})
            elif path == '/api/delete':
                repo.delete_row(q.get('m'), int(data.get('id')))
                self.send_json({'ok': True, 'msg': '已删除'})
            elif path == '/api/action':
                r = repo.apply_action(q.get('m'), int(data.get('id')), data.get('action'), data)
                self.send_json({'ok': True, 'data': r, 'msg': r.get('msg') or '操作成功'})
            elif path == '/api/master/save':
                rid = data.pop('id', None)
                new_id = repo.save_master(q.get('t'), data, int(rid) if rid else None)
                self.send_json({'ok': True, 'data': {'id': new_id}, 'msg': '保存成功'})
            elif path == '/api/master/delete':
                repo.delete_master(q.get('t'), int(data.get('id')))
                self.send_json({'ok': True, 'msg': '已删除'})
            elif path == '/api/settings':
                for k, v in data.items():
                    db.set_setting(k, v)
                self.send_json({'ok': True, 'msg': '设置已保存'})
            elif path == '/api/backup':
                import backup as bk
                p = bk.do_backup()
                self.send_json({'ok': True, 'msg': '备份完成：%s' % os.path.basename(p)})
            elif path == '/api/restore':
                import backup as bk
                bk.restore(data.get('file'))
                self.send_json({'ok': True, 'msg': '恢复完成，请刷新页面'})
            elif path == '/api/seed':
                import seed
                n = seed.load_demo()
                self.send_json({'ok': True, 'msg': '已灌入演示数据（%d 条业务记录）' % n})
            elif path == '/api/seed_clear':
                import seed
                seed.clear_all()
                self.send_json({'ok': True, 'msg': '已清空全部业务数据，基础数据保留'})
            elif path == '/api/d8_fmea':
                self.handle_d8_fmea(data, q)
            elif path == '/api/view/save':
                try:
                    vid = ui_config.save_view(q.get('m', ''), data)
                except ValueError as e:
                    self.send_json({'ok': False, 'msg': str(e)})
                    return
                self.send_json({'ok': True, 'data': {'id': vid}, 'msg': '视图已保存'})
            elif path == '/api/view/delete':
                ui_config.delete_view(int(data.get('id') or 0))
                self.send_json({'ok': True, 'msg': '视图已删除'})
            elif path == '/api/follow/save':
                m = q.get('m', '')
                if m not in db.MODULES:
                    self.fail('未知模块')
                    return
                ui_config.follow_save(m, int(data.get('id') or 0))
                self.send_json({'ok': True, 'msg': '已关注，可在「抄送我的」中查看'})
            elif path == '/api/follow/delete':
                m = q.get('m', '')
                if m not in db.MODULES:
                    self.fail('未知模块')
                    return
                ui_config.follow_delete(m, int(data.get('id') or 0))
                self.send_json({'ok': True, 'msg': '已取消关注'})
            elif path == '/api/sign':
                self.handle_sign(data, q)
            elif path == '/api/form_cfg/save':
                n = ui_config.save_form_cfg(q.get('m', ''), data.get('rows') or [])
                self.send_json({'ok': True, 'data': {'count': n}, 'msg': '表单配置已保存（%d 项）' % n})
            elif path == '/api/dash/save':
                n = ui_config.save_dash_cfg(data.get('scope') or '', data.get('layout') or [])
                self.send_json({'ok': True, 'data': {'count': n}, 'msg': '看板配置已保存（%d 个组件）' % n})
            elif path == '/api/print/save':
                m = q.get('m', '')
                tpl = ui_config.save_print_tpl(m, data.get('blocks') or {})
                self.send_json({'ok': True, 'data': tpl, 'msg': '打印模板已保存'})
            elif path == '/api/view/default':
                ui_config.view_set_default(q.get('m', ''), int(data.get('id') or 0))
                self.send_json({'ok': True, 'msg': '已设为默认视图'})
            elif path == '/api/view/copy':
                nid = ui_config.view_copy(q.get('m', ''), int(data.get('id') or 0))
                self.send_json({'ok': True, 'data': {'id': nid}, 'msg': '视图已复制'})
            else:
                self.fail('接口不存在', 404)
        except rules.RuleError as e:
            self.send_json({'ok': False, 'msg': str(e)})
        except Exception as e:
            log('POST %s 出错: %s\n%s' % (self.path, e, traceback.format_exc()))
            self.send_json({'ok': False, 'msg': '操作失败：%s' % e}, 500)

    def handle_d8_fmea(self, data, q):
        rid = int(data.get('id'))
        row = repo.get_row('d8', rid)
        if not row:
            self.fail('8D 单不存在', 404)
        if row.get('d7_fmea_code'):
            self.send_json({'ok': True, 'msg': '该 8D 单已生成 FMEA：%s' % row['d7_fmea_code']})
            return
        new_id = repo.save_row('fmea', rules.build_fmea_from_d8(row))
        code = repo.get_row('fmea', new_id)['code']
        conn = db.get_conn()
        try:
            conn.execute('UPDATE d8_complaint SET d7_fmea_code=? WHERE id=?', (code, rid))
            conn.commit()
        finally:
            conn.close()
        self.send_json({'ok': True, 'msg': '已生成 FMEA 记录 %s' % code})

    def handle_sign(self, data, q):
        """手写签名落盘：base64 PNG → data/attachments/sign/，记附件表。"""
        import base64
        import uuid as _uuid
        m = q.get('m', '')
        if m not in db.MODULES:
            self.fail('未知模块')
            return
        img = (data.get('image') or '').strip()
        if not img.startswith('data:image/png;base64,'):
            self.fail('签名数据格式不正确')
            return
        try:
            raw = base64.b64decode(img.split(',', 1)[1])
        except Exception:
            self.fail('签名数据解码失败')
            return
        if not raw or len(raw) > 2_000_000:
            self.fail('签名数据为空或超过 2MB')
            return
        sign_dir = os.path.join(db.ATTACH_DIR, 'sign')
        if not os.path.isdir(sign_dir):
            os.makedirs(sign_dir, exist_ok=True)
        name = 'sign_%s_%s.png' % (db.today_str().replace('-', ''),
                                   _uuid.uuid4().hex[:8])
        rel = os.path.join('sign', name)
        with open(os.path.join(db.ATTACH_DIR, rel), 'wb') as f:
            f.write(raw)
        rid = int(data.get('id') or 0)
        att_id = repo.add_attachment(m, rid, '签名_%s.png' % db.now_str()[11:16].replace(':', ''),
                                     rel, len(raw), 'image/png')
        self.send_json({'ok': True, 'data': {'id': att_id, 'url': '/files/' + rel.replace(os.sep, '/')},
                        'msg': '签名已保存'})

    def handle_upload(self, ctype, raw, q):
        if 'multipart/form-data' not in ctype:
            self.fail('上传格式不正确')
            return
        parts = parse_multipart(ctype, raw)
        if not parts:
            self.fail('未收到文件')
            return
        filename, content, mime = parts[0]
        if not filename:
            self.fail('未收到文件')
            return
        ok, saved = export_mod.save_upload(filename, content)
        if not ok:
            self.fail(saved)
            return
        biz_type = q.get('m', 'misc')
        biz_id = int(q.get('id') or 0)
        att_id = repo.add_attachment(biz_type, biz_id, os.path.basename(filename),
                                     saved, len(content), mime or '')
        self.send_json({'ok': True, 'data': {'id': att_id, 'name': os.path.basename(filename),
                                             'url': '/files/' + saved.replace(os.sep, '/')}})

    def handle_import(self, ctype, raw, q):
        target = q.get('t') or q.get('m')
        if 'multipart/form-data' in ctype:
            parts = parse_multipart(ctype, raw)
            if not parts:
                self.send_json({'ok': False, 'msg': '未收到文件，请重新选择 CSV 文件'})
                return
            raw = parts[0][1]
        ok, msg = export_mod.import_csv(target, raw)
        self.send_json({'ok': ok, 'msg': msg})


# ---------------------------------------------------------------- 元数据
def _f(f):
    d = {'n': f['n'], 'l': f['l'], 't': f['t'], 'r': f['r'], 'g': f['g'],
         'o': f['o'], 'd': f['d'], 'ro': f['ro'], 'hint': f['hint'], 'ref': f['ref'],
         'cb': f.get('cb', 0)}
    return d


def meta_of(m):
    if m not in db.MODULES:
        return {}
    mod = db.MODULES[m]
    d = {
        'm': m, 'table': mod['table'], 'label': mod['label'], 'kind': mod['kind'],
        'prefix': mod['prefix'],
        'fields': [_f(x) for x in mod['fields']],
        'tabs': mod.get('tabs', []),
        'status_list': db.STATUS.get(mod['kind'], []),
        'children': None,
        'search': mod.get('search', []),
    }
    if mod.get('child'):
        d['children'] = {'table': mod['child']['table'], 'label': mod['child']['label'],
                         'fields': [_f(x) for x in mod['child']['fields']]}
    if mod['kind'] == 'd8':
        d['steps'] = mod.get('steps', [])
        d['status_list'] = db.D8_STATUS_LIST
    d['actions_map'] = {s: rules.actions_for(m, s) for s in d['status_list']}
    d['always_hide'] = db.ALWAYS_HIDE.get(m, [])
    d['hide_groups'] = db.HIDE_GROUPS.get(m, [])
    if m in ('iqc', 'pqc', 'fqc', 'oqc', 'stock'):
        d['ncr_module'] = mod.get('ncr_module')
        # 增补 B2：业务类型驱动显隐规则
        d['biz_hide'] = db.BIZ_HIDE.get(m, {})
    if m.startswith('ncr-'):
        d['inspect_module'] = mod.get('inspect_module')
    return d


def master_meta(t):
    out = []
    for key in db.MASTER_ORDER:
        m = db.MASTER_MODULES[key]
        out.append({'t': key, 'label': m['label'], 'fields': [_f(x) for x in m['fields']],
                    'child': _f(m['child']['fields'][0]) if m.get('child') else None,
                    'childs': [_f(x) for x in m['child']['fields']] if m.get('child') else None})
    if t:
        for o in out:
            if o['t'] == t:
                return o
    return out


NAV = [
    {'sec': '概览', 'items': [
        {'label': '首页', 'url': '/', 'icon': 'home'},
        {'label': '我的待办', 'url': '/todo?scope=mine', 'icon': 'todo', 'badge': 'mine'},
        {'label': '我发起的', 'url': '/todo?scope=created', 'icon': 'todo', 'badge': 'created'},
        {'label': '我处理的', 'url': '/todo?scope=handled', 'icon': 'todo', 'badge': 'handled'},
        {'label': '抄送我的', 'url': '/todo?scope=cc', 'icon': 'todo', 'badge': 'cc'},
        {'label': '手机录入', 'url': '/m', 'icon': 'phone'},
        {'label': '应用说明', 'url': '/about', 'icon': 'info'},
        {'label': '统计分析', 'url': '/dashboard?m=overview', 'icon': 'chart'},
    ]},
    {'sec': '质量问题管理', 'items': [
        {'label': '质量问题反馈', 'url': '/list?m=feedback', 'icon': 'alert'},
        {'label': '质量问题改善', 'url': '/list?m=improve', 'icon': 'tool'},
        {'label': '质量反馈统计', 'url': '/dashboard?m=feedback', 'icon': 'chart'},
        {'label': '8D客诉流程', 'url': '/list?m=d8', 'icon': 'flag'},
        {'label': 'FMEA库', 'url': '/list?m=fmea', 'icon': 'layers'},
    ]},
    {'sec': 'IQC 来料检验', 'items': [
        {'label': '来料检验单', 'url': '/list?m=iqc', 'icon': 'in'},
        {'label': '来料不良处理单', 'url': '/list?m=ncr-i', 'icon': 'wrench'},
        {'label': 'IQC来料质量统计', 'url': '/dashboard?m=iqc', 'icon': 'chart'},
    ]},
    {'sec': 'IPQC 工序检验', 'items': [
        {'label': '首件检验单', 'url': '/list?m=pqc', 'icon': 'in'},
        {'label': '首件不良处理单', 'url': '/list?m=ncr-p', 'icon': 'wrench'},
        {'label': 'IPQC工序质量统计', 'url': '/dashboard?m=pqc', 'icon': 'chart'},
    ]},
    {'sec': 'FQC 产品检验', 'items': [
        {'label': '产品检验单', 'url': '/list?m=fqc', 'icon': 'in'},
        {'label': '产品不良处理单', 'url': '/list?m=ncr-f', 'icon': 'wrench'},
        {'label': 'FQC成品质量统计', 'url': '/dashboard?m=fqc', 'icon': 'chart'},
    ]},
    {'sec': 'OQC 发/退货检验', 'items': [
        {'label': '发/退货检验单', 'url': '/list?m=oqc', 'icon': 'in'},
        {'label': '发/退货不良处理单', 'url': '/list?m=ncr-o', 'icon': 'wrench'},
        {'label': 'OQC货品质量统计', 'url': '/dashboard?m=oqc', 'icon': 'chart'},
    ]},
    {'sec': '库存检验', 'items': [
        {'label': '库存检验单', 'url': '/list?m=stock', 'icon': 'in'},
        {'label': '库存不良处理单', 'url': '/list?m=ncr-s', 'icon': 'wrench'},
        {'label': '库存质量统计', 'url': '/dashboard?m=stock', 'icon': 'chart'},
    ]},
    {'sec': '基础数据', 'items': [
        {'label': '基础数据维护', 'url': '/master', 'icon': 'db'},
    ]},
]


def nav_data():
    s = db.get_settings()
    try:
        counts = ui_todo.badges()
    except Exception as e:
        log('待办角标计算失败: %s' % e)
        counts = {}
    nav = []
    for g in NAV:
        g2 = dict(g)
        g2['items'] = [dict(it) for it in g['items']]
        for it in g2['items']:
            if it.get('badge'):
                it['badge_n'] = counts.get(it['badge'], 0)
        nav.append(g2)
    return {'nav': nav, 'company': s.get('company_name', ''), 'app': '质量管理 QMS',
            'nav_collapsed': s.get('nav_collapsed', '')}


# ---------------------------------------------------------------- 启动
def _is_our_app(port):
    """探测端口上跑的是不是本程序（而不是别的软件）。"""
    try:
        import urllib.request
        with urllib.request.urlopen('http://%s:%d/api/nav' % (HOST, port), timeout=1.2) as r:
            body = r.read(8192)
        return b'"nav"' in body and b'"company"' in body
    except Exception:
        return False


def already_running():
    """本程序已在 8765 上运行（任意目录的副本）时，直接复用，不再抢占端口。"""
    try:
        s = socket.create_connection((HOST, PORTS[0]), timeout=0.6)
        s.close()
    except Exception:
        return False
    return _is_our_app(PORTS[0])


def open_browser_later(url):
    if os.environ.get('QMS_NO_BROWSER') == '1':
        return

    def _open():
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception as e:
            log('打开浏览器失败: %s' % e)
    threading.Timer(1.2, _open).start()


def start():
    db.init_db()
    if not CLOUD_MODE and already_running():
        print('服务已在运行，直接打开浏览器。')
        print('URL=http://%s:%d/' % (HOST, PORTS[0]))
        open_browser_later('http://%s:%d/' % (HOST, PORTS[0]))
        return 0
    httpd = None
    used_port = None
    for p in PORTS:
        try:
            httpd = QMSServer((BIND_HOST, p), Handler)
            used_port = p
            break
        except OSError:
            continue
    if httpd is None:
        print('端口 8765-8767 均被占用，无法启动。')
        return 1
    with open(PID_FILE, 'w') as f:
        f.write(str(os.getpid()))
    try:
        with open(os.path.join(db.DATA_DIR, 'server.url'), 'w') as f:
            f.write('http://%s:%d/' % (HOST, used_port))
    except OSError:
        pass
    print('质量管理工作台已启动：http://%s:%d/' % (HOST, used_port))
    print('URL=http://%s:%d/' % (HOST, used_port))
    if not CLOUD_MODE:
        ip = lan_ip()
        if ip:
            print('手机端=http://%s:%d/m' % (ip, used_port))
    log('服务启动，端口 %d，PID %d' % (used_port, os.getpid()))
    open_browser_later('http://%s:%d/' % (HOST, used_port))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        try:
            os.remove(PID_FILE)
        except OSError:
            pass
    return 0


if __name__ == '__main__':
    sys.exit(start())
