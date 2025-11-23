import sounddevice as sd
import numpy as np
import threading
from collections import deque
import whisper
import pygame
import time


class AudioMonitor:
    def __init__(self, config):
        self.config = config['detection']['audio_monitoring']
        self.sample_rate = self.config['sample_rate']
        self.chunk_size = 512  # ~32ms
        self.energy_threshold = self.config['energy_threshold']
        self.zcr_threshold = self.config['zcr_threshold']
        self.running = False
        self.audio_buffer = deque(maxlen=15)  # ~480ms storage window
        self.alert_system = None
        self.alert_logger = None

        pygame.mixer.init()

        if self.config.get('whisper_enabled', False):
            self.whisper_model = whisper.load_model(self.config['whisper_model'])

    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if hasattr(self, 'thread') and self.thread.is_alive():
            self.thread.join(timeout=1)

    def _run(self):
        """Capture audio continuously using sounddevice"""
        with sd.InputStream(channels=1, samplerate=self.sample_rate, callback=self._callback):
            while self.running:
                time.sleep(0.05)

    def _callback(self, indata, frames, time_info, status):
        """Executed automatically with each chunk"""
        audio = (indata[:, 0] * 32768).astype(np.int16)
        self.audio_buffer.append(audio)

        if self._is_voice(audio):
            self._handle_voice_detection()

    def _is_voice(self, audio):
        """Energy + zero crossing detection"""
        audio_norm = audio / 32768.0

        energy = np.mean(audio_norm ** 2)
        if energy < self.energy_threshold:
            return False

        zcr = np.mean(np.abs(np.diff(np.sign(audio_norm))))
        if zcr > self.zcr_threshold:
            return False

        return True

    def _handle_voice_detection(self):
        if self.alert_system:
            self.alert_system.speak_alert("VOICE_DETECTED")

        if self.alert_logger:
            self.alert_logger.log_alert("VOICE_DETECTED", "Voice detected")

        self._play_sound("alert.wav")

        if self.config.get('whisper_enabled', False):
            self._process_with_whisper()

    def _play_sound(self, file_path):
        """Play short tone using pygame"""
        try:
            pygame.mixer.music.load(file_path)
            pygame.mixer.music.play()
        except Exception as e:
            if self.alert_logger:
                self.alert_logger.log_alert("AUDIO_ALERT_ERROR", str(e))

    def _process_with_whisper(self):
        try:
            audio = np.concatenate(self.audio_buffer)
            result = self.whisper_model.transcribe(
                audio.astype(np.float32) / 32768.0, fp16=False, language="en"
            )

            text = result['text'].strip().lower()

            if any(word in text for word in ['help', 'answer', 'whisper']):
                if self.alert_system:
                    self.alert_system.speak_alert("SPEECH_VIOLATION")

        except Exception as e:
            if self.alert_logger:
                self.alert_logger.log_alert("WHISPER_ERROR", str(e))
