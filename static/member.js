/* 회원 전용 자료. 열람 권한은 서버(member/firestore.rules)가 판단하고, 이 파일은 화면만 그린다. */
(function () {
  'use strict';
  var root = document.getElementById('member');
  if (!root) return;
  var cfg = root.dataset, box = document.getElementById('member-view'), msg = document.getElementById('member-msg');
  var DOCS = 'projects/' + cfg.project + '/databases/(default)/documents';
  var ITEMS = [['bylaws', '정관'], ['members', '회원사 현황'], ['certified', '인증업체현황'], ['officers', '임원 명단']];
  var PART = 700000, MAX = 7000000, KEY = 'kcia-member';
  var session = null;
  try { session = JSON.parse(sessionStorage.getItem(KEY)); } catch (e) { session = null; }

  // ---------- 화면 도구 ----------
  function el(tag, props) {
    var n = document.createElement(tag);
    Object.keys(props || {}).forEach(function (k) {
      if (k === 'on') Object.keys(props.on).forEach(function (e) { n.addEventListener(e, props.on[e]); });
      else if (k in n) n[k] = props[k]; else n.setAttribute(k, props[k]);
    });
    [].slice.call(arguments, 2).forEach(function (c) { if (c !== null && c !== undefined) n.append(c); });
    return n;
  }
  function show() { box.replaceChildren.apply(box, [].slice.call(arguments).filter(Boolean)); }
  function say(text, bad) { msg.textContent = text || ''; msg.className = 'notice' + (text ? '' : ' hide') + (bad ? ' bad' : ''); }
  function field(label, props) {
    var i = el(props.rows ? 'textarea' : 'input', props);
    return { input: i, node: el('label', { className: 'field' }, el('span', {}, label), i) };
  }
  function button(text, fn, cls) {
    return el('button', { type: 'button', className: cls || 'btn', textContent: text, on: { click: function (e) { run(e.target, fn); } } });
  }
  function run(b, fn) {
    say(''); b.disabled = true;
    return Promise.resolve().then(fn).catch(fail).then(function () { b.disabled = false; });
  }
  function form(fields, text, fn) {
    var b = el('button', { type: 'submit', className: 'btn', textContent: text });
    return el.apply(null, ['form', { on: { submit: function (e) { e.preventDefault(); run(b, fn); } } }]
      .concat(fields.map(function (f) { return f.node; }), [b]));
  }
  var ERR = {
    INVALID_LOGIN_CREDENTIALS: '이메일 또는 비밀번호가 맞지 않습니다.', INVALID_PASSWORD: '이메일 또는 비밀번호가 맞지 않습니다.',
    EMAIL_NOT_FOUND: '이메일 또는 비밀번호가 맞지 않습니다.', INVALID_EMAIL: '이메일 주소를 확인해 주세요.',
    EMAIL_EXISTS: '이미 가입한 이메일입니다. 로그인하거나 비밀번호를 다시 설정해 주세요.',
    USER_DISABLED: '사용이 정지된 계정입니다. 사무국에 문의해 주세요.',
    TOO_MANY_ATTEMPTS_TRY_LATER: '시도가 너무 많습니다. 잠시 뒤 다시 해 주세요.',
    WEAK_PASSWORD: '비밀번호를 더 길게 정해 주세요.', PASSWORD_DOES_NOT_MEET_REQUIREMENTS: '비밀번호를 더 길고 복잡하게 정해 주세요.',
    CREDENTIAL_TOO_OLD_LOGIN_AGAIN: '안전을 위해 다시 로그인한 뒤 해 주세요.',
    PERMISSION_DENIED: '볼 수 있는 권한이 없습니다.', RESOURCE_EXHAUSTED: '오늘 이용량을 넘었습니다. 내일 다시 이용해 주세요.'
  };
  function fail(e) {
    if (e.code === 'SIGNED_OUT') { loginView(); say('로그인 시간이 지났습니다. 다시 로그인해 주세요.', true); return; }
    say(ERR[e.code] || e.text || '연결하지 못했습니다. 잠시 뒤 다시 해 주세요.', true);
  }
  function stop(text) { throw { text: text }; }

  // ---------- 서버 통신 ----------
  function call(url, opt) {
    return fetch(url, opt).then(function (r) {
      return r.text().then(function (t) {
        var d = {};
        try { d = t ? JSON.parse(t) : {}; } catch (e) { d = {}; }
        if (r.ok) return d;
        var er = d.error || {};
        throw { status: r.status, code: er.status && er.status !== 'INVALID_ARGUMENT' ? er.status : String(er.message || '').split(' ')[0] };
      });
    });
  }
  function auth(action, body) {
    return call(cfg.auth + '/v1/accounts:' + action + '?key=' + encodeURIComponent(cfg.key),
      { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Firebase-Locale': 'ko' }, body: JSON.stringify(body) });
  }
  function save(s) {
    session = s;
    if (s) sessionStorage.setItem(KEY, JSON.stringify(s)); else sessionStorage.removeItem(KEY);
  }
  function token() {
    if (!session) return Promise.reject({ code: 'SIGNED_OUT' });
    if (Date.now() < session.until) return Promise.resolve(session.id);
    return call(cfg.token + '/v1/token?key=' + encodeURIComponent(cfg.key), {
      method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: 'grant_type=refresh_token&refresh_token=' + encodeURIComponent(session.refresh)
    }).then(function (d) {
      save({ id: d.id_token, refresh: d.refresh_token, uid: d.user_id, email: session.email, until: Date.now() + (d.expires_in - 120) * 1000 });
      return session.id;
    }, function (e) {
      if (!e.status) throw e;
      save(null); throw { code: 'SIGNED_OUT' };
    });
  }
  function store(method, path, body) {
    return token().then(function (t) {
      return call(cfg.store + '/v1/' + path, {
        method: method, headers: { Authorization: 'Bearer ' + t, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined
      });
    }).catch(function (e) {
      if (e.status === 401) { save(null); throw { code: 'SIGNED_OUT' }; }
      throw e;
    });
  }
  function enc(v) {
    if (typeof v === 'boolean') return { booleanValue: v };
    if (typeof v === 'number') return { integerValue: String(v) };
    if (v instanceof Date) return { timestampValue: v.toISOString() };
    if (Array.isArray(v)) return { arrayValue: { values: v.map(enc) } };
    if (v && v.bytes !== undefined) return { bytesValue: v.bytes };
    if (v && typeof v === 'object') return { mapValue: { fields: encAll(v) } };
    return { stringValue: String(v) };
  }
  function encAll(o) { var r = {}; Object.keys(o).forEach(function (k) { r[k] = enc(o[k]); }); return r; }
  function dec(v) {
    if ('booleanValue' in v) return v.booleanValue;
    if ('integerValue' in v) return Number(v.integerValue);
    if ('arrayValue' in v) return (v.arrayValue.values || []).map(dec);
    if ('mapValue' in v) return decAll(v.mapValue.fields);
    if ('nullValue' in v) return null;
    return v[Object.keys(v)[0]];
  }
  function decAll(f) { var r = {}; Object.keys(f || {}).forEach(function (k) { r[k] = dec(f[k]); }); return r; }
  function read(path) {
    return store('GET', DOCS + '/' + path).then(function (d) { return decAll(d.fields); }, function (e) {
      if (e.status === 404) return null;
      throw e;
    });
  }
  function put(path, data, only) {
    var q = only ? '?' + only.map(function (f) { return 'updateMask.fieldPaths=' + f; }).join('&') : '';
    return store('PATCH', DOCS + '/' + path + q, { fields: encAll(data) });
  }
  function del(path) { return store('DELETE', DOCS + '/' + path); }
  function list(path) {
    var all = [];
    function next(t) {
      return store('GET', DOCS + '/' + path + '?pageSize=300' + (t ? '&pageToken=' + encodeURIComponent(t) : '')).then(function (d) {
        (d.documents || []).forEach(function (x) { all.push(Object.assign(decAll(x.fields), { id: x.name.split('/').pop() })); });
        return d.nextPageToken ? next(d.nextPageToken) : all;
      });
    }
    return next();
  }

  // ---------- 로그인 ----------
  function signIn(email, pw) {
    return auth('signInWithPassword', { email: email, password: pw, returnSecureToken: true }).then(function (d) {
      return auth('lookup', { idToken: d.idToken }).then(function (u) {
        if (!u.users[0].emailVerified) {
          return auth('sendOobCode', { requestType: 'VERIFY_EMAIL', idToken: d.idToken }).then(function () {
            loginView(); say('이메일 확인이 끝나지 않았습니다. 방금 보낸 메일의 링크를 누른 뒤 다시 로그인해 주세요.');
          });
        }
        save({ id: d.idToken, refresh: d.refreshToken, uid: d.localId, email: d.email, until: Date.now() + (d.expiresIn - 120) * 1000 });
        return home();
      });
    });
  }
  function loginView() {
    var id = field('이메일', { type: 'email', required: true, autocomplete: 'username' });
    var pw = field('비밀번호', { type: 'password', required: true, autocomplete: 'current-password' });
    show(el('h2', { textContent: '로그인' }), form([id, pw], '로그인', function () { return signIn(id.input.value.trim(), pw.input.value); }),
      el('p', { className: 'actions' }, button('처음 이용하기', joinView, 'link'), button('비밀번호 다시 설정', resetView, 'link')));
  }
  function joinView() {
    var id = field('이메일', { type: 'email', required: true, autocomplete: 'username' });
    var pw = field('비밀번호 (10자 이상)', { type: 'password', required: true, minLength: 10, autocomplete: 'new-password' });
    var ok = el('input', { type: 'checkbox', required: true });
    var agree = { node: el('label', { className: 'check' }, ok, el('span', {}, '회원 확인을 위해 이메일, 업체명, 이름을 수집·이용하는 데 동의합니다. 회원 확인이 끝나거나 탈퇴할 때까지 보관하며, 동의하지 않으면 온라인 열람을 이용할 수 없습니다. ',
      el('a', { href: '/privacy/', target: '_blank', textContent: '개인정보처리방침' }))) };
    show(el('h2', { textContent: '처음 이용하기' }), el('p', { textContent: '이메일을 확인한 뒤 업체명과 이름을 적으면 사무국이 회원 여부를 확인하고 승인합니다.' }),
      form([id, pw, agree], '확인 메일 받기', function () {
        return auth('signUp', { email: id.input.value.trim(), password: pw.input.value, returnSecureToken: true })
          .then(function (d) { return auth('sendOobCode', { requestType: 'VERIFY_EMAIL', idToken: d.idToken }); })
          .then(function () { loginView(); say('확인 메일을 보냈습니다. 메일의 링크를 누른 뒤 로그인해 주세요.'); });
      }), button('로그인으로 돌아가기', loginView, 'link'));
  }
  function resetView() {
    var id = field('이메일', { type: 'email', required: true, autocomplete: 'username' });
    show(el('h2', { textContent: '비밀번호 다시 설정' }), form([id], '설정 메일 받기', function () {
      return auth('sendOobCode', { requestType: 'PASSWORD_RESET', email: id.input.value.trim() }).catch(function (e) { if (e.code !== 'EMAIL_NOT_FOUND') throw e; })
        .then(function () { loginView(); say('가입한 이메일이면 비밀번호 설정 메일이 도착합니다.'); });
    }), button('로그인으로 돌아가기', loginView, 'link'));
  }
  function account() {
    return el('p', { className: 'account' }, session.email + ' ', button('로그아웃', function () { save(null); loginView(); say('로그아웃했습니다.'); }, 'link'),
      button('온라인 계정 삭제', removeView, 'link'));
  }
  function removeView() {
    var pw = field('비밀번호', { type: 'password', required: true, autocomplete: 'current-password' });
    show(el('h2', { textContent: '온라인 계정 삭제' }), el('p', { textContent: '홈페이지 계정과 신청 정보를 지웁니다. 협회 회원 자격은 그대로입니다.' }),
      form([pw], '계정 삭제', function () {
        return auth('signInWithPassword', { email: session.email, password: pw.input.value, returnSecureToken: true }).then(function (d) {
          return del('members/' + session.uid).then(function () { return auth('delete', { idToken: d.idToken }); });
        }).then(function () { save(null); loginView(); say('계정을 삭제했습니다.'); });
      }), button('돌아가기', home, 'link'));
  }

  // ---------- 회원 화면 ----------
  function home() {
    return Promise.all([read('admins/' + session.uid), read('members/' + session.uid)]).then(function (r) {
      if (r[0]) return adminView();
      if (!r[1]) return applyView();
      if (!r[1].approved) {
        return show(el('h2', { textContent: '승인을 기다리고 있습니다' }), el('p', { textContent: '사무국이 회원 여부를 확인하면 자료를 볼 수 있습니다. 문의: 070-8657-4433' }), account());
      }
      var open = ITEMS.filter(function (i) { return i[0] === 'bylaws' || r[1].access.indexOf(i[0]) >= 0; });
      return libraryView(open, r[1]);
    });
  }
  function applyView() {
    var co = field('업체명', { type: 'text', required: true, maxLength: 80, autocomplete: 'organization' });
    var nm = field('이름', { type: 'text', required: true, maxLength: 40, autocomplete: 'name' });
    show(el('h2', { textContent: '회원 확인 신청' }), form([co, nm], '신청하기', function () {
      if (!co.input.value.trim() || !nm.input.value.trim()) stop('업체명과 이름을 적어 주세요.');
      return put('members/' + session.uid, { company: co.input.value.trim(), name: nm.input.value.trim(), email: session.email, approved: false, access: [], applied: new Date() }).then(home);
    }), account());
  }
  function table(text) {
    var rows = text.replace(/\r/g, '').split('\n').filter(function (l) { return l.trim(); }).map(function (l) { return l.split('\t'); });
    var t = el('table', {}, el('thead', {}, el.apply(null, ['tr', {}].concat(rows[0].map(function (c) { return el('th', { scope: 'col', textContent: c }); })))),
      el.apply(null, ['tbody', {}].concat(rows.slice(1).map(function (r) {
        return el.apply(null, ['tr', {}].concat(rows[0].map(function (_, i) { return el('td', { textContent: r[i] || '' }); })));
      }))));
    return el('div', { className: 'table', tabIndex: 0, role: 'region', 'aria-label': '표' }, t);
  }
  function download(item, f) {
    var jobs = [];
    for (var i = 0; i < f.count; i++) jobs.push(read('library/' + item + '/parts/' + f.ver + '-' + i));
    return Promise.all(jobs).then(function (parts) {
      var blob = new Blob(parts.map(function (p) {
        if (!p) stop('파일이 바뀌었습니다. 새로고침한 뒤 다시 받아 주세요.');
        return Uint8Array.from(atob(p.data), function (c) { return c.charCodeAt(0); });
      }), { type: 'application/octet-stream' });
      var a = el('a', { href: URL.createObjectURL(blob), download: f.name });
      document.body.append(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 60000);
    });
  }
  function itemView(item, d) {
    var s = el('section', { className: 'item' }, el('h2', { textContent: item[1] }));
    if (!d) { s.append(el('p', { textContent: '아직 등록한 자료가 없습니다.' })); return s; }
    if (d.note) d.note.split('\n').forEach(function (l) { if (l.trim()) s.append(el('p', { textContent: l })); });
    if (d.table && d.table.trim()) s.append(table(d.table));
    if (d.file) s.append(el('p', {}, button(d.file.name + ' 내려받기', function () { return download(item[0], d.file); }, 'btn line')));
    return s;
  }
  function libraryView(items, me) {
    return Promise.all(items.map(function (i) { return read('library/' + i[0]); })).then(function (docs) {
      var rest = ITEMS.filter(function (i) { return items.indexOf(i) < 0; }).map(function (i) { return i[1]; });
      show.apply(null, [el('p', { textContent: me.company + ' ' + me.name + '님' })].concat(items.map(function (i, n) { return itemView(i, docs[n]); }),
        [rest.length ? el('p', { className: 'rest', textContent: rest.join(', ') + ' 자료는 권한을 받은 회원만 볼 수 있습니다. 필요하면 사무국에 요청해 주세요.' }) : null, account()]));
    });
  }

  // ---------- 관리자 화면 ----------
  function adminView() {
    return Promise.all([list('members')].concat(ITEMS.map(function (i) { return read('library/' + i[0]); }))).then(function (r) {
      var people = r[0].sort(function (a, b) { return a.approved - b.approved || a.company.localeCompare(b.company, 'ko'); });
      var wait = people.filter(function (p) { return !p.approved; }).length;
      show.apply(null, [el('h2', { textContent: '회원 승인과 권한' }),
        el('p', { textContent: '승인하면 정관을 볼 수 있습니다. 나머지 자료는 볼 수 있는 회원에게만 표시해 주세요. 승인 대기 ' + wait + '명, 전체 ' + people.length + '명' })]
        .concat(people.map(person), [el('h2', { textContent: '자료 올리기' })], ITEMS.map(function (i, n) { return editor(i, r[n + 1]); }), [account()]));
    });
  }
  function person(p) {
    function check(label, on) {
      var i = el('input', { type: 'checkbox', checked: on });
      return { input: i, node: el('label', { className: 'check' }, i, el('span', { textContent: label })) };
    }
    var ok = check('회원 승인', p.approved), acc = ITEMS.slice(1).map(function (i) { return check(i[1], p.access.indexOf(i[0]) >= 0); });
    var sure = false;
    return el('fieldset', { className: 'person' }, el('legend', { textContent: p.company + ' ' + p.name }), el('p', { textContent: p.email }),
      el.apply(null, ['div', { className: 'checks' }, ok.node].concat(acc.map(function (a) { return a.node; }))),
      el('p', { className: 'actions' }, button('저장', function () {
        var access = ok.input.checked ? ITEMS.slice(1).filter(function (_, n) { return acc[n].input.checked; }).map(function (i) { return i[0]; }) : [];
        return put('members/' + p.id, { approved: ok.input.checked, access: access }, ['approved', 'access']).then(adminView).then(function () { say(p.company + ' ' + p.name + '님의 권한을 저장했습니다.'); });
      }, 'btn line'), button('신청 삭제', function () {
        if (!sure) { sure = true; say('한 번 더 누르면 ' + p.company + ' ' + p.name + '님의 정보와 권한을 지웁니다.', true); return; }
        return del('members/' + p.id).then(adminView).then(function () { say('삭제했습니다.'); });
      }, 'link')));
  }
  function b64(buf) {
    var u = new Uint8Array(buf), s = '';
    for (var i = 0; i < u.length; i += 8192) s += String.fromCharCode.apply(null, u.subarray(i, i + 8192));
    return btoa(s);
  }
  function editor(item, d) {
    d = d || {};
    var note = field('안내 글 (기준일 등)', { rows: 2, value: d.note || '' });
    var tab = field('표 (엑셀에서 복사해 붙여 넣기, 첫 줄은 제목)', { rows: 5, value: d.table || '' });
    var file = field(d.file ? '파일 바꾸기 (지금 파일: ' + d.file.name + ')' : '파일 (7MB까지)', { type: 'file' });
    var drop = el('input', { type: 'checkbox' });
    var f = form([note, tab, file].concat(d.file ? [{ node: el('label', { className: 'check' }, drop, el('span', { textContent: '지금 파일 빼기' })) }] : []), item[1] + ' 저장', function () {
      var pick = file.input.files[0], ver = 'v' + Date.now(), next = drop.checked ? null : d.file, ready = Promise.resolve();
      if (new Blob([note.input.value, tab.input.value]).size > 900000) stop('글과 표가 너무 깁니다. 파일로 올려 주세요.');
      if (pick) {
        if (pick.size > MAX) stop('파일은 7MB까지 올릴 수 있습니다.');
        ready = pick.arrayBuffer().then(function (buf) {
          var n = Math.max(1, Math.ceil(buf.byteLength / PART)), chain = Promise.resolve();
          next = { name: pick.name, size: pick.size, ver: ver, count: n };
          for (var i = 0; i < n; i++) (function (i) {
            chain = chain.then(function () { return put('library/' + item[0] + '/parts/' + ver + '-' + i, { data: { bytes: b64(buf.slice(i * PART, (i + 1) * PART)) } }); });
          })(i);
          return chain;
        });
      }
      return ready.then(function () {
        var data = { note: note.input.value.trim(), table: tab.input.value, updated: new Date() };
        if (next) data.file = next;
        return put('library/' + item[0], data);
      }).then(function () {
        // 새 자료를 저장한 뒤에만 예전 파일을 지운다
        if (!d.file || next === d.file) return null;
        var olds = [];
        for (var i = 0; i < d.file.count; i++) olds.push(del('library/' + item[0] + '/parts/' + d.file.ver + '-' + i));
        return Promise.all(olds);
      }).then(adminView).then(function () { say(item[1] + ' 자료를 저장했습니다.'); });
    });
    return el('details', { className: 'editor' }, el('summary', { textContent: item[1] + (d.updated ? ' (' + new Date(d.updated).toLocaleDateString('ko-KR') + ' 저장)' : ' (자료 없음)') }), f);
  }

  if (session) { show(el('p', { textContent: '자료를 불러오고 있습니다.' })); home().catch(function (e) { if (session) show(account()); fail(e); }); } else loginView();
})();
