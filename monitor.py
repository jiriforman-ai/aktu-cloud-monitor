#!/usr/bin/env python3
"""Hlida dostupnost AKTU.cloud z internetu a pri vypadku / obnoveni posle zpravu na Telegram."""
import json, os, time, urllib.request, urllib.parse, ssl
from datetime import datetime
from zoneinfo import ZoneInfo

URL = os.environ.get("CHECK_URL", "https://aktu.cloud/login")
TOKEN, CHAT = os.environ["TELEGRAM_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
STATE = "state.json"
REMIND_MIN = 60          # pri trvajicim vypadku pripominat kazdou hodinu
TZ = ZoneInfo("Europe/Prague")

def now_txt(t=None):
    return datetime.fromtimestamp(t or time.time(), TZ).strftime("%d. %m. %H:%M")

def probe():
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "aktu-cloud-monitor"})
        with urllib.request.urlopen(req, timeout=25, context=ssl.create_default_context()) as r:
            body = r.read(200000)
            if r.status != 200: return f"server vrátil chybu {r.status}"
            if b"AKTU" not in body: return "stránka se načetla, ale bez obsahu galerie"
            return None
    except urllib.error.HTTPError as e:
        return f"server vrátil chybu {e.code}"
    except Exception as e:
        return f"nedostupné ({type(e).__name__}: {str(e)[:120]})"

def check():
    err = None
    for i in range(3):                       # 3 pokusy behem ~1 min, at neposilame plane poplachy
        err = probe()
        if not err: return None
        if i < 2: time.sleep(25)
    return err

def send(text):
    data = urllib.parse.urlencode({"chat_id": CHAT, "text": text, "disable_web_page_preview": "true"}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data, timeout=30).read()

def main():
    if os.environ.get("TEST") == "true":
        send("AKTU.cloud hlídání: zkušební zpráva – při výpadku cloudu sem přijde upozornění."); return
    try: st = json.load(open(STATE))
    except Exception: st = {"down": False}
    err, t = check(), time.time()
    if err:
        if not st.get("down"):
            send(f"POZOR: AKTU.cloud nefunguje – {err}.\nZjištěno {now_txt(t)} kontrolou z internetu. Klienti ani reportéři se teď nejspíš nepřipojí.")
            st = {"down": True, "since": t, "reminded": t, "err": err}
        elif t - st.get("reminded", t) >= REMIND_MIN * 60:
            send(f"AKTU.cloud stále nefunguje ({int((t - st['since']) // 60)} min) – {err}.")
            st["reminded"], st["err"] = t, err
    elif st.get("down"):
        send(f"AKTU.cloud znovu funguje ({now_txt(t)}). Výpadek trval asi {max(1, int((t - st['since']) // 60))} min.")
        st = {"down": False}
    json.dump(st, open(STATE, "w"))
    print("OK" if not err else "VYPADEK: " + err)

if __name__ == "__main__":
    main()
