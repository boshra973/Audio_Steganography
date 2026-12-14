import numpy as np
from pn_generator import generate_chips
import binascii

class Decoder:

    def __init__(self, stego_song, chips_per_segment ,segments_count , final_song_length, seed ):
        self.stego_song_l = stego_song[:,0]
        self.chips_per_segment = chips_per_segment
        self.segments_count = segments_count
        self.blocks = self.stego_song_l[:segments_count * chips_per_segment].reshape(segments_count, chips_per_segment)
        self.final_song_length = final_song_length
        self.seed = seed


    def __correlate(self):
        chip = np.array(generate_chips(self.seed, self.final_song_length))

        totals = []
        for block in self.blocks:
            for i in range(0, len(self.blocks)):
                element_chip = chip[i * self.chips_per_segment: (i + 1) * self.chips_per_segment - 1]
            totals.append(np.sum(block * element_chip))
        totals = np.array(totals)

        return (totals > 0).astype("uint8")


    def decode(self):
        bits = self.__correlate()
        packed_bytes = np.packbits(bits)

        crc = int.from_bytes(packed_bytes[129:131].tobytes())
        crc_calculated = binascii.crc_hqx(packed_bytes[0: 129], 0xFFFF)

        if (crc_calculated != crc):
            return -1
        else:
            length = int(packed_bytes[0])

            payload = packed_bytes[1: length + 1]
            text = payload.tobytes().decode("utf-8", errors="replace")

            return text