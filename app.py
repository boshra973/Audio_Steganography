import stego.Decoder as dec
import stego.Encoder as enc
import stego.ChipsGenerator as pn
import stego.spreader as sp
import stego.Embedder as em
import stego.Constants as pm
import stego.wavio as wv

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
            "Choose what you need to do: (1/2)\n\t1.\tEncrypt a message to a song.\n\t2.\tDecrypt a message from a song.\n>> "
        )
        if choice == '1' or choice == '2':
            break

    myConstants = pm.Constants(128, 32, (32, 22, 2, 1), 35, "secret key")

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
            print(f"{RED}Failure:{RESET}")
            print(f"Decoded Message is: '{myDecoder.msg}'")
            last_response = f"{RED}Failure:{RESET}" + '\n' + f"Decoded Message is: '{myDecoder.msg}'"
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
            print("Success:")
            print(f"Decoded Message is: '{myDecoder.msg}'")
            print("\nDebugging Info:\n")
            print(f"Message Bytes: {myDecoder.msg_stream}\n")
            print(f"Decoder's FCS: {myDecoder.calculated_fcs}")


if __name__ == "__main__":
    main()