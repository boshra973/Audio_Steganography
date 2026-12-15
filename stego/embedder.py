import math
import numpy as np

class Embedder:
    def __init__(self,
                 bits,
                 TARGET_SNR,
                 chips,
                 b_kP,
                 segments_count,
                 chips_per_segment,
                 song
                 ):
        self.y_stego = None
        self.segments_count = int(segments_count)
        self.M = None
        self.R = None
        self.L = None
        self.chips_per_segment = int(chips_per_segment)
        self.y_l_Stego = None
        self.y_r_Stego = None
        self.Song = song
        self.fs = None
        self.bits = bits
        self.TARGET_SNR = int(TARGET_SNR)
        self.chips = chips
        self.b_kP = b_kP

    def __stereo_to_mono(self):
        self.L=self.Song[:,0]
        self.R=self.Song[:,1]
        self.M = np.mean((self.L, self.R), axis=0)
        return self.L,self.R,self.M

    def __calculate_alpha(self,m):
        alpha = np.zeros(self.segments_count)
        for segment in range(self.segments_count):
            start = segment * self.chips_per_segment
            end = start + self.chips_per_segment
            M_k = self.M[start:end] #x[n]
            p_k = self.chips[start:end]
            h_k = np.mean(M_k * p_k)
            b_k = self.bits[segment]
            alpha[segment] = max(m - b_k * h_k, 0)
        return alpha

    def __calculate_snr(self,alpha):
        noise_energy = 2 * self.chips_per_segment * np.sum(alpha**2)
        signal_energy = np.sum(self.L ** 2 + self.R ** 2)
        if noise_energy == 0:
            return float('inf')
        return 10 * math.log10(signal_energy / noise_energy)

    def __get_alpha_k(self):
        low = 0
        high = 80.0
        while high - low > 1e-4:
            m = (low + high) / 2
            alpha_k = self.__calculate_alpha(m)
            currSNR = self.__calculate_snr(alpha_k)
            if currSNR > self.TARGET_SNR:
                low = m
            else:
                high = m
        m = (low + high) / 2
        alpha_k = self.__calculate_alpha(m)
        currSNR = self.__calculate_snr(alpha_k)
        return alpha_k, currSNR

    def embed(self):
        self.__stereo_to_mono()
        alpha_k, currSNR = self.__get_alpha_k()
        self.y_r_Stego = self.R.copy()
        self.y_l_Stego = self.L.copy()
        for segment in range(self.segments_count):
            start = segment * self.chips_per_segment
            end = start + self.chips_per_segment
            L_n = self.L[start:end]
            R_n = self.R[start:end]
            p_k_n = self.b_kP[start:end]
            self.y_r_Stego[start:end] = R_n + p_k_n * alpha_k[segment]
            self.y_l_Stego[start:end] = L_n + p_k_n * alpha_k[segment]
            self.y_stego = np.column_stack((self.y_l_Stego, self.y_r_Stego))
        return self.y_stego