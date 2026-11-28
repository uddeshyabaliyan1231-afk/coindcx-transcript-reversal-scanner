
import threading
import time
import io
import html
from contextlib import redirect_stdout
from http.server import HTTPServer, BaseHTTPRequestHandler

from coindcx_transcript_scanner import run_scanner

scan_data = {
    "status": "Starting",
    "last_scan": "Waiting",
    "output": "Waiting for first scan..."
}

lock = threading.Lock()


def scanner():
    while True:
        try:
            with lock:
                scan_data["status"] = "Scanning"

            buffer = io.StringIO()

            with redirect_stdout(buffer):
                run_scanner()

            with lock:
                scan_data["output"] = buffer.getvalue()
                scan_data["last_scan"] = time.strftime(
                    "%d-%m-%Y %H:%M:%S"
                )
                scan_data["status"] = "Running"

        except Exception as error:
            with lock:
                scan_data["status"] = "Error"
                scan_data["output"] = str(error)

        time.sleep(300)


class Handler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path == "/status":
            with lock:
                data = str(scan_data).encode()

            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(data)
            return

        with lock:
            status = html.escape(scan_data["status"])
            last_scan = html.escape(scan_data["last_scan"])
            output = html.escape(scan_data["output"])

        page = f"""
        <!DOCTYPE html>
        <html>
        <head>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <meta http-equiv="refresh" content="30">
        <title>CoinDCX Scanner</title>
        <style>
        body {{
            background:#101820;
            color:white;
            font-family:Arial;
            padding:18px;
        }}
        h1 {{color:#00e676;}}
        .card {{
            background:#202c39;
            padding:18px;
            border-radius:12px;
            margin:14px 0;
        }}
        pre {{
            white-space:pre-wrap;
            overflow-wrap:anywhere;
            font-size:14px;
        }}
        .status {{color:#00e676;}}
        </style>
        </head>
        <body>
        <h1>CoinDCX Scanner</h1>

        <div class="card">
            <h3>Trading Timeframe: 15 MIN</h3>
            <p>Exchange: CoinDCX Futures</p>
            <p>Scan interval: 5 minutes</p>
        </div>

        <div class="card">
            <h3>Scanner Status</h3>
            <p class="status">{status}</p>
            <p>Last completed scan: {last_scan}</p>
        </div>

        <div class="card">
            <h3>BUY / SELL Signals</h3>
            <pre>{output}</pre>
        </div>

        <p>Dashboard refreshes every 30 seconds.</p>
        </body>
        </html>
        """

        self.send_response(200)
        self.send_header(
            "Content-Type", "text/html; charset=utf-8"
        )
        self.end_headers()
        self.wfile.write(page.encode())


threading.Thread(target=scanner, daemon=True).start()

server = HTTPServer(("0.0.0.0", 10000), Handler)
server.serve_forever()
