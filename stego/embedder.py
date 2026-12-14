import math
import numpy as np
import soundfile as sf
import spreader
from stego import pn_generator
import bit_encoder
#np.set_printoptions(threshold=np.inf)
class Embedder:
    def __init__(self, bits, TARGET_SNR, p, b_kP,path, segments_count, chips_per_segment ):
        self.y_stego = None
        self.segments_count = segments_count
        self.M = None
        self.R = None
        self.L = None
        self.chips_per_segment = chips_per_segment
        self.y_l_Stego = None
        self.y_r_Stego = None
        self.Song = None
        self.fs = None
        self.bits = bits
        self.TARGET_SNR = TARGET_SNR
        self.p = p
        self.b_kP =b_kP
        self.path = path


    def __read_song(self):
        self.Song, self.fs = sf.read(self.path)
        return self.Song, self.fs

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
            p_k = self.p[start:end]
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

    def __embed(self,alpha_k):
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
        return  self.y_r_Stego, self.y_l_Stego
    def get_stego_audio(self):
        self.__read_song()
        self.__stereo_to_mono()
        alpha_k,currSNR = self.__get_alpha_k()
        print(currSNR)
        print(alpha_k)
        print("0 ---------------------------------------------------------------")
        self.__embed(alpha_k)
        print("1 ---------------------------------------------------------------")
        self.y_stego = np.column_stack((self.y_l_Stego, self.y_r_Stego))
        print("2 ---------------------------------------------------------------")
        print(self.y_stego)
        return self.y_stego


    def save_stego_audio(self,outputPath):
        self.y_stego = self.get_stego_audio()
        sf.write(outputPath,self.y_stego,self.fs,subtype='PCM_16')

Song = sf.read(r'C:\Users\ahmed\PycharmProjects\Audio_Steganography\samples\Seneen.wav')[0]
p = np.array(pn_generator.generate_chips('kelma ser',len(Song)))
myEncoder = bit_encoder.Bit_Encoder("ANA GAMED FASH5")
bits =  np.array(myEncoder.encode_message())
chips_per_segment =  len(Song)//1048
mySpread = spreader.Spreader(bits,p, 1048, chips_per_segment)
b_kP =   np.array(mySpread.spread())

print("chips_per_seg = ",chips_per_segment)
print("bits = ",len(bits))
print("p = ",len(p))
print("b_kP = ",len(b_kP))
myEmbedder = Embedder(bits,37,p, b_kP,r'C:\Users\ahmed\PycharmProjects\Audio_Steganography\samples\Seneen.wav',1048,chips_per_segment)
myEmbedder.save_stego_audio(r'C:\Users\ahmed\PycharmProjects\Audio_Steganography\samples\stego.wav')



