"""실제 Firebase 서버가 로그인하지 않은 접근을 막는지 확인한다.   python tests/check_live_rules.py"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
m = json.loads((Path(__file__).resolve().parent.parent / "content/site.json").read_text(encoding="utf-8")).get("member") or {}
if not m.get("project_id"):
    sys.exit("content/site.json 의 member 에 프로젝트 ID가 없습니다.")
base = f"https://firestore.googleapis.com/v1/projects/{m['project_id']}/databases/(default)/documents/"
bad = 0
for method, path in [("GET", p) for p in ("members", "admins", "library", "library/bylaws", "library/members", "library/certified",
                                          "library/officers", "library/bylaws/parts")] + [("PATCH", "library/bylaws"), ("PATCH", "admins/test"), ("PATCH", "members/test")] + [(m_, p) for p in ("trainees/test", "exams/test", "results/test", "course/key") for m_ in ("GET", "PATCH")] + [("GET", "certificates"), ("PATCH", "certificates/test")]:
    req = urllib.request.Request(base + path, method=method, headers={"Content-Type": "application/json"},
                                 data=b'{"fields":{}}' if method == "PATCH" else None)
    try:
        code, body = urllib.request.urlopen(req, timeout=15).status, ""
    except urllib.error.HTTPError as e:
        code, body = e.code, e.read().decode("utf-8", "replace")
    # 데이터베이스를 만들기 전에도 403이 나오므로, 규칙이 막은 응답인지 문구까지 본다.
    ok = code == 403 and "Missing or insufficient permissions" in body
    bad += not ok
    print("막힘" if ok else "위험", code, method, path)
sys.exit("데이터베이스와 규칙 게시 상태를 확인해야 합니다." if bad else 0)
