import enigma_stego.Decoder as dec
import enigma_stego.Encoder as enc
import enigma_stego.ChipsGenerator as pn
import enigma_stego.spreader as sp
import enigma_stego.Embedder as em
import enigma_stego.Constants as pm
import enigma_stego.wavio as wv
import enigma_stego.AttackChannel as ac

import numpy as np

RED = '\033[31m'
GREEN = '\033[32m'
BLUE = '\033[34m'
RESET = '\033[0m'

def clear_terminal():
    print("\x1b[2J\x1b[H", end="", flush=True)


def print_header():
    clear_terminal()
    print("            ---------------------------------------------------            ")
    print("            |                                                 |            ")
    print("            |          Audio Steganography Project =)         |            ")
    print("            |                                                 |            ")
    print("            ---------------------------------------------------            \n")

def main():
    while True:
        print_header()
        choice = input(
            "Choose what you need to do: (1/2/3)\n\t1.\tEncrypt a message to a song.\n\t2.\tDecrypt a message from a song.\n\t3.\tAttack a stego song (LPF / MP3) and measure BER.\n>> "
        )
        if choice in ('1', '2', '3'):
            break

    while True:
        print_header()
        secret_key = input("Enter the shared secret key: (must be the same for encoding and decoding)\n>> ")
        if secret_key != "":
            break

    myConstants = pm.Constants(128, 32, (32, 22, 2, 1), 35, secret_key)
    read_failed = 0
    while True:
        print_header()
        if read_failed:
            print(f"{RED}Invalid path: {path_to_song}\nTry again{RESET}")
        path_to_song = input("Enter the path to read the song: (Must be 16 PCM wav)\n>> ")
        path_to_song = path_to_song.strip()
        if len(path_to_song) >= 2 and path_to_song[0] == path_to_song[-1] and path_to_song[0] in "\"'":
            path_to_song = path_to_song[1:-1]
        myWavIO = wv.WavIO(myConstants.max_msg_size_in_bits)
        try:
            myWavIO.read_song(path_to_song)
            break
        except:
            read_failed = 1

    gen = pn.ChipsGenerator(
        myConstants.bit_to_chip,
        myConstants.lfsr_bits,
        myConstants.lfsr_taps
    )
    pn_sequence = gen.generate_chips(myConstants.key, myWavIO.final_song_length)

    if choice == '1':
        print_header()
        msg_to_be_encoded = input(f"Enter the secret message: (Max of {myConstants.max_payload_size_in_bytes} bytes)\n>> ")


        myEncoder = enc.BitEncoder(
            myConstants.max_payload_size_in_bytes,
            myConstants.max_header_size_in_bytes
        )
        encoded_msg = myEncoder.encode_message(msg_to_be_encoded)

        mySpread = sp.Spreader(
            encoded_msg,
            pn_sequence,
            myWavIO.segments_count,
            myWavIO.chips_per_segment,
            myWavIO.final_song_length
        )

        spread_msg = mySpread.spread()

        myEmbedder = em.Embedder(
            encoded_msg,
            myConstants.target_snr,
            pn_sequence,
            spread_msg,
            myWavIO.segments_count,
            myWavIO.chips_per_segment,
            myWavIO.song
        )
        stego_song = myEmbedder.embed()

        write_failed = 0
        while True:
            print_header()
            if write_failed:
                print(f"{RED}Invalid path: {output_path}\nTry again{RESET}")
            output_path = input('Enter the path and the name to save the stego song: (e.g., "./folder/song.wav")\n>> ')
            output_path = output_path.strip()
            if len(output_path) >= 2 and output_path[0] == output_path[-1] and output_path[0] in "\"'":
                output_path = output_path[1:-1]
            try:
                myWavIO.write_song(stego_song, output_path)
                break
            except:
                write_failed = 1

        repeat_flag = 0
        print(f"{GREEN}Audio Saved Successfully.{RESET}")
        last_response = f"{GREEN}Audio Saved Successfully.{RESET}"
        while True:
            if repeat_flag:
                print_header()
                repeat_flag = 0
                print(last_response)
            inner_choice = input("Do you want to print debugging info? (y/n)\n>> ")
            if inner_choice.lower() == 'y' or inner_choice.lower() == 'n':
                break
            repeat_flag = 1

        if inner_choice.lower() == 'y':
            print_header()
            print("\nDebugging Info:\n")
            print(f"Message Bytes: {myEncoder.binary_msg_bytes_stream}\n")
            print(f"Encoder's FCS: {myEncoder.fcs}")

    elif choice == '2':
        ## Decoder Logic
        myDecoder = dec.Decoder(
            myWavIO.song,
            myWavIO.chips_per_segment,
            myWavIO.segments_count,
            myWavIO.final_song_length,
            pn_sequence,
            myConstants.max_payload_size_in_bytes + myConstants.max_header_size_in_bytes
        )
        last_response = ""
        if myDecoder.decode() == -1:
            print(
                f"{RED}Failure: wrong key or damaged audio. The message cannot be trusted.{RESET}"
            )
            last_response = f"{RED}Failure: wrong key or damaged audio. The message cannot be trusted.{RESET}"
        else:
            print_header()
            print(f"{GREEN}Success:{RESET}")
            print(f"Decoded Message is: '{BLUE}{myDecoder.msg}{RESET}'")
            last_response = f"{GREEN}Success:{RESET}" + '\n' + f"Decoded Message is: '{BLUE}{myDecoder.msg}{RESET}'"

        repeat_flag = 0
        while True:
            if repeat_flag:
                print_header()
                print(last_response)
            inner_choice = input("Do you want to print debugging info? (y/n)\n>> ")
            if inner_choice.lower() == 'y' or inner_choice.lower() == 'n':
                break
            repeat_flag = 1

        if inner_choice.lower() == 'y':
            print_header()
            print(f"Decoded Message is: '{myDecoder.msg}'")
            print("\nDebugging Info:\n")
            print(f"Message Bytes: {myDecoder.msg_stream}\n")
            print(f"Decoder's FCS: {myDecoder.calculated_fcs}")

    elif choice == '3':
        ## Attack Channel Logic
        print_header()
        original_msg = input("Enter the ORIGINAL secret message (used to calculate BER, leave empty to skip):\n>> ")

        while True:
            print_header()
            attack_choice = input("Choose the attack: (1/2/3)\n\t1.\tLow-pass filter 15 kHz\n\t2.\tMP3 128 kbps\n\t3.\tBoth\n>> ")
            if attack_choice in ('1', '2', '3'):
                break

        channel = ac.AttackChannel(myWavIO.sampling_freq)
        attacked_song = channel.attack(
            myWavIO.song,
            use_lpf=attack_choice in ('1', '3'),
            use_mp3=attack_choice in ('2', '3')
        )

        write_failed = 0
        while True:
            print_header()
            if write_failed:
                print(f"{RED}Invalid path: {output_path}\nTry again{RESET}")
            output_path = input('Enter the path and the name to save the attacked song: (e.g., "./folder/attacked.wav")\n>> ')
            output_path = output_path.strip()
            if len(output_path) >= 2 and output_path[0] == output_path[-1] and output_path[0] in "\"'":
                output_path = output_path[1:-1]
            try:
                myWavIO.write_song(attacked_song, output_path)
                break
            except:
                write_failed = 1

        # read the attacked file back from disk (what a receiver would really get)
        attacked_io = wv.WavIO(myConstants.max_msg_size_in_bits)
        attacked_io.read_song(output_path)
        attacked_from_disk = attacked_io.song

        if attack_choice in ('2', '3'):
            attacked_from_disk, lag = channel.compensate_delay(myWavIO.song, attacked_from_disk)
            print(f"Compensated MP3 delay: {lag} samples")

        myDecoder = dec.Decoder(
            attacked_from_disk,
            myWavIO.chips_per_segment,
            myWavIO.segments_count,
            myWavIO.final_song_length,
            pn_sequence,
            myConstants.max_payload_size_in_bytes + myConstants.max_header_size_in_bytes
        )
        print_header()

        status = myDecoder.decode()

        print(f"{GREEN}Attacked song saved.{RESET}")

        if original_msg != "":
            newEnc = enc.BitEncoder(
                myConstants.max_payload_size_in_bytes,
                myConstants.max_header_size_in_bytes
            )

            bipolar_og_msg = newEnc.encode_message(original_msg)

            ber, errors = ac.AttackChannel.calculate_ber(newEnc.binary_msg_bits_stream, myDecoder._correlate())
            print(f"BER = {ber:.4f}  ({errors} wrong bits out of {len(newEnc.binary_msg_bits_stream)})")

if __name__ == "__main__":
    main()
