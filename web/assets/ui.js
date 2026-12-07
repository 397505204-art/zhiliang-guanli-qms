/* UI 复刻层脚本（P1–P4）：抽屉详情 / 筛选器 / 列设置 / 批量 / 全局搜索 / 快捷键 / 侧栏记忆。
   零依赖，挂在 QMS 命名空间下；由各页面按需调用。 */
(function () {
  'use strict';
  var QMS = window.QMS;
  var esc = QMS.esc;

  /* ================= 抽屉栈 ================= */
  var drawerStack = [];
  var panelStack = [];

  function registerPanel(p) { panelStack.push(p); return p; }
  function closeTopPanel() {
    var p = panelStack.pop();
    if (p) { p.close(); return true; }
    return false;
  }

  /* ---------- 抽屉详情 ---------- */
  QMS.openDetail = function (m, id, opts) {
    opts = opts || {};
    var mask = document.createElement('div');
    mask.className = 'ui-mask';
    var d = document.createElement('div');
    d.className = 'ui-drawer';
    d.innerHTML = '<div class="dh"><span class="code">加载中…</span>' +
      '<span class="x" title="关闭 (Esc)">✕</span></div>' +
      '<div class="dbody"><div class="skl"><div></div><div></div><div></div></div></div>';
    mask.appendChild(d);
    document.body.appendChild(mask);
    requestAnimationFrame(function () { mask.classList.add('on'); d.classList.add('on'); });

    var closed = false;
    var api = {
      m: m, id: id, opts: opts, mask: mask, el: d, close: null, refresh: null,
      setFollowed: null
    };
    api.close = function () {
      if (closed) return;
      closed = true;
      mask.classList.remove('on'); d.classList.remove('on');
      setTimeout(function () { if (mask.parentNode) mask.parentNode.removeChild(mask); }, 200);
      var i = drawerStack.indexOf(api);
      if (i >= 0) drawerStack.splice(i, 1);
    };
    drawerStack.push(api);
    mask.addEventListener('mousedown', function (e) { if (e.target === mask) api.close(); });
    d.querySelector('.x').onclick = api.close;

    api.refresh = function () {
      QMS.api.get('/api/detail', { m: m, id: id }).then(function (det) {
        renderDetail(api, det);
      }).catch(function (e) {
        d.querySelector('.dbody').innerHTML =
          '<div class="empty"><p>' + esc(e.message) + '</p></div>';
      });
    };
    api.refresh();
    return api;
  };

  QMS.closeTopUi = function () {
    if (panelStack.length) { closeTopPanel(); return true; }
    if (drawerStack.length) { drawerStack[drawerStack.length - 1].close(); return true; }
    return false;
  };

  function actionNeedsOpinion(action) {
    return { approve: '审批意见', reject: '驳回意见', mrp_done: 'MRP 评审意见（必填）',
      verify_ok: '验证意见', verify_no: '退回意见', confirm_true: '确认意见',
      confirm_false: '确认意见' }[action] || null;
  }

  /* ================= 流程页签（P2）：SVG 流转图 + 节点操作记录 ================= */
  var FLOW_COLORS = {
    done: { fill: '#E4F6EF', line: '#1FA97A', text: '#12805C' },
    current: { fill: '#2B6CB0', line: '#2B6CB0', text: '#FFFFFF' },
    pending: { fill: '#FFFFFF', line: '#CBD5E1', text: '#6B7280' },
    overdue: { fill: '#FCE9E9', line: '#D64545', text: '#B32C2C' }
  };

  function flowPaneHtml(det) {
    var nodes = det.flow || [];
    var NW = 96, GAP = 34, H = 96;
    var W = nodes.length * (NW + GAP) + 24;
    var isNcr = det.row && det.row.need_mrp !== undefined;
    var needMrp = isNcr && (det.row.need_mrp || '否') === '是';
    var s = '<div class="dsec"><div class="st">流转图' +
      (isNcr ? '（' + (needMrp ? '含 MRP 评审支路' : '无需 MRP，直通审批') + '）' : '') + '</div>' +
      '<div style="overflow-x:auto"><svg width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '">';
    if (isNcr && !needMrp && nodes.length >= 3) {
      var bx = 24 + NW + GAP / 2, bx2 = 24 + (nodes.length - 2) * (NW + GAP) + NW + GAP / 2;
      s += '<path d="M ' + bx + ' 22 C ' + (bx + 60) + ' -2, ' + (bx2 - 60) + ' -2, ' + bx2 + ' 22" ' +
        'fill="none" stroke="#94A3B8" stroke-width="1.4" stroke-dasharray="4 3"/>' +
        '<text x="' + ((bx + bx2) / 2) + '" y="14" text-anchor="middle" font-size="10" fill="#94A3B8">无需 MRP 直通</text>';
    }
    nodes.forEach(function (n, i) {
      var x = 24 + i * (NW + GAP), y = 30;
      var c = FLOW_COLORS[n.state] || FLOW_COLORS.pending;
      var delayed = n.state === 'overdue';
      s += '<g data-node="' + i + '" style="cursor:pointer">';
      if (i > 0) {
        s += '<line x1="' + (x - GAP) + '" y1="' + (y + 20) + '" x2="' + x + '" y2="' + (y + 20) +
          '" stroke="#CBD5E1" stroke-width="1.6" marker-end="url(#arw)"/>';
      }
      s += '<rect x="' + x + '" y="' + y + '" width="' + NW + '" height="40" rx="8" ' +
        'fill="' + c.fill + '" stroke="' + c.line + '" stroke-width="' + (delayed ? 2 : 1.4) + '"' +
        (delayed ? ' stroke-dasharray="0"' : '') + '/>';
      var label = n.label.length > 6 ? n.label.slice(0, 6) : n.label;
      s += '<text x="' + (x + NW / 2) + '" y="' + (y + 18) + '" text-anchor="middle" font-size="11" ' +
        'font-weight="600" fill="' + c.text + '">' + esc(label) + '</text>';
      s += '<text x="' + (x + NW / 2) + '" y="' + (y + 33) + '" text-anchor="middle" font-size="9" fill="' +
        (delayed ? '#D64545' : '#94A3B8') + '">' + esc(n.owner || (n.state === 'pending' ? '未开始' :
        n.state === 'overdue' ? '已超期' : '')) + '</text>';
      s += '<title>' + esc(n.label) + (n.owner ? '　' + n.owner : '') + (n.time ? '　' + n.time : '') + '</title>';
      s += '</g>';
    });
    s += '<defs><marker id="arw" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">' +
      '<path d="M0,0 L7,3.5 L0,7 Z" fill="#CBD5E1"/></marker></defs>';
    s += '</svg></div>';
    s += '<div class="flow-legend" style="color:#94A3B8;font-size:11px;margin-top:2px">' +
      '<span style="color:#1FA97A">● 已完成</span>　<span style="color:#2B6CB0">● 当前</span>　' +
      '<span style="color:#D64545">● 超期</span>　<span style="color:#CBD5E1">● 未开始</span>　' +
      '<span style="color:#6B7280">点击节点查看该节点的操作记录</span></div>';
    s += '<div class="dsec" data-nodeinfo style="display:none"></div>';
    if (det.step_log && det.step_log.length) {
      s += '<div class="dsec"><div class="st">8D 阶段流水（d8_step_log，只增不改）</div><div class="tline">' +
        det.step_log.map(function (t, i) {
          return '<div class="tl-i' + (i === 0 ? ' first' : '') + '"><span class="at">' + esc(t.at) + '</span>' +
            '<div class="bd"><span class="act">' + esc(t.from) + ' → ' + esc(t.to) + '</span>' +
            '<span class="who">' + esc(t.operator || '') + '</span>' +
            (t.note ? '<div class="note">' + esc(t.note) + '</div>' : '') + '</div></div>';
        }).join('') + '</div></div>';
    }
    return s;
  }

  function nodeInfoHtml(det, i, m) {
    var n = det.flow[i];
    var ops = [];
    (det.step_log || []).forEach(function (t) {
      if (t.step && n.label.indexOf(t.step) === 0) ops.push(t);
    });
    var h = '<div class="st">节点：' + esc(n.label) + '</div><div class="kv" style="margin-bottom:8px">' +
      '<div class="kv-i"><span class="k">状态</span><span class="v">' +
      ({ done: '已完成', current: '当前节点', pending: '未开始', overdue: '已超期' }[n.state] || n.state) +
      '</span></div>' +
      '<div class="kv-i"><span class="k">责任人</span><span class="v">' + esc(n.owner || '—') + '</span></div>' +
      '<div class="kv-i"><span class="k">时间</span><span class="v">' + esc(n.time || '—') + '</span></div></div>';
    if (ops.length) {
      h += '<div class="tline">' + ops.map(function (t, k) {
        return '<div class="tl-i' + (k === 0 ? ' first' : '') + '"><span class="at">' + esc(t.at) + '</span>' +
          '<div class="bd"><span class="act">' + esc(t.from) + ' → ' + esc(t.to) + '</span>' +
          '<span class="who">' + esc(t.operator || '') + '</span></div></div>';
      }).join('') + '</div>';
    } else {
      h += '<div class="att-none">该节点暂无独立流水；整单操作记录见「单据」页签时间轴或 ' +
        '<a href="/logs?m=' + esc(m || '') + '&id=' + esc(det.row.id) + '">查看全部</a></div>';
    }
    return h;
  }

  function bindFlowPane(api, det) {
    api.el.querySelectorAll('[data-pane="flow"] g[data-node]').forEach(function (g) {
      g.addEventListener('click', function () {
        showNodeInfo(api, det, parseInt(g.dataset.node, 10));
      });
    });
  }

  function showNodeInfo(api, det, i) {
    var box = api.el.querySelector('[data-nodeinfo]');
    if (!box) return;
    box.style.display = '';
    box.innerHTML = nodeInfoHtml(det, i, api.m);
    box.scrollIntoView({ block: 'nearest' });
  }

  function renderDetail(api, det) {
    var m = api.m, row = det.row || {};
    var dh = api.el.querySelector('.dh');
    dh.innerHTML = '<span class="code">' + esc(row.code || ('#' + row.id)) + '</span>' +
      QMS.pill(row.status) + '<span style="color:#9CA3AF;font-size:12px">' + esc(det.label) + '</span>' +
      '<span class="x" title="关闭 (Esc)">✕</span>';
    dh.querySelector('.x').onclick = api.close;

    var b = '';

    /* 2. 关键信息两列网格（12px 标签 / 13px 值） */
    b += '<div class="dsec"><div class="st">关键信息</div><div class="kv">' +
      det.keyinfo.map(function (x) {
        var num = /^[\d.,%\-]+$/.test(x.v);
        return '<div class="kv-i" title="' + esc(x.v) + '"><span class="k">' + esc(x.l) +
          '</span><span class="v' + (num ? ' num' : '') + '">' + esc(x.v) + '</span></div>';
      }).join('') + '</div></div>';

    /* 2.1 流程步骤条（可点节点看详情） */
    if (det.flow && det.flow.length) {
      b += '<div class="dsec"><div class="st">流程进度</div><div class="stepper">' +
        det.flow.map(function (n, ni) {
          return '<div class="stp ' + esc(n.state) + '" data-node="' + ni + '" style="cursor:pointer" ' +
            'title="' + esc(n.label) + (n.owner ? '　责任人：' + n.owner : '') + (n.time ? '　时间：' + n.time : '') + '">' +
            '<div class="dot"></div>' +
            '<div class="lb">' + esc(n.label) + '</div>' +
            '<div class="ow">' + esc(n.owner || '') + (n.time ? ' ' + esc(n.time) : '') + '</div></div>';
        }).join('') + '</div></div>';
    }

    /* 3. 明细子表（只读，超 8 行折叠） */
    if (det.item_label && det.items.length) {
      var flds = det.item_fields.filter(function (f) { return f.t !== 'attach'; });
      var rowsHtml = det.items.map(function (r) {
        return '<tr' + (r.judge === '不合格' ? ' class="bad"' : '') + '>' + flds.map(function (f) {
          var v = r[f.n];
          if (f.n === 'judge') return '<td>' + QMS.pill(v) + '</td>';
          return '<td' + (f.t === 'number' || f.t === 'int' ? ' class="num"' : '') + '>' +
            esc(v === null || v === undefined || v === '' ? '—' : v) + '</td>';
        }).join('') + '</tr>';
      });
      var headHtml = '<tr>' + flds.map(function (f) { return '<th>' + esc(f.l) + '</th>'; }).join('') + '</tr>';
      b += '<div class="dsec"><div class="st">' + esc(det.item_label) +
        '（' + det.items.length + ' 行）</div><div style="overflow:auto">';
      if (det.items.length > 8) {
        b += '<table class="read"><thead>' + headHtml + '</thead><tbody>' +
          rowsHtml.slice(0, 8).join('') + '</tbody></table>' +
          '<div class="fold-more" data-fold="1">展开全部 ' + det.items.length + ' 行 ▾</div>' +
          '<div style="display:none" data-full="1"><table class="read"><thead>' + headHtml +
          '</thead><tbody>' + rowsHtml.join('') + '</tbody></table></div>';
      } else {
        b += '<table class="read"><thead>' + headHtml + '</thead><tbody>' + rowsHtml.join('') + '</tbody></table>';
      }
      b += '</div></div>';
    }

    /* 4. 关联单据链 */
    b += '<div class="dsec"><div class="st">关联单据</div><div class="rel-chain">';
    if (det.related.length) {
      b += '<a class="rel-chip cur"><span class="a">' + esc(row.code || '') + '</span>' +
        '<span class="b">' + esc(det.label) + '</span></a>';
      det.related.forEach(function (r) {
        b += '<span class="rel-arw">➔</span>' +
          '<a class="rel-chip" data-m="' + esc(r.module) + '" data-id="' + r.id + '">' +
          '<span class="a">' + esc(r.code) + '</span><span class="b">' + esc(r.label) + ' ' +
          esc(r.status || '') + '</span></a>';
      });
    } else {
      b += '<span class="rel-none">暂无关联单据</span>';
    }
    b += '</div></div>';

    /* 5. 附件墙 */
    b += '<div class="dsec"><div class="st">附件（' + det.attachments.length + '）</div><div class="att-wall">';
    if (det.attachments.length) {
      det.attachments.forEach(function (a) {
        if (a.kind === 'image') {
          b += '<div class="att-cell" data-url="' + esc(a.url) + '" data-name="' + esc(a.name) + '">' +
            '<img src="' + esc(a.url) + '" alt="" loading="lazy"><div class="nm">' + esc(a.name) + '</div></div>';
        } else if (a.kind === 'pdf') {
          b += '<div class="att-cell" data-url="' + esc(a.url) + '" data-name="' + esc(a.name) + '">' +
            '<div class="ico pdf">PDF</div><div class="nm">' + esc(a.name) + '</div></div>';
        } else {
          b += '<a class="att-cell" href="' + esc(a.url) + '" download="' + esc(a.name) + '">' +
            '<div class="ico">📄</div><div class="nm">' + esc(a.name) + '</div></a>';
        }
      });
    } else {
      b += '<span class="att-none">未上传附件</span>';
    }
    b += '</div></div>';

    /* 6. 流程时间轴（op_log，最近 20 条） */
    b += '<div class="dsec"><div class="st">操作记录</div><div class="tline">';
    if (det.timeline.length) {
      det.timeline.forEach(function (t, i) {
        b += '<div class="tl-i' + (i === 0 ? ' first' : '') + '"><span class="at">' + esc(t.at) +
          '</span><div class="bd"><span class="act">' + esc(t.action) + '</span>' +
          '<span class="who">' + esc(t.who) + '</span>' +
          (t.note ? '<div class="note">' + esc(t.note) + '</div>' : '') + '</div></div>';
      });
    } else {
      b += '<div class="att-none">暂无操作记录</div>';
    }
    b += '</div>' + (det.timeline.length >= 20 ?
      '<div class="fold-more" data-alllog="1">查看全部 →</div>' : '') + '</div>';

    /* 单据 / 流程 双页签 */
    var body = api.el.querySelector('.dbody');
    body.innerHTML = '<div class="dtabs">' +
      '<div class="dtab on" data-t="doc">单据</div>' +
      '<div class="dtab" data-t="flow">流程</div></div>' +
      '<div data-pane="doc">' + b + '</div>' +
      '<div data-pane="flow" style="display:none">' + flowPaneHtml(det) + '</div>';
    body.querySelectorAll('.dtab').forEach(function (t) {
      t.onclick = function () {
        body.querySelectorAll('.dtab').forEach(function (x) { x.classList.remove('on'); });
        t.classList.add('on');
        body.querySelectorAll('[data-pane]').forEach(function (p) {
          p.style.display = p.dataset.pane === t.dataset.t ? '' : 'none';
        });
      };
    });
    bindFlowPane(api, det);
    body.querySelectorAll('.stepper .stp[data-node]').forEach(function (s) {
      s.onclick = function () {
        body.querySelectorAll('.dtab')[1].click();
        showNodeInfo(api, det, parseInt(s.dataset.node, 10));
      };
    });

    /* 7. 底部操作条 */
    var foot = api.el.querySelector('.dfoot') || api.el.appendChild(Object.assign(document.createElement('div'), { className: 'dfoot' }));
    foot.innerHTML = '';
    var mkBtn = function (label, cls, fn, title) {
      var el = document.createElement('button');
      el.className = 'btn ' + cls;
      el.textContent = label;
      if (title) el.title = title;
      el.onclick = fn;
      foot.appendChild(el);
      return el;
    };
    det.actions.forEach(function (a) {
      var action = a[0], label = a[1];
      mkBtn(label, action === 'delete' ? 'danger' : (action.indexOf('approve') === 0 ||
        action === 'confirm_true' || action === 'verify_ok' || action === 'close' ? 'primary' : ''), function () {
        doAction(api, det, action, label);
      });
    });
    foot.appendChild(Object.assign(document.createElement('span'), { className: 'spacer' }));
    mkBtn(det.followed ? '★ 已关注' : '☆ 关注', det.followed ? '' : 'ghost', function () {
      QMS.api.post(det.followed ? '/api/follow/delete' : '/api/follow/save', { id: api.id }, { m: m })
        .then(function (j) {
          QMS.toast(j.msg, 'ok');
          det.followed = !det.followed;
          renderDetail(api, det);
        }).catch(QMS.err);
    });
    mkBtn('签名', '', function () { QMS.openSign(m, api.id, function () { api.refresh(); }); }, '手写签名并保存为附件');
    mkBtn('编辑', '', function () { location.href = '/form?m=' + m + '&id=' + api.id; });
    mkBtn('打印', '', function () { window.open('/print?m=' + m + '&id=' + api.id); });
    mkBtn('刷新', 'ghost', function () { api.refresh(); });

    /* 交互绑定 */
    api.el.querySelectorAll('.fold-more[data-fold]').forEach(function (x) {
      x.onclick = function () {
        x.style.display = 'none';
        var full = api.el.querySelector('[data-full="1"]');
        if (full) full.style.display = '';
      };
    });
    api.el.querySelectorAll('[data-alllog]').forEach(function (x) {
      x.onclick = function () { location.href = '/logs?m=' + m + '&id=' + api.id; };
    });
    api.el.querySelectorAll('.rel-chip[data-m]').forEach(function (x) {
      x.onclick = function () { QMS.openDetail(x.dataset.m, x.dataset.id); };
    });
    api.el.querySelectorAll('.att-cell[data-url]').forEach(function (x) {
      x.onclick = function () {
        if (QMS.openPreview) QMS.openPreview(api.el.querySelectorAll('.att-cell[data-url]'), x);
        else window.open(x.dataset.url);
      };
    });

    if (api.opts.focusActions) {
      setTimeout(function () {
        var db2 = api.el.querySelector('.dbody');
        if (db2) db2.scrollTop = db2.scrollHeight;
      }, 60);
    }
    if (api.opts.onReady) api.opts.onReady(api, det);
  }

  function doAction(api, det, action, label) {
    var payload = {};
    var opinionField = actionNeedsOpinion(action);
    var go = function () {
      QMS.api.post('/api/action', payload, { m: api.m, id: api.id }).then(function (j) {
        QMS.toast(j.msg || (label + '成功'), 'ok');
        api.refresh();
        if (api.opts.onChanged) api.opts.onChanged();
      }).catch(QMS.err);
    };
    if (action === 'delete') {
      QMS.confirm('确认删除该单据？删除后可在日志中追溯。', '删除').then(function (yes) {
        if (!yes) return;
        QMS.api.post('/api/delete', { id: api.id }, { m: api.m }).then(function (j) {
          QMS.toast(j.msg || '已删除', 'ok');
          api.close();
          if (api.opts.onChanged) api.opts.onChanged();
        }).catch(QMS.err);
      });
      return;
    }
    if (opinionField) {
      QMS.promptForm(label, [{ n: '_op', l: opinionField.replace('（必填）', ''), t: 'textarea', r: action === 'mrp_done' }],
        {}).then(function (v) {
        if (v === null) return;
        if (action === 'mrp_done') payload.mrp_opinion = v._op;
        else if (action === 'approve') payload.approve_opinion = v._op;
        else if (action === 'reject') payload.approve_opinion = v._op || '驳回';
        else if (action === 'verify_ok') payload.verify_opinion = v._op;
        else if (action === 'verify_no') payload.verify_opinion = v._op || '验证无效，退回整改';
        else payload.confirm_opinion = v._op;
        go();
      });
      return;
    }
    go();
  }

  /* ================= 右滑面板：筛选器 ================= */
  QMS.filterPanel = function (meta, initConds, initLogic, onApply) {
    var old = panelStack.filter(function (p) { return p.kind === 'filter'; })[0];
    if (old) old.close();
    var mask = document.createElement('div');
    mask.className = 'ui-mask';
    var p = document.createElement('div');
    p.className = 'ui-panel p-filter';
    p.innerHTML = '<div class="ph"><span>筛选器</span><span class="x">✕</span></div>' +
      '<div class="pbody"><div class="flogic">条件间关系：<label><input type="radio" name="flogic" value="and" checked> 且</label>' +
      '<label><input type="radio" name="flogic" value="or"> 或</label></div>' +
      '<div data-rows></div><div class="fadd"><button class="btn sm" data-add>＋ 添加条件</button></div></div>' +
      '<div class="pfoot"><button class="btn" data-reset>重置</button>' +
      '<button class="btn" data-save>保存为视图</button><button class="btn primary" data-apply>应用</button></div>';
    mask.appendChild(p);
    document.body.appendChild(mask);
    requestAnimationFrame(function () { mask.classList.add('on'); p.classList.add('on'); });

    var conds = (initConds || []).map(function (c) { return Object.assign({}, c); });
    var logic = initLogic || 'and';
    var api = { kind: 'filter', close: null, conds: conds, logic: logic };
    api.close = function () {
      mask.classList.remove('on'); p.classList.remove('on');
      setTimeout(function () { if (mask.parentNode) mask.parentNode.removeChild(mask); }, 200);
      var i = panelStack.indexOf(api);
      if (i >= 0) panelStack.splice(i, 1);
    };
    registerPanel(api);
    mask.addEventListener('mousedown', function (e) { if (e.target === mask) api.close(); });
    p.querySelector('.x').onclick = api.close;

    var fields = meta.fields.filter(function (f) {
      return ['code', 'status', 'created_at', 'updated_at'].indexOf(f.n) >= 0 ||
        ['text', 'select', 'ref', 'date', 'datetime', 'number', 'int'].indexOf(f.t) >= 0;
    });
    var rowsBox = p.querySelector('[data-rows]');

    function opFor(f) {
      if (f.t === 'select' || f.t === 'ref') return ['in', 'eq'];
      if (f.t === 'date' || f.t === 'datetime' || f.t === 'number' || f.t === 'int') return ['range', 'eq'];
      return ['like', 'eq'];
    }

    function condRow(c) {
      var div = document.createElement('div');
      div.className = 'fcond';
      var fsel = document.createElement('select');
      fsel.innerHTML = fields.map(function (f) {
        return '<option value="' + esc(f.n) + '"' + (f.n === c.f ? ' selected' : '') + '>' + esc(f.l) + '</option>';
      }).join('');
      var osel = document.createElement('select');
      var OPS = { eq: '等于', like: '包含', in: '多选', range: '区间' };
      var vBox = document.createElement('div');
      vBox.style.cssText = 'display:contents';
      var del = document.createElement('button');
      del.className = 'del'; del.textContent = '✕'; del.title = '删除条件';
      function rebuildOps() {
        var f = fields.filter(function (x) { return x.n === fsel.value; })[0] || fields[0];
        osel.innerHTML = opFor(f).map(function (o) {
          return '<option value="' + o + '"' + (o === c.op ? ' selected' : '') + '>' + OPS[o] + '</option>';
        }).join('');
        rebuildVal();
      }
      function rebuildVal() {
        var f = fields.filter(function (x) { return x.n === fsel.value; })[0] || fields[0];
        var op = osel.value;
        vBox.innerHTML = '';
        if (op === 'in' && (f.t === 'select' || f.t === 'ref')) {
          var opts = f.o && f.o.length ? f.o : [];
          var wrap = document.createElement('div');
          wrap.style.cssText = 'max-height:96px;overflow:auto;border:1px solid #E5E7EB;border-radius:6px;padding:4px 8px;font-size:12px';
          wrap.innerHTML = opts.map(function (o) {
            var cur = Array.isArray(c.v) ? c.v : [];
            return '<label style="display:flex;gap:5px;align-items:center"><input type="checkbox" value="' + esc(o) + '"' +
              (cur.indexOf(o) >= 0 ? ' checked' : '') + '>' + esc(o) + '</label>';
          }).join('') || '<span style="color:#9CA3AF">无可选项</span>';
          vBox.appendChild(wrap);
        } else if (op === 'range') {
          var isDate = f.t === 'date' || f.t === 'datetime';
          var tp = isDate ? 'date' : (f.t === 'number' || f.t === 'int' ? 'number' : 'date');
          var vv = Array.isArray(c.v) ? c.v : ['', ''];
          vBox.innerHTML = '<div class="range2">' +
            '<input type="' + tp + '" data-r="0" value="' + esc(vv[0] || '') + '" placeholder="起">' +
            '<input type="' + tp + '" data-r="1" value="' + esc(vv[1] || '') + '" placeholder="止"></div>';
        } else {
          vBox.innerHTML = '<input type="text" value="' + esc(Array.isArray(c.v) ? '' : (c.v || '')) + '" placeholder="值">';
        }
        vBox.querySelectorAll('input,select').forEach(function (el) {
          el.onchange = el.oninput = function () { collect(div, c); };
        });
      }
      fsel.onchange = function () { c.f = fsel.value; c.op = opFor(fields.filter(function (x) { return x.n === fsel.value; })[0] || fields[0])[0]; c.v = ''; rebuildOps(); };
      osel.onchange = function () { c.op = osel.value; c.v = ''; rebuildVal(); };
      div.appendChild(fsel); div.appendChild(osel);
      var vb = document.createElement('div');
      vb.style.cssText = 'display:contents';
      vb.appendChild(vBox);
      div.appendChild(vb);
      div.appendChild(del);
      del.onclick = function () {
        var i = conds.indexOf(c);
        if (i >= 0) conds.splice(i, 1);
        div.remove();
      };
      rebuildOps();
      return div;
    }

    function collect(div, c) {
      var f = div.querySelector('select').value;
      var op = div.querySelectorAll('select')[1].value;
      var vBox = div.querySelectorAll('div')[1];
      if (op === 'in') {
        var vs = [];
        vBox.querySelectorAll('input[type=checkbox]:checked').forEach(function (x) { vs.push(x.value); });
        c.v = vs;
      } else if (op === 'range') {
        var ins = vBox.querySelectorAll('input');
        c.v = [ins[0] ? ins[0].value : '', ins[1] ? ins[1].value : ''];
      } else {
        var inp = vBox.querySelector('input');
        c.v = inp ? inp.value.trim() : '';
      }
      c.f = f; c.op = op;
    }

    function render() {
      rowsBox.innerHTML = '';
      conds.forEach(function (c) { rowsBox.appendChild(condRow(c)); });
    }
    p.querySelector('[data-add]').onclick = function () {
      var c = { f: fields[0] ? fields[0].n : '', op: 'like', v: '' };
      conds.push(c);
      rowsBox.appendChild(condRow(c));
    };
    p.querySelectorAll('input[name=flogic]').forEach(function (r) {
      r.onchange = function () { logic = r.value; };
    });
    (logic === 'or' ? p.querySelectorAll('input[name=flogic]')[1] : p.querySelectorAll('input[name=flogic]')[0]).checked = true;
    render();

    function collectAll() {
      conds.forEach(function (c, i) {
        var div = rowsBox.children[i];
        if (div) collect(div, c);
      });
      return conds.filter(function (c) { return c.f && c.v !== '' && !(Array.isArray(c.v) && !c.v.filter(function (x) { return x !== ''; }).length); });
    }
    p.querySelector('[data-apply]').onclick = function () {
      var cs = collectAll();
      api.close();
      onApply(cs, logic);
    };
    p.querySelector('[data-reset]').onclick = function () {
      conds.length = 0;
      render();
      api.close();
      onApply([], logic);
    };
    p.querySelector('[data-save]').onclick = function () {
      var cs = collectAll();
      var ctx = window.__listCtx || {};
      QMS.promptForm('保存为视图', [{ n: 'name', l: '视图名称', t: 'text', r: 1 }], {}).then(function (v) {
        if (!v || !v.name) return;
        QMS.api.post('/api/view/save', {
          name: v.name, filter: { conds: cs, logic: logic },
          columns: ctx.colState || null, group_by: ctx.groupBy || ''
        }, { m: ctx.module || '' }).then(function (j) {
          QMS.toast(j.msg || '视图已保存', 'ok');
          api.close();
          if (ctx.onViewsChanged) ctx.onViewsChanged();
        }).catch(QMS.err);
      });
    };
    return api;
  };

  /* ================= 右滑面板：列设置 ================= */
  QMS.colPanel = function (meta, colState, onSave) {
    var old = panelStack.filter(function (p) { return p.kind === 'cols'; })[0];
    if (old) old.close();
    var mask = document.createElement('div');
    mask.className = 'ui-mask';
    var p = document.createElement('div');
    p.className = 'ui-panel p-cols';
    p.innerHTML = '<div class="ph"><span>列设置</span><span class="x">✕</span></div>' +
      '<div class="pbody"><div data-rows></div>' +
      '<div class="col-freeze"><label style="display:flex;gap:6px;align-items:center;cursor:pointer">' +
      '<input type="checkbox" data-freeze' + (colState.freeze ? ' checked' : '') + '> 冻结首列（横向滚动时固定单号列）</label></div></div>' +
      '<div class="pfoot"><button class="btn" data-cancel>取消</button><button class="btn primary" data-save>保存到当前视图</button></div>';
    mask.appendChild(p);
    document.body.appendChild(mask);
    requestAnimationFrame(function () { mask.classList.add('on'); p.classList.add('on'); });
    var api = { kind: 'cols', close: null };
    api.close = function () {
      mask.classList.remove('on'); p.classList.remove('on');
      setTimeout(function () { if (mask.parentNode) mask.parentNode.removeChild(mask); }, 200);
      var i = panelStack.indexOf(api);
      if (i >= 0) panelStack.splice(i, 1);
    };
    registerPanel(api);
    mask.addEventListener('mousedown', function (e) { if (e.target === mask) api.close(); });
    p.querySelector('.x').onclick = api.close;

    var st = {
      order: (colState.order || []).slice(),
      hidden: (colState.hidden || []).slice(),
      widths: Object.assign({}, colState.widths || {}),
      freeze: !!colState.freeze
    };
    var firstKey = 'code';
    var rowsBox = p.querySelector('[data-rows]');
    if (!st.order.length) st.order = meta.fields.map(function (f) { return f.n; });
    if (st.order.indexOf(firstKey) < 0) st.order.unshift(firstKey);

    function render() {
      rowsBox.innerHTML = '';
      st.order.forEach(function (k, idx) {
        var f = meta.fields.filter(function (x) { return x.n === k; })[0];
        var label = k === 'code' ? '单据编号' :
          ({ _stage: '当前阶段', _days: '已用天数', _late: '是否超期', status: '状态',
            result: '检验结果', is_valid: '是否属实', verify_result: '验证结果',
            _op: '操作列', _ck: '勾选列' }[k] || (f ? f.l : k));
        var hidden = st.hidden.indexOf(k) >= 0;
        var div = document.createElement('div');
        div.className = 'crow';
        div.innerHTML = '<span class="hnd">⠿</span>' +
          '<label style="display:flex;align-items:center;gap:5px;flex:0 0 auto;cursor:pointer">' +
          '<input type="checkbox" data-vis' + (hidden ? '' : ' checked') + '></label>' +
          '<span class="nm">' + (k === firstKey ? '<span class="lk">🔒</span>' : '') + esc(label) + '</span>' +
          '<button class="mv" data-up>▲</button><button class="mv" data-dn>▼</button>' +
          '<input class="wid" type="number" data-w value="' + esc(st.widths[k] || '') + '" placeholder="宽">';
        div.querySelector('[data-vis]').onchange = function (e) {
          if (e.target.checked) st.hidden = st.hidden.filter(function (x) { return x !== k; });
          else if (st.hidden.indexOf(k) < 0) st.hidden.push(k);
        };
        div.querySelector('[data-up]').onclick = function () {
          if (idx <= 0) return;
          st.order.splice(idx, 1);
          st.order.splice(idx - 1, 0, k);
          render();
        };
        div.querySelector('[data-dn]').onclick = function () {
          if (idx >= st.order.length - 1) return;
          st.order.splice(idx, 1);
          st.order.splice(idx + 1, 0, k);
          render();
        };
        div.querySelector('[data-w]').onchange = function (e) {
          var n = parseInt(e.target.value, 10);
          if (n && n >= 50 && n <= 600) st.widths[k] = n;
          else delete st.widths[k];
        };
        rowsBox.appendChild(div);
      });
    }
    render();
    p.querySelector('[data-freeze]').onchange = function (e) { st.freeze = e.target.checked; };
    p.querySelector('[data-cancel]').onclick = api.close;
    p.querySelector('[data-save]').onclick = function () {
      api.close();
      onSave(JSON.parse(JSON.stringify(st)));
    };
    return api;
  };

  /* ================= 全局搜索 ================= */
  var gsTimer = null;
  QMS.onLayout = function (nav) {
    /* 侧栏折叠记忆 */
    var collapsed = (nav && nav.nav_collapsed || '').split(',').filter(function (x) { return x !== ''; });
    collapsed.forEach(function (i) {
      var g = document.querySelector('.nav-group[data-g="' + i + '"]');
      if (g) g.classList.add('collapsed');
    });
    document.querySelectorAll('.nav-sec').forEach(function (s) {
      s.onclick = function () {
        s.parentNode.classList.toggle('collapsed');
        var arr = [];
        document.querySelectorAll('.nav-group.collapsed').forEach(function (g) {
          arr.push(g.dataset.g);
        });
        QMS.api.post('/api/settings', { nav_collapsed: arr.join(',') }).catch(function () { });
      };
    });

    /* 全局搜索面板：300ms 防抖，3 字符起搜，每模块 ≤8 条 */
    var gs = document.getElementById('gsearch');
    if (!gs) return;
    var host = gs.parentNode;
    host.style.position = 'relative';
    var panel = document.createElement('div');
    panel.className = 'gs-panel';
    host.appendChild(panel);
    var items = [];
    var cur = -1;

    function hide() { panel.classList.remove('on'); items = []; cur = -1; }
    function run() {
      var v = gs.value.trim();
      if (v.length < 3) { hide(); return; }
      QMS.api.get('/api/search', { q: v }).then(function (groups) {
        items = [];
        var h = '';
        if (!groups.length) {
          h = '<div class="gs-empty">未找到匹配的单据（支持单号 / 物料 / 客户 / 描述）</div>';
        } else {
          groups.forEach(function (g) {
            h += '<div class="gs-g"><div class="gs-gt"><span>' + esc(g.label) + '</span><span>' +
              g.items.length + ' 条</span></div>';
            g.items.forEach(function (it) {
              var gi = items.length;
              items.push({ m: g.module, id: it.id });
              h += '<div class="gs-i" data-i="' + gi + '"><span class="c">' + esc(it.code || '#' + it.id) +
                '</span><span class="t">' + esc(it.title) + '</span><span class="s">' + esc(it.sub || '') + '</span></div>';
            });
            h += '</div>';
          });
        }
        panel.innerHTML = h;
        panel.classList.add('on');
        panel.querySelectorAll('.gs-i').forEach(function (el) {
          el.onclick = function () {
            var it = items[parseInt(el.dataset.i, 10)];
            hide();
            gs.value = '';
            QMS.openDetail(it.m, it.id);
          };
        });
      }).catch(function () { hide(); });
    }
    gs.oninput = function () {
      clearTimeout(gsTimer);
      gsTimer = setTimeout(run, 300);
    };
    gs.onkeydown = function (e) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        if (!items.length) return;
        cur = e.key === 'ArrowDown' ? Math.min(cur + 1, items.length - 1) : Math.max(cur - 1, 0);
        panel.querySelectorAll('.gs-i').forEach(function (el, i) {
          el.classList.toggle('on', i === cur);
          if (i === cur) el.scrollIntoView({ block: 'nearest' });
        });
      } else if (e.key === 'Enter') {
        e.preventDefault();
        if (items.length) {
          var it = items[Math.max(cur, 0)];
          hide();
          gs.value = '';
          QMS.openDetail(it.m, it.id);
        } else if (gs.value.trim().length >= 3) {
          location.href = '/list?m=' + (QMS.q('m') || 'iqc') + '&q=' + encodeURIComponent(gs.value.trim());
        }
      } else if (e.key === 'Escape') {
        hide();
        gs.blur();
      }
    };
    document.addEventListener('mousedown', function (e) {
      if (!host.contains(e.target)) hide();
    });
  };

  /* ================= 快捷键 ================= */
  document.addEventListener('keydown', function (e) {
    var k = (e.key || '').toLowerCase();
    if (e.key === 'Escape') {
      if (QMS.closeTopUi()) e.preventDefault();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && k === 'k') {
      var g = document.getElementById('gsearch');
      if (g) { g.focus(); g.select(); e.preventDefault(); }
      return;
    }
    if ((e.ctrlKey || e.metaKey) && k === 's') {
      if (typeof window._qmsSaveDraft === 'function') { window._qmsSaveDraft(); e.preventDefault(); }
      return;
    }
    if ((e.ctrlKey || e.metaKey) && k === 'p') {
      if (typeof window._qmsPrint === 'function') { window._qmsPrint(); e.preventDefault(); }
      return;
    }
  });
  /* ================= 预览层（P3）：图片缩放/旋转/切换，PDF 内嵌，其它下载 ================= */
  QMS.openPreview = function (cells, curEl) {
    var items = Array.prototype.map.call(cells, function (c) {
      return { url: c.dataset.url, name: c.dataset.name,
        kind: /\.pdf$/i.test(c.dataset.url || '') ? 'pdf' : 'img' };
    });
    if (!items.length) return;
    var idx = 0;
    for (var i = 0; i < cells.length; i++) { if (cells[i] === curEl) { idx = i; break; } }
    var mask = document.createElement('div');
    mask.className = 'ui-mask pv';
    document.body.appendChild(mask);
    requestAnimationFrame(function () { mask.classList.add('on'); });
    var scale = 1, rot = 0, closed = false;

    function render() {
      var it = items[idx];
      var body;
      if (it.kind === 'img') {
        body = '<div class="pv-body"><img id="pv-img" src="' + esc(it.url) + '" style="transform:scale(' +
          scale + ') rotate(' + rot + 'deg)"></div>';
      } else if (it.kind === 'pdf') {
        body = '<div class="pv-body"><iframe src="' + esc(it.url) + '#view=FitH"></iframe></div>';
      } else {
        body = '<div class="pv-body"><div class="pv-card"><div class="ico">📄</div>' +
          '<div class="nm">' + esc(it.name) + '</div>' +
          '<a class="btn primary" href="' + esc(it.url) + '" download="' + esc(it.name) + '">下载文件</a></div></div>';
      }
      var nav = items.length > 1 ?
        '<button class="pv-nav prev" data-n="-1">‹</button><button class="pv-nav next" data-n="1">›</button>' : '';
      mask.innerHTML = '<div class="pv-top"><span class="pv-name">' + esc(it.name) +
        '（' + (idx + 1) + '/' + items.length + '）</span>' +
        (it.kind === 'img' ? '<button class="btn sm" data-r="1">旋转</button>' +
          '<button class="btn sm" data-z="1">放大</button><button class="btn sm" data-z="-1">缩小</button>' : '') +
        '<a class="btn sm" href="' + esc(it.url) + '" download="' + esc(it.name) + '">下载</a>' +
        '<span class="x" title="关闭 (Esc)">✕</span></div>' + body + nav;
      mask.querySelector('.x').onclick = close;
      mask.querySelectorAll('[data-z]').forEach(function (b) {
        b.onclick = function () {
          scale = Math.min(5, Math.max(0.2, scale * (b.dataset.z === '1' ? 1.25 : 0.8)));
          render();
        };
      });
      mask.querySelectorAll('[data-r]').forEach(function (b) {
        b.onclick = function () { rot = (rot + 90) % 360; render(); };
      });
      mask.querySelectorAll('.pv-nav').forEach(function (b) {
        b.onclick = function () {
          idx = (idx + parseInt(b.dataset.n, 10) + items.length) % items.length;
          scale = 1; rot = 0;
          render();
        };
      });
      var img = mask.querySelector('#pv-img');
      if (img) {
        img.addEventListener('wheel', function (e) {
          e.preventDefault();
          scale = Math.min(5, Math.max(0.2, scale * (e.deltaY < 0 ? 1.15 : 0.87)));
          img.style.transform = 'scale(' + scale + ') rotate(' + rot + 'deg)';
        }, { passive: false });
      }
    }
    function close() {
      if (closed) return;
      closed = true;
      mask.classList.remove('on');
      setTimeout(function () { if (mask.parentNode) mask.parentNode.removeChild(mask); }, 200);
      document.removeEventListener('keydown', onKey);
    }
    function onKey(e) {
      if (e.key === 'Escape') { close(); }
      else if (e.key === 'ArrowLeft' && items.length > 1) { idx = (idx - 1 + items.length) % items.length; scale = 1; rot = 0; render(); }
      else if (e.key === 'ArrowRight' && items.length > 1) { idx = (idx + 1) % items.length; scale = 1; rot = 0; render(); }
    }
    document.addEventListener('keydown', onKey);
    mask.addEventListener('mousedown', function (e) { if (e.target === mask) close(); });
    render();
  };

  /* ================= 手写签名（P3） ================= */
  QMS.openSign = function (m, id, onSaved) {
    var mask = document.createElement('div');
    mask.className = 'ui-mask pv';
    mask.innerHTML = '<div class="sign-box"><div class="ph">手写签名<span class="x" title="关闭 (Esc)">✕</span></div>' +
      '<div class="sign-cv-wrap"><canvas id="sign-cv" width="600" height="160"></canvas></div>' +
      '<div class="sign-tip">请用鼠标或触屏在框内签名</div>' +
      '<div class="pfoot"><button class="btn" data-clear>清空</button>' +
      '<button class="btn" data-undo>撤销一笔</button><span class="spacer" style="flex:1"></span>' +
      '<button class="btn" data-cancel>取消</button>' +
      '<button class="btn primary" data-save>保存签名</button></div></div>';
    document.body.appendChild(mask);
    requestAnimationFrame(function () { mask.classList.add('on'); });
    var closed = false;
    function close() {
      if (closed) return;
      closed = true;
      mask.classList.remove('on');
      setTimeout(function () { if (mask.parentNode) mask.parentNode.removeChild(mask); }, 200);
      document.removeEventListener('keydown', onKey);
    }
    function onKey(e) { if (e.key === 'Escape') close(); }
    document.addEventListener('keydown', onKey);
    mask.addEventListener('mousedown', function (e) { if (e.target === mask) close(); });
    mask.querySelector('.x').onclick = close;
    mask.querySelector('[data-cancel]').onclick = close;

    var cv = mask.querySelector('#sign-cv');
    var ctx = cv.getContext('2d');
    ctx.lineWidth = 2.4;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.strokeStyle = '#1F2937';
    var strokes = [];
    var cur = null;
    var drawing = false;

    function pos(e) {
      var r = cv.getBoundingClientRect();
      return { x: (e.clientX - r.left) * (cv.width / r.width),
        y: (e.clientY - r.top) * (cv.height / r.height) };
    }
    function redraw() {
      ctx.clearRect(0, 0, cv.width, cv.height);
      strokes.forEach(function (st) {
        ctx.beginPath();
        st.forEach(function (p, i) { if (i === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y); });
        ctx.stroke();
      });
    }
    cv.addEventListener('pointerdown', function (e) {
      drawing = true;
      cur = [pos(e)];
      try { cv.setPointerCapture(e.pointerId); } catch (err) { }
      e.preventDefault();
    });
    cv.addEventListener('pointermove', function (e) {
      if (!drawing) return;
      cur.push(pos(e));
      redraw();
      ctx.beginPath();
      cur.forEach(function (p, i) { if (i === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y); });
      ctx.stroke();
    });
    window.addEventListener('pointerup', function () {
      if (drawing && cur && cur.length > 1) strokes.push(cur);
      cur = null;
      drawing = false;
    });
    mask.querySelector('[data-clear]').onclick = function () { strokes = []; redraw(); };
    mask.querySelector('[data-undo]').onclick = function () { strokes.pop(); redraw(); };
    mask.querySelector('[data-save]').onclick = function () {
      if (!strokes.length) { QMS.toast('请先签名', 'err'); return; }
      var data = cv.toDataURL('image/png');
      QMS.api.post('/api/sign', { image: data, id: id }, { m: m }).then(function (j) {
        QMS.toast(j.msg || '签名已保存', 'ok');
        close();
        if (onSaved) onSaved(j.data);
      }).catch(QMS.err);
    };
  };
})();
