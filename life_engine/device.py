"""USB display bridge. Firmware acknowledgements confirm frame delivery, not just writes."""
import base64
import binascii
import glob
import queue
import struct
import threading
import time
import zlib
from dataclasses import dataclass, field

try:
    import serial
except ImportError:
    serial = None

SIZE = 320
HEADER = struct.Struct('<4sIHHHHI')


def ports():
    return sorted(set(glob.glob('/dev/cu.usbmodem*') + glob.glob('/dev/cu.usbserial*')
                      + glob.glob('/dev/ttyACM*') + glob.glob('/dev/ttyUSB*')))


def decode_frame(data):
    """Validate bounds and byte count before accepting any device payload."""
    if data.get('resolution') != SIZE:
        raise ValueError('画面分辨率已更新，请强制刷新网页')
    values = [data.get(k) for k in ('x', 'y', 'width', 'height')]
    if any(type(v) is not int for v in values):
        raise ValueError('画面坐标必须是整数')
    x, y, width, height = values
    if x < 0 or y < 0 or width <= 0 or height <= 0 or x + width > SIZE or y + height > SIZE:
        raise ValueError('画面超出 320×320 显示区域')
    encoded = data.get('pixels')
    if not isinstance(encoded, str) or len(encoded) > 68268:
        raise ValueError('画面数据大小无效')
    try:
        pixels = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as error:
        raise ValueError('画面编码无效') from error
    if len(pixels) != width * height * 2:
        raise ValueError('画面像素数量与尺寸不符')
    return x, y, width, height, pixels


def frame_packet(sequence, frame):
    x, y, width, height, pixels = frame
    return HEADER.pack(b'LEF1', sequence, x, y, width, height, zlib.crc32(pixels)) + pixels


@dataclass
class Delivery:
    sequence: int
    frame: tuple
    done: threading.Event = field(default_factory=threading.Event)
    error: str = ''


class DisplayBridge:
    def __init__(self):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._serial = None
        self._queue = queue.Queue(maxsize=1)
        self._sequence = 0
        self._status = dict(connected=False, ready=False, port='', firmware='', frames=0,
                            last_ack=0, last_error='', session=0)

    def status(self):
        with self._lock:
            return {**self._status, 'available': serial is not None, 'ports': ports(),
                    'resolution': SIZE, 'patch_fps': 8}

    def connect(self, path):
        if serial is None:
            raise ValueError('USB 支持未安装，请使用 .venv/bin/python 启动服务')
        if path not in ports():
            raise ValueError('请选择当前检测到的 USB 串口')
        self.disconnect()
        try:
            device = serial.Serial(path, 921600, timeout=.04, write_timeout=1.5)
        except (serial.SerialException, OSError) as error:
            raise ValueError(f'无法打开串口：{error}') from error
        self._stop.clear()
        with self._lock:
            self._serial = device
            self._status.update(connected=True, ready=False, port=path, firmware='', frames=0,
                                last_ack=0, last_error='', session=self._status['session'] + 1)
        self._thread = threading.Thread(target=self._run, args=(device,), daemon=True)
        self._thread.start()
        return self.status()

    def disconnect(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        with self._lock:
            device = self._serial
            self._serial = None
            self._status.update(connected=False, ready=False)
        if device:
            device.close()
        self._thread = None
        self._fail_queue('设备连接已关闭')
        return self.status()

    def send(self, data):
        frame = decode_frame(data)
        with self._lock:
            if not self._status['ready']:
                raise ValueError('板子尚未就绪，请检查 USB 连接和固件')
            self._sequence = (self._sequence + 1) & 0xffffffff
            delivery = Delivery(self._sequence, frame)
        try:
            self._queue.put_nowait(delivery)
        except queue.Full as error:
            raise ValueError('正在发送上一帧，请稍后重试') from error
        if not delivery.done.wait(3):
            raise ValueError('板子确认画面超时，请重新连接')
        if delivery.error:
            raise ValueError(delivery.error)
        return {'ack': delivery.sequence, 'frames': self.status()['frames']}

    def _fail_queue(self, error):
        while True:
            try:
                delivery = self._queue.get_nowait()
            except queue.Empty:
                break
            delivery.error = error
            delivery.done.set()

    def _run(self, device):
        incoming = bytearray()
        inflight = None
        sent_at = 0
        opened_at = time.monotonic()
        try:
            while not self._stop.is_set():
                if inflight is None:
                    try:
                        inflight = self._queue.get_nowait()
                    except queue.Empty:
                        pass
                    if inflight:
                        packet = frame_packet(inflight.sequence, inflight.frame)
                        if device.write(packet) != len(packet):
                            raise OSError('USB 画面未完整写入')
                        sent_at = time.monotonic()
                incoming.extend(device.read(min(4096, device.in_waiting or 1)))
                while b'\n' in incoming:
                    line, _, rest = incoming.partition(b'\n')
                    incoming = bytearray(rest)
                    text = line.decode('ascii', errors='replace').strip()
                    if text == 'LE_READY 2 320 320':
                        with self._lock:
                            self._status.update(ready=True, firmware=text)
                    elif inflight and text == f'LE_ACK {inflight.sequence}':
                        with self._lock:
                            self._status['last_ack'] = inflight.sequence
                            self._status['frames'] += 1
                        inflight.done.set()
                        inflight = None
                    elif text.startswith('LE_ERROR'):
                        raise OSError(f'板子拒绝画面：{text}')
                if len(incoming) > 4096:
                    incoming.clear()
                now = time.monotonic()
                if inflight and now - sent_at > 2:
                    raise OSError('板子没有确认画面，请检查固件或重新连接')
                with self._lock:
                    ready = self._status['ready']
                if not ready and now - opened_at > 6:
                    raise OSError('未检测到 Life Engine 显示固件，请确认已烧录配套固件')
        except Exception as error:
            if not self._stop.is_set():
                with self._lock:
                    self._status['last_error'] = str(error)
        finally:
            device.close()
            with self._lock:
                self._status.update(connected=False, ready=False)
                if self._serial is device:
                    self._serial = None
            if inflight:
                inflight.error = '设备连接中断，画面未确认'
                inflight.done.set()
            self._fail_queue('设备连接中断，画面未发送')
