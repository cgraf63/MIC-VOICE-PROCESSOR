#!/usr/bin/env python3
"""
VOICE PROC quick start (one A4 page): from the ready-made image to the
processed voice on the transceiver. Layout after the SHACK-SERVER and
YAESU-REMOTE quick starts.

    python3 docs/quickstart/quickstart.py
        -> docs/quickstart/VOICE-PROC_QuickStart_EN.pdf
           docs/quickstart/VOICE-PROC_Kurzanleitung_DE.pdf

Needs: Python package playwright + Chromium (python -m playwright
install chromium, or CHROME=/path/to/chrome); font "Inter" if installed
(else Helvetica / Arial). Text in TEXT, layout in CSS - both languages
from one template.
"""

import html
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent

PRODUCT = "VOICE PROC"
URL = "github.com/cgraf63/MIC-VOICE-PROCESSOR"

TEXT = {
    "en": {
        "file": "VOICE-PROC_QuickStart_EN.pdf",
        "title": "Quick start",
        "subtitle": "Voice processor for the shack – gate, EQ, compressor, de-esser on a Raspberry Pi",
        "need_title": "You need",
        "need": [
            "<b>Raspberry Pi Zero 2 W</b> (also Pi 3 / 4 / 5)",
            "<b>microSD card</b> 8 GB or more, ideally A1 / A2",
            "<b>Power supply</b> 5 V / 2.5 A (also powers the Scarlett)",
            "<b>Scarlett Solo</b> (4th gen), on the Zero 2 W via a <b>micro-USB OTG</b> adapter",
            "<b>XLR cable</b>, <b>6.3 mm cable</b>, <b>attenuator</b> −30…−40 dB",
            "the image <b>voiceproc-x.y.z-arm64.img.xz</b>, a <b>phone</b>",
        ],
        "wire_title": "Wiring",
        "wire": ["Microphone", "Scarlett input 2 (XLR)", "Pi – USB socket", "Scarlett output 1 (6.3 mm)",
                 "Attenuator −30…−40 dB", "Transceiver MIC"],
        "usb": "USB",
        "set_title": "Scarlett settings",
        "set_rows": [("48V", "OFF"), ("Air", "OFF"), ("Direct Monitor", "OFF"),
                     ("Gain input 2", "peaks ≈ −12 dBFS")],
        "set_note": "PTT stays on the transceiver. Switch off its own speech processor and mic EQ.",
        "steps": [
            ("Write the card",
             "Open the <b>Raspberry Pi Imager</b> → choose the model → operating system: "
             "<b>Use custom</b> → choose the <b>.img.xz</b> → storage → <b>Write</b>. "
             "No customisation (Wi-Fi, user) needed – the box does that itself."),
            ("Connect and power on",
             "Card into the Pi, the Scarlett to the <b>USB</b> socket of the Zero 2 W (not PWR), "
             "microphone into <b>input 2</b>. Then power the Pi. The first start takes 1–2 minutes."),
            ("Wi-Fi",
             "After about 1.5 minutes the Wi-Fi <b>VOICEPROC-Setup</b> appears. Join it with your phone, "
             "the Wi-Fi page opens (otherwise <b>http://10.42.0.1</b>): your Wi-Fi (2.4 GHz), password, "
             "<b>Connect</b>. In the field without Wi-Fi: stay on the hotspot and open <b>http://10.42.0.1:8080</b>."),
            ("Open VOICE PROC",
             "In a browser (PC, tablet or phone in the same network):"
             "<span class='url'>http://voiceproc.local:8080</span>"
             "At the top right <b>LIVE · PI</b> shows the Scarlett is found. Set the gain, pick a preset "
             "(<b>RAGCHEW</b>, <b>DX</b>, <b>CONTEST</b>) and fine-tune with the EQ points in the spectrum."),
            ("On the air – and always up to date",
             "Scarlett <b>output 1</b> → attenuator → transceiver MIC. Adjust <b>MIC GAIN</b> so the ALC only "
             "moves slightly. New version: <b>SYSTEM → CHECK → UPDATE NOW</b>. Before unplugging: "
             "<b>SYSTEM → SHUT DOWN</b>."),
        ],
        "help_title": "If something does not work",
        "help": [
            ("voiceproc.local does not open (often on Android)",
             "IP address from your router or the phone's list: <b>http://&lt;IP&gt;:8080</b>."),
            ("The setup Wi-Fi comes back",
             "Wrong password, or a 5 GHz network – the Zero 2 W only supports 2.4 GHz. Join again and retry."),
            ("Top right shows NO AUDIO",
             "Scarlett on the Zero's <b>USB</b> socket, with an <b>OTG</b> adapter? It is found within 5 seconds."),
            ("Crackling, xruns, UNDERVOLTAGE",
             "The power supply is too weak – use 5 V / 2.5 A or more, short cable."),
            ("Service access (SSH)",
             "Put a file <b>voiceproc-access.txt</b> with <i>user=admin</i> and <i>password=…</i> on the "
             "<b>bootfs</b> partition of the card – read at boot and deleted."),
            ("Log without a screen",
             "<b>voiceproc-log.txt</b> on the <b>bootfs</b> partition: Wi-Fi attempts, IP address, access."),
        ],
        "more": "More:",
    },
    "de": {
        "file": "VOICE-PROC_Kurzanleitung_DE.pdf",
        "title": "Kurzanleitung",
        "subtitle": "Sprachprozessor fürs Shack – Gate, EQ, Kompressor, De-Esser auf dem Raspberry Pi",
        "need_title": "Du brauchst",
        "need": [
            "<b>Raspberry Pi Zero 2 W</b> (auch Pi 3 / 4 / 5)",
            "<b>microSD-Karte</b> ab 8 GB, am besten A1 / A2",
            "<b>Netzteil</b> 5 V / 2,5 A (versorgt auch das Scarlett)",
            "<b>Scarlett Solo</b> (4. Gen.), am Zero 2 W über <b>Micro-USB-OTG</b>-Adapter",
            "<b>XLR-Kabel</b>, <b>6,3-mm-Kabel</b>, <b>Abschwächer</b> −30…−40 dB",
            "das Image <b>voiceproc-x.y.z-arm64.img.xz</b>, ein <b>Handy</b>",
        ],
        "wire_title": "Verkabelung",
        "wire": ["Mikrofon", "Scarlett Eingang 2 (XLR)", "Pi – Buchse USB", "Scarlett Ausgang 1 (6,3 mm)",
                 "Abschwächer −30…−40 dB", "Transceiver MIC"],
        "usb": "USB",
        "set_title": "Scarlett-Einstellungen",
        "set_rows": [("48V", "AUS"), ("Air", "AUS"), ("Direct Monitor", "AUS"),
                     ("Gain Eingang 2", "Spitzen ≈ −12 dBFS")],
        "set_note": "Die PTT bleibt am Transceiver. Dessen Sprachprozessor und Mikrofon-EQ ausschalten.",
        "steps": [
            ("Karte schreiben",
             "<b>Raspberry Pi Imager</b> öffnen → Modell wählen → Betriebssystem: "
             "<b>Eigenes Image verwenden</b> → die <b>.img.xz</b> wählen → Speicher → <b>Schreiben</b>. "
             "Keine Anpassungen nötig (WLAN, Benutzer) – das macht die Box selbst."),
            ("Anschliessen und einschalten",
             "Karte in den Pi, das Scarlett an die Buchse <b>USB</b> des Zero 2 W (nicht PWR), "
             "Mikrofon in <b>Eingang 2</b>. Dann den Pi mit Strom versorgen. Der erste Start dauert 1–2 Minuten."),
            ("WLAN",
             "Nach etwa 1,5 Minuten erscheint das WLAN <b>VOICEPROC-Setup</b>. Mit dem Handy verbinden, "
             "die WLAN-Seite öffnet sich (sonst <b>http://10.42.0.1</b>): eigenes WLAN (2,4 GHz), Passwort, "
             "<b>Connect</b>. Unterwegs ohne WLAN: im Hotspot bleiben und <b>http://10.42.0.1:8080</b> öffnen."),
            ("VOICE PROC öffnen",
             "Im Browser (PC, Tablet oder Handy im selben Netz):"
             "<span class='url'>http://voiceproc.local:8080</span>"
             "Oben rechts zeigt <b>LIVE · PI</b>, dass das Scarlett gefunden ist. Gain einstellen, Preset wählen "
             "(<b>RAGCHEW</b>, <b>DX</b>, <b>CONTEST</b>) und mit den EQ-Punkten im Spektrum feinabstimmen."),
            ("Auf Sendung – und immer aktuell",
             "Scarlett <b>Ausgang 1</b> → Abschwächer → Transceiver MIC. <b>MIC GAIN</b> so einstellen, dass die ALC "
             "nur leicht ausschlägt. Neue Version: <b>SYSTEM → CHECK → UPDATE NOW</b>. Vor dem Ausstecken: "
             "<b>SYSTEM → SHUT DOWN</b>."),
        ],
        "help_title": "Wenn etwas nicht klappt",
        "help": [
            ("voiceproc.local geht nicht (oft bei Android)",
             "IP-Adresse aus dem Router oder der Liste des Handys: <b>http://&lt;IP&gt;:8080</b>."),
            ("Setup-WLAN kommt wieder",
             "Passwort falsch oder 5-GHz-Netz – der Zero 2 W kann nur 2,4 GHz. Nochmals verbinden."),
            ("Oben rechts steht NO AUDIO",
             "Scarlett an der Buchse <b>USB</b> des Zero, mit <b>OTG</b>-Adapter? Es wird nach 5 Sekunden gefunden."),
            ("Knacken, xruns, UNDERVOLTAGE",
             "Netzteil zu schwach – 5 V / 2,5 A oder mehr, kurzes Kabel."),
            ("Service-Zugang (SSH)",
             "Datei <b>voiceproc-access.txt</b> mit <i>user=admin</i> und <i>password=…</i> auf die Partition "
             "<b>bootfs</b> der Karte legen – wird beim Start gelesen und gelöscht."),
            ("Protokoll ohne Bildschirm",
             "<b>voiceproc-log.txt</b> auf der Partition <b>bootfs</b>: WLAN-Versuche, IP-Adresse, Zugang."),
        ],
        "more": "Mehr:",
    },
}

ACCENT = "#4e8c10"      # print-safe lime (the UI lime is too light on paper)
ACCENT_DARK = "#3a6a0a"
LIME = "#a6ff2e"

CSS = f"""
@page {{ size: A4; margin: 0; }}
* {{ box-sizing: border-box; }}
html {{ font-family: "Inter", "Helvetica Neue", Arial, sans-serif; color: #1c2530;
       -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ margin: 0; width: 210mm; height: 297mm; position: relative; overflow: hidden; }}
.head {{ background: #070b06; color: #e8f1e0; padding: 10mm 14mm 7mm; display: flex; align-items: center; gap: 7mm; }}
.head .logo {{ width: 22mm; height: 22mm; flex: none; }}
.head .logo svg {{ width: 100%; height: 100%; }}
.head .brand {{ font-size: 9pt; letter-spacing: 3px; color: {LIME}; font-weight: 700; }}
.head .brand span {{ color: #7d8f72; }}
.head h1 {{ margin: 1mm 0 1.5mm; font-size: 25pt; color: #fff; letter-spacing: -0.3px; }}
.head p {{ margin: 0; font-size: 11pt; color: #a3b597; }}
.main {{ padding: 6mm 14mm 0; display: grid; grid-template-columns: 1fr 60mm; gap: 8mm; }}
.steps {{ display: grid; gap: 3.2mm; align-content: start; }}
.step {{ display: grid; grid-template-columns: 10mm 1fr; gap: 4mm; }}
.num {{ width: 10mm; height: 10mm; border-radius: 50%; background: {ACCENT}; color: #fff;
       font-weight: 800; font-size: 13pt; display: flex; align-items: center; justify-content: center; }}
.step h2 {{ margin: 0.8mm 0 1mm; font-size: 12pt; color: {ACCENT_DARK}; }}
.step p {{ margin: 0; font-size: 9pt; line-height: 1.45; }}
.url {{ display: block; margin: 1.6mm 0; padding: 1.8mm 3.5mm; border-radius: 2mm; background: #070b06;
       color: {LIME}; font-weight: 700; font-size: 12pt; letter-spacing: .2px; }}
.side {{ display: grid; gap: 3.5mm; align-content: start; }}
.box {{ background: #f3f7ef; border: 1px solid #d5e0cb; border-radius: 3mm; padding: 3.5mm 4mm; }}
.box h3 {{ margin: 0 0 2.5mm; font-size: 10.5pt; color: {ACCENT_DARK}; text-transform: uppercase; letter-spacing: 1px; }}
.box ul {{ margin: 0; padding-left: 4mm; font-size: 8.6pt; line-height: 1.45; }}
.box li {{ margin-bottom: 1.2mm; }}
.wire svg {{ display: block; width: 100%; height: auto; margin: 0 0 3mm; }}
.wire table {{ width: 100%; border-collapse: collapse; font-size: 8.2pt; margin: 1mm 0 1.5mm; }}
.wire td {{ padding: .4mm 1mm; border-bottom: 1px solid rgba(0,0,0,.08); }}
.wire td:first-child {{ font-weight: 700; white-space: nowrap; }}
.wire td:last-child {{ color: #3e5a28; text-align: right; }}
.wire h4 {{ margin: 2mm 0 1mm; font-size: 9pt; color: {ACCENT_DARK}; }}
.wire p {{ margin: 0; font-size: 7.8pt; line-height: 1.4; color: #3a4652; }}
.help {{ margin: 5mm 14mm 0; border-top: 2px solid {ACCENT}; padding-top: 4mm; }}
.help h3 {{ margin: 0 0 3mm; font-size: 11pt; color: {ACCENT_DARK}; }}
.help-grid {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 2.5mm 6mm; font-size: 8.3pt; line-height: 1.4; }}
.help-grid b.t {{ display: block; color: #1c2530; margin-bottom: .5mm; }}
.foot {{ position: absolute; left: 14mm; right: 14mm; bottom: 8mm; display: flex; justify-content: space-between;
        font-size: 8pt; color: #5d6b78; border-top: 1px solid #d5e0cb; padding-top: 3mm; }}
.foot .link {{ color: {ACCENT}; font-weight: 600; }}
"""


def wire_box(t: dict) -> str:
    """signal chain as a small column of boxes, plus the Scarlett settings"""

    labels = t["wire"]
    h, gap, y0 = 13, 5.5, 2
    parts = []
    for i, lab in enumerate(labels):
        y = y0 + i * (h + gap)
        pi = i == 2
        fill = "#070b06" if pi else "#ffffff"
        stroke = ACCENT if not pi else "#070b06"
        color = LIME if pi else "#1c2530"
        parts.append(f"<rect x='2' y='{y}' width='156' height='{h}' rx='3' fill='{fill}' stroke='{stroke}' stroke-width='1.2'/>"
                     f"<text x='80' y='{y + h / 2 + 3.3}' font-size='9' font-weight='700' text-anchor='middle' "
                     f"fill='{color}'>{html.escape(lab)}</text>")
        if i < len(labels) - 1:
            ya, yb = y + h + 1, y + h + gap - 1
            parts.append(f"<line x1='80' y1='{ya}' x2='80' y2='{yb - 2}' stroke='{ACCENT}' stroke-width='1.4'/>"
                         f"<path d='M76 {yb - 3} L80 {yb} L84 {yb - 3}' fill='none' stroke='{ACCENT}' stroke-width='1.4'/>")
            if i in (1, 2):
                parts.append(f"<text x='88' y='{(ya + yb) / 2 + 2.5}' font-size='7' fill='#5d6b78'>{html.escape(t['usb'])}</text>")
    total = y0 + len(labels) * (h + gap) - gap + 2
    svg = f"<svg viewBox='0 0 160 {total}' xmlns='http://www.w3.org/2000/svg'>{''.join(parts)}</svg>"
    rows = "".join(f"<tr><td>{html.escape(k)}</td><td>{html.escape(v)}</td></tr>" for k, v in t["set_rows"])
    return (f"<div class='box wire'><h3>{html.escape(t['wire_title'])}</h3>{svg}"
            f"<h4>{html.escape(t['set_title'])}</h4><table>{rows}</table><p>{html.escape(t['set_note'])}</p></div>")


def page_html(lang: str, logo: str, version: str) -> str:

    t = TEXT[lang]

    steps = "".join(
        f"<div class='step'><div class='num'>{i}</div><div><h2>{html.escape(title)}</h2><p>{body}</p></div></div>"
        for i, (title, body) in enumerate(t["steps"], 1))
    need = "".join(f"<li>{item}</li>" for item in t["need"])
    help_items = "".join(f"<div><b class='t'>{html.escape(title)}</b>{body}</div>" for title, body in t["help"])

    return f"""<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<div class="head">
  <div class="logo">{logo}</div>
  <div><div class="brand"><span>SHACK-SERVER ·</span> {PRODUCT}</div><h1>{html.escape(t['title'])}</h1><p>{html.escape(t['subtitle'])}</p></div>
</div>
<div class="main">
  <div class="steps">{steps}</div>
  <div class="side"><div class="box"><h3>{html.escape(t['need_title'])}</h3><ul>{need}</ul></div>{wire_box(t)}</div>
</div>
<div class="help"><h3>{html.escape(t['help_title'])}</h3><div class="help-grid">{help_items}</div></div>
<div class="foot">
  <span>{html.escape(t['more'])} <span class="link">{URL}</span></span>
  <span>{PRODUCT}{(' · ' + html.escape(version)) if version else ''}</span>
</div>
</body></html>"""


def version() -> str:
    try:
        out = subprocess.run(["git", "-C", str(REPO), "log", "-1", "--format=%cs"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
        return out
    except Exception:
        return ""


def main() -> None:
    from playwright.sync_api import sync_playwright

    logo = (REPO / "web" / "assets" / "shack-server-logo.svg").read_text()
    chrome = os.environ.get("CHROME")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chrome) if chrome else playwright.chromium.launch()
        try:
            for lang, t in TEXT.items():
                page = browser.new_page()
                page.set_content(page_html(lang, logo, version()), wait_until="load")
                page.pdf(path=str(HERE / t["file"]), format="A4", print_background=True,
                         margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
                page.close()
                print(f"{lang}: {HERE / t['file']}")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
