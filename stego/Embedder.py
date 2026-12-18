import math
import numpy as np

class Embedder:
    def __init__(self,
                 bits,
                 target_snr,
                 chips,
                 b_k,
                 segments_count,
                 chips_per_segment,
                 song
                 ):
        self._y_stego = None
        self._segments_count = int(segments_count)
        self._M = None
        self._R = None
        self._L = None
        self._chips_per_segment = int(chips_per_segment)
        self._y_l_Stego = None
        self._y_r_Stego = None
        self._song = song
        self._fs = None
        self._bits = bits
        self._target_snr = float(target_snr)
        self._chips = chips
        self._b_k = b_k

    def _stereo_to_mono(self):
        self._L=self._song[:, 0]
        self._R=self._song[:, 1]
        self._M = np.mean((self._L, self._R), axis=0)
        return self._L, self._R, self._M

    def _calculate_alpha(self, m):
        alpha = np.zeros(self._segments_count)
        for segment in range(self._segments_count):
            start = segment * self._chips_per_segment
            end = start + self._chips_per_segment
            m_k = self._M[start:end] #x[n]
            p_k = self._chips[start:end]
            h_k = np.mean(m_k * p_k)
            b_k = self._bits[segment]
            bh = b_k * h_k
            a = max(m - bh, 0)
            alpha[segment] = a / 0.7 if bh < 0 else a
        return alpha

    def _calculate_snr(self, alpha):
        noise_energy = 2 * self._chips_per_segment * np.sum(alpha**2)
        signal_energy = np.sum(self._L ** 2 + self._R ** 2)
        if noise_energy == 0:
            return float('inf')
        return 10 * math.log10(signal_energy / noise_energy)

    def _get_alpha_k(self):
        low = 0.0
        high = 1.0

        while self._calculate_snr(self._calculate_alpha(high)) > self._target_snr:
            high *= 2

            if high > 10000:
                raise ValueError("Could not find upper bound.")
        while high - low > 1e-4:
            m = (low + high) / 2
            alpha_k = self._calculate_alpha(m)
            curr_snr = self._calculate_snr(alpha_k)
            if curr_snr > self._target_snr + 1e-4:
                low = m
            else:
                high = m
        m = (low + high) / 2
        alpha_k = self._calculate_alpha(m)
        curr_snr = self._calculate_snr(alpha_k)
        return alpha_k, curr_snr

    def embed(self):
        self._stereo_to_mono()
        alpha_k, curr_snr = self._get_alpha_k()
        self._y_r_Stego = self._R.copy()
        self._y_l_Stego = self._L.copy()
        for segment in range(self._segments_count):
            start = segment * self._chips_per_segment
            end = start + self._chips_per_segment
            l_n = self._L[start:end]
            r_n = self._R[start:end]
            p_k_n = self._b_k[start:end]
            self._y_r_Stego[start:end] = r_n + p_k_n * alpha_k[segment]
            self._y_l_Stego[start:end] = l_n + p_k_n * alpha_k[segment]
        self._y_stego = np.column_stack((self._y_l_Stego, self._y_r_Stego))
        return self._y_stego