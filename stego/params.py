import math

class Constants: 
    def __init__ (self, max_payload_size_in_bytes, LFSR_bits, LFSR_taps, targer_SNR,key):
        self.max_payload_size_in_bytes = max_payload_size_in_bytes
        self.max_header_size_in_bits = math.log2(self.max_payload_size_in_bytes)
        while self.max_header_size_in_bits % 8 != 0:
            self.max_header_size_in_bits += 1

        self.max_header_size_in_bytes = int(self.max_header_size_in_bits // 8)
        self.fcs_size_in_bits = 16
        self.max_msg_size_in_bits = (
            self.max_header_size_in_bits +
            self.max_payload_size_in_bytes * 8 +
            self.fcs_size_in_bits
        )
        self.LFSR_bits = LFSR_bits
        self.LFSR_taps = LFSR_taps
        self.bit_to_chip = {1: +1, 0: -1}
        self.target_SNR = targer_SNR
        self.key = key


    # Getters
    def get_max_payload_size_in_bytes(self):
        return self.max_payload_size_in_bytes
    
    def get_max_header_size_in_bits(self):
        return self.max_header_size_in_bits
    
    def get_fcs_size_in_bits(self):
        return self.fcs_size_in_bits

    def get_max_msg_size_in_bits(self):
        return self.max_msg_size_in_bits

    def get_LFSR_bits(self):
        return self.LFSR_bits
    
    def get_LFSR_taps(self):
        return self.LFSR_taps
    
    def get_bit_to_chip(self):
        return self.bit_to_chip
    
    def get_target_SNR(self):
        return self.target_SNR

    def get_key(self):
        return self.key

    def get_max_header_size_in_bytes(self):
        return self.max_header_size_in_bytes

    # Setter
    def set_max_payload_size_in_bytes(self, value):
        self.max_payload_size_in_bytes = value

    def set_max_header_size_in_bits(self, value):
        self.max_header_size_in_bits = value

    def set_fcs_size_in_bits(self, value):
        self.fcs_size_in_bits = value

    def set_max_msg_size_in_bits(self, value):
        self.max_msg_size_in_bits = value

    def set_LFSR_bits(self, value):
        self.LFSR_bits = value

    def set_LFSR_taps(self, value):
        self.LFSR_taps = value

    def set_bit_to_chip(self, value):
        self.bit_to_chip = value

    def set_target_SNR(self, value):
        self.target_SNR = value

    def set_key(self, value):
        self.key = value

    def set_max_header_size_in_bytes(self, value):
        self.max_header_size_in_bytes = value