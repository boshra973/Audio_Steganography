import numpy as np
class Spreader:
    def __init__(self,msgBits,P,segments_count,chips_per_segment):
        self.msgBits = msgBits
        self.P = P
        self.segments_count = segments_count
        self.chips_per_segment= chips_per_segment

    def spread(self):
        b_kp = np.array([],dtype=int)
        for segment in range(self.segments_count):  # checking the segment in segments
            start = segment * self.chips_per_segment
            end = start + self.chips_per_segment
            p_k = self.P[start:end]
            curr_b = self.msgBits[segment] * p_k
            b_kp = np.concatenate((b_kp,curr_b))
        return b_kp