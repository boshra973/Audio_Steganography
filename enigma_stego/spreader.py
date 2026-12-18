import numpy as np

class Spreader:

    def __init__(self, msg_bits ,chips, segments_count, chips_per_segment, final_song_length):
        self._msg_bits = msg_bits
        self._chips = chips
        self._final_song_length = int(final_song_length)
        self._segments_count = int(segments_count)
        self._chips_per_segment= int(chips_per_segment)

    def spread(self):
        b_kp = np.zeros(self._final_song_length, dtype=np.int8)
        for segment in range(self._segments_count):
            start = segment * self._chips_per_segment
            end = start + self._chips_per_segment
            b_kp[start:end] = self._msg_bits[segment] * self._chips[start:end]
        return np.array(b_kp)