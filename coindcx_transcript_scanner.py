import threading
import time
from flask import Flask, jsonify

app = Flask(__name__)

scanner_status = {
    "running": True,
    "last_scan": "Not started",
    "signals": []
}


def scanner_loop():
    while True:
        try:
            print("Starting new scan...")
            run_scanner()
            scanner_status["last_scan"] = time.strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        except Exception as e:
            print("Scanner error:", e)

        time.sleep(300)


@app.route("/")
def home():
    return """
    <h2>CoinDCX Transcript Reversal Scanner</h2>
    <p>Scanner service is running.</p>
    <p>Timeframe: 5 Minutes</p>
    <a href='/status'>Check Scanner Status</a>
    """


@app.route("/status")
def status():
    return jsonify(scanner_status)


# Import scanner functions from this same file:
# Keep your existing functions above this section.


if __name__ == "__main__":
    thread = threading.Thread(
        target=scanner_loop,
        daemon=True
    )
    thread.start()

    app.run(host="0.0.0.0", port=10000)
