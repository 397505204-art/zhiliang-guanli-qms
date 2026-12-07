/* 质量管理工作台 · 前端公共框架（原生 JS，零依赖，全中文） */
(function () {
  'use strict';

  var QMS = window.QMS = {};

  /* ---------------- 基础工具 ---------------- */
  function qs(id) { return document.getElementById(id); }
  function esc(s) {
    if (s === null || s === undefined) return '';
    return String(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function q(name) {
    var m = new URLSearchParams(location.search);
    return m.get(name) || '';
  }
  QMS.qs = qs; QMS.esc = esc; QMS.q = q;

  QMS.fmtNum = function (v, digits) {
    if (v === null || v === undefined || v === '') return '—';
    var n = Number(v);
    if (isNaN(n)) return v;
    if (digits === undefined) {
      return (Math.abs(n - Math.round(n)) < 1e-9) ? String(Math.round(n)) : n.toFixed(2);
    }
    return n.toFixed(digits);
  };
  QMS.fmtPct = function (v) {
    if (v === null || v === undefined || v === '') return '—';
    return Number(v).toFixed(2) + '%';
  };

  /* ---------------- API ---------------- */
  function qstr(params) {
    var a = [];
    for (var k in params) {
      if (params[k] !== undefined && params[k] !== null && params[k] !== '') {
        a.push(encodeURIComponent(k) + '=' + encodeURIComponent(params[k]));
      }
    }
    return a.length ? '?' + a.join('&') : '';
  }

  QMS.api = {
    get: function (url, params) {
      return fetch(url + qstr(params || {}), { headers: { 'Accept': 'application/json' } })
        .then(function (r) { return r.json(); })
        .then(function (j) {
          if (!j.ok) throw new Error(j.msg || '请求失败');
          return j.data;
        });
    },
    post: function (url, body, params) {
      return fetch(url + qstr(params || {}), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body || {})
      }).then(function (r) { return r.json(); }).then(function (j) {
        if (!j.ok) throw new Error(j.msg || '操作失败');
        return j;
      });
    }
  };

  QMS.err = function (e) { QMS.toast((e && e.message) || String(e), 'err'); };

  /* 前端异常不静默：统一提示，便于现场排查 */
  window.addEventListener('error', function (e) {
    if (e && e.message) QMS.toast('页面脚本异常：' + e.message, 'err');
  });
  window.addEventListener('unhandledrejection', function (e) {
    var m = e && e.reason && (e.reason.message || e.reason);
    if (m) QMS.toast('请求异常：' + m, 'err');
  });

  /* ---------------- 提示 ---------------- */
  var toastWrap = null;
  QMS.toast = function (msg, type) {
    if (!msg) return;
    if (!toastWrap) {
      toastWrap = document.createElement('div');
      toastWrap.className = 'toast-wrap';
      document.body.appendChild(toastWrap);
    }
    var d = document.createElement('div');
    d.className = 'toast ' + (type || 'info');
    d.textContent = msg;
    toastWrap.appendChild(d);
    setTimeout(function () {
      d.style.transition = 'opacity .25s';
      d.style.opacity = '0';
      setTimeout(function () { if (d.parentNode) d.parentNode.removeChild(d); }, 260);
    }, type === 'err' ? 4200 : 2400);
  };

  /* ---------------- 弹窗 ---------------- */
  function modal(opts) {
    var mask = document.createElement('div');
    mask.className = 'mask';
    var box = document.createElement('div');
    box.className = 'modal' + (opts.wide ? ' wide' : '');
    box.innerHTML = '<div class="mh"><span>' + esc(opts.title || '提示') +
      '</span><span class="x">✕</span></div>' +
      '<div class="mb"></div>' +
      '<div class="mf"></div>';
    var mb = box.querySelector('.mb');
    var mf = box.querySelector('.mf');
    if (typeof opts.body === 'string') mb.innerHTML = opts.body;
    else if (opts.body) mb.appendChild(opts.body);

    var close = function () { if (mask.parentNode) mask.parentNode.removeChild(mask); };
    box.querySelector('.x').onclick = close;
    (opts.buttons || []).forEach(function (b) {
      var el = document.createElement('button');
      el.className = 'btn ' + (b.cls || '');
      el.textContent = b.text;
      el.onclick = function () {
        if (b.onClick) { if (b.onClick(box, close) === false) return; }
        if (b.keep !== true) close();
      };
      mf.appendChild(el);
    });
    mask.appendChild(box);
    document.body.appendChild(mask);
    mask.addEventListener('mousedown', function (e) { if (e.target === mask && opts.maskClose !== false) close(); });
    return { box: box, close: close };
  }
  QMS.modal = modal;

  QMS.confirm = function (msg, okText) {
    return new Promise(function (resolve) {
      modal({
        title: '请确认', body: '<div style="padding:6px 2px;font-size:13px;line-height:1.7">' + msg + '</div>',
        buttons: [
          { text: '取消', onClick: function () { resolve(false); } },
          { text: okText || '确定', cls: 'primary', onClick: function () { resolve(true); } }
        ]
      });
    });
  };

  QMS.promptForm = function (title, fields, values) {
    return new Promise(function (resolve) {
      var wrap = document.createElement('div');
      fields.forEach(function (f) {
        var item = document.createElement('div');
        item.className = 'fitem';
        item.style.marginBottom = '10px';
        var v = (values && values[f.n]) || '';
        item.innerHTML = '<label>' + (f.r ? '<span class="req">*</span>' : '') + esc(f.l) + '</label>' +
          '<div class="fc">' + (f.t === 'textarea'
            ? '<textarea name="' + f.n + '" rows="3">' + esc(v) + '</textarea>'
            : '<input type="text" name="' + f.n + '" value="' + esc(v) + '">') + '</div>';
        wrap.appendChild(item);
      });
      var m = modal({
        title: title, body: wrap,
        buttons: [
          { text: '取消', onClick: function () { resolve(null); } },
          {
            text: '确定', cls: 'primary', onClick: function (box) {
              var out = {};
              fields.forEach(function (f) {
                out[f.n] = (box.querySelector('[name="' + f.n + '"]').value || '').trim();
              });
              resolve(out);
            }
          }
        ]
      });
      var first = wrap.querySelector('input,textarea');
      if (first) setTimeout(function () { first.focus(); }, 60);
    });
  };

  /* ---------------- 状态标签 ---------------- */
  var STATUS_CLS = {
    '草稿': 'gray', '待审批': 'orange', '待确认': 'orange', '待验证': 'orange', 'MRP评审': 'orange',
    '已通过': 'green', '已审批': 'green', '已转改善': 'green', '属实': 'green', '合格': 'green',
    '已驳回': 'red', '不合格': 'red', '不属实': 'red',
    '已关闭': 'dark', '结案(D8)': 'dark', '停用': 'gray',
    '整改中': 'blue', '处理中': 'blue', '让步接收': 'blue', '启用': 'green'
  };
  QMS.pill = function (v) {
    if (!v) return '';
    var cls = STATUS_CLS[v];
    if (!cls) {
      if (/^D\d|受理|小组|描述|围堵|根因|永久对策|验证$|标准化/.test(v)) cls = 'blue';
      else if (/超期/.test(v)) cls = 'red';
      else cls = 'gray';
    }
    return '<span class="pill ' + cls + '">' + esc(v) + '</span>';
  };

  /* ---------------- 布局 ---------------- */
  /* 侧栏线性图标（内联 SVG，零外部依赖） */
  var ICON_PATHS = {
    home: '<path d="M3 10.6 12 3l9 7.6"/><path d="M5.5 9.4V21h13V9.4"/>',
    todo: '<rect x="4" y="4" width="16" height="17" rx="2.5"/><path d="M8.5 9.5h7M8.5 14h7M8.5 18h4"/>',
    'in': '<path d="M4 12h11"/><path d="M11 7.5 15.5 12 11 16.5"/><path d="M19 4v16"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5"/><circle cx="12" cy="7.8" r=".9" fill="currentColor" stroke="none"/>',
    phone: '<rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/><path d="M10.5 18.5h3"/>',
    chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    alert: '<path d="M12 3.5 21 19.5H3z"/><path d="M12 9.5v4.5"/><circle cx="12" cy="17" r=".9" fill="currentColor" stroke="none"/>',
    db: '<ellipse cx="12" cy="6" rx="7.5" ry="3"/><path d="M4.5 6v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3V6"/><path d="M4.5 12v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6"/>',
    flag: '<path d="M5.5 21V4"/><path d="M5.5 4.5h11l-2 4 2 4h-11z"/>',
    layers: '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
    wrench: '<path d="M15.5 3.5a5 5 0 0 0-4.6 6.8L4 17.2V20h2.8l6.9-6.9a5 5 0 0 0 6.8-4.6l-3 3-2.9-2.9z"/>',
    doc: '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4"/><path d="M10 12h6M10 16h6"/>',
    chat: '<path d="M4 5.5h16v10H9l-5 4z"/><path d="M8.5 10.5h7"/>',
    check: '<circle cx="12" cy="12" r="9"/><path d="m8 12.2 2.8 2.8L16.5 9"/>',
    tool: '<path d="M4 20l7-7"/><path d="M14.5 4.5 19 9l-1.8 1.8-4.5-4.5z"/><path d="M13 10 6 17l1.5 1.5 7-7"/>'
  };

  /* 按业务语义挑图标：后端 icon 只有粗分类，同组项会撞成同一个箭头 */
  function pickIcon(it) {
    var l = it.label || '', u = it.url || '';
    if (l.indexOf('检验单') >= 0) return 'doc';
    if (l.indexOf('不良处理') >= 0) return 'alert';
    if (l.indexOf('反馈') >= 0) return 'chat';
    if (l.indexOf('改善') >= 0) return 'check';
    if (l.indexOf('统计') >= 0 || l.indexOf('分析') >= 0) return 'chart';
    return it.icon || 'flag';
  }

  function navIcon(name) {
    var p = ICON_PATHS[name] || ICON_PATHS.flag;
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + p + '</svg>';
  }

  QMS.layout = function (crumb) {
    return QMS.api.get('/api/nav').then(function (nav) {
      var cur = location.pathname + location.search;
      var path = location.pathname;
      var html = '<div class="sidebar"><div class="brand"><span class="logo">质</span>' +
        '<span class="txt">质量管理 QMS</span></div>';
      nav.nav.forEach(function (g, gi) {
        html += '<div class="nav-group" data-g="' + gi + '"><div class="nav-sec"><span>' + esc(g.sec) +
          '</span><span class="arw">▾</span></div>';
        g.items.forEach(function (it) {
          var active = '';
          if (it.url === path + location.search) active = ' active';
          else if (it.url === '/list?m=' + q('m') && path === '/list') active = ' active';
          else if (it.url === '/dashboard?m=' + q('m') && path === '/dashboard') active = ' active';
          else if (it.url === '/' && path === '/') active = ' active';
          html += '<a class="nav-item' + active + '" href="' + it.url + '">' +
            '<span class="ico">' + navIcon(pickIcon(it)) + '</span>' +
            '<span class="txt">' + esc(it.label) + '</span>' +
            (it.badge_n ? '<span class="nav-badge">' + it.badge_n + '</span>' : '') + '</a>';
        });
        html += '</div>';
      });
      html += '<div style="padding:14px 16px 20px;color:rgba(255,255,255,.42);font-size:11px;line-height:1.7">' +
        '本地单机版 v1<br>数据仅存本机</div></div>';

      var top = '<div class="topbar"><button class="navtoggle" id="navtoggle" aria-label="菜单">☰</button>' +
        '<span class="app">质量管理 QMS</span>' +
        '<span class="crumb">' + (crumb || '') + '</span><span class="spacer"></span>' +
        '<span class="gsearch"><input id="gsearch" placeholder="搜索单据编号 / 物料 / 客户" autocomplete="off"></span>' +
        '<a class="btn sm" href="/settings">设置</a></div>';

      var main = document.createElement('div');
      main.className = 'main';
      main.innerHTML = top + '<div class="content" id="content"></div>';
      document.body.insertAdjacentHTML('afterbegin', html + '<div class="navmask" id="navmask"></div>');
      document.body.appendChild(main);

      /* 手机端：汉堡开合侧栏（≤760px 生效，桌面按钮隐藏） */
      var _nt = document.getElementById('navtoggle');
      if (_nt) _nt.onclick = function () { document.body.classList.toggle('nav-open'); };
      var _nm = document.getElementById('navmask');
      if (_nm) _nm.onclick = function () { document.body.classList.remove('nav-open'); };

      document.querySelectorAll('.nav-sec').forEach(function (s) {
        s.onclick = function () { s.parentNode.classList.toggle('collapsed'); };
      });
      var gs = qs('gsearch');
      if (gs) {
        gs.onkeydown = function (e) {
          if (e.key === 'Enter' && gs.value.trim()) {
            location.href = '/list?m=' + (q('m') || 'iqc') + '&q=' + encodeURIComponent(gs.value.trim());
          }
        };
      }
      if (QMS.onLayout) { try { QMS.onLayout(nav); } catch (e) { } }
      return nav;
    });
  };

  /* ---------------- 分页 ---------------- */
  QMS.pager = function (data, onGo) {
    var d = document.createElement('div');
    d.className = 'pager';
    var s = '<span class="info">共 ' + data.total + ' 条，第 ' + data.page + '/' + data.pages + ' 页</span>';
    var add = function (p, label, on) {
      s += '<button class="pg' + (on ? ' on' : '') + '" data-p="' + p + '">' + label + '</button>';
    };
    add(Math.max(1, data.page - 1), '‹');
    var start = Math.max(1, data.page - 2), end = Math.min(data.pages, start + 4);
    for (var i = start; i <= end; i++) add(i, i, i === data.page);
    add(Math.min(data.pages, data.page + 1), '›');
    d.innerHTML = s;
    d.querySelectorAll('.pg').forEach(function (b) {
      b.onclick = function () { onGo(parseInt(b.dataset.p, 10)); };
    });
    return d;
  };

  /* ---------------- 表格 ---------------- */
  QMS.table = function (opts) {
    var cols = opts.columns, rows = opts.rows || [];
    var wrap = document.createElement('div');
    wrap.className = 'tablewrap';
    if (!rows.length) {
      wrap.innerHTML = QMS.emptyHtml(opts.emptyText || '暂无数据', opts.emptyBtn);
      return wrap;
    }
    var h = '<table class="grid"><thead><tr>';
    cols.forEach(function (c) {
      h += '<th class="' + (c.sort ? 'sortable' : '') + '" data-k="' + (c.key || '') + '" style="' +
        (c.width ? 'width:' + c.width + ';' : '') + '">' + esc(c.label) +
        (opts.sortField === c.key ? (opts.sortDir === 'asc' ? ' ↑' : ' ↓') : '') + '</th>';
    });
    h += '</tr></thead><tbody>';
    rows.forEach(function (r, i) {
      h += '<tr data-id="' + esc(r.id || '') + '">';
      cols.forEach(function (c) {
        var v = c.render ? c.render(r, i) : r[c.key];
        if (v === undefined || v === null) v = '';
        h += '<td class="' + (c.num ? 'num' : '') + (c.wrap ? ' wrap' : '') + '">' + v + '</td>';
      });
      h += '</tr>';
    });
    h += '</tbody></table>';
    wrap.innerHTML = h;
    if (opts.onSort) {
      wrap.querySelectorAll('th.sortable').forEach(function (th) {
        th.onclick = function () { opts.onSort(th.dataset.k); };
      });
    }
    if (opts.onRow) {
      wrap.querySelectorAll('tbody tr').forEach(function (tr) {
        tr.style.cursor = 'pointer';
        tr.onclick = function (e) {
          if (e.target.closest('button,a')) return;
          opts.onRow(tr.dataset.id);
        };
      });
    }
    return wrap;
  };

  QMS.emptyHtml = function (text, btn) {
    return '<div class="empty"><div class="ill"></div><p>' + esc(text || '暂无数据') + '</p>' +
      (btn ? '<button class="btn primary" onclick="' + btn.action + '">' + esc(btn.text) + '</button>' : '') +
      '</div>';
  };

  /* ---------------- 表单构建 ---------------- */
  var refCache = {};
  function loadRef(table, field) {
    var k = table + '|' + (field || '');
    if (!refCache[k]) {
      refCache[k] = QMS.api.get('/api/ref', { table: table, field: field || '' });
    }
    return refCache[k];
  }
  QMS.loadRef = loadRef;
  QMS.clearRef = function () { refCache = {}; };

  function fillRef(sel, table, field, value, parent) {
    return QMS.api.get('/api/ref', { table: table, field: field || '', parent: parent || '' })
      .then(function (opts) {
        var html = '<option value="">请选择</option>';
        var found = false;
        (opts || []).forEach(function (o) {
          var ov = String(o.value);
          if (ov === String(value)) found = true;
          html += '<option value="' + esc(ov) + '">' + esc(o.label) + '</option>';
        });
        if (value && !found) {
          html += '<option value="' + esc(value) + '" selected>' + esc(value) + '（原值）</option>';
        }
        sel.innerHTML = html;
        sel.value = value === null || value === undefined ? '' : String(value);
        var m = {};
        (opts || []).forEach(function (o) { m[String(o.value)] = o.raw; });
        sel.dataset.raw = JSON.stringify(m);
        return opts;
      });
  }

  function toLocal(v) {
    if (!v) return '';
    return String(v).replace(' ', 'T').slice(0, 16);
  }
  function fromLocal(v) {
    if (!v) return '';
    v = String(v).replace('T', ' ');
    return v.length === 16 ? v + ':00' : v;
  }

  QMS.buildForm = function (meta, data, opts) {
    opts = opts || {};
    data = data || {};
    var root = document.createElement('div');
    var groups = [], gmap = {};
    meta.fields.forEach(function (f) {
      if (!gmap[f.g]) { gmap[f.g] = []; groups.push(f.g); }
      gmap[f.g].push(f);
    });
    var els = {};

    /* 增补 C3：combobox 数据填充 + 命中时带出联动字段（手填不命中则原样保留） */
    function fillDatalist(inp, table, field, value) {
      /* 节点此刻可能还没挂到 document，必须从输入框父节点取 datalist */
      var dl = inp && (inp._dl || (inp._dl = inp.parentNode && inp.parentNode.querySelector('datalist')));
      if (!dl || !inp) return Promise.resolve([]);
      return QMS.api.get('/api/ref', { table: table, field: field || '', parent: '' })
        .then(function (opts) {
          dl.innerHTML = (opts || []).map(function (o) {
            return '<option value="' + esc(String(o.value)) + '">' + esc(o.label || '') + '</option>';
          }).join('');
          inp._opts = opts || [];
          inp.addEventListener('change', function () {
            var o = (inp._opts || []).filter(function (x) {
              return String(x.value) === inp.value;
            })[0];
            var map = {
              material_code: { material_name: 'name', spec: 'spec', unit: 'unit' },
              product_code:  { product_name: 'name', spec: 'spec', unit: 'unit' },
              product_name:  { spec: 'spec', unit: 'unit' }
            }[field] || {};
            var put = function (k, v) {
              var it = root.querySelector('.fitem[data-n="' + k + '"] [data-n="' + k + '"]');
              if (it) { it.value = v || ''; data[k] = it.value; }
            };
            if (o && o.raw) {
              Object.keys(map).forEach(function (k) { put(k, o.raw[map[k]]); });
              inp.dataset.lastMatch = inp.value;
            } else if (inp.dataset.lastMatch) {
              Object.keys(map).forEach(function (k) { put(k, ''); });
              delete inp.dataset.lastMatch;
            }
          });
          return opts;
        });
    }

    groups.forEach(function (gname) {
      var box = document.createElement('div');
      box.className = 'card form-group';
      box.innerHTML = '<div class="gt">' + esc(gname) + '</div>' +
        (gname === '责任与期限'
          ? '<div class="hint" style="margin:-4px 0 8px">选定责任部门并保存后，单据进入该部门「我的待办」；不需另点提交。</div>'
          : '');
      var grid = document.createElement('div');
      grid.className = 'fgrid';
      if (opts.singleCol) grid.classList.add('one');
      gmap[gname].forEach(function (f) { grid.appendChild(buildField(f)); });
      box.appendChild(grid);
      root.appendChild(box);
    });

    function buildField(f) {
      var item = document.createElement('div');
      item.className = 'fitem' + (f.t === 'textarea' || f.t === 'attach' ? ' full' : '');
      item.dataset.n = f.n;
      var v = data[f.n];
      if (v === null || v === undefined) v = f.d !== null && f.d !== undefined ? f.d : '';
      var stars = f.r ? '<span class="req">*</span>' : '';
      var input = '';
      if (f.t === 'textarea') {
        input = '<textarea data-n="' + f.n + '" ' + (f.ro ? 'readonly' : '') + '>' + esc(v) + '</textarea>';
      } else if (f.t === 'select') {
        var os = (f.o || []).slice();
        if (v && os.indexOf(v) < 0) os.push(v);
        input = '<select data-n="' + f.n + '"><option value="">请选择</option>' +
          os.map(function (o) {
            return '<option value="' + esc(o) + '"' + (o === v ? ' selected' : '') + '>' + esc(o) + '</option>';
          }).join('') + '</select>';
      } else if (f.t === 'ref' && f.cb) {
        /* 增补 C3：可手填 + 可下拉（combobox），手填值原样保存 */
        input = '<input type="text" data-n="' + f.n + '" data-ref="' + esc(f.ref) +
          '" list="dl_' + f.n + '" autocomplete="off" value="' + esc(v) + '"' +
          (f.ro ? ' readonly' : '') + ' placeholder="可手填，也可从下拉选">' +
          '<datalist id="dl_' + f.n + '"></datalist>';
      } else if (f.t === 'ref') {
        input = '<select data-n="' + f.n + '" data-ref="' + esc(f.ref) + '"><option value="">请选择</option></select>';
      } else if (f.t === 'attach') {
        input = '<div class="atts" data-n="' + f.n + '"></div>' +
          '<label class="upload-btn">＋ 上传附件（jpg/png/pdf）' +
          '<input type="file" style="display:none" accept=".jpg,.jpeg,.png,.gif,.bmp,.pdf,.doc,.docx,.xls,.xlsx"></label>';
      } else if (f.t === 'date') {
        input = '<input type="date" data-n="' + f.n + '" value="' + esc(v) + '" ' + (f.ro ? 'readonly' : '') + '>';
      } else if (f.t === 'datetime') {
        input = '<input type="datetime-local" data-n="' + f.n + '" value="' + esc(toLocal(v)) + '" ' +
          (f.ro ? 'readonly' : '') + '>';
      } else if (f.t === 'number' || f.t === 'int') {
        input = '<input type="number" step="' + (f.t === 'int' ? '1' : 'any') + '" data-n="' + f.n +
          '" value="' + esc(v) + '" ' + (f.ro ? 'readonly' : '') + '>';
      } else {
        input = '<input type="text" data-n="' + f.n + '" value="' + esc(v) + '" ' + (f.ro ? 'readonly' : '') + '>';
      }
      item.innerHTML = '<label>' + stars + esc(f.l) + '</label><div class="fc">' + input +
        (f.hint ? '<div class="hint">' + esc(f.hint) + '</div>' : '') + '</div>';
      var el = item.querySelector('[data-n="' + f.n + '"]');
      if (el) els[f.n] = el;
      if (f.t === 'ref' && f.cb) {
        fillDatalist(els[f.n], f.ref, f.n, v);
      } else if (f.t === 'ref') {
        var pv = '';
        if (f.ref === 'md_workshop' && f.n === 'team') {
          pv = (data.workshop || '');
        }
        fillRef(els[f.n], f.ref, f.n, v, pv).catch(function () { });
      }
      if (f.t === 'attach') {
        setupAttach(item, f, data);
      }
      return item;
    }

    function setupAttach(item, f, d) {
      var box = item.querySelector('.atts');
      var list = [];
      try {
        list = typeof d[f.n] === 'string' ? JSON.parse(d[f.n] || '[]') : (d[f.n] || []);
      } catch (e) { list = []; }
      var atts = d._attachments || [];
      list = atts.map(function (a) {
        return { id: a.id, name: a.file_name, url: '/files/' + a.rel_path,
          img: /\.(png|jpe?g|gif|bmp|webp)$/i.test(a.file_name || '') };
      })
        .concat(Array.isArray(list) ? list.filter(function (x) { return x && x.url; }) : []);
      var seen = {};
      list = list.filter(function (x) {
        if (!x || !x.url) return false;
        var k = x.id ? ('id:' + x.id) : ('url:' + x.url);
        if (seen[k] || seen['url:' + x.url]) return false;
        seen[k] = 1; seen['url:' + x.url] = 1;
        return true;
      });

      function render() {
        box.innerHTML = list.map(function (a, i) {
          var thumb = a.img ? '<img class="att-th" data-url="' + esc(a.url) + '" data-name="' + esc(a.name) +
          '" src="' + esc(a.url) + '" alt="" loading="lazy">' : '';
          return '<span class="att' + (a.img ? ' has-th' : '') + '">' + thumb +
            '<a href="' + esc(a.url) + '" target="_blank">' + esc(a.name) + '</a>' +
            '<span class="x" data-i="' + i + '">✕</span></span>';
        }).join('') || '<span class="hint">未上传附件；支持拖拽图片 / Ctrl+V 粘贴 / 点击选择</span>';
        box.querySelectorAll('.x').forEach(function (x) {
          x.onclick = function () { list.splice(parseInt(x.dataset.i, 10), 1); render(); };
        });
        box.querySelectorAll('img.att-th').forEach(function (im) {
          im.style.cursor = 'zoom-in';
          im.onclick = function () {
            if (window.QMS && QMS.openPreview) QMS.openPreview(box.querySelectorAll('img.att-th'), im);
            else window.open(im.src);
          };
        });
      }
      render();

      /* 图片压缩：长边 ≤1600、质量 0.82（canvas，浏览器端，不引 PIL） */
      function compressImage(file) {
        return new Promise(function (resolve) {
          var img = new Image();
          var url = URL.createObjectURL(file);
          img.onload = function () {
            try {
              var scale = Math.min(1, 1600 / Math.max(img.width, img.height));
              var cv = document.createElement('canvas');
              cv.width = Math.max(1, Math.round(img.width * scale));
              cv.height = Math.max(1, Math.round(img.height * scale));
              cv.getContext('2d').drawImage(img, 0, 0, cv.width, cv.height);
              cv.toBlob(function (blob) {
                URL.revokeObjectURL(url);
                resolve(blob || file);
              }, 'image/jpeg', 0.82);
            } catch (e) { URL.revokeObjectURL(url); resolve(file); }
          };
          img.onerror = function () { URL.revokeObjectURL(url); resolve(file); };
          img.src = url;
        });
      }

      function uploadFile(file) {
        if (!file) return;
        var ext = '.' + (file.name.split('.').pop() || '').toLowerCase();
        var okExt = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.pdf', '.doc', '.docx',
          '.xls', '.xlsx', '.txt', '.zip', '.mp4'];
        if (okExt.indexOf(ext) < 0) { QMS.toast('不支持的文件类型：' + ext, 'err'); return; }
        if (file.size > 20 * 1024 * 1024) { QMS.toast('单个文件不能超过 20MB', 'err'); return; }
        var send = function (blob, outName) {
          var fd = new FormData();
          fd.append('file', blob, outName);
          QMS.toast('正在上传…', 'info');
          fetch('/api/upload?m=' + encodeURIComponent(opts.m || 'misc') + '&id=' + (opts.id || 0),
            { method: 'POST', body: fd })
            .then(function (r) { return r.json(); })
            .then(function (j) {
              if (!j.ok) throw new Error(j.msg);
              var isImg = /\.(png|jpe?g|gif|bmp|webp)$/i.test(j.data.name);
              list.push({ id: j.data.id, name: j.data.name, url: j.data.url, img: isImg });
              render();
              QMS.toast('上传成功');
            }).catch(QMS.err);
        };
        if (/^image\//.test(file.type) && file.type !== 'image/gif') {
          compressImage(file).then(function (blob) {
            send(blob, file.name.replace(/\.[^.]+$/, '') + '.jpg');
          });
        } else {
          send(file, file.name);
        }
      }

      /* 拖拽上传 */
      box.addEventListener('dragover', function (e) {
        e.preventDefault();
        box.classList.add('drag');
      });
      box.addEventListener('dragleave', function () { box.classList.remove('drag'); });
      box.addEventListener('drop', function (e) {
        e.preventDefault();
        box.classList.remove('drag');
        Array.prototype.forEach.call(e.dataTransfer.files, uploadFile);
      });
      /* Ctrl+V 粘贴图片（表单页内生效） */
      document.addEventListener('paste', function (e) {
        if (!document.body.contains(box)) return;
        var items = e.clipboardData && e.clipboardData.items;
        if (!items) return;
        var files = [];
        for (var i = 0; i < items.length; i++) {
          if (items[i].kind === 'file') {
            var ff = items[i].getAsFile();
            if (ff) files.push(ff);
          }
        }
        if (files.length) {
          files.forEach(uploadFile);
          e.preventDefault();
        }
      });

      var fileInput = item.querySelector('input[type=file]');
      fileInput.onchange = function () {
        Array.prototype.forEach.call(fileInput.files, uploadFile);
        fileInput.value = '';
      };
      item._getAttach = function () { return JSON.stringify(list); };
    }

    /* ---- 明细子表 ---- */
    var childApi = null;
    if (meta.children && meta.children.fields) {
      childApi = buildChild(meta.children, data._items || []);
    }

    function buildChild(ch, rows) {
      var box = document.createElement('div');
      box.className = 'card';
      box.innerHTML = '<div class="card-h"><div class="t">' + esc(ch.label) + '</div>' +
        '<div class="sub">输入实测值自动判定；回车新增一行</div></div>';
      var wrap = document.createElement('div');
      wrap.style.overflow = 'auto';
      var table = document.createElement('table');
      table.className = 'sub';
      table.innerHTML = '<thead><tr>' + ch.fields.map(function (f) {
        var w = f.t === 'ref' ? 150 : (f.t === 'attach' ? 108 : (f.n === 'seq' ? 48 : (f.n === 'remark' ? 80 : 84)));
        return '<th style="min-width:' + w + 'px">' +
          (f.r ? '<span style="color:#D64545">*</span>' : '') + esc(f.l) + '</th>';
      }).join('') + '<th style="width:46px">操作</th></tr></thead><tbody></tbody>';
      wrap.appendChild(table);
      box.appendChild(wrap);
      var tbody = table.querySelector('tbody');
      var data2 = rows.map(function (r) { return Object.assign({}, r); });

      function cellInput(f, tr, r, idx) {
        var td = document.createElement('td');
        f = f;
        if (f.t === 'ref') {
          var sel = document.createElement('select');
          sel.innerHTML = '<option value="">选择</option>';
          loadRef(f.ref, f.n).then(function (opts3) {
            opts3.forEach(function (o) {
              var op = document.createElement('option');
              op.value = o.value; op.textContent = o.label;
              if (String(o.value) === String(r[f.n])) op.selected = true;
              sel.appendChild(op);
            });
            sel._opts = opts3;
          });
          sel.onchange = function () {
            var o = (sel._opts || []).filter(function (x) { return String(x.value) === String(sel.value); })[0];
            r[f.n] = sel.value;
            if (o && o.raw) {
              var map = { item_name: 'name', method: 'method', unit: 'unit', standard_value: 'standard_value',
                lower_limit: 'lower_limit', upper_limit: 'upper_limit' };
              for (var k in map) {
                if (map[k] in o.raw && k in r) r[k] = o.raw[map[k]];
              }
              render();
            }
          };
          td.appendChild(sel);
          return td;
        }
        if (f.t === 'select') {
          var s2 = document.createElement('select');
          s2.innerHTML = '<option value="">—</option>' + f.o.map(function (o) {
            return '<option value="' + esc(o) + '"' + (o === r[f.n] ? ' selected' : '') + '>' + esc(o) + '</option>';
          }).join('');
          s2.onchange = function () { r[f.n] = s2.value; if (f.n === 'judge') markBad(); };
          td.appendChild(s2);
          return td;
        }
        if (f.t === 'attach') {
          var tdA = document.createElement('td');
          tdA.style.minWidth = '96px';
          var boxA = document.createElement('div');
          boxA.className = 'row-atts';
          var btnA = document.createElement('label');
          btnA.className = 'mini-up';
          btnA.textContent = '＋附件';
          var fiA = document.createElement('input');
          fiA.type = 'file'; fiA.style.display = 'none';
          fiA.accept = '.jpg,.jpeg,.png,.gif,.bmp,.pdf';
          btnA.appendChild(fiA);
          tdA.appendChild(btnA);
          tdA.appendChild(boxA);
          var listA = function () {
            try {
              var v = r[f.n];
              return typeof v === 'string' ? JSON.parse(v || '[]') : (v || []);
            } catch (e) { return []; }
          };
          var renderA = function () {
            var arr = listA();
            boxA.innerHTML = arr.map(function (a, i) {
              return a.img
                ? '<span class="mini-att"><img src="' + esc(a.url) + '" title="' + esc(a.name) +
                  '"><i data-i="' + i + '">✕</i></span>'
                : '<span class="mini-att"><a href="' + esc(a.url) + '" target="_blank">' + esc(a.name) +
                  '</a><i data-i="' + i + '">✕</i></span>';
            }).join('');
            Array.prototype.forEach.call(boxA.querySelectorAll('i'), function (x) {
              x.onclick = function () {
                var arr2 = listA();
                arr2.splice(parseInt(x.dataset.i, 10), 1);
                r[f.n] = JSON.stringify(arr2);
                renderA();
              };
            });
            Array.prototype.forEach.call(boxA.querySelectorAll('img'), function (im) {
              im.onclick = function () { window.open(im.src); };
            });
          };
          fiA.onchange = function () {
            var file = fiA.files && fiA.files[0];
            fiA.value = '';
            if (!file) return;
            if (file.size > 20 * 1024 * 1024) { QMS.toast('单个文件不能超过 20MB', 'err'); return; }
            var fd = new FormData();
            fd.append('file', file, file.name);
            QMS.toast('正在上传…', 'info');
            fetch('/api/upload?m=item&id=0', { method: 'POST', body: fd })
              .then(function (x) { return x.json(); })
              .then(function (j) {
                if (!j.ok) throw new Error(j.msg);
                var arr = listA();
                arr.push({ id: j.data.id, name: j.data.name, url: j.data.url,
                  img: /\.(png|jpe?g|gif|bmp|webp)$/i.test(j.data.name) });
                r[f.n] = JSON.stringify(arr);
                renderA();
                QMS.toast('已添加附件');
              }).catch(QMS.err);
          };
          renderA();
          return tdA;
        }
        if (f.ro) {
          var sp = document.createElement('div');
          sp.className = 'ro';
          sp.textContent = r[f.n] === null || r[f.n] === undefined ? '' : r[f.n];
          td.appendChild(sp);
          return td;
        }
        var inp = document.createElement('input');
        inp.type = (f.t === 'number' || f.t === 'int') ? 'number' : 'text';
        if (f.t === 'number') inp.step = 'any';
        inp.value = r[f.n] === null || r[f.n] === undefined ? '' : r[f.n];
        inp.oninput = function () {
          r[f.n] = inp.value;
          if (['measured_value', 'lower_limit', 'upper_limit', 'method'].indexOf(f.n) >= 0) judgeRow(r, idx);
          if (f.n === 'defect_qty' || f.n === 'judge') markBad();
        };
        inp.onkeydown = function (e) { if (e.key === 'Enter') { e.preventDefault(); addRow(); } };
        td.appendChild(inp);
        return td;
      }

      function judgeRow(r, idx) {
        if (r.method !== '定量') return;
        var m = parseFloat(r.measured_value), lo = parseFloat(r.lower_limit), hi = parseFloat(r.upper_limit);
        var j = '';
        if (!isNaN(m)) {
          if (!isNaN(lo) && m < lo) j = '不合格';
          else if (!isNaN(hi) && m > hi) j = '不合格';
          else j = '合格';
        }
        r.judge = j;
        if (r.defect_qty === undefined || r.defect_qty === '' || r.defect_qty === null) {
          r.defect_qty = j === '不合格' ? 1 : 0;
        }
        var tr = tbody.children[idx];
        if (tr) {
          var sel = tr.querySelectorAll('select');
          var judgeSel = sel[sel.length - 1];
          if (judgeSel && judgeSel.closest('td')) judgeSel.value = j || '';
          tr.classList.toggle('bad', j === '不合格');
        }
        markBad();
      }

      function markBad() {
        var bad = data2.filter(function (r) { return r.judge === '不合格'; }).length;
        var total = 0;
        data2.forEach(function (r) {
          var v = parseFloat(r.defect_qty);
          if (!isNaN(v)) total += v;
          else if (r.judge === '不合格') total += 1;
        });
        total = Math.round(total * 100) / 100;
        var mq = document.getElementById('_item_summary');
        if (mq) mq.textContent = '共 ' + data2.length + ' 项，不合格 ' + bad + ' 项，不良数量合计 ' + total;
        var fq = els['defect_qty'];
        var lock = els['defect_qty_lock'];
        if (fq && !(lock && lock.value === '是')) { fq.value = total; }
        var rsel = els['result'];
        if (rsel && rsel.value !== '让步接收' && data2.length) {
          rsel.value = total > 0 ? '不合格' : '合格';
        }
        if (api0 && api0.onChange) api0.onChange();
      }

      function addRow() {
        data2.push({ seq: data2.length + 1 });
        render();
        var last = tbody.lastElementChild;
        if (last) { var i2 = last.querySelector('input,select'); if (i2) i2.focus(); }
      }

      function render() {
        tbody.innerHTML = '';
        data2.forEach(function (r, idx) {
          var tr = document.createElement('tr');
          if (r.judge === '不合格') tr.classList.add('bad');
          ch.fields.forEach(function (f) { tr.appendChild(cellInput(f, tr, r, idx)); });
          var td = document.createElement('td');
          td.style.textAlign = 'center';
          var del = document.createElement('button');
          del.className = 'btn sm danger';
          del.textContent = '删';
          del.title = '删除本行';
          del.onclick = function () { data2.splice(idx, 1); render(); markBad(); };
          td.appendChild(del);
          tr.appendChild(td);
          tbody.appendChild(tr);
        });
      }

      var bar = document.createElement('div');
      bar.className = 'sub-actions';
      bar.innerHTML = '<button class="btn sm primary">＋ 新增一行</button>' +
        '<span class="hint" id="_item_summary" style="color:#6B7280;font-size:12px;align-self:center"></span>';
      bar.querySelector('button').onclick = addRow;
      box.appendChild(bar);
      render();
      markBad();

      var api0 = { el: box, get: function () { return data2; }, onChange: null,
        set: function (rows) { data2 = rows || []; render(); markBad(); } };
      return api0;
    }

    /* ---- 联动 ---- */
    setTimeout(function () {
      if (els.material_code) {
        els.material_code.addEventListener('change', function () {
          var code = els.material_code.value;
          var raw = null;
          try { raw = JSON.parse(els.material_code.dataset.raw || '{}')[code]; } catch (e) { }
          var put = function (k, v) {
            var it = root.querySelector('.fitem[data-n="' + k + '"] [data-n="' + k + '"]');
            if (it) { it.value = v || ''; data[k] = it.value; }
          };
          if (raw) {
            /* 命中物料库：无条件覆盖，避免出现「编码=M-5001、名称=冷轧钢板」这种串行 */
            put('material_name', raw.name);
            put('spec', raw.spec);
            put('unit', raw.unit);
            els.material_code.dataset.lastMatch = code;
          } else if (els.material_code.dataset.lastMatch) {
            /* 从库内编码改成库外值：清掉上一手的联动值，逼着手填 */
            put('material_name', '');
            put('spec', '');
            put('unit', '');
            delete els.material_code.dataset.lastMatch;
          }
        });
      }
      if (els.defect_qty) els.defect_qty.addEventListener('input', function () { els.defect_qty.dataset.touched = '1'; });
      if (els.workshop && els.team) {
        els.workshop.addEventListener('change', function () {
          fillRef(els.team, 'md_workshop', 'team', '', els.workshop.value).catch(function () { });
          if (els.team) els.team.value = '';
        });
      }
      var calcAql = function () {
        if (!els.inspect_method || els.inspect_method.value !== '抽检') return;
        var rq = els.report_qty ? els.report_qty.value : '';
        if (!rq) return;
        QMS.api.get('/api/aql', { qty: rq, std_id: els.sampling_std_id ? els.sampling_std_id.value : '' })
          .then(function (d) {
            if (els.sample_qty && !els.sample_qty.dataset.touched) els.sample_qty.value = d.sample_qty;
            if (els.aql) els.aql.value = d.aql;
            if (els.ac) els.ac.value = d.ac;
            if (els.re) els.re.value = d.re;
            if (els.sampling_std_id && !els.sampling_std_id.value) els.sampling_std_id.value = String(d.std_id);
            QMS.toast('已按 ' + d.std + ' 自动带出样本量 ' + d.sample_qty + '，Ac ' + d.ac + ' / Re ' + d.re);
          }).catch(function (e) { QMS.toast(e.message, 'err'); });
      };
      if (els.report_qty) els.report_qty.addEventListener('change', calcAql);
      if (els.inspect_method) els.inspect_method.addEventListener('change', calcAql);
      if (els.sample_qty) els.sample_qty.addEventListener('input', function () { els.sample_qty.dataset.touched = '1'; });
      if (els.plan_id && childApi) {
        els.plan_id.addEventListener('change', function () {
          if (!els.plan_id.value) return;
          QMS.api.get('/api/plan_items', { id: els.plan_id.value }).then(function (rows) {
            if (!rows.length) { QMS.toast('该方案未配置检验项目', 'err'); return; }
            childApi.set(rows.map(function (r) {
              return { item_id: r.item_id, item_name: r.name, method: r.method, unit: r.unit,
                standard_value: r.standard_value, lower_limit: r.lower_limit,
                upper_limit: r.upper_limit, measured_value: '', judge: '' };
            }));
            QMS.toast('已带出 ' + rows.length + ' 个检验项目');
          }).catch(QMS.err);
        });
      }
    }, 0);

    /* ---- 检验结果汇总（样本数 / 合格数 / 不合格数 / 不良率） ---- */
    var summary = null;
    if (meta.kind === 'inspect') {
      summary = document.createElement('div');
      summary.className = 'card';
      summary.innerHTML = '<div class="card-h"><div class="t">检验结果汇总</div>' +
        '<div class="sub">不良率 = 不良数 ÷ 样本量，保留 2 位</div></div>' +
        '<div class="kpis" style="grid-template-columns:repeat(4,1fr)" id="_sum_kpi"></div>';
      var update = function () {
        var sq = parseFloat(els.sample_qty ? els.sample_qty.value : '') || 0;
        var dq = parseFloat(els.defect_qty ? els.defect_qty.value : '') || 0;
        var ok = Math.max(sq - dq, 0);
        var rate = sq > 0 ? (dq / sq * 100) : null;
        var cells = [
          ['样本数', sq, '件', ''], ['合格数', ok, '件', 'g'],
          ['不合格数', dq, '件', 'r'],
          ['不良率', rate === null ? '—' : rate.toFixed(2), rate === null ? '' : '%', 'o']
        ];
        summary.querySelector('#_sum_kpi').innerHTML = cells.map(function (c) {
          return '<div class="kpi ' + c[3] + '" style="cursor:default;box-shadow:none;border:1px solid #EEF1F5">' +
            '<div class="bar"></div><div class="lbl">' + c[0] + '</div><div class="val">' + c[1] +
            '<small>' + c[2] + '</small></div></div>';
        }).join('');
        if (els.ok_qty) els.ok_qty.value = sq > 0 ? ok : '';
        if (els.defect_rate) els.defect_rate.value = rate === null ? '' : rate.toFixed(2);
      };
      summary.update = update;
      if (els.sample_qty) els.sample_qty.addEventListener('input', update);
      if (els.defect_qty) els.defect_qty.addEventListener('input', update);
      if (childApi) childApi.onChange = update;
      setTimeout(update, 0);
    }

    return {
      el: root,
      summary: summary,
      getData: function (withChild) {
        var out = {};
        meta.fields.forEach(function (f) {
          var el = els[f.n];
          if (!el) {
            var item = root.querySelector('.fitem[data-n="' + f.n + '"]');
            if (f.t === 'attach' && item && item._getAttach) out[f.n] = item._getAttach();
            return;
          }
          if (el.tagName === 'SELECT') out[f.n] = el.value;
          else if (f.t === 'datetime') out[f.n] = fromLocal(el.value);
          else out[f.n] = el.value;
        });
        if (withChild !== false && childApi) out._items = childApi.get();
        return out;
      },
      setData: function (d) { },
      child: childApi
    };
  };

  /* ---------------- 图表 ---------------- */
  var charts = [];
  function baseGrid() { return { left: 44, right: 20, top: 30, bottom: 34 }; }

  QMS.chart = {
    line: function (dom, x, series, opts) {
      if (!dom || !window.echarts) return;
      var c = echarts.init(dom);
      var cols = ['#2B6CB0', '#1FA97A', '#E08A1E', '#7C5CD6', '#D64545', '#0EA5B7'];
      c.setOption({
        grid: baseGrid(), tooltip: { trigger: 'axis' },
        legend: { top: 0, right: 0, icon: 'roundRect', itemWidth: 10, itemHeight: 10, textStyle: { fontSize: 11, color: '#6B7280' } },
        xAxis: { type: 'category', data: x, boundaryGap: Boolean(opts && opts.gap), axisLine: { lineStyle: { color: '#E5E7EB' } }, axisLabel: { color: '#6B7280', fontSize: 11 } },
        yAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#F1F3F6' } }, axisLabel: { color: '#6B7280', fontSize: 11 } },
        series: series.map(function (s, i) {
          var col = cols[i % cols.length];
          if (s.type === 'bar') {
            return {
              name: s.name, type: 'bar', data: s.data, barMaxWidth: 22, connectNulls: true,
              stack: s.stack || null,
              itemStyle: { color: col, borderRadius: s.stack ? [0, 0, 0, 0] : [3, 3, 0, 0] }
            };
          }
          return {
            name: s.name, type: 'line', data: s.data, smooth: true, connectNulls: true,
            symbolSize: 5, lineStyle: { width: 2.4, color: col }, itemStyle: { color: col },
            areaStyle: {
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: col + '55' }, { offset: 1, color: col + '05' }])
            }
          };
        })
      });
      charts.push(c);
      return c;
    },
    bar: function (dom, data, name) {
      if (!dom || !window.echarts) return;
      var c = echarts.init(dom);
      c.setOption({
        grid: { left: 52, right: 18, top: 24, bottom: 58 },
        tooltip: { trigger: 'axis' },
        xAxis: {
          type: 'category', data: data.map(function (d) { return d.name; }),
          axisLabel: {
            color: '#6B7280', fontSize: 11, interval: 0, rotate: data.length > 3 ? 30 : 0,
            formatter: function (v) { return v.length > 7 ? v.slice(0, 7) + '…' : v; }
          },
          axisLine: { lineStyle: { color: '#E5E7EB' } }
        },
        yAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#F1F3F6' } }, axisLabel: { color: '#6B7280', fontSize: 11 } },
        series: [{
          name: name || '数量', type: 'bar', data: data.map(function (d) { return d.value; }),
          barMaxWidth: 26,
          itemStyle: {
            borderRadius: [4, 4, 0, 0],
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: '#4C8BE0' }, { offset: 1, color: '#1B3B6F' }])
          },
          label: { show: true, position: 'top', color: '#6B7280', fontSize: 11 }
        }]
      });
      charts.push(c);
      return c;
    },
    pie: function (dom, data, name) {
      if (!dom || !window.echarts) return;
      var c = echarts.init(dom);
      c.setOption({
        tooltip: { trigger: 'item', formatter: '{b}：{c}（{d}%）' },
        legend: { bottom: 0, icon: 'circle', itemWidth: 8, itemHeight: 8, textStyle: { fontSize: 11, color: '#6B7280' } },
        color: ['#2B6CB0', '#1FA97A', '#E08A1E', '#D64545', '#7C5CD6', '#0EA5B7', '#94A3B8'],
        series: [{
          name: name || '分布', type: 'pie', radius: ['42%', '66%'], center: ['50%', '45%'],
          avoidLabelOverlap: true,
          itemStyle: { borderColor: '#fff', borderWidth: 2 },
          label: { show: true, formatter: '{b}\n{c}', fontSize: 11, color: '#4B5563' },
          data: data
        }]
      });
      charts.push(c);
      return c;
    }
  };
  window.addEventListener('resize', function () {
    charts.forEach(function (c) { try { c.resize(); } catch (e) { } });
  });

  /* ---------------- 导出下载 ---------------- */
  QMS.download = function (url) {
    var a = document.createElement('a');
    a.href = url;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  QMS.uploadCsv = function (target, isMaster) {
    var inp = document.createElement('input');
    inp.type = 'file';
    inp.accept = '.csv';
    inp.onchange = function () {
      var f = inp.files[0];
      if (!f) return;
      var fd = new FormData();
      fd.append('file', f);
      QMS.toast('正在导入…', 'info');
      fetch('/api/import?' + (isMaster ? 't=' : 'm=') + encodeURIComponent(target),
        { method: 'POST', body: fd })
        .then(function (r) { return r.json(); })
        .then(function (j) {
          QMS.toast(j.msg, j.ok ? 'ok' : 'err');
          if (j.ok) setTimeout(function () { location.reload(); }, 900);
        }).catch(QMS.err);
    };
    inp.click();
  };

  QMS.uploadCsvRaw = function (target, isMaster, file) {
    var fd = new FormData();
    fd.append('file', file);
    return fetch('/api/import?' + (isMaster ? 't=' : 'm=') + encodeURIComponent(target),
      { method: 'POST', body: fd }).then(function (r) { return r.json(); });
  };

  /* ---------------- 页面通用 ---------------- */
  QMS.page = function (title, crumb) {
    document.title = title + ' · 质量管理 QMS';
    return QMS.layout(crumb || title).then(function () { return qs('content'); });
  };
})();
