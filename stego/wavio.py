import soundfile as sf

class WavIO:

    def __init__(self, bits_count):
        self.song = None
        self.song_length = None
        self.final_song_length = None
        self.sampling_freq = None
        self.segments_count = bits_count
        self.chips_per_segment = None

    def read_song(self, path_to_song):
        self.song, self.sampling_freq = sf.read(path_to_song)
        self.song_length = len(self.song)
        self.chips_per_segment = self.song_length // self.segments_count
        self.final_song_length = self.chips_per_segment * self.segments_count

    def write_song(self, stego_song, output_path):
        sf.write(output_path, stego_song, self.sampling_freq, subtype='PCM_16')

    def get_segments_count(self):
        return self.segments_count

    def get_chips_per_segment(self):
        return self.chips_per_segment

    def get_final_song_length(self):
        return self.final_song_length

    def get_song_length(self):
        return self.song_length

    def get_song(self):
        return self.song

    def get_sampling_freq(self):
        return self.sampling_freq