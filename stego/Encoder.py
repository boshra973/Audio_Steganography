import binascii
import numpy as np

class BitEncoder:

    def __init__(self, max_payload_size_in_bytes , max_header_size_in_bytes):
        self._fcs = None
        self._text = None

        self._binary_msg_bits_stream = None
        self._binary_msg_length_in_bits = None
        self._binary_msg_bytes_stream = None
        self._binary_msg_length_in_bytes = None
        self._bipolar_msg_bits_stream = None
        self._bipolar_msg_length_in_bits = None
        self._bipolar_msg_bytes_stream = None
        self._bipolar_msg_length_in_bytes = None

        self._max_header_size_in_bytes = max_header_size_in_bytes
        self._max_payload_size_in_bytes = max_payload_size_in_bytes

    def encode_message(self, text):
        self._text = text

        # 1.    Encode Text
        encoded_text = self._convert_to_encoded_bytes(self._text)
        if len(encoded_text) > self._max_payload_size_in_bytes:
            raise ValueError(f"UTF-8 encoded message exceeds {self._max_payload_size_in_bytes}-byte limit.")

        # 2.    Create Binary Header and Bipolar Header
        binary_header_bits = self._make_header(encoded_text)
        bipolar_header_bits = self._convert_to_bipolar_stream(binary_header_bits)

        # 3.    Create Binary Payload and Bipolar Payload
        binary_payload_bits = self._convert_to_binary_stream(encoded_text)
        bipolar_payload_bits = self._convert_to_bipolar_stream(binary_payload_bits)

        # 4.    Create Binary Message and Bipolar Message
        binary_msg_bits = np.concatenate((binary_header_bits, binary_payload_bits))
        bipolar_msg_bits = np.concatenate((bipolar_header_bits, bipolar_payload_bits))

        # 5.    Add padding (129 bytes = 1032 bits)
        binary_msg_bits = self._add_padding_in_bits(binary_msg_bits, len(binary_msg_bits), (self._max_header_size_in_bytes + self._max_payload_size_in_bytes) * 8, 0, 0)
        bipolar_msg_bits = self._add_padding_in_bits(bipolar_msg_bits, len(bipolar_msg_bits), (self._max_header_size_in_bytes + self._max_payload_size_in_bytes) * 8, -1, 0)

        # 6.    Pack Binary Message into Bytes instead of Bits
        binary_msg_bytes = np.packbits(binary_msg_bits)

        # 7.    Calculate the fcs and convert it to a stream of bits
        self._fcs = self._calc_fcs(binary_msg_bytes, 0xFFFF)
        binary_fcs_bits = np.array([int(bit) for bit in format(self._fcs, '016b')], dtype=np.uint8)
        bipolar_fcs_bits = self._convert_to_bipolar_stream(binary_fcs_bits)

        # 8. Concatenate Bipolar Message + CRC
        self._binary_msg_bits_stream = np.concatenate((binary_msg_bits, binary_fcs_bits))
        self._binary_msg_length_in_bits = len(self._binary_msg_bits_stream)
        self._binary_msg_bytes_stream = np.packbits(self._binary_msg_bits_stream)
        self._binary_msg_length_in_bytes = self._binary_msg_length_in_bits // 8

        self._bipolar_msg_bits_stream = np.concatenate((bipolar_msg_bits, bipolar_fcs_bits))
        self._bipolar_msg_length_in_bits = len(self._bipolar_msg_bits_stream)
        self._bipolar_msg_bytes_stream = np.packbits(self._bipolar_msg_bits_stream)
        self._bipolar_msg_length_in_bytes = self._bipolar_msg_length_in_bits // 8

        return np.array(self._bipolar_msg_bits_stream)

    @staticmethod
    def _convert_to_encoded_bytes(text):
        return text.encode("utf-8")

    @staticmethod
    def _convert_to_binary_stream(stream):
        return np.unpackbits(np.frombuffer(bytes(stream), dtype=np.uint8))

    @staticmethod
    def _convert_to_bipolar_stream(stream):
        stream = np.asarray(stream, dtype=np.int8)
        return np.where(stream == 0, -1, 1)

    @staticmethod
    def _make_header(encoded_text):
        header = np.array([len(encoded_text)], dtype=np.uint8)
        header_stream = "".join(format(byte, "08b") for byte in header)
        return np.array([int(bit) for bit in header_stream])

    @staticmethod
    def _add_padding_in_bits(my_list, current_size, desired_size, padding_var, pad_from_left):
        padding_size = desired_size - current_size
        if padding_size <= 0:
            return my_list
        padding = np.full(int(padding_size), int(padding_var))
        if pad_from_left:
            return np.concatenate((padding, my_list))
        else:
            return np.concatenate((my_list, padding))

    @staticmethod
    def _calc_fcs(data, crc_initial_value):
        return binascii.crc_hqx(data, crc_initial_value)

    #   <<<<<<<<<<      Getters     >>>>>>>>>

    @property
    def binary_msg_bits_stream(self):
        return self._binary_msg_bits_stream

    @property
    def binary_msg_length_in_bits(self):
        return self._binary_msg_length_in_bits

    @property
    def binary_msg_bytes_stream(self):
        return self._binary_msg_bytes_stream

    @property
    def binary_msg_length_in_bytes(self):
        return self._binary_msg_length_in_bytes

    @property
    def bipolar_msg_bits_stream(self):
        return self._bipolar_msg_bits_stream

    @property
    def bipolar_msg_length_in_bits(self):
        return self._bipolar_msg_length_in_bits

    @property
    def bipolar_msg_bytes_stream(self):
        return self._bipolar_msg_bytes_stream

    @property
    def bipolar_msg_length_in_bytes(self):
        return self._bipolar_msg_length_in_bytes

    @property
    def fcs(self):
        return self._fcs

    #   <<<<<<<<<<      Setters     >>>>>>>>>

    @binary_msg_bits_stream.setter
    def binary_msg_bits_stream(self, value):
        self._binary_msg_bits_stream = value

    @binary_msg_length_in_bits.setter
    def binary_msg_length_in_bits(self, value):
        self._binary_msg_length_in_bits = value

    @binary_msg_bytes_stream.setter
    def binary_msg_bytes_stream(self, value):
        self._binary_msg_bytes_stream = value

    @binary_msg_length_in_bytes.setter
    def binary_msg_length_in_bytes(self, value):
        self._binary_msg_length_in_bytes = value

    @bipolar_msg_bits_stream.setter
    def bipolar_msg_bits_stream(self, value):
        self._bipolar_msg_bits_stream = value

    @bipolar_msg_length_in_bits.setter
    def bipolar_msg_length_in_bits(self, value):
        self._bipolar_msg_length_in_bits = value

    @bipolar_msg_bytes_stream.setter
    def bipolar_msg_bytes_stream(self, value):
        self._bipolar_msg_bytes_stream = value

    @bipolar_msg_length_in_bytes.setter
    def bipolar_msg_length_in_bytes(self, value):
        self._bipolar_msg_length_in_bytes = value