import threading
import time
import io
import html
from contextlib import redirect_stdout
from http.server import HTTPServer, BaseHTTPRequestHandler
from coindcx_transcript_scanner import run_scanner

scan_data = {
    "status": "Starting",
    "last_scan": "Not scanned yet",
    "output": "Waiting for first scan..."
}

lock = threading.Lock()


def scanner():
    while True:
        try:
            buffer = io.StringIO()

            with redirect_stdout(buffer):
                run_scanner()

            with lock:
                scan_data["output"] = buffer.getvalue()
                scan_data["last_scan"] = time.strftime("%H:%M:%S")
                scan_data["status"] = "Running"

        except Exception as e:
            with lock:
                scan_data["status"] = "Error"
                scan_data["output"] = str(e)

        time.sleep(300)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        with lock:
            output = html.escape(scan_data["output"])
            status = html.escape(scan_data["status"])
            last_scan = html.escape(scan_data["last_scan"])

        page = f"""
        <html>
        <head>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <meta http-equiv="refresh" content="30">
        <title>CoinDCX Scanner</title>
        <style>
        body {{ background:#101820; color:white; font-family:Arial; padding:20px; }}
        h2 {{ color:#00e676; }}
        .card {{ background:#202c39; padding:15px; border-radius:10px; margin:12px 0; }}
        pre {{ white-space:pre-wrap; overflow-wrap:anywhere; }}
        </style>
        </head>
        <body>
        <h2>CoinDCX Scanner Dashboard</h2>
        <div class="card">Timeframe: 5 Minutes</div>
        <div class="card">Status: {status}</div>
        <div class="card">Last Scan: {last_scan}</div>
        <div class="card">
        <h3>BUY / SELL Signals</h3>
        <pre>{output}</pre>
        </div>
        <p>Page refreshes every 30 seconds.</p>
        </body>
        </html>
        """

        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(page.encode())


threading.Thread(target=scanner, daemon=True).start()

server = HTTPServer(("0.0.0.0", 10000), Handler)
server.serve_forever()
