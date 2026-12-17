# Audio Steganography (Spread Spectrum)

Hides a short text message (up to 128 bytes) inside a 16-bit PCM WAV song using direct-sequence spread spectrum, and recovers it later from the stego WAV alone (blind extraction: the original song is not needed).

**This milestone:** hide a short text in a clean WAV file and recover it without errors.

## Quick start (no Python needed)

1. Download `Audio_Steganography.zip` 
2. Unzip it. Keep `AudioStego.exe` and the `samples` folder together.
3. Run it, either way:
   - double-click `AudioStego.exe`, or
   - open PowerShell in that folder and run `.\AudioStego.exe` 

If Windows shows "Windows protected your PC", click **More info**, then **Run anyway**. This happens with any unsigned program.

## Using the program

The program is menu driven and asks for everything it needs.

### Option 1: hide a message in a song

1. Type `1`.
2. Enter the path of the song, a 16-bit PCM WAV, for example `samples\og_Ya-Ana-Ya-Ana.wav`. Spaces and quotes around the path are removed automatically.
3. Enter the secret message (maximum 128 bytes).
4. Enter the path and name for the stego song, for example `samples\stego_Ya-Ana-Ya-Ana.wav`. 
5. `Audio Saved Successfully.` appears. You can then print debugging info (`y`/`n`): the message bytes and the encoder's FCS (frame check sequence).

### Option 2: recover a message from a song

1. Type `2`.
2. Enter the path of the stego WAV, for example `samples\stego_Ya-Ana-Ya-Ana.wav`.
3. The program prints `Success:` and the decoded message, or `Failure:` if the message could not be recovered.
4. You can print debugging info (`y`/`n`): the message bytes and the decoder's FCS.

## Secret key

Both options use the same shared secret key, which is set in `app.py`:

```python
Constants(128, 32, (32, 22, 2, 1), 35, "secret key")
```

A message can only be recovered with the same key that hid it.

## Sample files

| File | 
|---|
| `.samples/og_Ya-Ana-Ya-Ana.wav` 
| `samples/stego_Ya-Ana-Ya-Ana.wav` 

Very short clips may not have room for a full-size message.


## How it works

1. **Text to frame:** the message becomes bits with a header and an FCS (frame check sequence) for error detection.
2. **Key to chips:** the secret key is hashed into a seed, and our own 32-bit LFSR turns it into a long +1/-1 chip sequence.
3. **Spread:** the song is divided into equal segments, one per bit of the largest possible frame. Each bit (as +1/-1) multiplies the chips of its own segment, so a longer song gives more chips per bit.
4. **Embed:** the spread signal is scaled so that the SNR against the original is the target value (35 dB) and is added to the audio samples.
5. **Recover (blind):** the decoder regenerates the same chips from the key, correlates each segment of the stego audio with them, takes the sign of the correlation as the bit, and rebuilds the message.

| Setting | Value |
|---|---|
| Max payload | 128 bytes |
| LFSR | 32 bits, taps (32, 22, 2, 1) |
| Target SNR | 35 dB |
| Bit to chip mapping | 1 to +1, 0 to -1 |
| Chips per bit | derived from the song length |


MP3 compression and low-pass robustness are not part of this milestone.

## Project structure

```
app.py                  menu, prompts, runs encode and decode
stego/
  Constants.py          shared settings
  ChipsGenerator.py     key-seeded LFSR chip generator (from scratch)
  Encoder.py            text to framed bits (header + FCS)
  spreader.py           bits x chips
  Embedder.py           scales and adds the signal to the song
  Decoder.py            correlation and message recovery
  wavio.py              reads and writes WAV files
samples/                input WAV files
```

## From-scratch rule

Written by the team: the PN sequence generator, the key hash, spreading and embedding, cross-correlation and message recovery.

Libraries used: `soundfile` for reading and writing WAV files only, and  `numpy` for arrays.
Library functions are not used for the PN generator, correlation or decoding.

## Demo video
(https://drive.google.com/drive/folders/1sDTFIOk7AMBtceaFZyzj5_Y-dArF2XTR?usp=sharing)

## Troubleshooting

- **"Invalid path: ... Try again":** the file does not exist, or it is not a readable 16-bit PCM WAV, or (when saving) the output folder does not exist.
- **Strange characters such as `[31m` on screen:** the console does not show colors. Run the exe from Windows Terminal or PowerShell.
- **The window closes right away:** run `.\AudioStego.exe` from PowerShell so the output stays visible.
- **`Failure:` when recovering:** the file is not a stego file made with the same key, or it was changed after embedding (this milestone targets clean files).
- **Antivirus warning:** a false alarm for programs built with PyInstaller. Allow it, or build from source.

## Team
- Abdrahman Ezzat 
- Abdelrahman Muhammed
- Ahmed Wael
- Alia Wael
- Aly Ahmed
- Bushra Bahgat
- Doha Ayman

