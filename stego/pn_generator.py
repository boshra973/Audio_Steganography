import numpy as np

class Chips_Generator: 
      def __init__ (self, bit_to_chip,LFSR_bits, taps =(32, 22, 2, 1)):
            self.bit_to_chip = bit_to_chip
            self.taps = taps
            self.LFSR_bits = LFSR_bits

      # get the discarded bit as a result of one shifting step
      def __shift_LFSR_one_step(self, curr_state): 
            discarded_bit = curr_state & 1 
            new_bit =0

            for t in self.taps: 
                new_bit ^= (curr_state>>(self.LFSR_bits-t))&1
    
            new_bit = new_bit << (self.LFSR_bits-1)
            curr_state = curr_state >> 1
            curr_state = curr_state | new_bit
            return discarded_bit

      # create bits_stream from all discarded bits  
      def __get_LFSR_bits_stream (self, length, curr_state):
            bits_stream = np.array([], dtype=np.uint8) 

            for i in range(int(length)):
                  bit = self.__shift_LFSR_one_step(curr_state)
                  bits_stream = np.append(bits_stream,bit)
            return bits_stream

      
      # mapping the bit_Stream 0s and 1s to -1/+1
      def __convert_bits_to_chips(self, bits):
            chips = np.array([], dtype= np.int8)

            for b in bits: 
                  chips = np.append(chips, self.bit_to_chip[b])
            return chips

      #create chips from the given key (converted to seed)
      def generate_chips (self, key, length): 
            my_hash_helper = self.Hash_Helper(self.LFSR_bits)
            return self.__convert_bits_to_chips(self.__get_LFSR_bits_stream(length, my_hash_helper.key_to_seed(key)))
      

      class Hash_Helper: 
            def __init__(self,LFSR_bits):
                  self.LFSR_bits = LFSR_bits

            def key_to_seed(self, key):
                  size_limit = 2 ** self.LFSR_bits - 1
                  if not isinstance(key, str) or key == "":
                        raise ValueError("The secret key must be a non-empty string.")
                  
                  seed = 2166136261        
                  prime = 16777619               
                  
                  for char in key:
                        seed = (seed * prime + ord(char)) % size_limit

                  if seed <= 0 or seed >= 2** size_limit: 
                        raise ValueError(f"Seed Must be between 1 and {2**size_limit -1}")

                  return seed
    

