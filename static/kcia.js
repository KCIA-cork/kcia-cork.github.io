/* 회원 전용 자료와 교육 화면이 함께 쓰는 화면 도구, 서버 통신, 로그인. */
window.KCIA = function (cfg, opts) {
  'use strict';
  var box = document.getElementById('member-view'), msg = document.getElementById('member-msg');
  var DOCS = 'projects/' + cfg.project + '/databases/(default)/documents';
  var KEY = 'kcia-member';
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
        return opts.home();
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
    var agree = { node: el('label', { className: 'check' }, ok, el('span', {}, opts.agree + ' ',
      el('a', { href: '/privacy/', target: '_blank', textContent: '개인정보처리방침' }))) };
    show(el('h2', { textContent: '처음 이용하기' }), el('p', { textContent: opts.intro }),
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
  return { el: el, show: show, say: say, field: field, button: button, form: form, fail: fail, stop: stop, auth: auth, save: save,
    read: read, put: put, del: del, list: list, loginView: loginView, docs: DOCS, session: function () { return session; } };
};
