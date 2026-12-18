#!/usr/bin/env python3
"""
p2p.py - chat sade mesle bisim (noskhe 3)
- AES-256-GCM encryption
- offline message replay (since=12h / since=last_id)
- persistent username (first run asks, then remembers)
"""
import sys, os, json, hashlib, threading, time, base64
from urllib.request import Request, urlopen

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:
    print("[-] baraye encryption niaz be 'cryptography' darid:")
    print("    pip install cryptography")
    sys.exit(1)

BASE = "https://ntfy.sh"
SESSION = os.urandom(4).hex()
STATE_FILE = ".p2p_state.json"

# ---------- state ----------
def load_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return {}

def save_state(state):
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[!] state save error: {e}")

# ---------- crypto ----------
def derive_key(channel):
    return hashlib.sha256(channel.encode()).digest()   # 32 bytes = AES-256

def encrypt(plain, key):
    nonce = os.urandom(12)
    ct = AESGCM(key).encrypt(nonce, plain.encode(), None)
    return nonce + ct

def decrypt(data, key):
    nonce, ct = data[:12], data[12:]
    return AESGCM(key).decrypt(nonce, ct, None).decode()

def make_topic(channel):
    h = hashlib.sha256(f"p2p-bisim:{channel}".encode()).hexdigest()[:20]
    return f"p2pbisim-{h}"

# ---------- main ----------
def main():
    # ---- username: bar aval miporsad, bad az an yadash mimanad ----
    state = load_state()
    name = state.get("name") or ""
    name = name.strip() if isinstance(name, str) else ""

    if not name:
        print("[*] avalin bar ast. khod ra moarefi kon.")
        while True:
            try:
                name = input("esm to (masalan ahmad): ").strip()
            except (EOFError, KeyboardInterrupt):
                return
            if name:
                break
            print("[!] esm khali ast, dobare bezan.")
        state["name"] = name
        save_state(state)
        print(f"[+] esm '{name}' save shod.")
    else:
        print(f"[*] khosh amadi, {name}")

    # ---- channel ----
    if len(sys.argv) > 1:
        channel = sys.argv[1].strip()
    else:
        try:
            channel = input("channel ra vared kon: ").strip()
        except (EOFError, KeyboardInterrupt):
            return
    if not channel:
        print("[-] channel khali ast")
        return

    topic = make_topic(channel)
    key = derive_key(channel)
    last_id = state.get("last_id")

    print(f"[*] channel  : {channel}")
    print(f"[*] topic    : {topic}")
    print("[*] vasl be ntfy.sh...")

    if last_id:
        since = last_id
        print(f"[*] az message {last_id} be baad...")
    else:
        since = "12h"
        print("[*] 12 saat akhar ra migiram...")

    stop = threading.Event()

    def sub():
        url = f"{BASE}/{topic}/json?since={since}"
        while not stop.is_set():
            try:
                with urlopen(url, timeout=60) as resp:
                    for line in resp:
                        if stop.is_set():
                            break
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            j = json.loads(line)
                            if j.get("event") != "message":
                                continue
                            mid = j.get("id")
                            raw = j.get("message", "")
                            if not mid or not raw:
                                continue
                            try:
                                ct = base64.b64decode(raw)
                                plain = decrypt(ct, key)
                                obj = json.loads(plain)
                            except Exception:
                                continue  # bad key / tampered / old format
                            sid = obj.get("s")
                            uname = obj.get("n", "?")
                            body = obj.get("m", "")
                            if sid != SESSION:
                                print(f"\n<< {uname} > {body}", flush=True)
                            # save last_id even for own messages (avoid replay)
                            state["last_id"] = mid
                            save_state(state)
                        except Exception:
                            pass
            except Exception:
                if stop.is_set():
                    break
                time.sleep(2)

    threading.Thread(target=sub, daemon=True).start()
    print("[+] amade. type kon va Enter bezan. 'quit' baraye khorooj.")
    print()

    while not stop.is_set():
        try:
            line = input()
        except (EOFError, KeyboardInterrupt):
            break
        line = line.strip()
        if not line:
            continue
        if line == "quit":
            break
        print(f"{name} > {line}", flush=True)
        payload = json.dumps({"s": SESSION, "n": name, "m": line})
        ct = encrypt(payload, key)
        body = base64.b64encode(ct).decode()
        try:
            data = json.dumps({"message": body}).encode()
            urlopen(
                Request(f"{BASE}/{topic}", data=data,
                        headers={"Content-Type": "application/json"},
                        method="POST"),
                timeout=5
            ).read()
        except Exception as e:
            print(f"[!] send error: {e}")

    stop.set()
    print("[*] khorooj")

if __name__ == "__main__":
    main()
