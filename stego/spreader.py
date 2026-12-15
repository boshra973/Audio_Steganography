import numpy as np

class Spreader:

    def __init__(self, msgBits ,chips, segments_count, chips_per_segment, final_song_length):
        self.msgBits = msgBits
        self.chips = chips
        self.final_song_length = int(final_song_length)
        self.segments_count = int(segments_count)
        self.chips_per_segment= int(chips_per_segment)

    def spread(self):
        b_kp = np.zeros(self.final_song_length, dtype=np.int8)
        for segment in range(self.segments_count):
            start = segment * self.chips_per_segment
            end = start + self.chips_per_segment
            b_kp[start:end] = self.msgBits[segment] * self.chips[start:end]
        return np.array(b_kp)