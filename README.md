# Audio Steganography (Enigma Stego)

[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![PyPI](https://img.shields.io/pypi/v/enigma-stego.svg)](https://pypi.org/project/enigma-stego/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Releases](https://img.shields.io/github/v/release/boshra973/Audio_Steganography)](https://github.com/boshra973/Audio_Steganography/releases/tag/v1.0.0)

A Direct Sequence Spread Spectrum (DSSS) audio steganography tool that hides short text messages inside 16-bit PCM WAV files and recovers them **blindly**, without needing the original cover audio.

## Features

- **DSSS embedding**: the message is spread with a key-derived chip sequence (LFSR-based) and added to the cover audio at a power set by a target SNR.
- **Blind extraction**: decoding needs only the stego file and the secret key, not the original song.
- **Integrity check**: the decoder compares a frame check sequence (FCS) to confirm the message was recovered correctly.
- **Robustness testing**: `AttackChannel` simulates a 15 kHz low-pass filter, MP3 compression (128k), or both, and reports the bit error rate (BER). SNR is measured when the original cover is supplied.
- **PDF report**: SNR, BER per attack, and original vs. decoded bit streams.
- **GUI**: hide, reveal, and attack lab pages, with a built-in audio player.
- **CLI**: menu-driven terminal interface.
- **Installable library**: `pip install enigma-stego`.

**Limits and targets**

- Message size: up to 128 bytes.
- Cover file: 16-bit PCM stereo WAV.
- Targets: SNR > 35 dB, BER < 1 % after a 15 kHz low-pass filter and 128 kbps MP3.

## Project Structure

```text
Audio_Steganography/
├── enigma_stego/          # Core installable DSSS steganography package
│   ├── __init__.py
│   ├── AttackChannel.py   # Attack/robustness simulations (uses ffmpeg for MP3)
│   ├── ChipsGenerator.py
│   ├── Constants.py
│   ├── Decoder.py
│   ├── Embedder.py
│   ├── Encoder.py
│   ├── spreader.py
│   └── wavio.py
├── samples/               # Sample audio files
├── backend.py             # Backend logic for the app
├── terminal_backend.py    # CLI backend / entry point
├── frontend.py            # Main GUI application
├── exp_frontend.py        # Experimental GUI frontend
├── report.py              # Reporting / metrics utility
├── pyproject.toml         # Package build configuration
├── requirements.txt       # Dependencies for running from source
├── app.spec               # PyInstaller spec
├── Enigma.spec            # PyInstaller spec
└── LICENSE                # MIT License
```

## Requirements

- Python 3.10+ (for the package or running from source)
- Windows, macOS, or Linux
- A 16-bit PCM stereo WAV file as the cover song
- `ffmpeg` on your `PATH`, **only** for the MP3 attack in `AttackChannel`

| Package | Used for |
|---|---|
| `numpy`, `scipy`, `soundfile` | Core package |
| `customtkinter`, `tkinterdnd2`, `reportlab`, `pillow` | GUI and PDF report (running from source) |

`tkinterdnd2` is optional. Without it, drag and drop is disabled and you use **Browse** instead.

---

## Usage Option 1: Pre-Built Executables (No Python Needed)

Download the latest build from [GitHub Releases](https://github.com/boshra973/Audio_Steganography/releases).

| OS | Asset |
|---|---|
| macOS (Apple Silicon) | `Enigma-macos-arm64.zip` |
| Windows | `Enigma.exe` |

### macOS

```bash
unzip Enigma-macos-arm64.zip
# keep the app and the samples/ folder together if the zip contains both
open Enigma.app        # or: ./Enigma
```

> The binaries are **unsigned**. If Gatekeeper blocks the app, right-click it, choose **Open**, then confirm. Alternatively, go to **System Settings → Privacy & Security** and click **Open Anyway**.

### Windows

1. Download `Enigma.exe` (keep it next to the `samples/` folder if provided).
2. Double-click to run.

> If SmartScreen shows "Windows protected your PC", click **More info → Run anyway**.

---

## Usage Option 2: Python Package (`enigma-stego`)

### Install

```bash
pip install enigma-stego
```

Alternatives:

```bash
# From TestPyPI
pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ enigma-stego

# Directly from GitHub
pip install "git+https://github.com/boshra973/Audio_Steganography.git"
```

### ffmpeg (only for `AttackChannel` MP3 attacks)

```bash
# macOS
brew install ffmpeg

# Ubuntu / Debian
sudo apt update && sudo apt install -y ffmpeg

# Windows
winget install Gyan.FFmpeg
# or download ffmpeg.exe and add it to PATH
```

Verify with `ffmpeg -version`.

### Public API

| Module | Class / function | Purpose |
|---|---|---|
| `Constants` | `Constants` | Configuration: payload size, LFSR, target SNR, key |
| `Encoder` | `BitEncoder` | Text → bipolar (-1/+1) bit stream with header and FCS |
| `ChipsGenerator` | `ChipsGenerator` | Key-derived LFSR chip sequence (-1/+1) |
| `spreader` | `Spreader` | Spreads message bits with the chips |
| `Embedder` | `Embedder` | Adds the spread signal to the cover at the target SNR |
| `Decoder` | `Decoder` | Blind extraction and FCS check |
| `AttackChannel` | `AttackChannel`, `get_ffmpeg()` | Low-pass, MP3 round trip, delay compensation, BER |
| `wavio` | `WavIO` | Read and write 16-bit PCM stereo WAV, segment sizing |

### Example

```python
import numpy as np

from enigma_stego.Constants import Constants
from enigma_stego.ChipsGenerator import ChipsGenerator
from enigma_stego.Encoder import BitEncoder
from enigma_stego.spreader import Spreader
from enigma_stego.Embedder import Embedder
from enigma_stego.Decoder import Decoder
from enigma_stego.AttackChannel import AttackChannel
from enigma_stego.wavio import WavIO

# 1. Configuration
consts = Constants(
    max_payload_size_in_bytes=128,
    lfsr_bits=32,
    lfsr_taps=(32, 22, 2, 1),
    target_snr=35,
    key="my-secret-key",
)

# 2. Encode the text into a bipolar (-1/+1) bit stream
encoder = BitEncoder(consts.max_payload_size_in_bytes, consts.max_header_size_in_bytes)
bits = encoder.encode_message("hello")

# 3. Read the cover song (16-bit PCM stereo WAV)
wav = WavIO(bits_count=<BITS_COUNT>)   # TODO: take the value from backend.py
wav.read_song("samples/<cover>.wav")

# 4. Generate chips and spread the bits
chipgen = ChipsGenerator(consts.bit_to_chip, consts.lfsr_bits, consts.lfsr_taps)
chips = chipgen.generate_chips(consts.key, <LENGTH>)   # TODO: take the length from backend.py
b_k = Spreader(
    bits, chips, wav.segments_count, wav.chips_per_segment, wav.final_song_length
).spread()

# 5. Embed and write the stego WAV
stego = Embedder(
    bits, consts.target_snr, chips, b_k,
    wav.segments_count, wav.chips_per_segment, wav.song,
).embed()
wav.write_song(stego, "stego.wav")

# 6. Blind decode (needs only the stego audio, the key-derived chips and the message size)
decoder = Decoder(
    stego, wav.chips_per_segment, wav.segments_count,
    wav.final_song_length, chips, msg_size=<MSG_SIZE>,   # TODO: take the value from backend.py
)
status = decoder.decode()      # 0 if the FCS matches, -1 otherwise
print(status, decoder.msg)

# 7. Robustness test (the MP3 step needs ffmpeg)
attack = AttackChannel(sampling_freq=wav.sampling_freq)   # defaults: 128k MP3, 15 kHz LPF, order 8
attacked = attack.attack(stego, use_lpf=True, use_mp3=True)
aligned, lag = attack.compensate_delay(stego, attacked)
ber, error_count = AttackChannel.calculate_ber(sent_bits, decoded_bits)
```

---

## Usage Option 3: Run from Source (GUI and CLI)

### Setup

```bash
git clone https://github.com/boshra973/Audio_Steganography
cd Audio_Steganography
python -m venv .venv

# macOS / Linux
source .venv/bin/activate
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# Windows (cmd)
.venv\Scripts\activate.bat

pip install -r requirements.txt
```

### GUI

```bash
python frontend.py
```

`exp_frontend.py` is the experimental frontend and starts the same way:

```bash
python exp_frontend.py
```

Switch pages with the tabs at the top. Light/Dark is the switch in the top-right corner. Pick files with **Browse** or drag them onto the window. Every page asks for the same **secret key**; the eye icon shows or hides it.

#### 1. Hide a message
1. Choose the **cover song** (16-bit PCM stereo WAV).
2. Type the **secret message**. The counter shows bytes used out of the 128-byte limit.
3. Enter the **secret key**.
4. Click **Hide message**. The stego song appears in the player.
5. Click **Save as…** to save the stego WAV.

#### 2. Reveal a message
1. Choose the **stego file** (WAV).
2. Enter the **same secret key** used to hide the message.
3. Click **Reveal message**. The text appears in the box; **Copy** copies it.
4. "No valid message found" means the key is wrong, or the file was damaged or never contained a message.

#### 3. Attack lab
1. Choose the **stego file**.
2. Optionally choose the **original cover song** (only needed to measure SNR).
3. Enter the **secret key**.
4. Pick the attack: **LPF 15 kHz**, **MP3 128k**, **LPF + MP3**, or **All three**.
5. Click **Run attack**. The result shows the BER for each attack.
6. Click **Save report (PDF)**:
   - Page 1: audio quality (SNR, target > 35 dB)
   - Page 2: robustness (BER after each attack, target < 1 %)
   - Page 3: original vs. decoded bit streams, wrong bits in red
7. **Save as…** in the player saves the attacked song.

The player (play, pause, seek, volume) lets you listen to the cover, stego, and attacked audio before saving.

### CLI

```bash
python terminal_backend.py
```

<!-- Fill in from terminal_backend.py: flags/menu, prompts, and a real example session -->

1. Run `python terminal_backend.py` from the project folder.
2. Choose an option from the menu:
   - `1`: hide a message (asks for `<cover path>`, `<message>`, `<key>`, `<output path>`)
   - `2`: reveal a message (asks for `<stego path>`, `<key>`)
   - `3`: attack the stego file (low-pass filter, MP3 compression, or both)
3. Use the same key for hiding and revealing.

Example session:

```text
            ---------------------------------------------------            
            |                                                 |            
            |          Audio Steganography Project =)         |            
            |                                                 |            
            ---------------------------------------------------            

Choose what you need to do: (1/2/3)
	1.	Encrypt a message to a song.
	2.	Decrypt a message from a song.
	3.	Attack a stego song (LPF / MP3) and measure BER.
>> 1
            ---------------------------------------------------            
            |                                                 |            
            |          Audio Steganography Project =)         |            
            |                                                 |            
            ---------------------------------------------------            

Enter the shared secret key: (must be the same for encoding and decoding)
>> dummy-key
            ---------------------------------------------------            
            |                                                 |            
            |          Audio Steganography Project =)         |            
            |                                                 |            
            ---------------------------------------------------            

Enter the path to read the song: (Must be 16 PCM wav)
>> ./samples/og_Ya-Ana-Ya-Ana.wav
            ---------------------------------------------------            
            |                                                 |            
            |          Audio Steganography Project =)         |            
            |                                                 |            
            ---------------------------------------------------            

Enter the secret message: (Max of 128 bytes)
>> Most Secret Message Ever
            ---------------------------------------------------            
            |                                                 |            
            |          Audio Steganography Project =)         |            
            |                                                 |            
            ---------------------------------------------------            

Enter the path and the name to save the stego song: (e.g., "./folder/song.wav")
>> ./samples/stego_Ya-Ana.wav
Audio Saved Successfully.
Do you want to print debugging info? (y/n)
>> n
```

---

## Notes

- Message size is limited to 128 bytes (can be edited using `Constans`)
- The secret key is never written into the PDF report.
- The MP3 attack requires `ffmpeg` on your `PATH`.

## Authors

| Name | GitHub |
|---|---|
| `Bushra Akram` | [`@boshra973`](https://github.com/boshra973) |
| `Abdrahman Ezzat` | [`@abdrrrahman`](https://github.com/Abdrrrahman)` |
| `Doha Ayman` | [`@doha-aymann`](https://github.com/doha-aymann)` |
| `Alia Wael` | [`@Alia-elnaggar`](https://github.com/Alia-elnaggar)` |
| `Aly Anany` | [`@Aly-Ahmed-123`](https://github.com/Aly-Ahmed-123) |
| `Abdelrahman Elshahed` | [`@Abdelrahman-m-elshahed`](https://github.com/Abdelrahman-m-elshahed) |
| `Ahmed Wael` | [`@AhmedWaelRocket`](https://github.com/AhmedWaelRocket) |

## License

Released under the [MIT License](LICENSE).