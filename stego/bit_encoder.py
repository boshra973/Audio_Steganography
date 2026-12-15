import binascii
import numpy as np
import math

class Bit_Encoder:

    def __init__(self, max_payload_size_in_bits , max_header_size_in_bytes):
        self.text = None
        self.bipolar_msg_bits = None
        self.bipolar_msg_length = None
        self.max_header_size_in_bytes = max_header_size_in_bytes
        self.max_payload_size_in_bytes = max_payload_size_in_bits

    def encode_message(self, text):
        self.text = text

        # 1.    Encode Text
        encoded_text = self.__convert_to_encoded_bytes(self.text)
        if len(encoded_text) > self.max_payload_size_in_bytes:
            raise ValueError(f"UTF-8 encoded message exceeds {self.max_payload_size_in_bytes}-byte header limit.")

        # 2.    Create Binary Header and Bipolar Header
        binary_header_bits = self.__make_header(encoded_text)
        bipolar_header_bits = self.__convert_to_bipolar_stream(binary_header_bits)

        # 3.    Create Binary Payload and Bipolar Payload
        binary_payload_bits = self.__convert_to_binary_stream(encoded_text)
        bipolar_payload_bits = self.__convert_to_bipolar_stream(binary_payload_bits)

        # 4.    Create Binary Message and Bipolar Message
        binary_msg_bits = np.concatenate((binary_header_bits, binary_payload_bits))
        bipolar_msg_bits = np.concatenate((bipolar_header_bits, bipolar_payload_bits))

        # 5.    Add padding (129 bytes = 1032 bits)
        binary_msg_bits = self.__add_padding_in_bits(binary_msg_bits, len(binary_msg_bits), (self.max_header_size_in_bytes + self.max_payload_size_in_bytes) * 8, 0, 0)
        bipolar_msg_bits = self.__add_padding_in_bits(bipolar_msg_bits, len(bipolar_msg_bits), (self.max_header_size_in_bytes + self.max_payload_size_in_bytes) * 8, -1, 0)

        # 6.    Pack Binary Message into Bytes instead of Bits
        binary_msg_bytes = np.packbits(binary_msg_bits)

        # 7.    Calculate the fcs and convert it to a stream of bits
        fcs = self.__get_fcs(binary_msg_bytes, 0xFFFF)
        binary_fcs_bits = np.array([int(bit) for bit in format(fcs, '016b')], dtype=np.uint8)
        bipolar_fcs_bits = self.__convert_to_bipolar_stream(binary_fcs_bits)

        # 8. Concatenate Bipolar Message + CRC
        self.bipolar_msg_bits = np.concatenate((bipolar_msg_bits, bipolar_fcs_bits))
        self.bipolar_msg_length = len(self.bipolar_msg_bits)
        return np.array(self.bipolar_msg_bits)

    def __convert_to_encoded_bytes(self, text):
        return text.encode("utf-8")

    def __convert_to_binary_stream(self, stream):
        return np.unpackbits(np.frombuffer(bytes(stream), dtype=np.uint8))

    def __convert_to_bipolar_stream(self, stream):
        stream = np.asarray(stream, dtype=np.int8)
        return np.where(stream == 0, -1, 1)

    def __make_header(self, encoded_text):
        header = np.array([len(encoded_text)], dtype=np.uint8)
        header_stream = "".join(format(byte, "08b") for byte in header)
        return np.array([int(bit) for bit in header_stream])

    def __add_padding_in_bits(self, list, current_size, desired_size, padding_var, pad_from_left ):
        padding_size = desired_size - current_size
        if padding_size <= 0:
            return list
        padding = np.full(int(padding_size), int(padding_var))
        if pad_from_left:
            return np.concatenate((padding, list))
        else:
            return np.concatenate((list, padding))

    def __get_fcs(self, data, crc_initial_value):
        return binascii.crc_hqx(data, crc_initial_value)

    def get_bits_count(self):
        return self.bipolar_msg_length