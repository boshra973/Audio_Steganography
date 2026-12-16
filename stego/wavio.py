import soundfile as sf

class WavIO:

    def __init__(self, bits_count):
        self._song = None
        self._song_length = None
        self._final_song_length = None
        self._sampling_freq = None
        self._segments_count = bits_count
        self._chips_per_segment = None

    def read_song(self, path_to_song):
        try:
            self._song, self._sampling_freq = sf.read(path_to_song)
        except sf.SoundFileError as e:
            raise

        self._song_length = len(self._song)
        self._chips_per_segment = self._song_length // self._segments_count
        self._final_song_length = self._chips_per_segment * self._segments_count

    def write_song(self, stego_song, output_path):
        try:
            sf.write(output_path, stego_song, self._sampling_freq, subtype='PCM_16')
        except sf.SoundFileError as e:
            raise

    @property
    def segments_count(self):
        return self._segments_count

    @property
    def chips_per_segment(self):
        return self._chips_per_segment

    @property
    def final_song_length(self):
        return self._final_song_length

    @property
    def song_length(self):
        return self._song_length

    @property
    def song(self):
        return self._song

    @property
    def sampling_freq(self):
        return self._sampling_freq