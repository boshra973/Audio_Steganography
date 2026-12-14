import stego.bit_encoder as be
import stego.wavio as wv
import stego.pn_generator as pn
import stego.spreader as sp
import stego.embedder as em
import numpy as np
import stego.text_decoder as dec

############### Bushraaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa ################################
############### Ezzatttttttttttttttt Waeellllllllll  Reaperrrrrrr  ###############################

TARGET_SNR = 35

myEncoder = be.Bit_Encoder('You are blood of our blood, flesh of our flesh, the living Germany.')
encoded_msg = myEncoder.encode_message()

myWavIO = wv.WavIO(myEncoder.get_bits_count())
myWavIO.read_song('./samples/og_Ya-Ana-Ya-Ana.wav')

pn_sequence = np.array(pn.generate_chips('Seed', myWavIO.get_final_song_length()))

mySpread = sp.Spreader(
    encoded_msg, pn_sequence,
    myWavIO.get_segments_count(),
    myWavIO.get_chips_per_segment(),
    myWavIO.get_final_song_length()
    )

spreaded_msg = mySpread.spread()

myEmbedder = em.Embedder(
    encoded_msg,
    TARGET_SNR,
    pn_sequence,
    spreaded_msg,
    myWavIO.get_segments_count(),
    myWavIO.get_chips_per_segment(),
    myWavIO.get_song()
)
stego_song = myEmbedder.embed()

myWavIO.write_song(stego_song, './samples/stego_Ya-Ana-Ya-Ana.wav')

############ Dohaaaaaaaaaaaaaaaa  ALyyyyyyyyyy  Aliaaaaaaaaaaaaaaaa ####################################

myWavIO = wv.WavIO(1048)
myWavIO.read_song('./samples/stego_Ya-Ana-Ya-Ana.wav')

pn_sequence = np.array(pn.generate_chips('Seed', myWavIO.get_final_song_length()))

myDecoder = dec.Decoder(myWavIO.get_song(), myWavIO.get_chips_per_segment() , myWavIO.get_segments_count() ,myWavIO.get_final_song_length(), pn_sequence)
text = myDecoder.decode()
print(text)

print(myDecoder.get_stego_fcs())
print(myDecoder.get_calculated_fcs())



