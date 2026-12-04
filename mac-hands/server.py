"""mac-hands: sees and clicks the Mac on behalf of Claude Code sessions.

Runs as a launchd agent from a binary that never moves, so its Accessibility
and Screen Recording grants do not depend on Claude Code's own binary. Listens on 127.0.0.1
only and requires the bearer token in ~/.config/mac-hands/token.

POST / with JSON {"action": "...", ...}. Coordinates are in screen points
(the same units as the screenshots this returns).
"""
import json
import os
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import Quartz
from ApplicationServices import AXIsProcessTrusted, AXIsProcessTrustedWithOptions

PORT = int(os.environ.get("MAC_HANDS_PORT", "8472"))
TOKEN = open(os.path.expanduser("~/.config/mac-hands/token")).read().strip()
SHOT_DIR = os.path.expanduser("~/.cache/mac-hands")
os.makedirs(SHOT_DIR, exist_ok=True)

KEYCODES = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9,
    "b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17, "1": 18, "2": 19,
    "3": 20, "4": 21, "6": 22, "5": 23, "=": 24, "9": 25, "7": 26, "-": 27, "8": 28,
    "0": 29, "]": 30, "o": 31, "u": 32, "[": 33, "i": 34, "p": 35, "l": 37, "j": 38,
    "'": 39, "k": 40, ";": 41, "\\": 42, ",": 43, "/": 44, "n": 45, "m": 46, ".": 47,
    "`": 50, "return": 36, "enter": 36, "tab": 48, "space": 49, "delete": 51,
    "backspace": 51, "escape": 53, "esc": 53, "forwarddelete": 117, "home": 115,
    "end": 119, "pageup": 116, "pagedown": 121, "left": 123, "right": 124,
    "down": 125, "up": 126, "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96,
    "f6": 97, "f7": 98, "f8": 100, "f9": 101, "f10": 109, "f11": 103, "f12": 111,
}
MODS = {
    "cmd": Quartz.kCGEventFlagMaskCommand, "command": Quartz.kCGEventFlagMaskCommand,
    "shift": Quartz.kCGEventFlagMaskShift,
    "opt": Quartz.kCGEventFlagMaskAlternate, "option": Quartz.kCGEventFlagMaskAlternate,
    "alt": Quartz.kCGEventFlagMaskAlternate,
    "ctrl": Quartz.kCGEventFlagMaskControl, "control": Quartz.kCGEventFlagMaskControl,
    "fn": Quartz.kCGEventFlagMaskSecondaryFn,
}
TAP = Quartz.kCGHIDEventTap


def main_bounds():
    b = Quartz.CGDisplayBounds(Quartz.CGMainDisplayID())
    return int(b.size.width), int(b.size.height)


def post(ev):
    Quartz.CGEventPost(TAP, ev)
    time.sleep(0.02)


def mouse(kind, x, y, button=Quartz.kCGMouseButtonLeft, clicks=1, flags=0):
    ev = Quartz.CGEventCreateMouseEvent(None, kind, (x, y), button)
    Quartz.CGEventSetIntegerValueField(ev, Quartz.kCGMouseEventClickState, clicks)
    if flags:
        Quartz.CGEventSetFlags(ev, flags)
    post(ev)


def mod_flags(names):
    flags = 0
    for n in names or []:
        flags |= MODS[n.lower()]
    return flags


def do_click(a):
    x, y = float(a["x"]), float(a["y"])
    button = a.get("button", "left")
    count = int(a.get("count", 1))
    flags = mod_flags(a.get("modifiers"))
    if button == "right":
        down, up, btn = Quartz.kCGEventRightMouseDown, Quartz.kCGEventRightMouseUp, Quartz.kCGMouseButtonRight
    else:
        down, up, btn = Quartz.kCGEventLeftMouseDown, Quartz.kCGEventLeftMouseUp, Quartz.kCGMouseButtonLeft
    mouse(Quartz.kCGEventMouseMoved, x, y)
    time.sleep(0.05)
    for i in range(1, count + 1):
        mouse(down, x, y, btn, i, flags)
        mouse(up, x, y, btn, i, flags)
    return {"clicked": [x, y], "button": button, "count": count}


def do_move(a):
    mouse(Quartz.kCGEventMouseMoved, float(a["x"]), float(a["y"]))
    return {"moved": [a["x"], a["y"]]}


def do_drag(a):
    x1, y1, x2, y2 = (float(a[k]) for k in ("x", "y", "to_x", "to_y"))
    mouse(Quartz.kCGEventMouseMoved, x1, y1)
    mouse(Quartz.kCGEventLeftMouseDown, x1, y1)
    steps = 20
    for i in range(1, steps + 1):
        mouse(Quartz.kCGEventLeftMouseDragged, x1 + (x2 - x1) * i / steps, y1 + (y2 - y1) * i / steps)
    mouse(Quartz.kCGEventLeftMouseUp, x2, y2)
    return {"dragged": [x1, y1, x2, y2]}


def do_scroll(a):
    if "x" in a and "y" in a:
        mouse(Quartz.kCGEventMouseMoved, float(a["x"]), float(a["y"]))
    ev = Quartz.CGEventCreateScrollWheelEvent(
        None, Quartz.kCGScrollEventUnitLine, 2, int(a.get("dy", 0)), int(a.get("dx", 0)))
    post(ev)
    return {"scrolled": [a.get("dx", 0), a.get("dy", 0)]}


def do_type(a):
    text = a["text"]
    for i in range(0, len(text), 16):
        chunk = text[i:i + 16]
        for is_down in (True, False):
            ev = Quartz.CGEventCreateKeyboardEvent(None, 0, is_down)
            Quartz.CGEventKeyboardSetUnicodeString(ev, len(chunk), chunk)
            post(ev)
    return {"typed": len(text)}


def do_key(a):
    parts = [p.strip().lower() for p in a["key"].split("+")]
    key = parts[-1]
    flags = mod_flags(parts[:-1])
    if key not in KEYCODES:
        raise ValueError(f"unknown key: {key}")
    for is_down in (True, False):
        ev = Quartz.CGEventCreateKeyboardEvent(None, KEYCODES[key], is_down)
        Quartz.CGEventSetFlags(ev, flags)
        post(ev)
    return {"pressed": a["key"]}


def do_screenshot(a):
    path = a.get("path") or os.path.join(SHOT_DIR, "shot.png")
    if os.path.exists(path):
        os.remove(path)
    cmd = ["/usr/sbin/screencapture", "-x", "-m"]
    if a.get("cursor"):
        cmd.append("-C")
    r = subprocess.run(cmd + [path], capture_output=True, text=True, timeout=20)
    if not os.path.exists(path):
        raise RuntimeError(f"screencapture made no file: {r.stderr.strip()}")
    w, h = main_bounds()
    # Scale to screen points so screenshot pixels equal click coordinates.
    subprocess.run(["/usr/bin/sips", "--resampleWidth", str(w), path],
                   capture_output=True, timeout=20)
    return {"path": path, "width": w, "height": h}


def do_osascript(a):
    r = subprocess.run(["/usr/bin/osascript", "-e", a["script"]],
                       capture_output=True, text=True, timeout=int(a.get("timeout", 30)))
    return {"code": r.returncode, "stdout": r.stdout.strip(), "stderr": r.stderr.strip()}


def do_check(a):
    return {
        "accessibility": bool(AXIsProcessTrusted()),
        "screen_recording": bool(Quartz.CGPreflightScreenCaptureAccess()),
        "screen": main_bounds(),
        "pid": os.getpid(),
        "executable": sys.executable,
    }


def do_request(a):
    """Ask macOS for both grants. This puts the helper in the Settings lists."""
    ax = AXIsProcessTrustedWithOptions({"AXTrustedCheckOptionPrompt": True})
    sr = Quartz.CGRequestScreenCaptureAccess()
    return {"accessibility": bool(ax), "screen_recording": bool(sr)}


ACTIONS = {
    "click": do_click, "move": do_move, "drag": do_drag, "scroll": do_scroll,
    "type": do_type, "key": do_key, "screenshot": do_screenshot,
    "osascript": do_osascript, "check": do_check, "request": do_request,
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), fmt % args))

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.headers.get("authorization") != f"Bearer {TOKEN}":
            return self.reply(401, {"error": "bad token"})
        try:
            a = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
            fn = ACTIONS.get(a.get("action"))
            if not fn:
                return self.reply(400, {"error": f"unknown action; have {sorted(ACTIONS)}"})
            sys.stderr.write("%s action=%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), a.get("action")))
            self.reply(200, {"ok": True, **fn(a)})
        except Exception as e:  # report, keep serving
            self.reply(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
