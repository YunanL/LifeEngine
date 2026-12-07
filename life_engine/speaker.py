"""Local computer audio output. No browser autoplay permission is required."""
import os
import shutil
import subprocess
import tempfile
import threading


class ComputerSpeaker:
    def __init__(self):
        self.player = shutil.which('afplay')
        self._lock = threading.Lock()
        self._process = None
        self._path = None
        self.last_error = ''
        self.play_count = 0

    def status(self):
        with self._lock:
            return {'available': bool(self.player), 'playing': bool(self._process and self._process.poll() is None),
                    'plays': self.play_count, 'error': self.last_error}

    def play(self, wav, volume=.35):
        if not self.player:
            raise ValueError('当前电脑没有可用的本地音频播放器')
        with self._lock:
            if self._process and self._process.poll() is None:
                self._process.terminate()
            handle, path = tempfile.mkstemp(prefix='lifeengine-voice-', suffix='.wav')
            try:
                with os.fdopen(handle, 'wb') as output:
                    output.write(wav)
                process = subprocess.Popen([self.player, '-v', str(min(1,max(0,volume)/.6)), path],
                                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            except OSError as error:
                os.unlink(path)
                self.last_error = str(error)
                raise ValueError(f'电脑播放失败：{error}') from error
            self._process = process
            self.play_count += 1
            self.last_error = ''
            threading.Thread(target=self._reap, args=(process,path), daemon=True).start()
            return {'started': True, 'plays': self.play_count}

    def _reap(self, process, path):
        _, error = process.communicate()
        if process.returncode not in (0,-15):
            with self._lock:
                if self._process is process:
                    self.last_error = error.decode(errors='replace')[:300]
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass

    def stop(self):
        with self._lock:
            if self._process and self._process.poll() is None:
                self._process.terminate()
