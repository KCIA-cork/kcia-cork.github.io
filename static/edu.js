/* 온라인 포설교육. 진도·채점·수료증 권한은 서버(member/firestore.rules)가 판단한다.
   정답은 이 파일과 홈페이지에 없다. 관리자만 읽을 수 있는 곳(course/key)에 저장하고, 채점은 관리자 화면에서 한다. */
(function () {
  'use strict';
  var root = document.getElementById('edu'), data = document.getElementById('course');
  if (!root) return;
  var K = window.KCIA(root.dataset, {
    home: home,
    intro: '이메일을 확인한 뒤 이름, 업체명, 연락처를 적으면 교육을 시작할 수 있습니다. 협회 회원이 아니어도 됩니다.',
    agree: '교육 신청과 이수 기록 관리를 위해 이메일, 이름, 업체명, 연락처를 수집·이용하는 데 동의합니다. 동의하지 않으면 온라인 교육을 이용할 수 없습니다.'
  });
  var el = K.el, show = K.show, say = K.say, field = K.field, button = K.button, form = K.form, fail = K.fail, stop = K.stop,
    auth = K.auth, save = K.save, read = K.read, put = K.put, del = K.del, list = K.list, loginView = K.loginView;
  function text(tag, t, cls) { return el(tag, { textContent: t, className: cls || '' }); }
  function items(tag, rows) { return el.apply(null, [tag, {}].concat(rows.map(function (r) { return text('li', r); }))); }

  // ---------- 수료증 번호 확인 ----------
  if (root.dataset.page === 'verify') {
    var no = field('수료증 번호', { type: 'text', required: true, maxLength: 20, autocomplete: 'off' });
    var out = el('div', { 'aria-live': 'polite' });
    show(form([no], '확인하기', function () {
      var v = no.input.value.trim().toUpperCase();
      out.replaceChildren();
      if (!/^KCIA-\d{4}-[A-Z2-9]{8}$/.test(v)) stop('번호 형식을 확인해 주세요. 예: KCIA-2027-ABCD2345');
      return fetch(root.dataset.store + '/v1/' + K.docs + '/certificates/' + v).then(function (r) {
        if (r.status === 404) { out.append(text('p', '해당 번호의 수료증을 찾을 수 없습니다.')); return null; }
        if (!r.ok) stop('확인하지 못했습니다. 잠시 뒤 다시 해 주세요.');
        return r.json().then(function (d) {
          var f = d.fields;
          out.append(text('h2', '확인된 수료증입니다'), el('dl', { className: 'info' },
            text('dt', '성명'), text('dd', f.name.stringValue), text('dt', '업체'), text('dd', f.company.stringValue),
            text('dt', '교육'), text('dd', f.course.stringValue), text('dt', '발급일'), text('dd', f.date.stringValue)));
        });
      });
    }), out);
    return;
  }

  var course = JSON.parse(data.textContent);
  var IDS = course.lessons.map(function (l) { return l.id; }), N = course.questions.length;
  function uid() { return K.session().uid; }
  function account() {
    return el('p', { className: 'account' }, K.session().email + ' ', button('로그아웃', function () { save(null); loginView(); say('로그아웃했습니다.'); }, 'link'),
      button('온라인 계정 삭제', removeView, 'link'));
  }
  function removeView() {
    var pw = field('비밀번호', { type: 'password', required: true, autocomplete: 'current-password' });
    show(text('h2', '온라인 계정 삭제'), text('p', '홈페이지 계정과 신청 정보를 지웁니다. 낸 답안, 채점이 끝난 이수 기록과 수료증은 남습니다. 지우려면 사무국에 요청해 주세요.'),
      form([pw], '계정 삭제', function () {
        var id = uid();
        return auth('signInWithPassword', { email: K.session().email, password: pw.input.value, returnSecureToken: true }).then(function (d) {
          // 하나라도 지우지 못하면 계정을 남겨 다시 할 수 있게 한다
          return del('trainees/' + id).then(function () { return del('members/' + id); })
            .then(function () { return auth('delete', { idToken: d.idToken }); });
        }).then(function () { save(null); loginView(); say('계정을 삭제했습니다.'); });
      }), button('돌아가기', home, 'link'));
  }

  // ---------- 교육생 ----------
  function home() {
    return Promise.all([read('admins/' + uid()), read('trainees/' + uid()), read('results/' + uid())]).then(function (r) {
      if (r[0]) return adminView();
      if (r[2]) return resultView(r[2]);
      if (!r[1]) return applyView();
      if (r[1].done.length < IDS.length) return lessonView(r[1].done.length);
      return read('exams/' + uid()).then(function (e) {
        if (!e) return examView();
        show(text('h2', '채점을 기다리고 있습니다'), text('p', '답안을 받았습니다. 사무국이 본인 여부와 점수를 확인하면 이 화면에 결과가 나옵니다.'), account());
      });
    });
  }
  function applyView() {
    var nm = field('이름 (수료증에 적힙니다)', { type: 'text', required: true, maxLength: 40, autocomplete: 'name' });
    var co = field('업체명', { type: 'text', required: true, maxLength: 80, autocomplete: 'organization' });
    var ph = field('연락처', { type: 'tel', required: true, maxLength: 20, autocomplete: 'tel' });
    var ok = el('input', { type: 'checkbox', required: true });
    var keep = root.dataset.keep ? root.dataset.keep + '년' : '협회가 정한 기간';
    var agree = { node: el('label', { className: 'check' }, ok, el('span', {},
      '교육 이수 확인과 수료증 발급을 위해 이름, 업체명, 연락처, 이메일, 진도, 답안, 점수를 수집·이용하고, 이수 기록을 ' + keep + ' 동안 보관하는 데 동의합니다. 동의하지 않으면 온라인 교육을 이용할 수 없습니다. ',
      el('a', { href: '/privacy/', target: '_blank', textContent: '개인정보처리방침' }))) };
    show(text('h2', '교육 신청'), form([nm, co, ph, agree], '교육 신청', function () {
      var n = nm.input.value.trim(), c = co.input.value.trim(), p = ph.input.value.trim();
      if (!n || !c || !p) stop('이름, 업체명, 연락처를 모두 적어 주세요.');
      return put('trainees/' + uid(), { name: n, company: c, phone: p, email: K.session().email, done: [], applied: new Date() }).then(home);
    }), account());
  }
  function lesson(l) { return [items('ul', l.points)]; }
  function lessonView(n) {
    var l = course.lessons[n];
    var past = course.lessons.slice(0, n).map(function (p) { return el.apply(null, ['details', { className: 'editor' }, text('summary', p.title)].concat(lesson(p))); });
    show.apply(null, [text('p', '진도 ' + n + ' / ' + IDS.length), el('progress', { max: IDS.length, value: n, 'aria-label': '진도' }),
      text('h2', (n + 1) + '. ' + l.title)].concat(lesson(l), [el('p', {}, button('이 차시를 마쳤습니다', function () {
        return put('trainees/' + uid(), { done: IDS.slice(0, n + 1) }, ['done']).then(home);
      }))], past.length ? [text('h3', '다시 보기')].concat(past) : [], [account()]));
  }
  function examView() {
    var sets = course.questions.map(function (q, i) {
      return el.apply(null, ['fieldset', { className: 'person' }, text('legend', (i + 1) + '. ' + q.q)].concat(q.choices.map(function (c, j) {
        return el('label', { className: 'check' }, el('input', { type: 'radio', name: 'q' + i, value: String(j), required: true }), text('span', c));
      })));
    });
    show(text('h2', '시험'), text('p', N + '문항입니다. 제출하면 고칠 수 없습니다.'), form(sets.map(function (s) { return { node: s }; }), '답안 제출', function () {
      var answers = sets.map(function (s) { var c = s.querySelector('input:checked'); return c ? Number(c.value) : -1; });
      if (answers.indexOf(-1) >= 0) stop('모든 문항에 답해 주세요.');
      return put('exams/' + uid(), { answers: answers, submitted: new Date(), version: course.version }).then(home);
    }), account());
  }
  function resultView(r) {
    if (!r.passed) return show(text('h2', '합격 기준에 이르지 못했습니다'), text('p', N + '문항 중 ' + r.score + '문항을 맞혔습니다. 다시 응시하려면 사무국에 문의해 주세요.'), account());
    show(el('div', { className: 'cert' }, text('p', '번호 ' + r.certNo), text('h2', '수료증'),
      el('dl', { className: 'info' }, text('dt', '성명'), text('dd', r.name), text('dt', '업체'), text('dd', r.company),
        text('dt', '교육'), text('dd', course.title), text('dt', '발급일'), text('dd', r.date)),
      text('p', '위 사람은 위 교육 과정을 마쳤습니다.'), text('p', '사단법인 한국코르크산업협회', 'issuer')),
      el('p', { className: 'actions' }, button('인쇄하기', function () { window.print(); }),
        el('a', { href: '/edu/verify/', textContent: '수료증 번호 확인 화면' })), account());
  }

  // ---------- 관리자 ----------
  function certNo() {
    var a = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789', r = crypto.getRandomValues(new Uint8Array(8));
    return 'KCIA-' + new Date().getFullYear() + '-' + Array.from(r, function (x) { return a[x % 32]; }).join('');
  }
  function mask(n) { return n.length < 2 ? n : n.length === 2 ? n[0] + '*' : n[0] + '*'.repeat(n.length - 2) + n[n.length - 1]; }
  function adminView() {
    return Promise.all([read('course/key'), list('trainees'), list('exams'), list('results')]).then(function (r) {
      var key = r[0] && r[0].version === course.version && r[0].answers.length === N ? r[0] : null;
      var by = function (a) { var m = {}; a.forEach(function (x) { m[x.id] = x; }); return m; };
      var exams = by(r[2]), results = by(r[3]), people = by(r[1]);
      // 계정을 지운 사람의 이수 기록도 보이게 한다
      r[3].forEach(function (x) { if (!people[x.id]) r[1].push({ id: x.id, name: x.name, company: x.company, phone: '', email: '', done: IDS }); });
      var wait = r[1].filter(function (p) { return exams[p.id] && !results[p.id]; }).length;
      show.apply(null, [text('h2', '정답과 합격 기준'), keyForm(key), text('h2', '교육생'),
        text('p', '채점 대기 ' + wait + '명, 전체 ' + r[1].length + '명. 이름·업체·연락처로 본인을 확인한 뒤 승인해 주세요.')]
        .concat(r[1].map(function (p) { return person(p, exams[p.id], results[p.id], key, r[3]); }), [account()]));
    });
  }
  function keyForm(key) {
    var selects = course.questions.map(function (q, i) {
      var s = el.apply(null, ['select', { required: true }, el('option', { value: '', textContent: '정답 선택' })].concat(
        q.choices.map(function (c, j) { return el('option', { value: String(j), textContent: c }); })));
      if (key) s.value = String(key.answers[i]);
      return { input: s, node: el('label', { className: 'field' }, text('span', (i + 1) + '. ' + q.q), s) };
    });
    var pass = field('합격에 필요한 정답 수', { type: 'number', required: true, min: 1, max: N, value: key ? key.pass : '' });
    var f = form(selects.concat([pass]), '정답 저장', function () {
      return put('course/key', { answers: selects.map(function (s) { return Number(s.input.value); }), pass: Number(pass.input.value), version: course.version })
        .then(adminView).then(function () { say('정답을 저장했습니다.'); });
    });
    f.className = 'key';
    return el('details', { className: 'editor', open: !key }, text('summary', key ? '정답 저장됨 (바꾸려면 여기를 누르세요)' : '정답을 먼저 저장해야 채점할 수 있습니다'), f);
  }
  function person(p, exam, result, key, all) {
    if (result) { p.name = result.name; p.company = result.company; }
    var mail = (result && result.email) || p.email;
    // 계정을 새로 만들어 다시 본 사람을 알아볼 수 있게 이전 결과를 알린다
    var before = all.filter(function (x) { return x.id !== p.id && ((mail && x.email === mail) || (x.name === p.name && x.company === p.company)); });
    var state = result ? (result.passed ? '합격 ' + result.certNo : '불합격') : exam ? '채점 대기' : '수강 중 ' + p.done.length + ' / ' + IDS.length;
    var acts = [];
    if (!result && exam && exam.version !== course.version) state += ', 문항이 바뀌기 전 답안';
    if (!result && exam && key && exam.version === course.version && p.done.length === IDS.length) {
      var score = key.answers.filter(function (a, i) { return exam.answers[i] === a; }).length, ok = score >= key.pass;
      state += ', 점수 ' + score + ' / ' + N;
      acts.push(button(ok ? '합격 승인' : '불합격 처리', function () {
        var date = new Date().toLocaleDateString('sv-SE'), no = ok ? certNo() : '';
        var cert = ok ? put('certificates/' + no, { name: mask(p.name), company: p.company, course: course.title, date: date }) : Promise.resolve();
        return cert.then(function () { return put('results/' + p.id, { name: p.name, company: p.company, email: p.email, score: score, passed: ok, certNo: no, date: date }); })
          .then(adminView).then(function () { say(p.name + '님을 ' + (ok ? '합격 처리했습니다.' : '불합격으로 처리했습니다.')); });
      }, 'btn line'));
    }
    if (result) {
      var sure = false;
      acts.push(button(result.passed ? '수료 취소' : '다시 응시 허용', function () {
        if (result.passed && !sure) { sure = true; say('한 번 더 누르면 ' + p.name + '님의 수료증과 답안을 지웁니다.', true); return; }
        var cert = result.certNo ? del('certificates/' + result.certNo) : Promise.resolve();
        return cert.then(function () { return del('exams/' + p.id).catch(function (e) { if (e.status !== 404) throw e; }); })
          .then(function () { return del('results/' + p.id); }).then(adminView).then(function () { say(p.name + '님이 다시 응시할 수 있습니다.'); });
      }, 'link'));
    }
    if (!result && exam && exam.version !== course.version) {
      acts.push(button('다시 응시 허용', function () {
        return del('exams/' + p.id).then(adminView).then(function () { say(p.name + '님이 다시 응시할 수 있습니다.'); });
      }, 'link'));
    }
    if (p.email) {
      var really = false;
      acts.push(button('신청 정보 삭제', function () {
        if (!really) { really = true; say('한 번 더 누르면 ' + p.name + '님의 신청 정보' + (result ? '' : '와 답안') + '를 지웁니다.', true); return; }
        var first = result ? Promise.resolve() : del('exams/' + p.id);
        return first.then(function () { return del('trainees/' + p.id); }).then(adminView).then(function () { say('삭제했습니다.'); });
      }, 'link'));
    }
    var warn = before.length ? [text('p', '확인 필요: 같은 이메일 또는 이름·업체의 이전 기록 ' + before.length + '건', 'notice')] : [];
    return el.apply(null, ['fieldset', { className: 'person' }, text('legend', p.name + ' ' + p.company),
      text('p', [p.phone, p.email].filter(Boolean).join(' / ')), text('p', state)].concat(warn, [el.apply(null, ['p', { className: 'actions' }].concat(acts))]));
  }

  if (K.session()) { show(text('p', '불러오고 있습니다.')); home().catch(function (e) { if (K.session()) show(account()); fail(e); }); } else loginView();
})();
