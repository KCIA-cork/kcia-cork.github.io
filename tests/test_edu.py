"""온라인 포설교육 화면 점검. test_member 의 가짜 서버로 크롬에서 끝까지 눌러 본다.   python tests/test_edu.py
눌러 보며 확인하려면: python tests/test_edu.py demo"""
import functools
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_member import Api, CHROME, DB, DONE, RESULT, USERS, build  # noqa: E402

DRIVER = r"""
const log = [], f = document.getElementById('f');
const wait = ms => new Promise(r => setTimeout(r, ms));
const D = () => f.contentDocument, text = () => D().getElementById('member-view').textContent, note = () => D().getElementById('member-msg').textContent;
async function until(fn, what) { for (let i = 0; i < 100; i++) { try { if (fn()) return; } catch (e) {} await wait(30); } throw new Error('기다림 끝: ' + what + ' / ' + note() + ' / ' + text().slice(0, 300)); }
const btn = (t, root) => [...(root || D()).querySelectorAll('button')].find(b => b.textContent === t);
const inputs = q => [...D().querySelectorAll('#member-view ' + q)];
async function open(u) { f.src = (u || '/edu/') + '?' + Math.random(); await wait(60); await until(() => D().readyState === 'complete' && D().getElementById('member-view').children.length > 0, '화면 열기'); }
const api = (a, b) => fetch('/v1/accounts:' + a, { method: 'POST', body: JSON.stringify(b) });
const me = () => JSON.parse(f.contentWindow.sessionStorage.getItem('kcia-member'));
const direct = async (method, p, fields) => (await fetch('/v1/projects/demo/databases/(default)/documents/' + p, { method, headers: { Authorization: 'Bearer ' + me().id }, body: fields ? JSON.stringify({ fields }) : undefined })).status;
async function join(mail) { btn('처음 이용하기').click(); await until(() => btn('확인 메일 받기'), '가입'); inputs('input[type=email]')[0].value = mail; inputs('input[type=password]')[0].value = 'password-10'; inputs('input[type=checkbox]')[0].checked = true; btn('확인 메일 받기').click(); await until(() => note().includes('확인 메일을 보냈습니다'), '메일'); await api('testVerify', { email: mail }); }
async function login(mail) { await until(() => btn('로그인'), '로그인 화면'); inputs('input[type=email]')[0].value = mail; inputs('input[type=password]')[0].value = 'password-10'; btn('로그인').click(); }
async function logout() { btn('로그아웃').click(); await until(() => btn('로그인'), '로그아웃'); }
async function apply(name) { await until(() => btn('교육 신청'), '신청 화면'); const t = inputs('input[type=text], input[type=tel]'); t[0].value = name; t[1].value = '<i>시험상사</i>'; t[2].value = '010-0000-0000'; const c = inputs('input[type=checkbox]')[0]; if (!c || !c.required) throw new Error('신청 화면에 동의 칸이 없습니다'); c.checked = true; btn('교육 신청').click(); }
async function lessons() { for (let i = 0; i < 7; i++) { await until(() => btn('이 차시를 마쳤습니다') && text().includes((i) + ' / 7'), '차시 ' + i); btn('이 차시를 마쳤습니다').click(); } await until(() => btn('답안 제출'), '시험'); }
function choose(n) { inputs('fieldset').forEach(q => { q.querySelector('input[value="' + n + '"]').checked = true; }); }
const row = name => [...D().querySelectorAll('fieldset.person')].find(x => x.textContent.includes(name));
const S = v => ({ stringValue: v });
(async () => {
  try {
    await open(); await join('one@test'); await login('one@test'); await apply('홍길동');
    await until(() => btn('이 차시를 마쳤습니다'), '1차시'); const uid = me().uid;
    log.push('차시 건너뛰기 ' + await direct('PATCH', 'trainees/' + uid + '?updateMask.fieldPaths=done', { done: { arrayValue: { values: ['cause','material','base','primer','lower','upper','finish'].map(S) } } }));
    log.push('수강 전 시험 ' + await direct('PATCH', 'exams/' + uid, { answers: { arrayValue: { values: [] } } }));
    await lessons(); choose(0); btn('답안 제출').click(); await until(() => text().includes('채점을 기다리고'), '제출');
    log.push('정답 읽기 ' + await direct('GET', 'course/key') + ', 점수 쓰기 ' + await direct('PATCH', 'results/' + uid, { passed: { booleanValue: true } }) + ', 수료증 쓰기 ' + await direct('PATCH', 'certificates/KCIA-2027-AAAAAAAA', { name: S('x') }) + ', 답안 고치기 ' + await direct('PATCH', 'exams/' + uid, { answers: { arrayValue: { values: [] } } }) + ', 남의 목록 ' + await direct('GET', 'trainees'));
    log.push('채점 전 답안 지우기 ' + await direct('DELETE', 'exams/' + uid));
    await logout();
    await join('three@test'); await login('three@test'); await apply('박세번'); await lessons(); choose(0); btn('답안 제출').click(); await until(() => text().includes('채점을 기다리고'), '제출3');
    const u3 = me().uid; await direct('DELETE', 'trainees/' + u3);
    log.push('답안 뒤 이름 바꿔 다시 신청 ' + await direct('PATCH', 'trainees/' + u3, { name: S('다른이름'), company: S('x'), phone: S('1'), email: S('three@test'), done: { arrayValue: {} } })); await logout();
    await join('two@test'); await login('two@test'); await apply('이영희'); await lessons(); choose(1); btn('답안 제출').click(); await until(() => text().includes('채점을 기다리고'), '제출2'); await logout();
    await join('admin@test'); await api('testAdmin', { email: 'admin@test' }); await login('admin@test'); await until(() => btn('정답 저장'), '관리자');
    log.push(text().includes('정답을 먼저 저장') ? '정답 없으면 채점 불가' : '정답 없이 채점됨');
    inputs('form.key select').forEach(s => { s.value = '0'; }); inputs('form.key input[type=number]')[0].value = '8'; btn('정답 저장').click(); await until(() => note().includes('정답을 저장'), '정답');
    btn('합격 승인', row('홍길동')).click(); await until(() => note().includes('합격 처리'), '승인');
    btn('불합격 처리', row('이영희')).click(); await until(() => note().includes('불합격으로'), '불합격'); await logout();
    await login('one@test'); await until(() => text().includes('수료증'), '수료증');
    const no = (text().match(/KCIA-\d{4}-[A-Z2-9]{8}/) || [])[0]; log.push(no ? '수료증 번호 발급' : '번호 없음');
    log.push('합격 뒤 답안 지우기 ' + await direct('DELETE', 'exams/' + uid) + ', 태그 실행 ' + D().querySelectorAll('#member-view i').length + '건'); await logout();
    await login('two@test'); await until(() => text().includes('합격 기준에 이르지 못했습니다'), '불합격 화면'); await logout();
    await login('admin@test'); await until(() => row('이영희'), '관리자2'); btn('다시 응시 허용', row('이영희')).click(); await until(() => note().includes('다시 응시할 수'), '재응시'); await logout();
    await login('two@test'); await until(() => btn('답안 제출'), '재응시 화면'); log.push('다시 응시 가능'); await logout();
    await join('four@test'); await login('four@test'); await apply('홍길동'); await lessons(); choose(0); btn('답안 제출').click(); await until(() => text().includes('채점을 기다리고'), '제출4'); await logout();
    await login('admin@test'); await until(() => btn('합격 승인'), '관리자4');
    log.push([...D().querySelectorAll('fieldset.person')].some(x => x.textContent.includes('이전 기록')) ? '같은 사람 경고' : '경고 없음');
    await direct('PATCH', 'course/key?updateMask.fieldPaths=version', { version: S('old') }); await logout();
    await login('admin@test'); await until(() => btn('정답 저장'), '관리자5');
    log.push(text().includes('정답을 먼저 저장') && !btn('합격 승인') ? '문항이 바뀌면 채점 불가' : '예전 정답으로 채점됨'); await logout();
    await open('/edu/verify/'); inputs('input')[0].value = no.toLowerCase(); btn('확인하기').click(); await until(() => text().includes('확인된 수료증'), '진위');
    log.push('진위 확인 ' + (text().includes('홍*동') && !text().includes('홍길동') ? '이름 가림' : '이름 노출'));
    inputs('input')[0].value = 'KCIA-2027-ZZZZZZZZ'; btn('확인하기').click(); await until(() => text().includes('찾을 수 없습니다'), '없는 번호');
    inputs('input')[0].value = '../course/key'; btn('확인하기').click(); await until(() => note().includes('번호 형식'), '형식'); log.push('잘못된 번호 거부');
    log.push('끝');
  } catch (e) { log.push('실패: ' + e.message); }
  api('testDone', { text: log.join('\n') });
})();
"""


def serve(out, port=0):
    srv = ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Api, directory=str(out)))
    os.environ["KCIA_MEMBER_TEST"] = f"http://127.0.0.1:{srv.server_port}"
    build.OUT = out
    build.build()
    return srv


def demo():
    """가짜 서버로 교육 화면을 눌러 보는 시연. 실제 계정과 개인정보를 쓰지 않는다."""
    for uid, mail in (("d1", "learner@test"), ("d2", "admin@test")):
        USERS[uid] = {"email": mail, "pw": "demo-pass-10", "verified": True}
    DB["admins/d2"] = {}
    srv = serve(Path(tempfile.mkdtemp()) / "www", int(sys.argv[2]) if len(sys.argv) > 2 else 8124)
    print(f"시연: http://127.0.0.1:{srv.server_port}/edu/  (learner@test, admin@test / demo-pass-10)", flush=True)
    srv.serve_forever()


@unittest.skipUnless(CHROME, "크롬이 없습니다")
class Edu(unittest.TestCase):
    def test_whole_course(self):
        tmp = Path(tempfile.mkdtemp())
        old = build.OUT
        USERS.clear(), DB.clear(), RESULT.clear(), DONE.clear()
        srv = None
        try:
            srv = serve(tmp / "www")
            (tmp / "www/t.html").write_text('<meta charset="utf-8"><iframe id="f" width="1100" height="900"></iframe><script src="/t.js"></script>', encoding="utf-8")
            (tmp / "www/t.js").write_text(DRIVER, encoding="utf-8")
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            chrome = subprocess.Popen([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp / 'p'}",
                                       "--remote-debugging-port=0", os.environ["KCIA_MEMBER_TEST"] + "/t.html"],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            DONE.wait(90)
            chrome.kill()
            chrome.wait(10)
            text = RESULT[0] if RESULT else "결과 없음"
            print(text)
            self.assertTrue(text.endswith("끝"), text)
            for need in ("차시 건너뛰기 403", "수강 전 시험 403", "정답 읽기 403, 점수 쓰기 403, 수료증 쓰기 403, 답안 고치기 403, 남의 목록 403",
                         "정답 없으면 채점 불가", "채점 전 답안 지우기 403", "답안 뒤 이름 바꿔 다시 신청 403", "같은 사람 경고", "문항이 바뀌면 채점 불가", "수료증 번호 발급", "합격 뒤 답안 지우기 403, 태그 실행 0건", "다시 응시 가능", "이름 가림", "잘못된 번호 거부"):
                self.assertIn(need, text)
        finally:
            if srv:
                srv.shutdown()
            os.environ.pop("KCIA_MEMBER_TEST", None)
            build.OUT = old
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    demo() if sys.argv[1:2] == ["demo"] else unittest.main()
