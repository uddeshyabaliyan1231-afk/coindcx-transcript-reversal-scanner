import os
import time
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from coindcx_transcript_scanner import run_scanner

data = {
    "status": "STARTING",
    "last_scan": "--",
    "pairs": 0,
    "scanned": 0,
    "signals": [],
    "error": ""
}

lock = threading.Lock()


def scan_loop():
    while True:
        try:
            with lock:
                data["status"] = "SCANNING"
                data["error"] = ""

            results = run_scanner() or []

            with lock:
                data["signals"] = results
                data["scanned"] = data["pairs"]
                data["last_scan"] = time.strftime("%H:%M:%S")
                data["status"] = "LIVE"

        except Exception as e:
            with lock:
                data["status"] = "ERROR"
                data["error"] = str(e)

        time.sleep(300)


def dashboard():
    return """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="30">
<title>CoinDCX Scanner</title>
<style>
*{box-sizing:border-box}
body{
 margin:0;padding:18px;background:#080f20;
 color:#e8eefb;font-family:Arial,sans-serif
}
h1{font-size:25px;margin:5px 0 10px}
.sub{color:#9eabc3;line-height:1.6}
.panel,.stat{
 background:#111e33;border:1px solid #263650;
 border-radius:14px;padding:17px;margin:14px 0
}
button{
 background:#193453;color:white;border:1px solid #345273;
 padding:14px;border-radius:10px;font-size:15px
}
input{
 width:100%;padding:14px;margin-top:14px;
 background:#0b172b;border:1px solid #40516c;
 color:white;border-radius:10px;font-size:16px
}
.grid{
 display:grid;grid-template-columns:1fr 1fr;gap:10px
}
.stat{margin:0;min-width:0}
.stat small{color:#a7b5cc}
.stat h2{font-size:27px;margin:12px 0 0}
.green{color:#21d69a}
.red{color:#ff718b}
.yellow{color:#f4d17b}
.tablewrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;min-width:520px}
th,td{
 padding:13px 9px;text-align:left;
 border-bottom:1px solid #2a3950;font-size:13px
}
th{color:#a9b8d0}
.buy{color:#20d99b;font-weight:bold}
.sell{color:#ff718b;font-weight:bold}
.wait{color:#f4d17b}
</style>
</head>
<body>

<h1>Transcript Exact-Sequence Reversal Scanner</h1>
<div class="sub">
CoinDCX India · USDT Futures · 15-minute chart trigger
</div>

<div class="panel">
<button onclick="location.reload()">Refresh Dashboard</button>
<p>Trading timeframe: <b>15 MINUTES</b></p>
<p>Automatic scan interval: <b>5 MINUTES</b></p>
<input id="search" placeholder="Search coin..." oninput="filterCoins()">
<p id="progress" class="yellow">Loading scanner...</p>
</div>

<div class="grid">
 <div class="stat">
  <small>Live perpetual pairs</small>
  <h2 id="pairs">--</h2>
 </div>
 <div class="stat">
  <small>Scanned</small>
  <h2 id="scanned">--</h2>
 </div>
 <div class="stat">
  <small>BUY signals</small>
  <h2 class="green" id="buys">0</h2>
 </div>
 <div class="stat">
  <small>SELL signals</small>
  <h2 class="red" id="sells">0</h2>
 </div>
</div>

<div class="panel">
<h3>Transcript sequence results</h3>
<p class="sub">
Only confirmed BUY/SELL signals are displayed.
</p>
<div class="tablewrap">
<table>
<thead>
<tr>
<th>Contract</th>
<th>Direction</th>
<th>Entry Reference</th>
<th>Structure</th>
<th>Score</th>
</tr>
</thead>
<tbody id="results">
<tr><td colspan="5">Waiting for first scan...</td></tr>
</tbody>
</table>
</div>
</div>

<div class="sub">
Status: <b id="status">Starting</b><br>
Last completed scan: <span id="last">--</span><br>
<span id="error"></span>
</div>

<script>
let allSignals=[];

function filterCoins(){
 const q=document.getElementById("search").value.toUpperCase();
 showSignals(allSignals.filter(x=>x.coin.toUpperCase().includes(q)));
}

function showSignals(items){
 const body=document.getElementById("results");

 if(!items.length){
  body.innerHTML='<tr><td colspan="5">No confirmed signals yet.</td></tr>';
  return;
 }

 body.innerHTML=items.map(x=>`
 <tr>
 <td>${x.coin}</td>
 <td class="${x.signal==='BUY'?'buy':'sell'}">${x.signal}</td>
 <td>${x.price}</td>
 <td>${x.level}</td>
 <td>${x.score}</td>
 </tr>`).join("");
}

async function updateDashboard(){
 try{
  const response=await fetch("/api");
  const d=await response.json();

  allSignals=d.signals||[];

  document.getElementById("pairs").textContent=d.pairs;
  document.getElementById("scanned").textContent=d.scanned;
  document.getElementById("buys").textContent=
    allSignals.filter(x=>x.signal==="BUY").length;
  document.getElementById("sells").textContent=
    allSignals.filter(x=>x.signal==="SELL").length;

  document.getElementById("status").textContent=d.status;
  document.getElementById("last").textContent=d.last_scan;
  document.getElementById("error").textContent=d.error||"";
  document.getElementById("progress").textContent=
    d.status==="SCANNING"?"Scanning all available pairs...":
    d.status==="LIVE"?"Scan completed":"Waiting for scanner";

  filterCoins();
 }catch(e){
  document.getElementById("status").textContent="Connecting...";
 }
}

updateDashboard();
setInterval(updateDashboard,10000);
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path == "/api":
            with lock:
                payload = json.dumps(data).encode()

            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write(payload)
            return

        page = dashboard().encode()

        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(page)


threading.Thread(target=scan_loop, daemon=True).start()

port = int(os.environ.get("PORT", 10000))
server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
server.serve_forever()
