# MIC VOICE PROCESSOR

Sprachprozessor für den Amateurfunk auf Basis eines Raspberry Pi: Noise Gate, EQ, Kompressor, De-Esser und Limiter mit Spektrum-Anzeige. Bedient wird er über eine Weboberfläche im Stil des Shack-Servers.

![VOICE PROC im Betrieb: Pi Zero 2 W mit Scarlett Solo, Preset DX](docs/screenshot.png)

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

Farbschemata Lime, Petrol, Orange und Pink:

![Farbvarianten](docs/farbvarianten.png)

### System, Update und Ausschalten

Das Feld **SYSTEM** unten auf der Seite zeigt:
- **CPU, RAM und Temperatur** des Pi, alle 2 Sekunden aktualisiert
- **Stromversorgung**: Meldet der Pi Unterspannung, ist das Netzteil zu schwach. Das ist die häufigste Ursache für xruns.
- **Software-Update** wie beim SHACK-SERVER: *Prüfen* holt die Liste neuer Änderungen von GitHub, *Jetzt aktualisieren* spielt sie ein, prüft die neue Version mit den Tests und startet den Dienst neu. Schlagen die Tests fehl, bleibt die alte Version. Die Seite lädt danach von selbst neu. Protokoll: `/var/lib/voiceproc/update.log`.
- **Neustart und Ausschalten**, jeweils mit zweitem Tippen zur Bestätigung. Vor dem Ausstecken immer ausschalten, das schont die SD-Karte.

Dafür ist `/opt/voiceproc` eine Git-Kopie dieses Repos. Eine sudo-Regel (`deploy/sudoers-voiceproc`) erlaubt dem Dienst genau drei Befehle: `systemctl reboot`, `systemctl poweroff` und das Starten von `voiceproc-update.service`.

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

Unter [**Releases**](https://github.com/cgraf63/MIC-VOICE-PROCESSOR/releases) liegt ein fertiges Image `voiceproc-<version>-arm64.img.xz` auf Basis von Raspberry Pi OS Lite (64 Bit). Es läuft auf Pi Zero 2 W, 3, 4 und 5.

### Erster Start

1. Das Image mit dem **Raspberry Pi Imager** schreiben (*Eigenes Image verwenden*). Anpassungen im Imager sind nicht nötig, das WLAN richtest du per Hotspot ein.
2. Die Karte einstecken, das Scarlett per USB anschliessen und den Pi einschalten. Der erste Start dauert 1–2 Minuten.
3. Netzwerk:
   - **Mit Kabel** (Pi 4/5) direkt weiter zu Schritt 4.
   - **Ohne Kabel** erscheint nach etwa 1,5 Minuten das WLAN **VOICEPROC-Setup**. Mit dem Handy verbinden, die Einrichtungsseite öffnet sich (sonst `http://10.42.0.1` öffnen). Dort dein WLAN wählen, das Passwort eingeben und auf *Verbinden* tippen.
4. Im Browser **http://voiceproc.local:8080/** öffnen.

![WLAN-Einrichtung](docs/wlan-einrichtung.png)

**Ohne WLAN (portabel, Fieldday):** Ist kein bekanntes WLAN erreichbar, bleibt der Hotspot **VOICEPROC-Setup** offen. Die Audio-Verarbeitung läuft in jedem Fall weiter. Über den Hotspot erreichst du die Oberfläche direkt unter `http://10.42.0.1:8080/`, die Einrichtungsseite verlinkt sie auch. Solange ein Handy mit dem Hotspot verbunden ist, bleibt er stehen.

**Verhalten später:** Der Hotspot öffnet nur, wenn kein Netzwerk da ist. Mit gespeichertem WLAN wartet der Pi nach dem Start 3 Minuten, etwa weil der Router nach einem Stromausfall noch startet. Fällt das WLAN im Betrieb länger als 3 Minuten aus, öffnet der Hotspot wieder. Solange niemand den Hotspot benutzt, versucht der Pi alle 5 Minuten das gespeicherte WLAN erneut.

**Fehlersuche ohne Bildschirm:** Die WLAN-Einrichtung schreibt ein Protokoll auf die Boot-Partition: `voiceproc-log.txt`. Die Karte in den PC stecken und die Datei öffnen. Darin stehen die Verbindungsversuche, die IP-Adresse und die Signalstärke.

**Zero 2 W:** Er kann nur **2,4 GHz**. Das Stromsparen des WLAN-Chips ist im Image abgeschaltet. Scheitert die Verbindung bei Routern im WPA2/WPA3-Mischbetrieb, versucht es die Einrichtung automatisch ein zweites Mal mit WPA2.

**Service-Zugang (SSH):** SSH ist ausgeschaltet. Für den Zugang legst du auf der Boot-Partition (`bootfs`) eine Textdatei `voiceproc-access.txt` an:

```
user=admin
password=MeinGeheimnis123
```

Beim nächsten Start legt der Pi den Benutzer an (mit sudo), schaltet SSH ein und löscht die Datei wieder. Danach: `ssh admin@voiceproc.local`.

### Image bauen

GitHub: **Actions → Image bauen → Run workflow**, die Version ist optional, z. B. `0.2.0`. Nach etwa 20–40 Minuten liegt das Image im Release **v<version>**, zusammen mit einer `.sha256`- und einer `.info.txt`-Datei. Ein Tag `v0.2.0` löst den Bau ebenfalls aus.

Lokal unter Linux (root; auf x86 zusätzlich `qemu-user-static`):

```bash
sudo ./image/build.sh --version 0.2.0
```

| Datei | Zweck |
|---|---|
| `image/build.sh` | Basis-Image laden, vergrössern, im chroot anpassen, verkleinern, mit xz packen |
| `image/files/customize.sh` | läuft im Image: Pakete, Benutzer, Voice-Prozessor, Tests, Dienste |
| `image/files/wifi-setup.py` | Hotspot und Captive Portal für die WLAN-Wahl (nur Standardbibliothek) |
| `image/files/voiceproc-access.sh` | Service-Zugang über `voiceproc-access.txt` |

Das Image-System ist vom SHACK-SERVER-Image übernommen.

### Installation auf einem bestehenden Pi

```bash
git clone https://github.com/cgraf63/MIC-VOICE-PROCESSOR.git
cd MIC-VOICE-PROCESSOR
sudo ./deploy/install.sh
```

Das Skript installiert die Pakete, legt den Benutzer `voiceproc` an, legt in `/opt/voiceproc` eine Git-Kopie an (für das Update aus der Oberfläche), richtet Dienste und sudo-Regel ein und startet den Dienst. Danach ist die Oberfläche unter `http://<pi>:8080/` erreichbar.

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
- [x] Fertiges SD-Karten-Image mit WLAN-Einrichtung per Hotspot
- [x] Systemanzeige (CPU, RAM, Temperatur, Unterspannung), Software-Update, Neustart/Ausschalten
- [ ] Test auf dem Pi mit Scarlett Solo und FTDX10, Feinabstimmung der Presets
- [ ] Optional: schreibgeschütztes Dateisystem, Hotspot-Modus, Taster für Preset/Bypass

## Lizenz

MIT, siehe [LICENSE](LICENSE). Beiträge sind willkommen.
