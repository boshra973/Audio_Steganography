from stego.params import LFSR_Bits, LFSR_Taps, Bit_to_Chip
from stego.keyutil import key_to_seed

class PNGenerator: 
      def __init__ (self, seed, number_of_bits = LFSR_Bits, taps = LFSR_Taps): 
            if seed <= 0 or seed >= 2** number_of_bits: 
                  raise ValueError("Seed Must be between 1 and 2^nbits -1")
            self.seed = seed
            self. number_of_bits = number_of_bits
            self. taps = taps
            self.curr_state = seed

      def Reset(self): 
            self.curr_state = self.seed 

      def LFSR_Step(self): 
            discarded_bit = self.curr_state & 1; 
            new_bit =0;

            for t in self.taps: 
                new_bit ^= (self.curr_state>>(self.number_of_bits-t))&1; 
    
            new_bit = new_bit << (self.number_of_bits-1)
            self.curr_state = self.curr_state >> 1
            self.curr_state = self.curr_state | new_bit

            return discarded_bit

      def LFSR_bits_Stream (self, length):
             
            bit_Stream =[] 
            for i in range (length): 
                  bit = self.LFSR_Step()
                  bit_Stream.append(bit); 
            return bit_Stream

      
      ## mapping the bit_Stream 0s and 1s to -1/+1; 
      def bits_to_chips(self, bits): 
            chips =[]
            for b in bits: 
                  chips.append(Bit_to_Chip[b])
            return chips

      def LFSR_Final_Sequence (self, length): 
            return self.bits_to_chips(self.LFSR_bits_Stream(length))




def generate_chips (key,length): 
            seed = key_to_seed(key)
            gen = PNGenerator(seed)
            return gen.LFSR_Final_Sequence(length)





#### testing the bits stream 
# print(LFSR_bits_Stream(9,15,4,(4,3)))

### testing 
# state = 0b1001
# for x in range(20): 
#     out, state = LFSR_Step(state, 4, (4,3))
#     print(bin(state),end=" \n")


## testing on a larger scale 
#if __name__ == "__main__":
# def period(nbits, taps):
#             seed = 1
#             state = seed
#             steps = 0
#             while True:
#                 _, state = LFSR_Step(state, nbits, taps)
#                 steps += 1
#                 if state == seed:
#                     return steps
#     # print(period(4, (4, 3)))              # expect 15
#     # print(period(8, (8, 6, 5, 4)))        # expect 255
#     # print(period(16, (16, 14, 13, 11))) 
#     # print (period (24, ( 22, 2,1))) 