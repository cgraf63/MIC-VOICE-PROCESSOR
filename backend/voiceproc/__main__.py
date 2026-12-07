"""Start:  python3 -m voiceproc [--device Scarlett] [--simulate] ...

Ohne --simulate wird die Soundkarte per sounddevice/PortAudio geöffnet:
Eingang -> Kette -> Ausgang (Mono, auf alle Ausgangskanäle verteilt).
"""
import argparse
import asyncio
import copy
import logging
import os
import threading
import time

import numpy as np

from .dsp import DEFAULT_STATE, FS, Chain, sanitize_state
from .server import App, Store

log = logging.getLogger("voiceproc")
HERE = os.path.dirname(os.path.abspath(__file__))


def _preset(name, **over):
    s = copy.deepcopy(DEFAULT_STATE)
    for mod, vals in over.items():
        s[mod].update(vals)
    return {"name": name, "state": sanitize_state(s)}


def _bands(hp, low, lowg, mid, midg, pres, presg, lp):
    return [{"id": "HPF", "type": "hp", "f": hp, "q": 0.71, "g": 0},
            {"id": "LOW", "type": "peak", "f": low, "q": 1.0, "g": lowg},
            {"id": "MID", "type": "peak", "f": mid, "q": 1.0, "g": midg},
            {"id": "PRES", "type": "peak", "f": pres, "q": 1.2, "g": presg},
            {"id": "LPF", "type": "lp", "f": lp, "q": 0.71, "g": 0}]


DEFAULT_PRESETS = [
    _preset("DX", comp={"thr": -30, "ratio": 6, "attack": 3, "release": 80, "makeup": 11},
            eq={"on": True, "bands": _bands(150, 300, -5, 1000, 0, 2200, 5, 2700)}),
    _preset("RAGCHEW", comp={"thr": -22, "ratio": 3, "attack": 8, "release": 140, "makeup": 6},
            deess={"thr": -30, "range": 3},
            eq={"on": True, "bands": _bands(100, 250, -2, 1000, 0, 2000, 2, 2900)}),
    _preset("CONTEST", comp={"thr": -34, "ratio": 8, "attack": 2, "release": 60, "makeup": 14},
            deess={"thr": -34, "range": 5},
            eq={"on": True, "bands": _bands(200, 350, -6, 1200, 1, 2300, 6, 2600)}),
]


def auto_block():
    try:
        with open("/proc/device-tree/model") as f:
            model = f.read()
    except OSError:
        return 256
    return 128 if ("Pi 4" in model or "Pi 5" in model or "Pi 500" in model or "Compute Module 4" in model
                   or "Compute Module 5" in model) else 256


def find_device(sd, name):
    if name is None:
        return None
    if name.isdigit():
        return int(name)
    for i, d in enumerate(sd.query_devices()):
        if name.lower() in d["name"].lower() and d["max_input_channels"] > 0 and d["max_output_channels"] > 0:
            return i
    raise SystemExit(f"Kein Audiogerät mit '{name}' gefunden. Liste: python3 -m voiceproc --list-devices")


def start_audio(chain, args):
    import sounddevice as sd
    dev = find_device(sd, args.device)
    info = sd.query_devices(dev if dev is not None else sd.default.device[0])
    in_ch = max(args.in_channel, 1)
    out_ch = max(1, min(2, int(info["max_output_channels"])))
    col = in_ch - 1

    def cb(indata, outdata, frames, t, status):
        if status:
            chain.xruns += 1
        try:
            outdata[:] = chain.process(indata[:, col])[:, None]
        except Exception:
            log.exception("Fehler in der Audio-Verarbeitung")
            outdata.fill(0)

    stream = sd.Stream(samplerate=FS, blocksize=args.block, device=(dev, dev), channels=(in_ch, out_ch),
                       dtype="float32", latency="low", callback=cb)
    stream.start()
    lat = stream.latency
    log.info("Audio: %s, %d Hz, Block %d, Latenz in/out %.1f/%.1f ms", info["name"], FS, args.block,
             lat[0] * 1000, lat[1] * 1000)
    return stream, {"mode": "audio", "device": info["name"], "fs": FS, "block": args.block}


def start_sim(chain, args):
    from .simsource import SpeechSim
    sim = SpeechSim()

    def run():
        n, nxt = args.block, time.perf_counter()
        while True:
            chain.process(sim.block(n))
            nxt += n / FS
            d = nxt - time.perf_counter()
            if d > 0:
                time.sleep(d)
            elif d < -0.5:
                nxt = time.perf_counter()
    threading.Thread(target=run, daemon=True).start()
    log.info("Simulation aktiv (keine Soundkarte)")
    return None, {"mode": "sim", "device": "Simulation", "fs": FS, "block": args.block}


def main():
    ap = argparse.ArgumentParser(prog="voiceproc", description="Mic Voice Processor für den Raspberry Pi")
    ap.add_argument("--device", default="Scarlett", help="Name (Teil) oder Nummer des Audiogeräts")
    ap.add_argument("--in-channel", type=int, default=2, help="Eingang des Mikrofons (Scarlett Solo 4: XLR = 2)")
    ap.add_argument("--block", default="auto", help="Blockgrösse in Samples oder 'auto' (128 auf Pi 4/5, sonst 256)")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--state", default=os.path.expanduser("~/.config/voiceproc/state.json"))
    ap.add_argument("--web", default=os.environ.get("VOICEPROC_WEB", os.path.join(HERE, "..", "..", "web")))
    ap.add_argument("--simulate", action="store_true", help="ohne Soundkarte mit synthetischer Stimme laufen")
    ap.add_argument("--list-devices", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    args.block = auto_block() if str(args.block) == "auto" else int(args.block)

    if args.list_devices:
        import sounddevice as sd
        print(sd.query_devices())
        return

    store = Store(args.state, DEFAULT_PRESETS)
    chain = Chain(store.current)
    chain.process(np.zeros(args.block, dtype=np.float32))  # Filter vorbereiten
    stream, info = start_sim(chain, args) if args.simulate else start_audio(chain, args)
    app = App(chain, store, args.web, info)
    try:
        asyncio.run(app.serve(args.host, args.port))
    except KeyboardInterrupt:
        pass
    finally:
        store.save()
        if stream is not None:
            stream.stop()
            stream.close()


if __name__ == "__main__":
    main()
