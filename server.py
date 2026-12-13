#!/usr/bin/env python3
"""Glass Music Python server.

Drop a .py file into plugins/ (or name it plugin_<name>.py next to this file) and it becomes an API at  http://HOST:PORT/<file name>/...
A plugin may define any of these functions (all optional, sync or async):

    search(q)                              -> [{"id","title","artist","album","duration","artwork","audio"}]
    lyrics(artist, title, album, duration) -> {"lrc": "..."} or {"plain": "..."}
    audio(artist, title, album, id)        -> {"url": "..."}  (or just a string)
    art(artist, album)                     -> {"url": "..."}  (or just a string)

Run:   python server.py          (PORT and API_TOKEN are read from the environment)
"""
import asyncio, importlib.util, inspect, json, os, sys, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.join(HERE, "plugins")
TOKEN = os.environ.get("API_TOKEN", "")
PORT = int(os.environ.get("PORT", "8000"))
PLUGINS, ERRORS = {}, {}


def find_plugins():
    """plugins/<name>.py  or, for hosts where uploading folders is awkward, plugin_<name>.py next to server.py"""
    for d, prefix in ((PLUGIN_DIR, ""), (HERE, "plugin_")):
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith(".py") and not f.startswith("_") and f.startswith(prefix) and f != "server.py":
                yield os.path.join(d, f), f[len(prefix):-3]


def load_plugins():
    for path, name in find_plugins():
        try:
            spec = importlib.util.spec_from_file_location("plugin_" + name, path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            PLUGINS[name] = mod
        except Exception as e:  # missing dependency, syntax error...
            ERRORS[name] = "%s: %s" % (type(e).__name__, e)
            print("Could not load plugin %s: %s" % (name, ERRORS[name]), file=sys.stderr)


def call(mod, fn, args):
    f = getattr(mod, fn, None)
    if f is None:
        raise LookupError("plugin has no %s()" % fn)
    r = f(*args)
    if inspect.isawaitable(r):
        r = asyncio.run(r)
    return r


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(204, {})

    def do_GET(self):
        u = urlparse(self.path)
        qs = {k: v[0] for k, v in parse_qs(u.query).items()}
        if TOKEN and self.headers.get("Authorization", "") != "Bearer " + TOKEN and qs.get("token") != TOKEN:
            return self._send(401, {"error": "bad or missing API token"})
        parts = [p for p in u.path.split("/") if p]
        if not parts:
            return self._send(200, {"plugins": sorted(PLUGINS), "errors": ERRORS})
        if len(parts) != 2 or parts[0] not in PLUGINS:
            return self._send(404, {"error": "unknown plugin or endpoint", "plugins": sorted(PLUGINS)})
        mod, fn = PLUGINS[parts[0]], parts[1]
        try:
            if fn == "search":
                out = call(mod, "search", [qs.get("q", "")])
            elif fn == "lyrics":
                out = call(mod, "lyrics", [qs.get("artist", ""), qs.get("title", ""), qs.get("album", ""), num(qs.get("duration"))])
            elif fn == "audio":
                out = call(mod, "audio", [qs.get("artist", ""), qs.get("title", ""), qs.get("album", ""), qs.get("id", "")])
            elif fn == "art":
                out = call(mod, "art", [qs.get("artist", ""), qs.get("album", "")])
            else:
                return self._send(404, {"error": "unknown endpoint"})
            if isinstance(out, str) and fn in ("audio", "art"):
                out = {"url": out}
            self._send(200, out if out is not None else {})
        except LookupError as e:
            self._send(404, {"error": str(e)})
        except Exception as e:
            traceback.print_exc()
            self._send(500, {"error": "%s: %s" % (type(e).__name__, e)})

    def log_message(self, fmt, *a):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % a))


if __name__ == "__main__":
    load_plugins()
    print("Plugins:", ", ".join(sorted(PLUGINS)) or "(none)", "| port", PORT, "| token", "on" if TOKEN else "off")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
