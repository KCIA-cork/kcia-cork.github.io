"""이 PC에서 홈페이지를 미리 본다.  python preview.py  (끝낼 때는 창을 닫는다)"""
import functools
import sys
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from build import OUT, build


class Server(ThreadingHTTPServer):
    request_queue_size = 128


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8123
    build()
    server = Server(("127.0.0.1", port), functools.partial(Handler, directory=str(OUT)))
    if len(sys.argv) < 2:
        webbrowser.open(f"http://127.0.0.1:{port}/")
    print(f"http://127.0.0.1:{port}/")
    server.serve_forever()
