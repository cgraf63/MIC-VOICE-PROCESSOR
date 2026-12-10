"""HTTP + WebSocket-Server (nur Standardbibliothek).

GET /      -> web/index.html
GET /ws    -> WebSocket mit dem in README beschriebenen JSON-Protokoll
"""
import asyncio
import base64
import copy
import hashlib
import json
import logging
import mimetypes
import os
import struct

from .dsp import apply_set, sanitize_state
from .system import SysInfo, Updater, power, version_info

log = logging.getLogger("voiceproc.server")
WS_GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_MSG = 1 << 20


class Store:
    """Aktueller Zustand und Presets, gespeichert als JSON."""

    def __init__(self, path, default_presets):
        self.path = path
        self.presets = default_presets
        self.preset = 0
        self.current = copy.deepcopy(default_presets[0]["state"])
        try:
            with open(path) as f:
                d = json.load(f)
            self.presets = [{"name": str(p.get("name", f"P{i+1}"))[:16], "state": sanitize_state(p.get("state"))}
                            for i, p in enumerate(d.get("presets", []))] or self.presets
            self.preset = min(int(d.get("preset", 0)), len(self.presets) - 1)
            self.current = sanitize_state(d.get("current", self.presets[self.preset]["state"]))
        except FileNotFoundError:
            pass
        except Exception as e:  # beschädigte Datei: mit Defaults weiter
            log.warning("Zustand nicht lesbar (%s), nehme Defaults", e)

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w") as f:
                json.dump({"current": self.current, "preset": self.preset, "presets": self.presets}, f, indent=1)
            os.replace(tmp, self.path)
        except OSError as e:  # z. B. schreibgeschütztes Dateisystem
            log.warning("Speichern fehlgeschlagen: %s", e)


class Client:
    def __init__(self, writer):
        self.writer = writer
        self.lock = asyncio.Lock()
        self.alive = True

    async def send(self, obj):
        if not self.alive:
            return
        data = json.dumps(obj, separators=(",", ":")).encode()
        n = len(data)
        if n < 126:
            hdr = struct.pack("!BB", 0x81, n)
        elif n < 65536:
            hdr = struct.pack("!BBH", 0x81, 126, n)
        else:
            hdr = struct.pack("!BBQ", 0x81, 127, n)
        try:
            async with self.lock:
                self.writer.write(hdr + data)
                await asyncio.wait_for(self.writer.drain(), 2.0)
        except Exception:
            self.alive = False

    async def send_raw(self, op, payload=b""):
        try:
            async with self.lock:
                self.writer.write(struct.pack("!BB", 0x80 | op, len(payload)) + payload)
                await self.writer.drain()
        except Exception:
            self.alive = False


async def ws_read(reader):
    """Liest eine vollständige Nachricht. Gibt (opcode, bytes) zurück."""
    buf, first_op = b"", None
    while True:
        b1, b2 = await reader.readexactly(2)
        op, fin, ln = b1 & 0x0F, b1 & 0x80, b2 & 0x7F
        if ln == 126:
            ln = struct.unpack("!H", await reader.readexactly(2))[0]
        elif ln == 127:
            ln = struct.unpack("!Q", await reader.readexactly(8))[0]
        if ln + len(buf) > MAX_MSG:
            raise ValueError("Nachricht zu gross")
        mask = await reader.readexactly(4) if b2 & 0x80 else None
        data = await reader.readexactly(ln)
        if mask and ln:
            m = (mask * (ln // 4 + 1))[:ln]
            data = (int.from_bytes(data, "big") ^ int.from_bytes(m, "big")).to_bytes(ln, "big")
        if op >= 0x8:  # Steuerframes stehen für sich
            return op, data
        if first_op is None:
            first_op = op
        buf += data
        if fin:
            return first_op, buf


class App:
    def __init__(self, chain, store, webroot, info):
        self.chain = chain
        self.store = store
        self.webroot = os.path.abspath(webroot)
        self.info = info
        self.clients = set()
        self._save_task = None
        self.sysinfo = SysInfo()
        self.updater = Updater()
        self.info["version"] = version_info()
        chain.set_state(store.current)

    # -- Zustand -----------------------------------------------------------
    def state_msg(self):
        return {"type": "state", "state": self.store.current, "presets": self.store.presets,
                "preset": self.store.preset, "info": self.info}

    def _schedule_save(self):
        if self._save_task:
            self._save_task.cancel()

        async def later():
            await asyncio.sleep(3)
            self.store.save()
        self._save_task = asyncio.create_task(later())

    async def broadcast(self, obj, skip=None):
        for c in list(self.clients):
            if c is not skip:
                await c.send(obj)

    async def on_message(self, client, msg):
        t = msg.get("type")
        st = self.store
        if t == "hello":
            await client.send(self.state_msg())
            await client.send(self.sysinfo.read())
            await client.send(self.updater.status())
        elif t == "update_status":
            await client.send(self.updater.status())
        elif t == "update_check":
            await asyncio.to_thread(self.updater.check)
            await self.broadcast(self.updater.status())
        elif t == "update_run":
            ok, message = await asyncio.to_thread(self.updater.run)
            await self.broadcast({"type": "notice", "ok": ok, "message": message})
            await self.broadcast(self.updater.status())
        elif t == "power":
            action = msg.get("action")
            if action in ("reboot", "poweroff"):
                await self.broadcast({"type": "notice", "ok": True,
                                      "message": "Rebooting ..." if action == "reboot" else "Shutting down ..."})
                ok, message = await asyncio.to_thread(power, action)
                await self.broadcast({"type": "notice", "ok": ok, "message": message})
        elif t == "set":
            try:
                v = apply_set(st.current, msg.get("path"), msg.get("value"))
            except (ValueError, TypeError, KeyError) as e:
                log.info("set abgelehnt: %s", e)
                return
            self.chain.set_state(st.current)
            self._schedule_save()
            await self.broadcast({"type": "set", "path": msg["path"], "value": v}, skip=client)
        elif t == "preset":
            i = int(msg.get("index", 0))
            if 0 <= i < len(st.presets):
                byp = st.current["bypass"]
                st.preset = i
                st.current = copy.deepcopy(st.presets[i]["state"])
                st.current["bypass"] = byp
                self.chain.set_state(st.current)
                self._schedule_save()
                await self.broadcast(self.state_msg())
        elif t == "save":
            i = int(msg.get("index", st.preset))
            if 0 <= i < len(st.presets):
                if isinstance(msg.get("state"), dict):
                    st.current = sanitize_state(msg["state"])
                    self.chain.set_state(st.current)
                snap = copy.deepcopy(st.current)
                snap["bypass"] = False
                st.presets[i]["state"] = snap
                st.preset = i
                st.save()
                await self.broadcast(self.state_msg())

    # -- Verbindungen ------------------------------------------------------
    async def handle(self, reader, writer):
        try:
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 10)
        except Exception:
            writer.close()
            return
        lines = head.decode("latin-1").split("\r\n")
        try:
            method, target, _ = lines[0].split(" ", 2)
        except ValueError:
            writer.close()
            return
        hdr = {}
        for ln in lines[1:]:
            if ":" in ln:
                k, v = ln.split(":", 1)
                hdr[k.strip().lower()] = v.strip()
        path = target.split("?", 1)[0]
        if path == "/ws" and "websocket" in hdr.get("upgrade", "").lower():
            await self._ws(reader, writer, hdr)
        else:
            await self._http(writer, method, path)

    async def _http(self, writer, method, path):
        if path in ("/", ""):
            path = "/index.html"
        fp = os.path.abspath(os.path.join(self.webroot, path.lstrip("/")))
        if method not in ("GET", "HEAD") or not fp.startswith(self.webroot + os.sep) or not os.path.isfile(fp):
            body = b"not found"
            writer.write(b"HTTP/1.1 404 Not Found\r\nContent-Length: 9\r\nConnection: close\r\n\r\n" + body)
        else:
            with open(fp, "rb") as f:
                body = f.read()
            ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
            if ctype.startswith("text/"):
                ctype += "; charset=utf-8"
            writer.write((f"HTTP/1.1 200 OK\r\nContent-Type: {ctype}\r\nContent-Length: {len(body)}\r\n"
                          "Cache-Control: no-cache\r\nConnection: close\r\n\r\n").encode())
            if method == "GET":
                writer.write(body)
        try:
            await writer.drain()
        finally:
            writer.close()

    async def _ws(self, reader, writer, hdr):
        key = hdr.get("sec-websocket-key", "").encode()
        accept = base64.b64encode(hashlib.sha1(key + WS_GUID).digest()).decode()
        writer.write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                      f"Sec-WebSocket-Accept: {accept}\r\n\r\n").encode())
        await writer.drain()
        client = Client(writer)
        self.clients.add(client)
        log.info("Client verbunden (%d)", len(self.clients))
        try:
            while client.alive:
                op, data = await ws_read(reader)
                if op == 0x8:
                    await client.send_raw(0x8)
                    break
                if op == 0x9:
                    await client.send_raw(0xA, data[:125])
                    continue
                if op != 0x1:
                    continue
                try:
                    msg = json.loads(data)
                except ValueError:
                    continue
                if isinstance(msg, dict):
                    await self.on_message(client, msg)
        except (asyncio.IncompleteReadError, ConnectionError, ValueError):
            pass
        finally:
            client.alive = False
            self.clients.discard(client)
            writer.close()
            log.info("Client getrennt (%d)", len(self.clients))

    async def ticker(self, hz=20):
        n = 0
        while True:
            await asyncio.sleep(1 / hz)
            n += 1
            if not self.clients:
                self.chain.read_meters()
                continue
            if n % (2 * hz) == 0:
                await self.broadcast(self.sysinfo.read())
            if n % (10 * hz) == 0 and self.updater.status()["running"]:
                await self.broadcast(self.updater.status())
            m = self.chain.read_meters()
            m["mode"] = self.info.get("mode")
            m["device"] = self.info.get("device")
            await self.broadcast(m)
            await self.broadcast(self.chain.spectrum())
            for c in [c for c in self.clients if not c.alive]:
                self.clients.discard(c)

    async def serve(self, host, port):
        srv = await asyncio.start_server(self.handle, host, port)
        log.info("Web-Oberfläche: http://%s:%d/", host if host != "0.0.0.0" else "<pi-adresse>", port)
        asyncio.create_task(self.ticker())
        async with srv:
            await srv.serve_forever()
