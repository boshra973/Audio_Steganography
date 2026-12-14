import numpy as np

class Spreader:

    def __init__(self, msgBits ,P, segments_count, chips_per_segment, final_song_length):
        self.msgBits = msgBits
        self.P = P
        self.final_song_length = final_song_length
        self.segments_count = segments_count
        self.chips_per_segment= chips_per_segment

    def spread(self):
        b_kp = np.zeros(self.final_song_length, dtype=np.int8)
        for segment in range(self.segments_count):  # checking the segment in segments
            start = segment * self.chips_per_segment
            end = start + self.chips_per_segment
            p_k = self.P[start:end]
            b_kp[start:end] = self.msgBits[segment] * p_k
        return np.array(b_kp)