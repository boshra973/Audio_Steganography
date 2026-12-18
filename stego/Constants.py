import math

class Constants: 
    def __init__ (self, max_payload_size_in_bytes, lfsr_bits, lfsr_taps, target_snr, key):
        self._max_payload_size_in_bytes = int(max_payload_size_in_bytes)
        self._max_header_size_in_bits = math.log2(self._max_payload_size_in_bytes)
        while self._max_header_size_in_bits % 8 != 0:
            self._max_header_size_in_bits += 1

        self._max_header_size_in_bytes = int(self._max_header_size_in_bits // 8)
        self._fcs_size_in_bits = 16
        self._max_msg_size_in_bits = int(
            self._max_header_size_in_bits +
            self._max_payload_size_in_bytes * 8 +
            self._fcs_size_in_bits
        )
        self._LFSR_bits = lfsr_bits
        self._LFSR_taps = lfsr_taps
        self._bit_to_chip = {1: +1, 0: -1}
        self._target_snr = int(target_snr) + 0.2
        self._key = key

    #   <<<<<<<<<<      Getters     >>>>>>>>>

    @property
    def max_payload_size_in_bytes(self):
        return self._max_payload_size_in_bytes

    @property
    def max_header_size_in_bits(self):
        return self._max_header_size_in_bits

    @property
    def fcs_size_in_bits(self):
        return self._fcs_size_in_bits

    @property
    def max_msg_size_in_bits(self):
        return self._max_msg_size_in_bits

    @property
    def lfsr_bits(self):
        return self._LFSR_bits

    @property
    def lfsr_taps(self):
        return self._LFSR_taps

    @property
    def bit_to_chip(self):
        return self._bit_to_chip

    @property
    def target_snr(self):
        return self._target_snr

    @property
    def key(self):
        return self._key

    @property
    def max_header_size_in_bytes(self):
        return self._max_header_size_in_bytes

    #   <<<<<<<<<<      Setters     >>>>>>>>>

    @max_payload_size_in_bytes.setter
    def max_payload_size_in_bytes(self, value):
        self._max_payload_size_in_bytes = value

    @max_header_size_in_bits.setter
    def max_header_size_in_bits(self, value):
        self._max_header_size_in_bits = value

    @fcs_size_in_bits.setter
    def fcs_size_in_bits(self, value):
        self._fcs_size_in_bits = value

    @max_msg_size_in_bits.setter
    def max_msg_size_in_bits(self, value):
        self._max_msg_size_in_bits = value

    @lfsr_bits.setter
    def lfsr_bits(self, value):
        self._LFSR_bits = value

    @lfsr_taps.setter
    def lfsr_taps(self, value):
        self._LFSR_taps = value

    @bit_to_chip.setter
    def bit_to_chip(self, value):
        self._bit_to_chip = value

    @target_snr.setter
    def target_snr(self, value):
        self._target_snr = value

    @key.setter
    def key(self, value):
        self._key = value

    @max_header_size_in_bytes.setter
    def max_header_size_in_bytes(self, value):
        self._max_header_size_in_bytes = value