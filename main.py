import time, threading, requests
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
from flask import Flask

app = Flask(__name__)
@app.route('/')
def home():
    return "Bot Running"

BOT_TOKEN = "9079963700:AAGUK4hYP7d2q_AwiKKy6hmvvxtAkhkDqYw"

CHAT_ID = "@QXPROSIGNAL"
COOLDOWN_MIN = 10
TIMEFRAMES = ["1m", "2m", "5m"]
PAIRS = {
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X",
    "USD/JPY": "USDJPY=X",
    "AUD/USD": "AUDUSD=X",
    "USD/CAD": "USDCAD=X",
    "BTC/USD": "BTC-USD",
}
last_time = {}

def send_msg(text):
    url = "https://api.telegram.org/bot" + BOT_TOKEN + "/sendMessage"
    try:
        requests.post(url, json={"chat_id": CHAT_ID, "text": text}, timeout=10)
    except Exception as e:
        print("Send error:", e)

def get_rsi(s, p=14):
    d = s.diff()
    g = d.where(d > 0, 0).rolling(p).mean()
    l = -d.where(d < 0, 0).rolling(p).mean()
    rs = g / l
    return 100 - (100 / (1 + rs))

def get_macd(s):
    e12 = s.ewm(span=12).mean()
    e26 = s.ewm(span=26).mean()
    m = e12 - e26
    sig = m.ewm(span=9).mean()
    return m, sig

def get_vol(df):
    v = df["Volume"]
    s = v.rolling(5).mean()
    l = v.rolling(10).mean()
    return (s - l) / l * 100

def check(name, sym, tf):
    try:
        df = yf.download(sym, period="2d", interval=tf, progress=False, auto_adjust=True)
        if df is None or len(df) < 210:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        c = df["Close"]
        e50 = c.ewm(span=50).mean()
        e200 = c.ewm(span=200).mean()
        rsi = get_rsi(c)
        ma20 = c.rolling(20).mean()
        sd20 = c.rolling(20).std()
        up = ma20 + (2 * sd20)
        low = ma20 - (2 * sd20)
        macd, msig = get_macd(c)
        vol = get_vol(df)
        mom = c - c.shift(10)
        lc = float(c.iloc[-1])
        lr = float(rsi.iloc[-1])
        l50 = float(e50.iloc[-1])
        l200 = float(e200.iloc[-1])
        lup = float(up.iloc[-1])
        llow = float(low.iloc[-1])
        lm = float(macd.iloc[-1])
        lms = float(msig.iloc[-1])
        lvo = float(vol.iloc[-1])
        lmo = float(mom.iloc[-1])
        uptrend = l50 > l200
        downtrend = l50 < l200
        call_c = 0
        if lr < 35: call_c += 1
        if lc <= llow * 1.001: call_c += 1
        if lm > lms: call_c += 1
        if lmo > 0: call_c += 1
        put_c = 0
        if lr > 65: put_c += 1
        if lc >= lup * 0.999: put_c += 1
        if lm < lms: put_c += 1
        if lmo < 0: put_c += 1
        exp = int(tf.replace("m", ""))
        now = datetime.now() + timedelta(hours=8)
        entry = now.strftime("%I:%M %p")
        expiry = (now + timedelta(minutes=exp)).strftime("%I:%M %p")
        key = name + "_" + tf
        if key in last_time:
            diff = (now - last_time[key]).total_seconds()
            if diff < COOLDOWN_MIN * 60:
                return None
        if uptrend and call_c >= 3 and lvo > 0:
            last_time[key] = now
            msg = "CALL - " + name + " | " + tf.upper()
            msg = msg + "\nTime: " + entry + " - " + expiry + " (WITA)"
            msg = msg + "\nRSI: " + str(round(lr, 1))
            msg = msg + " | Vol: " + str(round(lvo, 1)) + "%"
            msg = msg + "\nTrend: UPTREND | Bollinger Low"
            msg = msg + "\n" + tf.upper() + " - CALL"
            return msg
        if downtrend and put_c >= 3 and lvo > 0:
            last_time[key] = now
            msg = "PUT - " + name + " | " + tf.upper()
            msg = msg + "\nTime: " + entry + " - " + expiry + " (WITA)"
            msg = msg + "\nRSI: " + str(round(lr, 1))
            msg = msg + " | Vol: " + str(round(lvo, 1)) + "%"
            msg = msg + "\nTrend: DOWNTREND | Bollinger High"
            msg = msg + "\n" + tf.upper() + " - PUT"
            return msg
        return None
    except Exception as e:
        print("Error", name, tf, e)
        return None

def run_bot():
    send_msg("QXPRO Bot ON - Render - 1M 2M 5M - WITA")
    print("Bot Started...")
    while True:
        for tf in TIMEFRAMES:
            for name, sym in PAIRS.items():
                sig = check(name, sym, tf)
                if sig:
                    print("SIGNAL:", name, tf)
                    send_msg(sig)
                    time.sleep(2)
        print("Checking...")
        time.sleep(30)

if __name__ == "__main__":
    threading.Thread(target=run_bot, daemon=True).start()
    app.run(host="0.0.0.0", port=10000)
