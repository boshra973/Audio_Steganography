import stego.text_decoder as dec
import stego.bit_encoder as enc
import stego.pn_generator as pn
import stego.spreader as sp
import stego.embedder as em
import stego.params as pm
import stego.wavio as wv
import numpy as np

print("Welcome to Audio Steganography =)")
while True: 
    choice = int(input("Choose what you need to do: (1/2)\n\t1.\tEncrypt a message to a song.\n\t2.\tDecrypt a message from a song.\n"))
    if choice == 1 or choice == 2:
        break

myConstants = pm.Constants(128, 32, (32, 22, 2, 1), 35,"secret key")

path_to_choosen_song = input("Enter the path to read the original song: (Must be 16 PCM wav)\n")
myWavIO = wv.WavIO(myConstants.get_max_msg_size_in_bits())
myWavIO.read_song(path_to_choosen_song)

gen = pn.Chips_Generator(
    myConstants.get_bit_to_chip(),
    myConstants.get_LFSR_bits(),
    myConstants.get_LFSR_taps()
)
pn_sequence = gen.generate_chips(myConstants.get_key(), myWavIO.get_final_song_length())

if choice == 1:
    ## Encoder Logic
    msg_to_be_encoded = input(f"Enter the secret message: (Max of {myConstants.max_payload_size_in_bytes} bytes)\n")
    path_to_save_stego = input('Enter the path and the name to save the stego song: (e.g., "./folder/song.wav")\n')
    myEncoder = enc.Bit_Encoder(
        myConstants.get_max_payload_size_in_bytes(),
        myConstants.get_max_header_size_in_bytes()
    )
    encoded_msg = myEncoder.encode_message(msg_to_be_encoded)

    mySpread = sp.Spreader(
        encoded_msg,
        pn_sequence,
        myWavIO.get_segments_count(),
        myWavIO.get_chips_per_segment(),
        myWavIO.get_final_song_length()
        )

    spreaded_msg = mySpread.spread()

    myEmbedder = em.Embedder(
        encoded_msg,
        myConstants.get_target_SNR(),
        pn_sequence,
        spreaded_msg,
        myWavIO.get_segments_count(),
        myWavIO.get_chips_per_segment(),
        myWavIO.get_song()
    )
    stego_song = myEmbedder.embed()

    myWavIO.write_song(stego_song, path_to_save_stego)

elif choice ==2:  
    ## Decoder Logic
    myDecoder = dec.Decoder(
        myWavIO.get_song(),
        myWavIO.get_chips_per_segment(),
        myWavIO.get_segments_count(),
        myWavIO.get_final_song_length(),
        pn_sequence,
        myConstants.get_max_payload_size_in_bytes() + myConstants.get_max_header_size_in_bytes()
    )
    if myDecoder.decode() == -1:
        print("Failure")
        print(myDecoder.get_text())
        print(myDecoder.get_calculated_fcs())
        print(myDecoder.get_stego_fcs())
    else:
        print("Success")
        print(myDecoder.get_text())

key = input("\nProgram Finished.\nPress Any Key To Exit.")