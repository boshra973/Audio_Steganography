import os, sys
import shutil
import subprocess
import tempfile
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

import os
import sys
import shutil
import stat


def get_ffmpeg():
    """Return the path to ffmpeg (bundled with PyInstaller, next to the script, or on system PATH).

    Works on Windows, Linux and macOS.
    Raises FileNotFoundError if ffmpeg cannot be located.
    """
    exe_name = "ffmpeg.exe" if sys.platform.startswith("win") else "ffmpeg"

    # Directories to look in for a bundled copy
    search_dirs = []
    if getattr(sys, "frozen", False):
        # PyInstaller: onefile extracts to _MEIPASS, onedir lives next to the exe
        if hasattr(sys, "_MEIPASS"):
            search_dirs.append(sys._MEIPASS)
        search_dirs.append(os.path.dirname(sys.executable))
    else:
        search_dirs.append(os.path.dirname(os.path.abspath(__file__)))

    for base in search_dirs:
        for candidate in (
            os.path.join(base, exe_name),
            os.path.join(base, "ffmpeg", exe_name),  # if bundled in a subfolder
        ):
            if os.path.isfile(candidate):
                _ensure_executable(candidate)
                return candidate

    # Fallback: system PATH (shutil.which handles .exe on Windows automatically)
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg

    raise FileNotFoundError(
        "ffmpeg not found. Install it or bundle it with the app "
        "(e.g. PyInstaller: --add-binary \"ffmpeg;.\" on Windows, \"ffmpeg:.\" on Linux/macOS)."
    )


def _ensure_executable(path):
    """On Unix, make sure the bundled binary has the executable bit set."""
    if os.name != "nt" and not os.access(path, os.X_OK):
        try:
            os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        except OSError:
            pass

class AttackChannel():
    def __init__(self, sampling_freq, mp3_bitrate="128k", cut_off_freq=15000, lpf_order=8):
        self._fs = int (sampling_freq)
        self._bitrate = mp3_bitrate
        self._cut_off = cut_off_freq
        self._order = lpf_order

    def low_pass (self, audio):
        nyquist =  self._fs/2
        if self._cut_off >= nyquist:
            return audio.copy()
        sos = butter(self._order, self._cut_off/nyquist,btype='low', output='sos')
        return sosfiltfilt(sos, audio, axis=0)

    def mp3_round_trip(self, audio):
        ffmpeg = get_ffmpeg() # get the ffmpeg path

        og_length = len(audio)
        channels = 1 if audio.ndim == 1 else audio.shape[1]

        with tempfile.TemporaryDirectory() as tmp:
            wav_in = os.path.join(tmp, "in.wav")
            mp3_file = os.path.join(tmp, "temp.mp3")
            wav_out = os.path.join(tmp, "out.wav")

            sf.write(wav_in, audio, self._fs, subtype="PCM_16")

            # WAV to MP3
            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error",
                 "-i", wav_in,
                 "-codec:a", "libmp3lame",
                 "-b:a", self._bitrate,
                 mp3_file],
                check=True
            )

            # MP3 to WAV
            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error",
                 "-i", mp3_file,
                 "-ar", str(self._fs),
                 "-ac", str(channels),
                 wav_out],
                check=True
            )

            decoded, _ = sf.read(wav_out)

        return self._fix_length(decoded, og_length)

    @staticmethod
    def _fix_length(audio, target_length):
        audio_length = len(audio)
        if audio_length > target_length:
            return audio[:target_length]
        if audio_length < target_length:
            pad_shape = ((target_length - audio_length,) + audio.shape[1:])
            return np.concatenate((audio, np.zeros(pad_shape)))

        return audio


    def compensate_delay(self, reference, attacked, max_lag=3000):
        ref    = reference[:,0] if reference.ndim == 2 else reference
        attack = attacked[:,0] if attacked.ndim == 2 else attacked
        num_of_samples =  min(len(ref), len(attack), (10 * self._fs))
        best_lag, best_score = 0, -np.inf
        for lag in range(-max_lag, max_lag + 1, 1):
            if lag >= 0:
                ref_overlap ,att_overlap  = ref[:num_of_samples - lag], attack[lag:num_of_samples]
            else:
                ref_overlap ,att_overlap  = ref[-lag:num_of_samples], attack[:num_of_samples + lag]

            score = np.dot(ref_overlap ,att_overlap)
            if score > best_score:
                best_lag, best_score = lag, score

        if best_lag > 0:
             shifted = np.concatenate((attacked[best_lag:], np.zeros((best_lag,) + attacked.shape[1:])))
        elif best_lag < 0:
            shifted = np.concatenate((np.zeros((-best_lag,) + attacked.shape[1:]), attacked[:best_lag]))
        else:
            shifted = attacked

        return shifted, best_lag

    def attack(self, audio, use_lpf=True, use_mp3=True):
        attacked_audio = audio
        if use_lpf:
            attacked_audio = self.low_pass(attacked_audio)
        if use_mp3:
            attacked_audio = self.mp3_round_trip(attacked_audio)
        return attacked_audio

    @staticmethod
    def calculate_ber(sent_bits, decoded_bits):
        sent = (np.asarray(sent_bits) > 0).astype(np.uint8)
        got  = (np.asarray(decoded_bits) > 0).astype(np.uint8)
        num_of_samples = min(len(sent), len(got))
        errors = int(np.sum(sent[:num_of_samples] != got[:num_of_samples]))
        return errors/num_of_samples, errors