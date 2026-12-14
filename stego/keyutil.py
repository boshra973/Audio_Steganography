from params import LFSR_Bits
def validate_key(key):
      if not isinstance(key, str) or key == "":
        raise ValueError("The secret key must be a non-empty string.")

      
def simple_string_hash(text, size_limit=2 ** LFSR_Bits - 1 ):
    hash_value = 2166136261        
    prime = 16777619               
    
    for char in text:
        hash_value = (hash_value * prime + ord(char)) % size_limit

    return hash_value

def key_to_seed(key): 

    validate_key(key)   

    h = simple_string_hash(key)
    return h


# #Testing
# print(key_to_seed("kelma ser"))  # Output: 62
# print(key_to_seed("kelma mesh ser"))  # Output: 42
# print(key_to_seed("kelma ser"))  # Output: 42
