import numpy as np
import binascii

class Decoder:

    def __init__(self, stego_song, chips_per_segment ,segments_count, final_song_length , chips, msg_size ):
        self._msg_stream = None
        self._stego_song_l = stego_song[:,0]
        self._stego_song_r = stego_song[:,1]
        self._chips_per_segment = int(chips_per_segment)
        self._segments_count = int(segments_count)
        self._final_song_length = int(final_song_length)
        self._blocks =np.mean((self._stego_song_l, self._stego_song_r), axis=0)[:self._final_song_length].reshape(self._segments_count, self._chips_per_segment)
        self._stego_fcs = None
        self._calculated_fcs = None
        self._msg = None
        self._chips = chips
        self._msg_size = int(msg_size)

    def _correlate(self):
        totals = []
        for i in range(self._segments_count):
            chips_per_block = self._chips[i * self._chips_per_segment: (i + 1) * self._chips_per_segment]
            totals.append(np.sum(self._blocks[i] * chips_per_block))

        totals = np.array(totals)
        return (totals > 0).astype("uint8")

    def decode(self):
        bits = self._correlate()
        self._msg_stream = packed_bytes = np.packbits(bits)

        self._stego_fcs = int.from_bytes(packed_bytes[-2:].tobytes(), byteorder='big')
        self._calculated_fcs = int(binascii.crc_hqx(packed_bytes[0: self._msg_size], 0xFFFF))

        length = int(packed_bytes[0])

        payload = packed_bytes[1: length + 1]
        self._msg = payload.tobytes().decode("utf-8", errors="replace")

        if self._stego_fcs != self._calculated_fcs:
           return -1
        else :
            return 0

    @property
    def calculated_fcs(self):
        return self._calculated_fcs

    @property
    def stego_fcs(self):
        return self._stego_fcs

    @property
    def msg(self):
        return self._msg

    @property
    def msg_stream(self):
        return self._msg_stream