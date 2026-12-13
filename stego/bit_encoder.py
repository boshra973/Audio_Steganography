import binascii
import numpy as np

class Bit_Encoder:

    def __init__(self, text):
        self.text = text

    def encode_message(self):
        # 1.    Encode Text
        encoded_text = self.__convert_to_encoded_bytes(self.text)

        # 2.    Create Binary Header and Bipolar Header
        binary_header_bits = self.__make_header()
        bipolar_header_bits = self.__convert_to_bipolar_stream(binary_header_bits)

        # 3.    Create Binary Payload and Bipolar Payload
        binary_payload_bits = self.__convert_to_binary_stream(encoded_text)
        bipolar_payload_bits = self.__convert_to_bipolar_stream(binary_payload_bits)

        # 3.    Create Binary Message and Bipolar Message
        binary_msg = np.concatenate((binary_header_bits, binary_payload_bits))
        bipolar_msg = np.concatenate((bipolar_header_bits, bipolar_payload_bits))

        # 4.    Add padding (129 bytes = 1032 bits)
        binary_msg = self.__add_padding(binary_msg, len(binary_msg), 129 * 8, 0, 0)
        bipolar_msg = self.__add_padding(bipolar_msg, len(bipolar_msg), 129 * 8, 0, 0)

        # 5.    Pack Binary Message into Bytes instead of Bits
        binary_msg_bytes = np.packbits(binary_msg)

        # 8.    Calculate the fcs and convert it to a stream of bits
        fcs = self.__get_fcs(binary_msg_bytes, 0xFFFF)
        binary_fcs_bits = self.__get_fcs_stream(fcs)
        bipolar_fcs_bits = self.__convert_to_bipolar_stream(binary_fcs_bits)

        # 11. Concatenate Bipolar Message + CRC
        return np.concatenate((bipolar_msg, bipolar_fcs_bits))

    def __convert_to_encoded_bytes(self, text):
        return text.encode("utf-8")

    def __convert_to_binary_stream(self, stream):
        return np.unpackbits(np.frombuffer(bytes(stream), dtype=np.uint8))

    def __convert_to_bipolar_stream(self, stream):
        if isinstance(stream, np.ndarray):
            if np.issubdtype(stream.dtype, np.str_):
                stream = stream.astype(int)
        elif isinstance(stream, str):
            stream = np.array([int(bit) for bit in stream])
        return np.where(stream == 0, -1, stream)

    def __make_header(self):
        header = np.array([len(self.text)], dtype=np.uint8)
        header_stream = "".join(format(byte, "08b") for byte in header)
        return np.array([int(bit) for bit in header_stream])

    def __add_padding(self, list, current_size, desired_size, padding_var, pad_from_left ):
        padding_size = desired_size - current_size
        if padding_size <= 0:
            return list
        padding = np.full(padding_size, padding_var)
        if pad_from_left:
            return np.concatenate((padding, list))
        else:
            return np.concatenate((list, padding))

    def __get_fcs(self, data, crc_initial_value):
        return binascii.crc_hqx(data, crc_initial_value)

    def __get_fcs_stream(self, fcs):
        return np.array([int(bit) for bit in format(fcs, '016b')], dtype=np.uint8)