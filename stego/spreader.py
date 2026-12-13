import pn_generator as pn
import bit_encoder as be
import numpy as np
import soundfile as sf


# song = sf.read(r'D:\Audio_Steganography\samples\Seneen.wav')[0]
# SEGMENTS_NUMBER = 1048
# SEGMENT_SIZE = (len(song[:,0]) // SEGMENTS_NUMBER)                           # N


class Spreader:
    def __init__(self,msgBits,P,N):
        self.msgBits = msgBits
        self.P = P
        self.N = N

    def spread(self):
        b_kp = np.array([],dtype=int)
        for segment in range(SEGMENTS_NUMBER):  # checking the segment in segments
            start = segment * SEGMENT_SIZE
            end = start + SEGMENT_SIZE
            p_k = self.P[start:end]
            curr_b = self.msgBits[segment] * self.P
            b_kp = np.concatenate((b_kp,curr_b))
        return b_kp