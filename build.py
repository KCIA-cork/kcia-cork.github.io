"""한국코르크산업협회 홈페이지 생성기.

content/ 의 글과 static/ 의 파일을 읽어 완성된 홈페이지를 만든다.
파이썬 기본 기능만 쓰므로 따로 설치할 것이 없다.   사용법: python build.py
"""
import hashlib
import html
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parent
# 협회 PC에서는 OneDrive가 결과 폴더를 잠그므로 임시 폴더에 만든다
OUT = ROOT / "_site" if os.environ.get("GITHUB_ACTIONS") else Path(tempfile.gettempdir()) / "kcia-homepage-preview"
esc = lambda s: html.escape(str(s if s is not None else ""), quote=True)

NAV = [
    ("협회 소개", [("인사말", "/about/greeting/"), ("주요 사업", "/about/business/"), ("연혁", "/about/history/"),
                ("조직도", "/about/organization/"), ("오시는 길", "/about/location/")]),
    ("정책·협력", "/work/policy/"),
    ("조사·자료", [("조사·연구 사업", "/work/research/"), ("산업동향", "/trends/"), ("자료실", "/resources/")]),
    ("교육", "/work/education/"),
    ("회원", [("회원 지원", "/work/members/"), ("회원 가입 안내", "/members/join/"), ("증명서·확인서 발급 안내", "/members/documents/")]),
    ("홍보·행사", [("전시·홍보 사업", "/work/promotion/"), ("공지사항", "/notice/")]),
    ("표준·인증", [("표준·인증 사업", "/work/standard/"), ("인증 신청 안내", "/certification/"), ("인증심사기준·규정 공고", "/certification/rules/")]),
    ("산업진흥", "/work/industry/"),
    ("지속가능경영", [("지속가능경영 사업", "/work/sustainability/"), ("코르크 이야기", "/cork/")]),
]
BOARDS = {"notice": "공지사항", "trends": "산업동향", "resources": "자료실"}
# 예전 홈페이지(10page) 주소 → 새 주소
OLD_PAGES = {"ab01": "/about/greeting/", "ab02": "/about/business/", "ab03": "/about/history/",
             "ab04": "/about/organization/", "ab05": "/about/location/", "rg00": "/members/join/",
             "rg01": "/members/join/", "me01": "/about/organization/"}


# 회원 로그인(Firebase) 주소. 시험할 때만 KCIA_MEMBER_TEST 로 바꾼다
SERVERS = {"auth": "https://identitytoolkit.googleapis.com", "token": "https://securetoken.googleapis.com",
           "store": "https://firestore.googleapis.com"}
WARNINGS = []


def warn(msg):
    WARNINGS.append(msg)
    print(f"::warning::{msg}" if os.environ.get("GITHUB_ACTIONS") else f"주의: {msg}")


# ---------- 글 읽기 ----------
def read_entry(path):
    """맨 앞의 JSON 머리말과 그 아래 본문을 나눈다."""
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").lstrip()
    if not text.startswith("{"):
        raise ValueError(f"{path.name}: 머리말({{ ... }})이 없습니다")
    meta, end = json.JSONDecoder().raw_decode(text)
    return meta, text[end:].strip()


def load_posts(board):
    posts = []
    for p in (ROOT / "content" / board).glob("*.md"):
        # 글 하나가 잘못돼도 나머지 홈페이지는 그대로 만든다
        try:
            meta, body = read_entry(p)
            if meta.get("draft"):
                continue
            if not meta.get("title"):
                raise ValueError("제목이 없습니다")
            d = datetime.fromisoformat(str(meta["date"])[:10]).date()
        except (ValueError, KeyError) as e:
            warn(f"글을 건너뛰었습니다 {board}/{p.name}: {e!r}")
            continue
        posts.append({**meta, "date": d, "body": body, "slug": p.stem, "board": board,
                      "url": f"/{board}/{quote(p.stem)}/"})
    return sorted(posts, key=lambda x: (bool(x.get("pinned")), x["date"], x["slug"]), reverse=True)


# ---------- 마크다운 ----------
URL = r"(&lt;.+?&gt;|(?:[^()\s]|\([^()\s]*\))+)"


def safe_url(u):
    u = html.unescape(u).strip().strip("<>").replace(" ", "%20")
    if u.lower().startswith("www."):
        u = "https://" + u
    try:
        ok = u.startswith(("/", "#")) or urlsplit(u).scheme.lower() in ("http", "https", "mailto", "tel")
    except ValueError:
        ok = False
    if not ok:
        warn(f"잘못된 링크 주소라 연결하지 않았습니다: {u}")
    return esc(u) if ok else "#"


def inline(s):
    keep = []

    def stash(h):
        keep.append(h)
        return f"\x00{len(keep) - 1}\x00"

    def link(m):
        u = safe_url(m[2])
        ext = ' target="_blank" rel="noopener"' if u.startswith("http") else ""
        return stash(f'<a href="{u}"{ext}>') + m[1] + stash("</a>")

    s = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|<>~])", lambda m: stash(esc(m[1])), s)
    s = esc(s)
    s = re.sub(r"`([^`]+)`", lambda m: stash(f"<code>{m[1]}</code>"), s)
    s = re.sub(r"!\[([^\]]*)\]\(" + URL + r"(?:\s+&quot;.*?&quot;)?\)",
               lambda m: stash(f'<img src="{safe_url(m[2])}" alt="{m[1]}" loading="lazy">'), s)
    s = re.sub(r"\[([^\]]+)\]\(" + URL + r"(?:\s+&quot;.*?&quot;)?\)", link, s)
    s = re.sub(r"&lt;(https?://[^\s&]+(?:&amp;[^\s&]+)*)&gt;", r"\1", s)
    s = re.sub(r"https?://(?:(?!&(?:quot|gt|lt|#x27);)[\w\-./?%&=#:;~+@!$*,])+(?<![.,;:!?])",
               lambda m: stash(f'<a href="{m[0]}" target="_blank" rel="noopener">{m[0]}</a>'), s, flags=re.A)
    s = re.sub(r"(?<![\w.@])[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
               lambda m: stash(f'<a href="mailto:{m[0]}">{m[0]}</a>'), s, flags=re.A)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![A-Za-z0-9])([*_])(?!\s)(.+?)(?<!\s)\1(?![A-Za-z0-9])", r"<em>\2</em>", s)
    while "\x00" in s:
        s = re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m[1])], s)
    return link_phones(s)


PHONE = re.compile(r"(?<![\w-])(?:\+82-\d{1,2}|0\d{1,2})-\d{3,4}-\d{4}(?![\w-])", re.A)


def link_phones(s):
    """본문의 전화번호를 전화 링크로 바꾼다. 이미 링크·코드·태그 안이거나 팩스 번호면 그대로 둔다."""
    def tel(m):
        if re.search(r"(팩스|fax)[^0-9]{0,6}$", m.string[:m.start()], re.I):
            return m[0]
        return f'<a href="tel:{m[0]}">{m[0]}</a>'

    parts = re.split(r"(<a\b[^>]*>.*?</a>|<code>.*?</code>|<[^>]+>)", s, flags=re.S)
    parts[::2] = [PHONE.sub(tel, t) for t in parts[::2]]
    return "".join(parts)


LIST = re.compile(r"^(\s*)([-*+]|\d{1,2}[.)])\s+(.*)$")
BLOCK = re.compile(r"^(#{1,6}\s|>|\s*([-*+]|\d{1,2}[.)])\s+|\||(-{3,}|\*{3,})\s*$)")


def render_list(lines):
    """들여쓰기로 한 단계 이상 중첩된 목록을 만든다."""
    first = LIST.match(lines[0])
    base, tag = len(first[1]), "ol" if first[2][0].isdigit() else "ul"
    items = []
    for ln in lines:
        m = LIST.match(ln)
        if m and len(m[1]) <= base:
            items.append([m[3], []])
        elif m or items[-1][1]:
            items[-1][1].append(ln)
        else:
            items[-1][0] += " " + ln.strip()
    start = re.match(r"\d+", first[2])
    attr = f' start="{start[0]}"' if start and start[0] != "1" else ""
    return f"<{tag}{attr}>" + "".join(
        f"<li>{inline(t)}{render_list(sub) if sub else ''}</li>" for t, sub in items) + f"</{tag}>"


def markdown(text):
    lines, out, i = text.replace("\r\n", "\n").split("\n"), [], 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
        elif m := re.match(r"^(#{1,6})\s+(.*?)\s*#*$", ln):
            n = min(max(len(m[1]), 2), 4)      # h1 은 페이지 제목에만 쓴다
            out.append(f"<h{n}>{inline(m[2])}</h{n}>")
            i += 1
        elif re.match(r"^(-{3,}|\*{3,})\s*$", ln):
            out.append("<hr>")
            i += 1
        elif ln.startswith(">"):
            q = []
            while i < len(lines) and lines[i].startswith(">"):
                q.append(re.sub(r"^>\s?", "", lines[i]))
                i += 1
            out.append(f"<blockquote>{markdown(chr(10).join(q))}</blockquote>")
        elif ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|?\s*$", lines[i + 1]):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            # 3열 이상은 휴대폰에서 행을 세로로 쌓으므로 칸마다 이름을 붙인다
            short = len(rows[0]) == 3 and all(len(c) <= 20 for r in rows for c in r)
            wide = len(rows[0]) > 2 and not short
            role = lambda r: f' role="{r}"' if wide else ""
            names = [re.sub(r"<[^>]+>", "", inline(c)) for c in rows[0]]
            label = lambda n: f' data-label="{names[n] if n < len(names) else ""}"' if wide else ""
            head = "".join(f'<th scope="col"{role("columnheader")}>{inline(c)}</th>' for c in rows[0])
            body = "".join(f'<tr{role("row")}>' + "".join(f'<td{label(n)}{role("cell")}>{inline(c)}</td>' for n, c in enumerate(r))
                           + "</tr>" for r in rows[2:])
            out.append(f'<div class="table" tabindex="0" role="region" aria-label="표">'
                       f'<table class="{"stack" if wide else "cols3" if short else "cols2"}"{role("table")}>'
                       f'<thead{role("rowgroup")}><tr{role("row")}>{head}</tr></thead>'
                       f'<tbody{role("rowgroup")}>{body}</tbody></table></div>')
        elif LIST.match(ln):
            ordered, block = LIST.match(ln)[2][0].isdigit(), []
            while i < len(lines):
                cur, m = lines[i], LIST.match(lines[i])
                if not cur.strip():
                    nxt = LIST.match(lines[i + 1]) if i + 1 < len(lines) else None
                    if not nxt or (not nxt[1] and nxt[2][0].isdigit() != ordered):
                        break
                elif m and not m[1] and m[2][0].isdigit() != ordered:
                    break
                elif not m and not cur.startswith(" "):
                    break
                else:
                    block.append(cur)
                i += 1
            out.append(render_list(block))
        else:
            para = [ln]
            i += 1
            while i < len(lines) and lines[i].strip() and not BLOCK.match(lines[i]):
                para.append(lines[i])
                i += 1
            # 관리자 화면에서 줄을 바꾸면 화면에서도 줄이 바뀐다
            out.append("<p>" + "<br>".join(inline(p.rstrip(" \\").strip()) for p in para) + "</p>")
    return "\n".join(out)


# ---------- 화면 틀 ----------
def menu(url):
    out = []
    for name, target in NAV:
        if isinstance(target, str):
            cur = ' aria-current="page"' if url == target else ""
            out.append(f'<li><a class="top" href="{target}"{cur}>{name}</a></li>')
        else:
            here = " here" if any(url.startswith(u) for _, u in target) else ""
            sub = "".join(f'<li><a href="{u}"{" aria-current=page" if url == u else ""}>{n}</a></li>' for n, u in target)
            out.append(f'<li class="has-sub"><button class="top{here}" type="button" aria-expanded="false">{name}</button>'
                       f"<ul>{sub}</ul></li>")
    return "".join(out)


def sized(main):
    """사진이 늦게 떠도 글이 밀리지 않도록 가로·세로 크기를 넣는다."""
    from imgsize import size

    def add(m):
        tag = m[0]
        src = re.search(r' src="(/[^"]+)"', tag)
        if not src or " width=" in tag:
            return tag
        try:
            w, h = size(ROOT / "static" / unquote(html.unescape(src[1])).lstrip("/"))
        except (OSError, ValueError):
            return tag
        return f'<img width="{w}" height="{h}"{tag[4:]}'

    return re.sub(r"<img\b[^>]*>", add, main)


def contents(body):
    """h2 에 이름표를 붙이고 (이름표, 제목) 목록을 돌려준다."""
    found = []

    def add(m):
        text = html.unescape(re.sub(r"<[^>]+>", "", m[1])).strip()
        base = re.sub(r"[^\w]+", "-", text).strip("-") or "part"
        key, n = base, 2
        while any(k == key for k, _ in found):
            key, n = f"{base}-{n}", n + 1
        found.append((key, text))
        return f'<h2 id="{key}">{m[1]}</h2>'

    return re.sub(r"<h2>(.*?)</h2>", add, body, flags=re.S), found


def frame(url, body, cls="", lang="ko", toc=True):
    """하위 페이지 본문. 왼쪽에 같은 묶음 메뉴와 목차를 둔다."""
    group, items = next(((n, t) for n, t in NAV if not isinstance(t, str) and any(url.startswith(u) for _, u in t)), ("", []))
    side = ""
    if items:
        exact = any(url == u for _, u in items)
        links = "".join(
            f'<li><a href="{u}"{" aria-current=page" if url == u else " class=here" if not exact and url.startswith(u) else ""}>{n}</a></li>'
            for n, u in items)
        side = f'<nav class="side-menu" aria-label="{group} 메뉴"><p>{group}</p><ul>{links}</ul></nav>'
    if toc:
        marked, found = contents(body)
        if len(found) >= 3:
            body = marked
            label = "On this page" if lang == "en" else "이 페이지 내용"
            side += (f'<details class="toc" open><summary>{label}</summary><ul>'
                     + "".join(f'<li><a href="#{k}">{esc(t)}</a></li>' for k, t in found) + "</ul></details>")
    cls = f"prose {cls}".strip()
    if not side:
        return f'<div class="wrap {cls}">{body}</div>'
    return f'<div class="wrap doc"><div class="side">{side}</div><article class="{cls}">{body}</article></div>'


def member_config(site):
    """site.json 의 member 에 프로젝트 정보가 모두 있을 때만 회원 로그인을 켠다."""
    test = os.environ.get("KCIA_MEMBER_TEST")
    if test:
        return {"project": "demo", "key": "test", **{k: test for k in SERVERS}}
    m = site.get("member") or {}
    pid, key = str(m.get("project_id") or "").strip(), str(m.get("api_key") or "").strip()
    if not pid and not key:
        return None
    if not re.fullmatch(r"[a-z][a-z0-9-]{4,29}", pid) or not re.fullmatch(r"[\w-]{30,60}", key):
        warn("회원 로그인을 켜지 않았습니다: 프로젝트 ID와 웹 API 키를 확인하세요")
        return None
    if "Firebase" not in (ROOT / "content/pages/privacy.md").read_text(encoding="utf-8"):
        warn("회원 로그인을 켜지 않았습니다: 개인정보처리방침을 먼저 member/privacy.md 내용으로 바꾸세요")
        return None
    return {"project": pid, "key": key, **SERVERS}


def edu_open(site, member):
    """온라인 교육은 site.json 의 edu.open 을 켜고 개인정보처리방침에 교육 항목을 넣은 뒤에만 만든다."""
    if not member:
        return False
    if os.environ.get("KCIA_MEMBER_TEST"):
        return True
    if not (site.get("edu") or {}).get("open"):
        return False
    if not str(site["edu"].get("keep_years") or "").isdigit():
        warn("온라인 교육을 켜지 않았습니다: 이수 기록 보유 기간(edu.keep_years)을 먼저 정해 주세요")
        return False
    if "교육 이수" not in (ROOT / "content/pages/privacy.md").read_text(encoding="utf-8"):
        warn("온라인 교육을 켜지 않았습니다: 개인정보처리방침에 member/privacy-edu.md 내용을 먼저 넣으세요")
        return False
    return True


def app_page(cfg, ident, title, lead, extra="", page=""):
    """로그인이 필요한 화면의 틀. member.js 와 edu.js 가 #member-view 안을 그린다."""
    data = "".join(f' data-{k}="{esc(v)}"' for k, v in cfg.items()) + (f' data-page="{page}"' if page else "")
    return (head(title, lead, "교육" if ident == "edu" else "회원")
            + f'<div class="wrap prose member" id="{ident}"{data}><p id="member-msg" class="notice hide" role="status"></p>'
            '<div id="member-view" class="member-view"><noscript><p>이 페이지는 자바스크립트를 켜야 이용할 수 있습니다.</p></noscript></div></div>'
            f'{extra}<script src="/kcia.js" defer></script><script src="/{ident}.js" defer></script>')


def member_page(cfg):
    return app_page(cfg, "member", "회원 전용 자료",
                    "정관은 승인된 회원이, 회원사 현황과 인증업체현황, 임원 명단은 권한을 받은 회원이 볼 수 있습니다.")


def edu_pages(cfg):
    course = (ROOT / "content/course/course.json").read_text(encoding="utf-8")
    course = json.loads(course)
    # 문항이 바뀌면 예전 정답표와 답안으로 채점하지 않도록 판 번호를 붙인다
    course["version"] = hashlib.sha256(json.dumps(course["questions"], ensure_ascii=False).encode()).hexdigest()[:12]
    course = json.dumps(course, ensure_ascii=False).replace("<", chr(92) + "u003c")
    cfg = {k: v for k, v in cfg.items() if k != "edu"}   # keep 은 동의 문구에 쓴다
    return (("/edu/", "온라인 포설교육", "현장포설 관리자 교육을 듣고 시험을 본 뒤, 사무국 확인을 거쳐 수료증을 받습니다.",
             app_page(cfg, "edu", "온라인 포설교육", "차시를 차례로 마치면 시험을 볼 수 있습니다.",
                      f'<script type="application/json" id="course">{course}</script>')),
            ("/edu/verify/", "수료증 번호 확인", "협회가 발급한 교육 수료증의 번호가 맞는지 확인합니다.",
             app_page(cfg, "edu", "수료증 번호 확인", "수료증에 적힌 번호를 입력해 주세요.", page="verify")))


def layout(site, url, title, desc, main, lang="ko", image=None, noindex=False, connect=""):
    name = site["name"]
    full = f"{name}" if url == "/" else f"{title} | {name}"
    base = site["url"].rstrip("/")
    org = {"@context": "https://schema.org", "@type": "Organization", "name": name,
           "legalName": f"사단법인 {name}", "alternateName": ["KCIA", site["name_en"]], "url": base + "/",
           "logo": base + "/images/logo.png", "email": site["email"], "telephone": "+82-" + site["phone"].lstrip("0"),
           "address": {"@type": "PostalAddress", "addressCountry": "KR", "streetAddress": site["address"]}}
    ld = f'<script type="application/ld+json">{json.dumps(org, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>' if url == "/" else ""
    bar = site.get("banner") or {}
    banner = ""
    if bar.get("show") and bar.get("text") and lang == "ko":
        t = esc(bar["text"])
        banner = f'<div class="banner">{f"""<a href="{safe_url(bar["link"])}">{t}</a>""" if bar.get("link") else t}</div>'
    robots = '<meta name="robots" content="noindex">' if noindex else f'<link rel="canonical" href="{base}{url}">'
    verify = f'<meta name="google-site-verification" content="{esc(site["google_verification"])}">' if site.get("google_verification") else ""
    en = lang == "en"
    theme = "heritage home" if url == "/" else "heritage"
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; img-src 'self' data:; script-src 'self'; connect-src 'self'{connect}; style-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'">
<title>{esc(full)}</title>
<meta name="description" content="{esc(desc)}">
{robots}{verify}
<meta property="og:type" content="website"><meta property="og:site_name" content="{esc(name)}">
<meta property="og:title" content="{esc(full)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{base}{url}"><meta property="og:image" content="{base}{image or '/images/og.jpg'}">
<link rel="icon" href="/images/favicon.png"><link rel="stylesheet" href="/site.css">
{ld}
</head>
<body class="{theme}">
<a class="skip" href="#main">{"Skip to content" if en else "본문 바로가기"}</a>
{banner}
<header class="site-header"><div class="wrap bar">
<a class="logo" href="/"><img class="logo-screen" src="/images/logo-white.png" width="{site['_logow'][0]}" height="{site['_logow'][1]}" alt="사단법인 한국코르크산업협회 Korea Cork Industry Association"><img class="logo-print" src="/images/logo.png" width="{site['_logo'][0]}" height="{site['_logo'][1]}" alt="사단법인 한국코르크산업협회 Korea Cork Industry Association"></a>
<button class="menu-btn" type="button" aria-expanded="false" aria-controls="menu">메뉴</button>
<nav id="menu" aria-label="주 메뉴"><ul class="menu">{menu(url)}<li><a class="top" href="/en/" lang="en"{' aria-current="page"' if en else ''}>English</a></li></ul></nav>
</div></header>
<main id="main" tabindex="-1">
{sized(main)}
</main>
<footer class="site-footer"><div class="wrap foot">
<img src="/images/logo-white.png" width="{site['_logow'][0]}" height="{site['_logow'][1]}" alt="사단법인 한국코르크산업협회" loading="lazy">
<address>{esc(site['address'])}<br><span>전화 <a href="tel:{esc(site['phone'])}">{esc(site['phone'])}</a></span> <span>팩스 {esc(site['fax'])}</span> <span>이메일 <a href="mailto:{esc(site['email'])}">{esc(site['email'])}</a></span><br>협회장 {esc(site['chair'])} · 사업자등록번호 {esc(site['biz_no'])}</address>
<p><a href="/privacy/">개인정보처리방침</a></p>
<p class="copy">© {esc(site['name_en'])}</p>
</div></footer>
<script src="/site.js" defer></script>
</body></html>
"""


def write(url, text):
    p = OUT / unquote(url).lstrip("/")
    if url.endswith("/"):
        p = p / "index.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def head(title, lead="", crumb="", extra=""):
    c = f'<p class="crumb">{crumb}</p>' if crumb else ""
    return f'<div class="page-head"><div class="wrap">{c}<h1>{esc(title)}</h1>{f"<p>{esc(lead)}</p>" if lead else ""}{extra}</div></div>'


def crumb_for(url):
    return next((n for n, t in NAV if not isinstance(t, str) and any(url.startswith(u) for _, u in t)), "")


def fdate(d):
    return f'<time datetime="{d.isoformat()}">{d.year}.{d.month:02}.{d.day:02}</time>'


def post_list(posts):
    if not posts:
        return '<p class="empty">등록된 글이 없습니다.</p>'
    return '<ul class="posts">' + "".join(
        f'<li><a href="{p["url"]}">{"<b class=pin>중요</b>" if p.get("pinned") else ""}{esc(p["title"])}</a>{fdate(p["date"])}</li>'
        for p in posts) + "</ul>"


def file_items(files, report=False):
    """첨부파일마다 (주소, 이름, 형식, 크기, 외부 주소 여부)를 돌려준다."""
    items = []
    for f in files or []:
        path = f.get("file") or ""
        if path.startswith(("http://", "https://")):
            items.append((safe_url(path), f.get("name") or path, "", "", True))
            continue
        local = ROOT / "static" / unquote(path).lstrip("/")
        if not local.is_file():
            if report:
                warn(f"첨부파일을 찾을 수 없어 뺐습니다: {path}")
            continue
        kb = max(1, round(local.stat().st_size / 1024))
        size = f"{kb / 1024:.1f}MB" if kb >= 1024 else f"{kb}KB"
        items.append((esc(quote(unquote(path))), f.get("name") or local.name, local.suffix[1:].upper(), size, False))
    return items


def file_attr(external):
    return ' target="_blank" rel="noopener"' if external else " download"


def files_html(files):
    rows = []
    for href, name, kind, size, external in file_items(files, report=True):
        if external:
            rows.append(f'<li><a href="{href}"{file_attr(True)}>{esc(name)}</a></li>')
        else:
            rows.append(f'<li><a href="{href}" download>{esc(name)}</a> <span>{kind} · {size}</span></li>')
    return f'<section class="files"><h2>내려받기</h2><ul>{"".join(rows)}</ul></section>' if rows else ""


# 본문에 이 문장이 있을 때만 제목 아래에도 보여 준다
OPEN_TO_ALL = "협회 회원인지와 업체 규모에 관계없이 신청할 수 있습니다."


def page_actions(site, stem, meta, body):
    """인증·가입 안내의 제목 아래 버튼."""
    if stem not in ("certification", "join"):
        return ""
    note = f"<p>{OPEN_TO_ALL}</p>" if stem == "certification" and OPEN_TO_ALL in body else ""
    files = file_items(meta.get("files"))
    buttons, more = "", ""
    if files:
        href, _, kind, _, external = files[0]
        buttons = f'<a class="btn" href="{href}"{file_attr(external)}>신청서 내려받기{f" ({kind})" if kind else ""}</a>'
        more = "".join(f'<a class="more" href="{h}"{file_attr(x)}>{esc(k or n)} 신청서 내려받기</a>' for h, n, k, _, x in files[1:])
    buttons += f'<a class="btn line" href="mailto:{esc(site["email"])}">이메일 보내기</a>'
    return f'{note}<div class="actions">{buttons}{more}</div>'


def resource_list(posts):
    if not posts:
        return post_list(posts)
    out = ""
    for p in posts:
        files = "".join(
            f'<li><span>{esc(name)}{f" ({kind} · {size})" if kind else ""}</span>'
            f'<a href="{href}"{file_attr(external)} aria-label="{esc(name)} 내려받기">내려받기</a></li>'
            for href, name, kind, size, external in file_items(p.get("files")))
        pin = "<b class=pin>중요</b>" if p.get("pinned") else ""
        out += (f'<li><h2><a href="{p["url"]}">{pin}{esc(p["title"])}</a></h2><p>{fdate(p["date"])}</p>'
                f'{f"<ul>{files}</ul>" if files else ""}</li>')
    return f'<ul class="res">{out}</ul>'


def home(site, posts):
    h = site["home"]
    links = "".join(f'<li><a href="{safe_url(l["url"])}" target="_blank" rel="noopener">{esc(l["name"])}</a></li>' for l in site["links"])
    files = ""
    for stem, label in (("join", "입회신청서"), ("certification", "인증 신청서")):
        meta, _ = read_entry(ROOT / f"content/pages/{stem}.md")
        for href, _, kind, _, external in file_items(meta.get("files"))[:1]:
            files += f'<a class="btn line" href="{href}"{file_attr(external)}>{label} 내려받기{f" ({kind})" if kind else ""}</a>'
    paths = "".join(
        f'<li><a href="{u}"><b>{esc(t)}</b><span>{esc(d)}</span><em>{m}</em></a></li>' for u, t, d, m in (
            ("/certification/", "발주처·설계 담당자", "놀이터 코르크 바닥의 단체표준과 인증 기준을 확인하세요.", "기준 확인하기"),
            ("/members/join/", "제조·시공·유통 업체", h["join_text"], "가입 방법 보기"),
            ("/work/education/", "현장포설 교육 대상자", "현장포설 관리자 교육의 내용과 준비 상황을 안내합니다.", "교육 안내 보기")))
    story = "".join(
        f'<li><figure><img src="/images/{img}" alt="{alt}" loading="lazy">{f"<figcaption>{cap}</figcaption>" if cap else ""}</figure>'
        f'<p class="step">{step}</p><h3>{title}</h3><p>{text}</p></li>' for img, alt, cap, step, title, text in (
            ("story-harvest.jpg", "껍질을 벗겨 낸 코르크참나무와 주변 숲 (모로코 현장)", "", "수확", "나무는 베지 않고 껍질만",
             "코르크는 코르크참나무와 굴참나무의 껍질에서 얻습니다. 껍질을 거둔 뒤 약 9~10년이 지나면 비슷한 두께로 다시 자랍니다."),
            ("story-stock.jpg", "야적장에 쌓아 둔 수확한 코르크 껍질", "", "원료", "거둔 껍질을 한곳에",
             "수확한 껍질은 야적장에 모아 쌓아 둡니다. 이 껍질이 코르크 제품의 원료가 됩니다."),
            ("story-lay.jpg", "교육 실습에서 코르크 알갱이 바닥재를 펴 바르는 모습", "교육 실습 장면", "시공", "바닥에 펴 바르는 실습",
             "코르크 알갱이 바닥재는 바닥에 펴 발라 시공합니다. 사진은 시공 방법을 익히는 교육 실습 장면입니다.")))
    biz = "".join(
        f'<li><a href="/work/{x["slug"]}/"><h3>{esc(x["title"])}</h3><p>{esc(x["lead"])}</p></a></li>' for x in areas())
    lessons = "".join(f"<li>{t}</li>" for t in ("하자 원인", "재료 확인", "바탕 처리", "프라이머", "하부층", "상부층", "마감·안전"))
    return f"""<section class="hero">
<div class="wrap"><div class="hero-text"><h1>{esc(h['title']).replace(chr(10), '<br>')}</h1><p class="lead">{esc(h['lead'])}</p>
<p class="actions"><a class="btn" href="/certification/">단체표준인증 안내</a><a class="btn line" href="/members/join/">회원 가입 안내</a></p></div>
<div class="photo-frame"><img src="/images/play.jpg" width="1498" height="849" alt="물결 무늬 코르크 바닥 위에 미끄럼틀이 놓인 어린이 놀이터" fetchpriority="high"></div></div>
</section>
<nav class="wrap paths" aria-label="방문자별 바로가기"><ul>{paths}</ul></nav>
<section class="wrap block layers"><div><h2>아이들 놀이터의 코르크 바닥은 두 층입니다</h2>
<p>협회와 한국경관포장공업협동조합이 함께 만든 단체표준 SPS-F-KSPIC-006-7621:2024가 층의 두께와 품질을 정합니다.</p>
<p><a class="more" href="/certification/">품질 기준과 인증 안내 보기</a></p></div>
<ol class="stackup" aria-label="위에서 아래로 본 바닥 구조">
<li class="top-layer"><b>상층</b><span>코팅한 코르크 알갱이, 두께 15mm 이상</span></li>
<li class="base-layer"><b>하층</b><span>굵은 코르크 알갱이, 두께 50mm 이상</span></li>
<li class="primer"><b>프라이머</b><span>바닥과 코르크를 붙입니다</span></li>
<li class="concrete"><b>콘크리트</b><span>깨끗하고 마른 바탕</span></li></ol></section>
<div class="tint"><section class="wrap block areas"><h2>협회가 하는 일</h2><ul>{biz}</ul></section></div>
<section class="training"><div class="wrap">
<div><h2>현장포설 교육</h2><p>인증심사기준은 현장포설 관리자의 교육 이수를 필수로 정합니다. {"온라인으로 들을 수 있습니다." if site.get("edu_open") else "온라인 교육을 준비하고 있습니다."}</p>
<p class="actions"><a class="btn" href="/work/education/">교육 안내 보기</a></p></div>
<ol>{lessons}</ol></div></section>
<section class="wrap block news home-news">
<div><h2>공지사항</h2>{post_list(posts['notice'][:4])}<p><a class="more" href="/notice/">공지사항 전체 보기</a></p></div>
<div><h2>산업동향</h2>{post_list(posts['trends'][:4])}<p><a class="more" href="/trends/">산업동향 전체 보기</a></p></div>
</section>
<div class="tint"><section class="wrap block story"><h2>코르크는 나무껍질에서 시작합니다</h2><ol>{story}</ol></section></div>
<section class="tint contact"><div class="wrap">
<div><h2>문의하기</h2><p>전화 <a href="tel:{esc(site['phone'])}">{esc(site['phone'])}</a><br>이메일 <a href="mailto:{esc(site['email'])}">{esc(site['email'])}</a></p></div>
<p class="actions">{files}</p>
</div></section>
<nav class="wrap related" aria-label="관련 기관"><h2>관련 기관</h2><ul>{links}</ul></nav>"""


def history(site):
    data = json.loads((ROOT / "content/history.json").read_text(encoding="utf-8"))["years"]
    out = ""
    for y in sorted(data, key=lambda y: -int(y["year"])):
        li = "".join(f"<li><b>{int(e['month'])}월</b><span>{esc(e['text'])}</span></li>" for e in y["events"])
        out += f'<section><h2>{esc(y["year"])}</h2><ul>{li}</ul></section>'
    return f'<div class="history">{out}</div>'


def orgchart(site):
    return """<div class="org" role="group" aria-label="협회 조직도">
<p class="o1">협회장</p><div class="o2"><p>전무이사</p><ul><li>단체표준심사위원회</li><li>인증위원회</li><li>공평성위원회</li></ul></div><ul class="o3"><li>인증팀</li><li>관리팀</li></ul></div>
<h2>위원회의 역할</h2><dl class="info roles"><dt>단체표준심사위원회</dt><dd>단체표준의 제정·개정·폐지와 적합 여부 확인을 심의·의결합니다.</dd>
<dt>인증위원회</dt><dd>인증의 승인·유지·정지·취소와 인증심사기준의 제정·개정을 심의·의결합니다.</dd>
<dt>공평성위원회</dt><dd>인증업무의 공평성 방침과 위험 예방에 관한 사항을 심의·의결합니다.</dd></dl>
<p>세 위원회의 구성과 역할은 <a href="/certification/rules/">단체표준 인증업무규정</a> 제5조, 제19조, 제20조에 따릅니다.</p>"""


def location(site):
    q = quote(re.split(r"[,，]", site["address"])[0])
    return f"""<dl class="info"><dt>주소</dt><dd>{esc(site['address'])}</dd><dt>전화</dt><dd><a href="tel:{esc(site['phone'])}">{esc(site['phone'])}</a></dd>
<dt>팩스</dt><dd>{esc(site['fax'])}</dd><dt>이메일</dt><dd><a href="mailto:{esc(site['email'])}">{esc(site['email'])}</a></dd></dl>
<p class="actions"><a class="btn" href="https://map.naver.com/p/search/{q}" target="_blank" rel="noopener">네이버 지도에서 보기</a><a class="more" href="https://map.kakao.com/?q={q}" target="_blank" rel="noopener">카카오맵에서 보기</a></p>"""


def areas():
    return json.loads((ROOT / "content/areas.json").read_text(encoding="utf-8"))["areas"]


def figure_flow():
    steps = ("신청", "서류 검토", "심사 통보", "공장심사", "제품심사", "인증 심의", "계약과 발급")
    li = "".join(f"<li>{t}</li>" for t in steps)
    return f'<h2>인증은 이렇게 진행됩니다</h2><ol class="flow">{li}</ol><p><a href="/certification/">단계별 설명과 제출 서류 보기</a></p>'


def figure_cycle():
    steps = (("껍질을 거둡니다", "나무는 베지 않습니다."), ("원료가 됩니다", "거둔 껍질로 코르크 제품을 만듭니다."),
             ("껍질이 다시 자랍니다", "약 9~10년이면 비슷한 두께가 됩니다."), ("다시 거둡니다", "같은 나무에서 이어 갑니다."))
    li = "".join(f"<li><b>{t}</b><span>{d}</span></li>" for t, d in steps)
    return f'<h2>한 나무에서 되풀이되는 수확</h2><ol class="cycle">{li}</ol><p>네 번째 단계 다음에는 다시 두 번째 단계로 이어집니다.</p>'


FIGURES = {"flow": figure_flow, "cycle": figure_cycle}


def area_page(site, a, edu=False):
    def mail(subject):
        body = "".join(f"{f}: \r\n" for f in a["ask"])
        return f'mailto:{esc(site["email"])}?subject={quote(subject)}&amp;body={quote(body)}'
    items = "".join(f'<li class="biz">{esc(i)}</li>' for i in a["items"])
    buttons = "".join(f'<a class="btn{" line" if n else ""}" href="{mail(subject)}">{esc(label)}</a>'
                      for n, (label, subject) in enumerate(a["actions"]))
    body = (f'<h2>하는 일</h2><p>정관 제4조 {esc(a["article"])}에 정한 사업입니다.</p><ul>{items}</ul>'
            + (FIGURES[a["figure"]]() if a.get("figure") else ""))
    if a["slug"] == "education" and edu:
        body += ('<h2>온라인 포설교육</h2><p>단체표준 현장포설 관리자 교육을 홈페이지에서 들을 수 있습니다.</p>'
                 '<p class="actions"><a class="btn" href="/edu/">교육 듣기</a><a class="more" href="/edu/verify/">수료증 번호 확인</a></p>')
    elif a["slug"] == "education":
        body += ('<h2>온라인 포설교육</h2><p>단체표준 현장포설 관리자 교육을 홈페이지에서 들을 수 있도록 준비 중입니다. '
                 '지금 교육이 필요하면 아래 버튼으로 문의해 주세요.</p>')
    if a.get("done"):
        body += "<h2>지금까지 한 일</h2><ul>" + "".join(f"<li>{esc(x)}</li>" for x in a["done"]) + "</ul>"
    ways = "".join(f"<li>{esc(x)}</li>" for x in a["ways"])
    links = "".join(f'<li><a href="{u}">{esc(t)}</a></li>' for t, u in a["links"])
    body += (f'<h2>참여하는 방법</h2><ul>{ways}</ul><p class="actions">{buttons}</p>'
             f'<p>버튼을 누르면 적을 항목이 담긴 메일 창이 열립니다. 열리지 않으면 {esc(site["email"])}로 보내 주세요.</p>'
             f'<h2>관련 자료</h2><ul>{links}</ul>')
    url = f'/work/{a["slug"]}/'
    return head(a["title"], a["lead"], crumb_for(url)) + frame(url, body, toc=False)


SPECIAL = {"history": history, "orgchart": orgchart, "location": location}


def redirect(target):
    return (f'<!doctype html><html lang="ko"><meta charset="utf-8"><title>페이지가 이동했습니다</title><meta name="robots" content="noindex">'
            f'<meta http-equiv="refresh" content="0;url={target}"><p>페이지가 이동했습니다. <a href="{target}">새 페이지로 가기</a></p></html>')


def build():
    from imgsize import size
    site = json.loads((ROOT / "content/site.json").read_text(encoding="utf-8"))
    # 윈도우에서 폴더 삭제가 막히는 일이 있어 폴더는 두고 파일만 새로 쓴다
    for f in list(OUT.rglob("*")):
        if f.is_file():
            f.chmod(0o666)
            f.unlink()
    for f in (ROOT / "static").rglob("*"):
        if f.is_file():
            dst = OUT / f.relative_to(ROOT / "static")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dst)
    for k, f in (("_logo", "logo.png"), ("_logow", "logo-white.png")):
        w, h = size(ROOT / "static/images" / f)
        site[k] = (220, round(h * 220 / w))
    member = member_config(site)
    edu = edu_open(site, member)
    site["edu_open"] = edu
    if edu:
        member["edu"] = "1"
        member["keep"] = str((site.get("edu") or {}).get("keep_years") or "")
    links = dict(NAV)["회원"]
    links[:] = [x for x in links if x[1] != "/members/area/"] + ([("회원 전용 자료", "/members/area/")] if member else [])
    posts = {b: load_posts(b) for b in BOARDS}
    urls = []

    def page(url, title, desc, main, **kw):
        write(url, layout(site, url, title, desc, main, **kw))
        if not kw.get("noindex"):
            urls.append((url, kw.get("mod")))

    write("/", layout(site, "/", site["name"], site["description"], home(site, posts)))
    urls.append(("/", None))

    for p in sorted((ROOT / "content/pages").glob("*.md")):
        m, body = read_entry(p)
        url, lang = m["url"], m.get("lang") or "ko"
        img = f'<img class="figure" src="{esc(m["image"])}" alt="{esc(m.get("image_alt", ""))}">' if m.get("image") else ""
        inner = img + markdown(body) + (SPECIAL[m["special"]](site) if m.get("special") else "") + files_html(m.get("files"))
        page(url, m["title"], m["description"], head(m["title"], m.get("lead", ""), crumb_for(url), page_actions(site, p.stem, m, body))
             + frame(url, inner, esc(p.stem), lang), lang=lang)

    for a in areas():
        page(f'/work/{a["slug"]}/', a["title"], f'{a["title"]}. {a["lead"]}', area_page(site, a, edu))

    for b, name in BOARDS.items():
        page(f"/{b}/", name, site["board_descriptions"][b],
             head(name, "", crumb_for(f"/{b}/"))
             + frame(f"/{b}/", resource_list(posts[b]) if b == "resources" else post_list(posts[b]), "wide", toc=False))
        for p in posts[b]:
            text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", markdown(p["body"]))).strip()
            main = (f'<div class="page-head"><div class="wrap"><p class="crumb">{name}</p><h1>{esc(p["title"])}</h1><p>{fdate(p["date"])}</p></div></div>'
                    + frame(p["url"], f'{markdown(p["body"])}{files_html(p.get("files"))}<p class="back"><a class="btn line" href="/{b}/">목록으로</a></p>'))
            page(p["url"], p["title"], html.unescape(text)[:110] or p["title"], main)

    if member:
        hosts = " " + " ".join(sorted({member[k] for k in SERVERS}))
        write("/members/area/", layout(site, "/members/area/", "회원 전용 자료", "한국코르크산업협회 회원 전용 자료입니다. 로그인한 뒤 이용할 수 있습니다.",
                                       member_page(member), noindex=True, connect=hosts))
        if edu:
            for url, title, desc, main in edu_pages(member):
                write(url, layout(site, url, title, desc, main, noindex=True, connect=hosts))
    else:
        (OUT / "member.js").unlink()
    write("/404.html", layout(site, "/404.html", "페이지를 찾을 수 없습니다", "페이지를 찾을 수 없습니다",
          head("페이지를 찾을 수 없습니다", "주소가 바뀌었거나 없어진 페이지입니다.")
          + '<div class="wrap prose"><p><a class="btn" href="/">첫 화면으로 가기</a></p></div>', noindex=True))

    for old, new in OLD_PAGES.items():
        write(f"/page/{old}/", redirect(new))
    write("/member/login/", redirect("/members/area/" if member else "/"))
    old_posts = {str(p["old_id"]): p["url"] for b in posts.values() for p in b if p.get("old_id")}
    write("/old-links.json", json.dumps({"posts": old_posts, "boards": {
        "bd01": "/notice/", "bd02": "/trends/", "bd03": "/resources/", "ct01": "/certification/",
        "ct02": "/certification/", "me02": "/members/join/", "rg02": "/members/join/", "rg03": "/members/join/"}}))
    for u in ("/board/list/", "/board/view/"):
        write(u, redirect("/notice/").replace('<meta http-equiv="refresh" content="0;url=/notice/">', '<script src="/old-links.js"></script>'))

    base = site["url"].rstrip("/")
    write("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + "".join(f"<url><loc>{base}{u}</loc></url>" for u, _ in urls) + "</urlset>\n")
    write("/robots.txt", f"User-agent: *\nDisallow: /admin/\nSitemap: {base}/sitemap.xml\n")
    # 예전 신청서 내려받기 주소 유지
    for ext in ("docx", "pdf"):
        dst = OUT / "public/download" / f"입회신청서_2026년기준.{ext}"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / f"static/files/membership-application-2026.{ext}", dst)
    # 관리자 화면이 저장할 저장소 이름은 GitHub가 알려 준 값을 쓴다
    cfg = OUT / "admin/config.yml"
    cfg.write_text(cfg.read_text(encoding="utf-8").replace("ACCOUNT/REPOSITORY", os.environ.get("GITHUB_REPOSITORY", "ACCOUNT/REPOSITORY")), encoding="utf-8")
    return urls


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(f"완료: {len(build())}쪽을 만들었습니다. {OUT}")
        if WARNINGS and os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
                f.write("warnings=yes\n")
    except (ValueError, KeyError, json.JSONDecodeError) as e:
        sys.exit(f"홈페이지를 만들지 못했습니다: {e!r}")
