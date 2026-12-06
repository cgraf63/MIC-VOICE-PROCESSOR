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

## Backend (`backend/`)

Das Backend ist ein einziges Python-Programm. Die Audio-Kette rechnet mit numpy/scipy, Webserver und WebSocket nutzen nur die Standardbibliothek, die Soundkarte läuft über `sounddevice` (PortAudio).

| Stufe | Umsetzung |
|---|---|
| Noise Gate | Spitzenwert-Detektor auf dem Eingang, Hold, Attack/Release, Range |
| EQ | RBJ-Biquads: HPF und LPF mit 24 dB/Okt, 3 Glocken, genau wie die Kurve in der GUI |
| Kompressor | RMS-Detektor, 6 dB Soft-Knee, Attack/Release, Makeup |
| De-Esser | Split-Band: Der Bandpass-Anteil um die gewählte Frequenz wird dynamisch abgesenkt |
| Limiter | Decke −1 dBFS mit 1 Block Vorschau, danach eine harte Sicherheitsgrenze |

Die Regelgrössen werden pro Block berechnet und innerhalb des Blocks interpoliert. Bei Block 256 (48 kHz) beträgt die Laufzeit der Kette etwa 2 Blöcke (≈ 11 ms), dazu kommt der Puffer der Soundkarte. Bypass hat dieselbe Laufzeit, deshalb klickt das Umschalten nicht.

## Fertiges Image (empfohlen)

Unter [**Releases**](https://github.com/cgraf63/MIC-VOICE-PROCESSOR/releases) liegt ein fertiges Image `voiceproc-vX.Y.Z.img.xz` auf Basis von Raspberry Pi OS Lite (Trixie, 64 Bit). Es läuft auf Pi Zero 2 W, 3, 4 und 5.

1. Den **Raspberry Pi Imager** starten, *Betriebssystem* → *Eigenes Image verwenden* → die `.img.xz`-Datei wählen.
2. In den **Anpassungen** WLAN (Land CH), Benutzer mit Passwort und bei Bedarf SSH einstellen. Den Hostnamen `voiceproc` beibehalten.
3. Die Karte in den Pi stecken, das Scarlett per USB anschliessen und den Pi einschalten. Der erste Start dauert 1–2 Minuten.
4. Im Browser **http://voiceproc.local/** öffnen. Unter Windows ohne Bonjour die IP-Adresse aus dem Router verwenden.

Ohne Anpassungen bleibt das Benutzerkonto gesperrt. Die Weboberfläche funktioniert trotzdem, beim Pi 4/5 dann über Ethernet.

Das Image baut GitHub Actions automatisch (`.github/workflows/image.yml`, mit [pi-gen](https://github.com/RPi-Distro/pi-gen)), sobald ein Tag `v*` gepusht wird. Ein neues Release erstellst du so:

```bash
git tag v0.2.0 && git push origin v0.2.0
```

### Installation auf einem bestehenden Pi

```bash
git clone https://github.com/cgraf63/MIC-VOICE-PROCESSOR.git
cd MIC-VOICE-PROCESSOR
sudo ./deploy/install.sh
```

Das Skript installiert die Pakete, legt den Benutzer `voiceproc` an, kopiert alles nach `/opt/voiceproc` und startet den Dienst. Danach ist die Oberfläche unter `http://<pi>/` erreichbar.

- Einstellungen: `/etc/default/voiceproc` (Gerät, Eingangskanal, Blockgrösse, Port), danach `sudo systemctl restart voiceproc`
- Beim **Scarlett Solo 4. Gen.** ist der XLR-Eingang Kanal **2** (Voreinstellung), beim Solo 3. Gen. Kanal 1.
- Log: `journalctl -u voiceproc -f`
- Blockgrösse: `auto` wählt 128 auf Pi 4/5 und 256 auf Zero 2 W/Pi 3. Zeigt die GUI xruns an, die Blockgrösse erhöhen.
- Empfohlen ist Raspberry Pi OS **Lite**. Läuft PipeWire/PulseAudio, belegt es die Soundkarte möglicherweise.
- Die Schriften lädt die Seite aus dem Netz. Ohne Internet im Shack erscheinen Ersatzschriften, die Funktion ist dieselbe.

### Ohne Soundkarte testen (PC oder Pi)

```bash
cd backend
python3 -m voiceproc --simulate --port 8080      # synthetische Stimme, http://localhost:8080/
python3 -m tests.test_dsp                        # Offline-Tests der Kette
```

## Status

- [x] Weboberfläche mit Farbschemata
- [x] Audio-Kette, Webserver mit WebSocket, Presets mit Speicherung
- [x] systemd-Dienst und Installationsskript
- [x] Fertiges SD-Karten-Image über GitHub Actions
- [ ] Test auf dem Pi mit Scarlett Solo und FTDX10, Feinabstimmung der Presets
- [ ] Optional: schreibgeschütztes Dateisystem, Hotspot-Modus, Taster für Preset/Bypass

## Lizenz

MIT, siehe [LICENSE](LICENSE). Beiträge sind willkommen.
