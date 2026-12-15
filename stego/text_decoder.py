import numpy as np
import stego.pn_generator as pn
import binascii

class Decoder:

    def __init__(self, stego_song, chips_per_segment ,segments_count, final_song_length , chips, msg_size ):
        self.stego_song_l = stego_song[:,0]
        self.chips_per_segment = int(chips_per_segment)
        self.segments_count = int(segments_count)
        self.final_song_length = int(final_song_length)
        self.blocks = self.stego_song_l[:self.final_song_length].reshape(self.segments_count, self.chips_per_segment)
        self.stego_fcs = None
        self.calculated_fcs = None
        self.text = None
        self.chips = chips
        self.msg_size = int(msg_size)

    def __correlate(self):
        #chips = np.array(pn.generate_chips(self.seed, self.final_song_length))
        totals = []
        for i in range(self.segments_count):
            chips_per_block = self.chips[i * self.chips_per_segment: (i + 1) * self.chips_per_segment]
            totals.append(np.sum(self.blocks[i] * chips_per_block))

        totals = np.array(totals)
        return (totals > 0).astype("uint8")


    def decode(self):
        bits = self.__correlate()
        packed_bytes = np.packbits(bits)

        self.stego_fcs = int.from_bytes(packed_bytes[-2:].tobytes(),byteorder='big')
        self.calculated_fcs = int(binascii.crc_hqx(packed_bytes[0: self.msg_size], 0xFFFF))

        length = int(packed_bytes[0])
        payload = packed_bytes[1: length + 1]
        self.text = payload.tobytes().decode("utf-8", errors="replace")

        if self.stego_fcs != self.calculated_fcs:
           return -1
        else :
            return 0

    def get_calculated_fcs(self):
        return self.calculated_fcs

    def get_stego_fcs(self):
        return self.stego_fcs

    def get_text(self):
        return self.text