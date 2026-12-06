# MIC VOICE PROCESSOR

Sprachprozessor für den Amateurfunk auf Basis eines Raspberry Pi: Noise Gate, EQ, Kompressor, De-Esser und Limiter mit Spektrum-Anzeige. Bedient wird er über eine Weboberfläche im Stil des Shack-Servers.

![Farbvarianten](docs/farbvarianten.png)

## Signalweg

```
ATR1300x ──XLR──> Scarlett Solo (Mic-In) ──USB──> Raspberry Pi (DSP-Kette)
                                                        │
FTDX10 MIC <── bestehender Adapter <── Abschwächer −30…−40 dB <── Scarlett Line-Out 6,3 mm
```

- Die PTT läuft unverändert über den Fussschalter direkt am FTDX10. Der Pi hat keine Verbindung zum Transceiver.
- Der USB-Anschluss des FTDX10 bleibt frei für den PC.
- Notfall-Bypass: Das Mikrofon direkt in den Adapter stecken.

## Hardware

- Raspberry Pi 4 (oder Zero 2 W ohne Display, Bedienung per Browser)
- Focusrite Scarlett Solo (4. Generation): **Direct Monitor AUS, 48V AUS, Air AUS**
- Abschwächer: 4,7 kΩ in Reihe, 100 Ω gegen Masse (≈ −34 dB)
- Optional ein 1:1-Trenntrafo gegen Brummen, Ferrite auf allen Kabeln

## Kette und Startwerte (SSB)

| Modul | Werte |
|---|---|
| Gate | Threshold −45 dB, Hold 150 ms, Release 200 ms, Range −25 dB |
| EQ | Hochpass 120 Hz · −4 dB bei 250 Hz · +3 dB bei 2 kHz · Tiefpass 2,9 kHz |
| Kompressor | Ratio 4:1–6:1, 6–10 dB Gain-Reduktion, Attack 5 ms, Release 100 ms |
| De-Esser | 3 kHz, 2–4 dB |
| Limiter | −1 dBFS |

Am FTDX10 den internen Sprachprozessor und den Mikrofon-EQ ausschalten. Den ALC nur leicht ausschlagen lassen.

## Weboberfläche (`web/index.html`)

- Spektrum von 0 bis 4 kHz (vor und nach der Bearbeitung), EQ-Punkte zum Ziehen, Mausrad ändert Q
- Pegel- und Gain-Reduktions-Anzeigen, Presets DX, RAGCHEW und CONTEST, Bypass
- Farbschemata: Lime, Petrol, Orange, Pink (auch per URL `#theme=petrol`)
- Ohne Backend läuft die Seite im **DEMO**-Modus mit simulierter Stimme.

### WebSocket-Protokoll (`/ws`, JSON)

Server → Client
- `{type:"state", state:{...}}`
- `{type:"meters", in, out, gate, comp, deess, limit}`
- `{type:"spectrum", pre:[256], post:[256]}`: Werte in dB, Bins linear von 0 bis 4000 Hz

Client → Server
- `{type:"set", path:"comp.thr", value:-26}`
- `{type:"preset", index:1}`
- `{type:"save", index:1, state:{...}}`
- `{type:"hello"}`

## Status

- [x] Weboberfläche (Demo-Modus)
- [ ] Backend: Audio-Kette (LV2: LSP Gate, LSP Parametric EQ, LSP Compressor, Calf Deesser, Limiter)
- [ ] Python-Webserver mit WebSocket, Spektrum-Abgriff
- [ ] systemd-Dienst, schreibgeschütztes Dateisystem
