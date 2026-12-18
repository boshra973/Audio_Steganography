import numpy as np


class ChipsGenerator:
    def __init__(self, bit_to_chip, lfsr_bits=32, taps=(32, 22, 2, 1)):
        self._bit_to_chip = bit_to_chip
        self._taps = taps
        self._lfsr_bits = int(lfsr_bits)

    # get the discarded bit as a result of one shifting step
    def _shift_lfsr_one_step(self, curr_state):
        discarded_bit = curr_state & 1
        new_bit = 0

        for t in self._taps:
            new_bit ^= (curr_state >> (self._lfsr_bits - t)) & 1

        new_bit = new_bit << (self._lfsr_bits - 1)
        curr_state = curr_state >> 1
        curr_state = curr_state | new_bit
        return discarded_bit, curr_state

    # create bits_stream from all discarded bits
    def _get_lfsr_bits_stream(self, length, initial_state):
        bits_stream = []
        curr_state = initial_state
        for i in range(int(length)):
            bit, curr_state = self._shift_lfsr_one_step(curr_state)
            bits_stream.append(bit)
        return bits_stream

    # mapping the bit_Stream 0s and 1s to -1/+1
    def _convert_bits_to_chips(self, bits):
        chips = []
        for b in bits:
            chips.append(self._bit_to_chip[b])
        return np.array(chips, dtype=np.int8)

    #create chips from the given key (converted to seed)
    def generate_chips(self, key, length):
        my_hash_helper = self._HashHelper(self._lfsr_bits)
        return self._convert_bits_to_chips(self._get_lfsr_bits_stream(length, my_hash_helper.key_to_seed(key)))

    class _HashHelper:
        def __init__(self, lfsr_bits):
            self._lfsr_bits = lfsr_bits

        def key_to_seed(self, key):
            size_limit = 2 ** self._lfsr_bits - 1
            if not isinstance(key, str) or key == "":
                raise ValueError("The secret key must be a non-empty string.")

            seed = 2166136261
            prime = 16777619

            for char in key:
                seed = (seed * prime + ord(char)) % size_limit

            if seed == 0:
                seed = 1

            return seed
