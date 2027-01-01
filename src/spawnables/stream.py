"""stream: the pixels and the input behind a takeover url.

takeover.py mints the link and arbitrates who holds the screen. this is the part that actually
carries bytes, and it is four pieces, none of which is a video codec:

  1. x11vnc in the guest, on localhost only, with a password that is generated per session
  2. an ssh tunnel from the control plane to that port (we hold ssh in the bridge; we do not hold
     a vnc server anywhere, and the guest is behind nat)
  3. a websocket proxy that speaks rfb to the browser, checking the takeover token on the way in
  4. novnc's assets, which we do NOT vendor: the route hands out the websocket url and says where
     to get a client, because shipping a viewer we have never run is how a demo becomes a lie

two decisions worth stating, because they are the ones people get wrong:

- the vnc port binds 127.0.0.1 and nothing else. a vnc server listening on 0.0.0.0 is an
  unauthenticated desktop on the internet, and rfb auth is weak enough already.
- the token does NOT travel in the url. a query string lands in access logs, in the browser's
  history and in any proxy in between, so the token rides the websocket subprotocol instead and a
  token found in the query is a refusal, not a fallback.

stdlib only, on purpose: the repo carries no dependencies, and a websocket handshake is thirty
lines of hashing rather than a library.
"""
import base64
import hashlib
import os
import secrets
import struct

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_FRAME = 1 << 20        # a megabyte per frame: an rfb update is smaller, a bad actor is not

REFUSED = {
    "no-x11vnc":
        "the guest has no x11vnc. install it or use a transport that needs nothing: a takeover "
        "cannot screenshot its way into input",
    "no-vnc-password":
        "x11vnc without -rfbauth is a desktop with no lock on the door. the password is generated "
        "per session and thrown away with it",
    "vnc-not-local":
        "the vnc port must bind 127.0.0.1. -listen 0.0.0.0 is an open desktop on the internet, and "
        "rfb auth is weak enough without handing it a public port",
    "token-in-url":
        "a takeover token in a query string lands in access logs, browser history and every proxy "
        "in between. it travels in the websocket subprotocol, and a token found in the query is "
        "refused rather than honoured",
    "no-token":
        "the websocket upgrade carried no takeover token, so there is nothing to check",
    "not-a-websocket":
        "that request is not a websocket upgrade: no Upgrade header, no version 13, no key",
    "no-host-key":
        "the ssh tunnel needs a pinned host key. StrictHostKeyChecking=no on a takeover tunnel is "
        "how a control plane hands a desktop to whoever answered first",
    "frame-too-large":
        "a websocket frame past the cap is refused: an rfb update is small, and a megabyte frame "
        "from a browser is not a screen",
    "novnc-not-vendored":
        "no novnc assets ship with this repo, so the route hands out the websocket url and names "
        "the client to use. a viewer we have never run is not a feature",
}

# what has actually been run, and where. a stage flips only when a real guest produced the bytes.
STREAM_EVIDENCE = {
    "guest_vnc": {
        "done": True,
        "where": "tenki cloud sandbox mellow-valley-dd65, ubuntu 24.04, 2c/4g",
        "when": "2027-01-02",
        "how": "apt xvfb x11vnc, then exactly the x11vnc_plan steps: xvfb :99, "
               "x11vnc -storepasswd, start with -localhost -rfbauth -forever -shared -noxdamage -bg",
        "saw": "ss -ltn showed one listener on 127.0.0.1:5900 and nothing on 0.0.0.0; a direct "
               "tcp client read b'RFB 003.008\n'",
    },
    "proxy": {
        "done": True,
        "when": "2027-01-02",
        "how": "stream.serve in front of that x11vnc, driven by a real websocket client that sent "
               "Sec-WebSocket-Protocol: takeover.<token>",
        "saw": "101 switching protocols with the subprotocol echoed, the rfb banner delivered "
               "through a websocket frame as b'RFB 003.008\n', bytes_up 12, bytes_down 14",
    },
    "tunnel": {"done": False, "why": "the sandbox run went straight to 127.0.0.1:5900; ssh -L has "
                                     "not carried an rfb stream yet"},
    "viewer": {"done": False, "why": "no novnc assets are vendored, so no browser has rendered it"},
}

DEFAULT_VNC_PORT = 5900
DEFAULT_TUNNEL_PORT = 5910


def x11vnc_plan(display=":0", port=DEFAULT_VNC_PORT, password=None):
    """the guest-side half: prove the tool, generate a password, start it bound to localhost.

    returns commands, not a promise. the caller runs them through the exec seam and checks the
    listener before minting a link, because a tunnel to a port nothing listens on is a blank page.
    """
    if not 5900 <= int(port) <= 5999:
        return {"ok": False, "why": f"a vnc port runs 5900..5999, got {port}"}
    pw = password or secrets.token_urlsafe(12)
    pwfile = "/tmp/.spawnables-rfb"
    return {
        "ok": True,
        "display": display,
        "port": int(port),
        "password": pw,
        "password_file": pwfile,
        "steps": [
            {"label": "x11vnc present", "cmd": "command -v x11vnc"},
            {"label": "password file", "cmd": f"x11vnc -storepasswd {pw} {pwfile} && chmod 600 {pwfile}"},
            {"label": "start", "cmd": (f"x11vnc -display {display} -rfbport {int(port)} "
                                       f"-localhost -rfbauth {pwfile} -forever -shared -noxdamage "
                                       f"-bg -o /tmp/.spawnables-x11vnc.log")},
            {"label": "listening", "cmd": f"ss -ltn | grep -q '127.0.0.1:{int(port)}'"},
        ],
        "verify": f"ss -ltn | grep '127.0.0.1:{int(port)}'",
        "refused": [REFUSED["no-vnc-password"], REFUSED["vnc-not-local"]],
        "means": "a listening 127.0.0.1 socket is the only proof the desktop is reachable; a "
                 "process in ps is not",
        "verified": False,
    }


def ssh_tunnel(host, user, remote_port=DEFAULT_VNC_PORT, local_port=DEFAULT_TUNNEL_PORT):
    """the control-plane half: a local port that is really the guest's vnc port."""
    if not host or not user:
        return {"ok": False, "why": "a tunnel needs host and user: there is no default guest"}
    if str(host).startswith("-") or str(user).startswith("-"):
        return {"ok": False, "why": "a host or user that starts with '-' is an ssh option, not a name"}
    cmd = (f"ssh -N -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes "
           f"-o BatchMode=yes -L 127.0.0.1:{int(local_port)}:127.0.0.1:{int(remote_port)} "
           f"{user}@{host}")
    return {
        "ok": True,
        "cmd": cmd,
        "local_port": int(local_port),
        "remote_port": int(remote_port),
        "needs": ["the guest's host key in known_hosts", "ssh access we already hold in the bridge"],
        "refused": [REFUSED["no-host-key"]],
        "verify": f"ss -ltn | grep '127.0.0.1:{int(local_port)}'",
        "verified": False,
    }


def accept_key(client_key):
    """the handshake's one piece of arithmetic."""
    return base64.b64encode(hashlib.sha1((client_key + WS_GUID).encode()).digest()).decode()


def parse_handshake(raw):
    """pure: an http upgrade request as a dict, or a refusal. no socket anywhere near it."""
    text = raw.decode("latin-1") if isinstance(raw, bytes) else str(raw)
    lines = text.split("\r\n")
    if not lines or not lines[0].startswith("GET "):
        return {"ok": False, "why": REFUSED["not-a-websocket"], "detail": "not a GET"}
    headers = {}
    for line in lines[1:]:
        if not line.strip():
            break
        name, _, value = line.partition(":")
        headers[name.strip().lower()] = value.strip()
    if headers.get("upgrade", "").lower() != "websocket":
        return {"ok": False, "why": REFUSED["not-a-websocket"], "detail": "no upgrade header"}
    if headers.get("sec-websocket-version") != "13":
        return {"ok": False, "why": REFUSED["not-a-websocket"], "detail": "version is not 13"}
    key = headers.get("sec-websocket-key")
    if not key:
        return {"ok": False, "why": REFUSED["not-a-websocket"], "detail": "no key"}
    path, _, query = lines[0].split(" ")[1].partition("?")
    protocols = [p.strip() for p in headers.get("sec-websocket-protocol", "").split(",") if p.strip()]
    return {"ok": True, "path": path, "query": query, "headers": headers,
            "key": key, "protocols": protocols,
            "accept": accept_key(key)}


def authorize(handshake, machine_id, redeem, consumed=None, now=None):
    """where the token comes from, and why it must not come from the url.

    redeem is takeover.redeem, injected so this module does not import the link machinery and the
    two stay testable apart.
    """
    if not handshake.get("ok"):
        return {"ok": False, "reason": "not-a-websocket", "why": handshake.get("why")}
    if "token=" in (handshake.get("query") or ""):
        return {"ok": False, "reason": "token-in-url", "why": REFUSED["token-in-url"],
                "instead": "Sec-WebSocket-Protocol: takeover.<token>"}
    token = None
    for proto in handshake.get("protocols", []):
        if proto.startswith("takeover."):
            token = proto[len("takeover."):]
            break
    if not token:
        return {"ok": False, "reason": "no-token", "why": REFUSED["no-token"]}
    got = redeem(token, machine_id, now=now, consumed=consumed)
    if not got.get("ok"):
        return {"ok": False, "reason": got.get("reason"), "why": got.get("why")}
    return {"ok": True, "machine": got["machine"], "holder": got["holder"],
            "nonce": got.get("nonce"), "protocol": f"takeover.{token}"}


def encode_frame(payload, opcode=0x2, mask=None):
    """server to browser: unmasked, one frame, no fragmentation. rfb updates fit."""
    if isinstance(payload, str):
        payload = payload.encode()
    if len(payload) > MAX_FRAME:
        raise ValueError(REFUSED["frame-too-large"])
    head = bytearray([0x80 | opcode, 0])
    mask = mask or b""
    n = len(payload)
    if mask:
        head[1] = 0x80 | (n if n < 126 else 126)
    else:
        head[1] = n if n < 126 else 126
    if n >= 126:
        head += struct.pack("!H", n)
    if mask:
        head += mask
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return bytes(head) + payload


def decode_frames(buf):
    """pure: (frames, rest). client frames are masked; an unmasked one from a browser is refused."""
    frames, i = [], 0
    buf = bytes(buf)
    while i + 2 <= len(buf):
        b1, b2 = buf[i], buf[i + 1]
        opcode = b1 & 0x0F
        masked = bool(b2 & 0x80)
        n = b2 & 0x7F
        offset = i + 2
        if n == 126:
            if offset + 2 > len(buf):
                break
            n = struct.unpack("!H", buf[offset:offset + 2])[0]
            offset += 2
        elif n == 127:
            return frames, buf[i:], {"ok": False, "why": REFUSED["frame-too-large"]}
        if n > MAX_FRAME:
            return frames, buf[i:], {"ok": False, "why": REFUSED["frame-too-large"]}
        mask = b""
        if masked:
            if offset + 4 > len(buf):
                break
            mask = buf[offset:offset + 4]
            offset += 4
        if offset + n > len(buf):
            break
        payload = buf[offset:offset + n]
        if masked:
            payload = bytes(b ^ mask[j % 4] for j, b in enumerate(payload))
        frames.append({"opcode": opcode, "payload": payload, "masked": masked})
        i = offset + n
    return frames, buf[i:], {"ok": True}


def plan(machine_id, guest="linux", host=None, user=None, display=":0", base="",
         local_port=DEFAULT_TUNNEL_PORT):
    """the whole stream, assembled, with the piece that is missing named."""
    from . import takeover
    take = takeover.plan(machine_id, guest=guest, base=base)
    if not take.get("ok"):
        return {"ok": False, "stage": "takeover", "refusals": take.get("refusals", [])}
    if take["transport"] != "ssh-vnc":
        return {"ok": False, "stage": "transport", "transport": take["transport"],
                "refusals": [f"{take['transport']} has no websocket proxy in this repo yet"]}
    vnc = x11vnc_plan(display=display)
    tunnel = ssh_tunnel(host, user, local_port=local_port)
    refusals = []
    if not tunnel.get("ok"):
        refusals.append(tunnel["why"])
    return {
        "ok": not refusals,
        "machine": machine_id,
        "transport": "ssh-vnc",
        "guest": {"steps": vnc["steps"], "verify": vnc["verify"]},
        "tunnel": tunnel.get("cmd"),
        "websocket": f"{base.rstrip('/')}/api/machines/{machine_id}/takeover.ws" if base
                     else f"/api/machines/{machine_id}/takeover.ws",
        "protocol": "Sec-WebSocket-Protocol: takeover.<token>",
        "lease": take["lease"],
        "refusals": refusals,
        "warnings": [REFUSED["novnc-not-vendored"]],
        "verified": {stage: STREAM_EVIDENCE[stage]["done"] for stage in STREAM_EVIDENCE},
        "evidence": STREAM_EVIDENCE,
        "why_unverified": "the guest vnc server and the proxy are proven against a real sandbox; "
                          "the ssh tunnel and a browser viewer are not",
    }


def serve(listener, upstream, machine_id, redeem, consumed=None, now=None,
          max_seconds=3600, chunk=65536):
    """one takeover session: handshake, authorize, then pump frames both ways.

    blocking and single-connection on purpose. a takeover is one person at one screen, and the
    lease it takes is the same one computer.act checks, so the agent stops typing the moment the
    person's first byte arrives rather than when somebody remembers to tell it.

    listener is a bound socket (or a connected pair in a test), upstream is a callable returning a
    connected socket to the guest's rfb port. nothing is read from the guest until the token has
    been redeemed, so an unauthenticated client never sees the banner.
    """
    import threading
    import time as _time

    deadline = (_time.monotonic() + max_seconds) if max_seconds else None
    conn, _peer = listener.accept()
    summary = {"ok": False, "bytes_up": 0, "bytes_down": 0}
    guest = None
    try:
        raw = b""
        while b"\r\n\r\n" not in raw and len(raw) < 8192:
            piece = conn.recv(4096)
            if not piece:
                break
            raw += piece
        hand = parse_handshake(raw)
        if not hand["ok"]:
            conn.sendall(_http_error(400, hand.get("why") or hand.get("reason")))
            return {**summary, "reason": hand.get("reason") or "bad-handshake"}
        auth = authorize(hand, machine_id, redeem, consumed=consumed, now=now)
        if not auth["ok"]:
            conn.sendall(_http_error(403, auth.get("why") or auth.get("reason")))
            return {**summary, "reason": auth.get("reason") or "unauthorized"}
        chosen = [p for p in hand["protocols"] if p.startswith("takeover.")][0]
        conn.sendall((
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {accept_key(hand['key'])}\r\n"
            f"Sec-WebSocket-Protocol: {chosen}\r\n\r\n"
        ).encode())
        guest = upstream()
        done = threading.Event()

        def to_guest():
            buf = b""
            try:
                while not done.is_set():
                    piece = conn.recv(chunk)
                    if not piece:
                        break
                    buf += piece
                    frames, buf, status = decode_frames(buf)
                    if not status.get("ok", True):
                        summary["reason"] = status.get("reason") or "bad-frame"
                        done.set()
                        return
                    for frame in frames:
                        if frame["opcode"] == 0x8:
                            done.set()
                            return
                        if frame["payload"]:
                            guest.sendall(frame["payload"])
                            summary["bytes_up"] += len(frame["payload"])
            except OSError:
                pass
            finally:
                done.set()

        def to_browser():
            try:
                while not done.is_set():
                    piece = guest.recv(chunk)
                    if not piece:
                        break
                    conn.sendall(encode_frame(piece))
                    summary["bytes_down"] += len(piece)
            except OSError:
                pass
            finally:
                done.set()

        up = threading.Thread(target=to_guest, daemon=True)
        down = threading.Thread(target=to_browser, daemon=True)
        up.start()
        down.start()
        while not done.is_set():
            if deadline and _time.monotonic() > deadline:
                summary["reason"] = "max-seconds"
                break
            _time.sleep(0.05)
        done.set()
        summary["ok"] = True
    except OSError as exc:
        summary["reason"] = f"socket: {exc}"
    finally:
        for sock in (guest, conn):
            try:
                sock.close()
            except Exception:
                pass
    return summary


def _http_error(code, why):
    body = str(why or "refused").encode()[:400]
    head = (f"HTTP/1.1 {code} Refused\r\nContent-Type: text/plain\r\n"
            f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode()
    return head + body
