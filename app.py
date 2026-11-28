import threading
import time
from http.server import HTTPServer, BaseHTTPRequestHandler
from coindcx_transcript_scanner import run_scanner


def scanner():
    while True:
        try:
            run_scanner()
        except Exception as e:
            print("Scanner error:", e)

        time.sleep(300)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(
            b"CoinDCX Scanner is running"
        )


threading.Thread(target=scanner, daemon=True).start()

server = HTTPServer(("0.0.0.0", 10000), Handler)
server.serve_forever()
