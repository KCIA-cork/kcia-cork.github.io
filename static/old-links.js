// 예전 홈페이지 게시판 주소로 들어온 방문자를 새 주소로 보낸다.
fetch('/old-links.json').then(function (r) { return r.json(); }).then(function (m) {
  var q = new URLSearchParams(location.search);
  location.replace(m.posts[q.get('bd_id') + '-' + q.get('wr_id')] || m.boards[q.get('bd_id')] || '/');
}).catch(function () { location.replace('/'); });
