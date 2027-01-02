"""회원 전용 자료 화면 점검. 가짜 서버에 firestore.rules 와 같은 조건을 두고 크롬으로 끝까지 눌러 본다.
실제 Firebase 규칙은 python tests/check_live_rules.py 로 따로 확인한다.   python tests/test_member.py"""
import functools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build  # noqa: E402

CHROME = next((p for p in ("C:/Program Files/Google/Chrome/Application/chrome.exe",
                           "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe") if Path(p).exists()), None)
USERS, DB, DENIED, RESULT = {}, {}, [], []
DONE = threading.Event()
ROOT_DOC = "/v1/projects/demo/databases/(default)/documents/"


def flat(fields):
    def one(v):
        k, x = next(iter(v.items()))
        return [one(i) for i in x.get("values", [])] if k == "arrayValue" else x
    return {k: one(v) for k, v in (fields or {}).items()}


LESSONS = ["cause", "material", "base", "primer", "lower", "upper", "finish"]


def allowed(op, path, uid, new):
    """member/firestore.rules 와 같은 판단"""
    u = USERS.get(uid)
    signed = bool(u and u["verified"])
    admin = signed and f"admins/{uid}" in DB
    mine = flat(DB.get(f"members/{uid}")) if signed else {}
    p = path.split("/")
    mine_only = signed and len(p) == 2 and p[1] == uid
    has_result = f"results/{uid}" in DB
    if p[0] == "trainees":
        old = flat(DB.get(path)) if path in DB else None
        if op in ("get", "delete"):
            return admin or mine_only
        if op == "list":
            return admin
        if op == "create":
            if f"exams/{uid}" in DB or has_result or not {"name", "company", "phone", "email", "done"} <= set(new):
                return False
            return mine_only and set(new) <= {"name", "company", "phone", "email", "done", "applied"} and new["done"] == [] \
                and new["email"] == u["email"] and 0 < len(new["name"]) <= 40 and 0 < len(new["company"]) <= 80 and 0 < len(new["phone"]) <= 20
        changed = {k for k in set(new) | set(old) if new.get(k) != old.get(k)}   # 빠진 항목도 변경이다
        n = len(old["done"]) + 1
        return mine_only and changed <= {"done"} and n <= 7 and new["done"] == LESSONS[:n]
    if p[0] == "exams":
        if op == "get":
            return admin or mine_only
        if op == "list":
            return admin
        if op == "create":
            done = flat(DB.get(f"trainees/{uid}")).get("done", [])
            return mine_only and not has_result and len(done) == 7 and set(new) <= {"answers", "submitted", "version"} and isinstance(new.get("version"), str) and len(new["answers"]) <= 50
        if op == "delete":
            return admin
        return False
    if p[0] == "results":
        if op == "get":
            return admin or mine_only
        return admin and op in ("list", "create", "delete")
    if p[0] == "course":
        return admin
    if p[0] == "certificates":
        return op == "get" or (admin and op in ("list", "create", "delete"))
    if p[0] == "admins":
        return op == "get" and signed and len(p) == 2 and p[1] == uid
    if p[0] == "members":
        own = signed and len(p) == 2 and p[1] == uid
        old = flat(DB.get(path)) if path in DB else None
        if op in ("get", "delete"):
            return admin or own
        if op == "list":
            return admin
        if op == "create":
            return own and new["approved"] is False and new["access"] == [] and new["email"] == u["email"] and 0 < len(new["company"]) <= 80
        return admin and all(new[k] == old[k] for k in new if k not in ("approved", "access"))
    if p[0] == "library":
        if op == "get":
            return admin or (mine.get("approved") is True and (p[1] == "bylaws" or p[1] in mine["access"]))
        return admin
    return False


class Api(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, data):
        b = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def body(self):
        return self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()

    def do_POST(self):
        path, raw = urlsplit(self.path).path, self.body()
        if path == "/v1/token":
            uid = parse_qs(raw)["refresh_token"][0]
            return self.reply(200, {"id_token": uid, "refresh_token": uid, "user_id": uid, "expires_in": "3600"})
        d, act = json.loads(raw), path.split(":")[-1]
        by = {u["email"]: k for k, u in USERS.items()}
        bad = lambda m: self.reply(400, {"error": {"code": 400, "message": m, "status": "INVALID_ARGUMENT"}})
        if act == "signUp":
            if d["email"] in by:
                return bad("EMAIL_EXISTS")
            uid = f"u{len(USERS) + 1}"
            USERS[uid] = {"email": d["email"], "pw": d["password"], "verified": False}
            return self.reply(200, {"idToken": uid, "localId": uid})
        if act == "signInWithPassword":
            uid = by.get(d["email"])
            if not uid or USERS[uid]["pw"] != d["password"]:
                return bad("INVALID_LOGIN_CREDENTIALS")
            return self.reply(200, {"idToken": uid, "refreshToken": uid, "localId": uid, "email": d["email"], "expiresIn": "3600"})
        if act == "lookup":
            return self.reply(200, {"users": [{"emailVerified": USERS[d["idToken"]]["verified"]}]})
        if act == "delete":
            USERS.pop(d["idToken"])
        if act == "testVerify":      # 시험에서 메일 링크를 누른 것으로 처리
            USERS[by[d["email"]]]["verified"] = True
        if act == "testDone":
            RESULT.append(d["text"])
            DONE.set()
        if act == "testAdmin":
            DB[f"admins/{by[d['email']]}"] = {}
        return self.reply(200, {})

    def data(self, op):
        path = unquote(urlsplit(self.path).path)[len(ROOT_DOC):]
        uid = (self.headers.get("Authorization") or "").replace("Bearer ", "")
        new = None
        if op == "write":
            new = dict(json.loads(self.body())["fields"])
            mask = parse_qs(urlsplit(self.path).query).get("updateMask.fieldPaths")
            if mask:
                new = {**DB.get(path, {}), **{k: new[k] for k in mask}}
            op = "update" if path in DB else "create"
        if op == "get" and len(path.split("/")) % 2:
            op = "list"
        if not allowed(op, path, uid, flat(new) if new else None):
            DENIED.append((op, path, uid))
            return self.reply(403, {"error": {"code": 403, "message": "Missing or insufficient permissions.", "status": "PERMISSION_DENIED"}})
        if op == "list":
            return self.reply(200, {"documents": [{"name": "x/" + k, "fields": v} for k, v in DB.items() if re.fullmatch(path + "/[^/]+", k)]})
        if op == "delete":
            DB.pop(path, None)
        elif new is not None:
            DB[path] = new
        elif path not in DB:
            return self.reply(404, {"error": {"code": 404, "message": "not found", "status": "NOT_FOUND"}})
        return self.reply(200, {"name": path, "fields": DB.get(path, {})})

    def do_GET(self):
        return self.data("get") if self.path.startswith("/v1/") else super().do_GET()

    def do_PATCH(self):
        return self.data("write")

    def do_DELETE(self):
        return self.data("delete")


DRIVER = r"""
const log = [], out = document.getElementById('out'), f = document.getElementById('f');
const wait = ms => new Promise(r => setTimeout(r, ms));
const D = () => f.contentDocument, text = () => D().getElementById('member-view').textContent, note = () => D().getElementById('member-msg').textContent;
async function until(fn, what) { for (let i = 0; i < 100; i++) { try { if (fn()) return; } catch (e) {} await wait(30); } throw new Error('기다림 끝: ' + what + ' / ' + note() + ' / ' + text().slice(0, 200)); }
const btn = (t, root) => [...(root || D()).querySelectorAll('button')].find(b => b.textContent === t);
const inputs = q => [...D().querySelectorAll('#member-view ' + q)];
function set(i, v) { i.value = v; }
async function open() { f.src = '/members/area/?' + Math.random(); await wait(60); await until(() => D().getElementById('member-view').children.length > 1 && D().readyState === 'complete', '화면 열기'); }
async function join(mail) { btn('처음 이용하기').click(); await until(() => btn('확인 메일 받기'), '가입'); set(inputs('input[type=email]')[0], mail); set(inputs('input[type=password]')[0], 'password-10'); inputs('input[type=checkbox]')[0].checked = true; btn('확인 메일 받기').click(); await until(() => note().includes('확인 메일을 보냈습니다'), '메일'); }
async function login(mail, pw) { await until(() => btn('로그인'), '로그인 화면'); set(inputs('input[type=email]')[0], mail); set(inputs('input[type=password]')[0], pw || 'password-10'); btn('로그인').click(); }
async function logout() { btn('로그아웃').click(); await until(() => btn('로그인'), '로그아웃'); }
const api = (a, b) => fetch('/v1/accounts:' + a, { method: 'POST', body: JSON.stringify(b) });
const direct = async p => (await fetch('/v1/projects/demo/databases/(default)/documents/' + p, { headers: { Authorization: 'Bearer ' + JSON.parse(f.contentWindow.sessionStorage.getItem('kcia-member')).id } })).status;
async function card(name) { return [...D().querySelectorAll('fieldset')].find(x => x.textContent.includes(name)); }
(async () => {
  try {
    await open(); await join('member@test'); await login('member@test'); await until(() => note().includes('이메일 확인이 끝나지'), '미확인 차단'); log.push('메일 확인 전 차단');
    await api('testVerify', { email: 'member@test' });
    await login('member@test', 'wrong-password'); await until(() => note().includes('맞지 않습니다'), '틀린 비밀번호'); log.push('틀린 비밀번호 거부');
    await login('member@test'); await until(() => text().includes('회원 확인 신청'), '신청 화면');
    const t = inputs('input[type=text]'); set(t[0], '<b>시험상사</b>'); set(t[1], '홍길동'); btn('신청하기').click(); await until(() => text().includes('승인을 기다리고'), '대기');
    log.push('승인 전 정관 ' + await direct('library/bylaws')); await logout();
    await join('admin@test'); await api('testVerify', { email: 'admin@test' }); await api('testAdmin', { email: 'admin@test' });
    await login('admin@test'); await until(() => text().includes('승인 대기 1명'), '관리자');
    let e = D().querySelectorAll('details')[0]; e.open = true; let a = e.querySelectorAll('textarea'); set(a[0], '시행 2025.3.21.');
    const big = new Uint8Array(1500000); for (let i = 0; i < big.length; i++) big[i] = (i * 31) % 251;
    const dt = new DataTransfer(); dt.items.add(new File([big], '정관.pdf')); e.querySelector('input[type=file]').files = dt.files;
    btn('정관 저장', e).click(); await until(() => note().includes('정관 자료를 저장'), '정관 저장');
    e = D().querySelectorAll('details')[1]; set(e.querySelectorAll('textarea')[1], '업체명\t지역\n가나상사\t서울\n<img src=x>\t부산'); btn('회원사 현황 저장', e).click(); await until(() => note().includes('회원사 현황 자료를'), '현황 저장');
    let c = await card('시험상사'); c.querySelectorAll('input')[0].checked = true; btn('저장', c).click(); await until(() => note().includes('권한을 저장'), '승인'); await logout();
    await login('member@test'); await until(() => text().includes('정관.pdf'), '정관 보임');
    log.push('승인 회원: 정관 보임, 회원사 현황 ' + (text().includes('가나상사') ? '보임' : '안 보임') + ', 서버 ' + await direct('library/members') + ', 목록 ' + await direct('members') + ', 임원 ' + await direct('library/officers'));
    let got = null; const W = f.contentWindow, mk = W.URL.createObjectURL; W.URL.createObjectURL = b => { got = b; return mk.call(W.URL, b); };
    btn('정관.pdf 내려받기').click(); await until(() => got, '내려받기'); const g = new Uint8Array(await got.arrayBuffer());
    log.push('내려받은 파일 ' + (g.length === big.length && g.every((x, i) => x === big[i]) ? '원본과 같음' : '다름')); await logout();
    await login('admin@test'); await until(() => text().includes('승인 대기 0명'), '관리자2'); c = await card('시험상사'); c.querySelectorAll('input')[1].checked = true; btn('저장', c).click(); await until(() => note().includes('권한을 저장'), '권한'); await logout();
    await login('member@test'); await until(() => text().includes('가나상사'), '현황 보임'); log.push('권한 회원: 회원사 현황 보임, 임원 ' + await direct('library/officers') + ', 태그 실행 ' + D().querySelectorAll('#member-view img, #member-view b').length + '건');
    const s = JSON.parse(f.contentWindow.sessionStorage.getItem('kcia-member')); s.until = 0; f.contentWindow.sessionStorage.setItem('kcia-member', JSON.stringify(s)); await open(); await until(() => text().includes('가나상사'), '토큰 갱신'); log.push('로그인 연장 정상'); await logout();
    await login('admin@test'); await until(() => text().includes('승인 대기'), '관리자3'); c = await card('시험상사'); c.querySelectorAll('input')[0].checked = false; btn('저장', c).click(); await until(() => note().includes('권한을 저장'), '회수'); await logout();
    await login('member@test'); await until(() => text().includes('승인을 기다리고'), '회수됨'); log.push('회수 뒤 정관 ' + await direct('library/bylaws') + ', 현황 ' + await direct('library/members'));
    btn('온라인 계정 삭제').click(); await until(() => btn('계정 삭제'), '삭제 화면'); set(inputs('input[type=password]')[0], 'password-10'); btn('계정 삭제').click(); await until(() => note().includes('계정을 삭제했습니다'), '삭제'); log.push('계정 삭제 정상');
    log.push('끝');
  } catch (e) { log.push('실패: ' + e.message); }
  api('testDone', { text: log.join('\n') });
})();
"""


@unittest.skipUnless(CHROME, "크롬이 없습니다")
class Member(unittest.TestCase):
    def test_whole_flow(self):
        tmp = Path(tempfile.mkdtemp())
        old = build.OUT
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Api, directory=str(tmp / "www")))
            url = f"http://127.0.0.1:{srv.server_port}"
            os.environ["KCIA_MEMBER_TEST"] = url
            build.OUT = tmp / "www"
            build.build()
            (tmp / "www/t.html").write_text('<meta charset="utf-8"><pre id="out"></pre><iframe id="f" width="1100" height="900"></iframe><script src="/t.js"></script>', encoding="utf-8")
            (tmp / "www/t.js").write_text(DRIVER, encoding="utf-8")
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            chrome = subprocess.Popen([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp / 'p'}",
                                       "--remote-debugging-port=0", url + "/t.html"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            DONE.wait(50)
            chrome.kill()
            chrome.wait(10)
            text = RESULT[0] if RESULT else "결과 없음"
            print(text)
            self.assertTrue(text.endswith("끝"), text)
            for need in ("승인 전 정관 403", "회원사 현황 안 보임, 서버 403, 목록 403, 임원 403", "원본과 같음", "임원 403, 태그 실행 0건", "회수 뒤 정관 403, 현황 403"):
                self.assertIn(need, text)
        finally:
            srv.shutdown()
            os.environ.pop("KCIA_MEMBER_TEST", None)
            build.OUT = old
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
