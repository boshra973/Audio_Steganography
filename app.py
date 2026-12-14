import stego.bit_encoder as be
import stego.wavio as wv
import stego.pn_generator as pn
import stego.spreader as sp
import stego.embedder as em
import numpy as np

TARGET_SNR = 37

myEncoder = be.Bit_Encoder('You are blood of our blood, flesh of our flesh, the living Germany.')
encoded_msg = myEncoder.encode_message()

myWavIO = wv.WavIO(myEncoder.get_bits_count())
myWavIO.read_song('./samples/og_Seneen.wav')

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

myWavIO.write_song(stego_song, './samples/stego_Seneen2.wav')






