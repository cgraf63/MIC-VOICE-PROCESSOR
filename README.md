# MIC VOICE PROCESSOR

Voice processor for amateur radio on a Raspberry Pi: noise gate, EQ, compressor, de-esser and limiter with a spectrum display. It is operated from a web UI in the style of the SHACK-SERVER.

![VOICE PROC in operation: Pi Zero 2 W with Scarlett Solo, preset DX](docs/screenshot.png)

**Quick start (PDF):** [English](docs/quickstart/VOICE-PROC_QuickStart_EN.pdf) · [Deutsch](docs/quickstart/VOICE-PROC_Kurzanleitung_DE.pdf)

## Signal path

```
ATR1300x ──XLR──> Scarlett Solo (mic in) ──USB──> Raspberry Pi (DSP chain)
                                                        │
FTDX10 MIC <── existing adapter <── attenuator −30…−40 dB <── Scarlett line out 6.3 mm
```

- PTT stays on the foot switch, straight to the FTDX10. The Pi has no connection to the transceiver.
- The USB port of the FTDX10 stays free for the PC.
- Emergency bypass: plug the microphone straight into the adapter.

## Hardware

- Raspberry Pi Zero 2 W, 3, 4 or 5 (operated from a browser, no display needed)
- Focusrite Scarlett Solo (4th gen): **Direct Monitor OFF, 48V OFF, Air OFF**; microphone on **input 2** (XLR)
- Attenuator: 4.7 kΩ in series, 100 Ω to ground (≈ −34 dB)
- Optional: a 1:1 isolation transformer against hum, ferrites on all cables
- Pi Zero 2 W: Scarlett via a micro-USB **OTG** adapter on the **USB** socket (not PWR), power supply 5 V / 2.5 A

## Chain and starting values (SSB)

| Module | Values |
|---|---|
| Gate | threshold −45 dB, hold 150 ms, release 200 ms, range −25 dB |
| EQ | high-pass 120 Hz · −4 dB at 250 Hz · +3 dB at 2 kHz · low-pass 2.9 kHz |
| Compressor | ratio 4:1–6:1, 6–10 dB gain reduction, attack 5 ms, release 100 ms |
| De-esser | 3 kHz, 2–4 dB |
| Limiter | −1 dBFS |

On the FTDX10, switch off the internal speech processor and the mic EQ. Let the ALC move only slightly.

## Web UI (`web/index.html`)

- Spectrum 0 to 4 kHz (before and after processing), drag the EQ points, scroll wheel changes Q
- Level and gain reduction meters, presets DX, RAGCHEW and CONTEST, bypass
- Colour themes lime, petrol, orange and pink (also via URL, e.g. `#theme=petrol`)
- Without a backend the page runs in **DEMO** mode with a simulated voice.

![Colour themes](docs/color-themes.png)

### System, update and shutdown

The **SYSTEM** panel at the bottom of the page shows:
- **CPU, RAM and temperature** of the Pi, refreshed every 2 seconds
- **Power supply**: if the Pi reports undervoltage, the power supply is too weak – the most common cause of xruns.
- **Software update** as on the SHACK-SERVER: *CHECK* fetches the list of new changes from GitHub, *UPDATE NOW* installs them, tests the new version and restarts the service. If the tests fail, the old version stays. The page then reloads by itself. Log: `/var/lib/voiceproc/update.log`.
- **Reboot and shut down**, each confirmed by a second tap. Always shut down before unplugging – it protects the SD card.

For this, `/opt/voiceproc` is a git checkout of this repo. A sudo rule (`deploy/sudoers-voiceproc`) allows the service exactly three commands: `systemctl reboot`, `systemctl poweroff` and starting `voiceproc-update.service`.

### WebSocket protocol (`/ws`, JSON)

Server → client
- `{type:"state", state:{...}, presets:[...], preset, info}`
- `{type:"meters", in, out, gate, comp, deess, limit, xruns, mode, device}`
- `{type:"spectrum", pre:[256], post:[256]}`: values in dB, bins linear from 0 to 4000 Hz
- `{type:"sys", cpu, mem_used, mem_total, temp, power, uptime}`
- `{type:"update", ...}`, `{type:"notice", ok, message}`

Client → server
- `{type:"set", path:"comp.thr", value:-26}`
- `{type:"preset", index:1}`
- `{type:"save", index:1, state:{...}}`
- `{type:"update_check"}`, `{type:"update_run"}`, `{type:"power", action:"reboot"|"poweroff"}`
- `{type:"hello"}`

## Backend (`backend/`)

The backend is a single Python program. The audio chain uses numpy/scipy, the web server and WebSocket use only the standard library, the sound card runs via `sounddevice` (PortAudio).

| Stage | Implementation |
|---|---|
| Noise gate | peak detector on the input, hold, attack/release, range |
| EQ | RBJ biquads: HPF and LPF at 24 dB/oct, 3 peaking bands, exactly like the curve in the UI |
| Compressor | RMS detector, 6 dB soft knee, attack/release, make-up |
| De-esser | split band: the band-pass part around the chosen frequency is reduced dynamically |
| Limiter | ceiling −1 dBFS with one block of look-ahead, then a hard safety clip |

Control values are computed per block and interpolated within the block. At block 256 (48 kHz) the chain adds about 2 blocks (≈ 11 ms), plus the sound card buffer. Bypass has the same latency, so switching does not click.

Without a sound card the UI keeps running (status **NO AUDIO**) and the device is searched for every 5 seconds; plugging in or pulling out the Scarlett is detected.

## Ready-made image (recommended)

The image `voiceproc-<version>-arm64.img.xz` is based on Raspberry Pi OS Lite (64-bit) and runs on the Pi Zero 2 W, 3, 4 and 5. It is built in a separate, private repo: it clones this repo to `/opt/voiceproc` and installs via `deploy/install.sh --image`, so later updates come straight from **SYSTEM → Software update** in the UI.

### First start

1. Write the image with the **Raspberry Pi Imager** (*Use custom*). No customisation in the Imager needed – the Wi-Fi is set up via the hotspot.
2. Insert the card, connect the Scarlett via USB and power up the Pi. The first start takes 1–2 minutes.
3. Network:
   - **With a cable** (Pi 4/5): go straight to step 4.
   - **Without a cable**, the Wi-Fi **VOICEPROC-Setup** appears after about 1.5 minutes. Join it with your phone; the setup page opens (otherwise open `http://10.42.0.1`). Choose your Wi-Fi, enter the password and tap *Connect*.
4. Open **http://voiceproc.local:8080/** in the browser.

![Wi-Fi setup](docs/wifi-setup.png)

**Without Wi-Fi (portable, field day):** if no known Wi-Fi is in range, the hotspot **VOICEPROC-Setup** stays open. The audio processing keeps running in any case. Over the hotspot the UI is at `http://10.42.0.1:8080/`; the setup page links to it too. As long as a phone is connected to the hotspot, it stays up.

**Later on:** the hotspot only opens when there is no network. With a saved Wi-Fi the Pi waits 3 minutes after boot, e.g. while the router is still starting after a power cut. If the Wi-Fi drops for more than 3 minutes during operation, the hotspot opens again. While nobody uses the hotspot, the Pi retries the saved Wi-Fi every 5 minutes.

**Troubleshooting without a screen:** the Wi-Fi setup and the service access write a log to the boot partition: `voiceproc-log.txt`. Put the card into a PC and open the file – it lists the connection attempts, the IP address and the signal strength.

**Zero 2 W:** it only supports **2.4 GHz**. Wi-Fi power saving is switched off in the image. If the connection fails on routers in mixed WPA2/WPA3 mode, the setup automatically tries a second time with WPA2.

**Service access (SSH):** SSH is off. For access, create a text file `voiceproc-access.txt` on the boot partition (`bootfs`):

```
user=admin
password=MySecret123
```

At the next boot the Pi creates the user (with sudo), switches SSH on and deletes the file again. Then: `ssh admin@voiceproc.local`.

### Installing on an existing Pi

```bash
sudo apt-get install -y git
git clone https://github.com/cgraf63/MIC-VOICE-PROCESSOR.git
cd MIC-VOICE-PROCESSOR
sudo ./deploy/install.sh
```

The script installs the packages, creates the user `voiceproc`, sets up a git checkout in `/opt/voiceproc` (for the update from the UI), installs the services and the sudo rule and starts the service. The UI is then at `http://<pi>:8080/`.

- Settings: `/etc/default/voiceproc` (device, input channel, block size, port), then `sudo systemctl restart voiceproc`
- On the **Scarlett Solo 4th gen** the XLR input is channel **2** (default), on the Solo 3rd gen channel 1.
- Log: `journalctl -u voiceproc -f`
- Block size: `auto` picks 128 on a Pi 4/5 and 256 on a Zero 2 W/Pi 3. If the UI shows xruns, increase the block size.
- Raspberry Pi OS **Lite** is recommended. If PipeWire/PulseAudio is running, it may hold the sound card.
- The page loads its fonts from the internet. Without internet in the shack, fallback fonts appear; everything works the same.

### Testing without a sound card (PC or Pi)

```bash
cd backend
python3 -m voiceproc --simulate --port 8080      # synthetic voice, http://localhost:8080/
python3 -m tests.test_dsp                        # offline tests of the chain
```

## Quick start PDF

`docs/quickstart/quickstart.py` builds the one-page quick start in English and German (layout as for the SHACK-SERVER and YAESU-REMOTE):

```bash
python3 docs/quickstart/quickstart.py
```

## Status

- [x] Web UI with colour themes
- [x] Audio chain, web server with WebSocket, presets with storage
- [x] systemd service and install script
- [x] Ready-made SD card image with Wi-Fi setup via hotspot (separate repo)
- [x] System panel (CPU, RAM, temperature, undervoltage), software update, reboot/shutdown
- [x] Tested on a Pi Zero 2 W with Scarlett Solo
- [ ] Fine-tuning of the presets on the air
- [ ] Optional: read-only file system, button for preset/bypass

## Licence

MIT, see [LICENSE](LICENSE). Contributions are welcome.
