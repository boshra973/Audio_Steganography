# all constants should be here 
LFSR_Bits = 32
LFSR_Taps = (32, 22, 2, 1)

# chips number will be adjusted later
# -> it means the number of chips for each bit 
Chips_per_bit = 1000

Alpha = 0.02; 

Bit_to_Chip = {1: +1, 0: -1}

Max_message_size_bytes = 128; 

def total_chips(number_of_bits): 
    return number_of_bits * Chips_per_bit

