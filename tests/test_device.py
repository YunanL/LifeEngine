import base64
import collections
import struct
import time
import unittest
import zlib
from unittest.mock import patch

from life_engine.device import DisplayBridge, HEADER, decode_frame, frame_packet


def frame(width=2, height=2, x=0, y=0):
    return dict(resolution=320, x=x, y=y, width=width, height=height,
                pixels=base64.b64encode(b'\x00\xf8' * width * height).decode())


class FakeSerial:
    """Acknowledge only after validating the exact binary wire format."""
    def __init__(self):
        self.incoming = collections.deque(b'LE_READY 2 320 320\n')
        self.closed = False
        self.packets = []

    @property
    def in_waiting(self):
        return len(self.incoming)

    def read(self, count):
        if not self.incoming:
            time.sleep(.002)
            return b''
        # Deliberately split status lines across reads.
        return bytes(self.incoming.popleft() for _ in range(min(count, 3, len(self.incoming))))

    def write(self, packet):
        magic, seq, x, y, w, h, crc = HEADER.unpack_from(packet)
        assert magic == b'LEF1'
        assert len(packet) == 20 + w * h * 2
        assert zlib.crc32(packet[20:]) == crc
        self.packets.append(packet)
        self.incoming.extend(f'LE_ACK {seq}\n'.encode())
        return len(packet)

    def close(self):
        self.closed = True


class DisplayTests(unittest.TestCase):
    def test_frame_bounds_size_encoding_and_types(self):
        self.assertEqual(len(decode_frame(frame(320,32))[-1]),20480)
        self.assertEqual(len(decode_frame(frame(320,80))[-1]),51200)
        self.assertEqual(len(decode_frame(frame(168,76,x=80,y=118))[-1]),25536)
        for invalid in [frame(x=-1), frame(x=319), frame(y=319),
                        {**frame(), 'resolution':160}, frame(320,320), {**frame(), 'width': True}, {**frame(), 'height': 1.5},
                        {**frame(), 'pixels': '!!!!'}, {**frame(), 'pixels': ''}]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                decode_frame(invalid)

    def test_wire_header_crc_and_rgb565_endianness(self):
        packet = frame_packet(42, decode_frame(frame(x=40, y=59)))
        magic, seq, x, y, w, h, crc = struct.unpack('<4sIHHHHI', packet[:20])
        self.assertEqual((magic, seq, x, y, w, h), (b'LEF1', 42, 40, 59, 2, 2))
        self.assertEqual(packet[20:22], b'\x00\xf8')
        self.assertEqual(crc, zlib.crc32(packet[20:]))

    def test_connection_handshake_acknowledgement_and_disconnect(self):
        fake = FakeSerial()
        with patch('life_engine.device.ports', return_value=['/dev/cu.usbmodem-test']), \
                patch('life_engine.device.serial') as serial:
            serial.Serial.return_value = fake
            bridge = DisplayBridge()
            try:
                bridge.connect('/dev/cu.usbmodem-test')
                deadline = time.monotonic() + 1
                while not bridge.status()['ready'] and time.monotonic() < deadline:
                    time.sleep(.005)
                self.assertTrue(bridge.status()['ready'])
                result = bridge.send(frame())
                self.assertEqual(result['frames'], 1)
                self.assertEqual(bridge.status()['last_ack'], result['ack'])
                self.assertEqual(len(fake.packets), 1)
            finally:
                bridge.disconnect()
            self.assertTrue(fake.closed)
            self.assertFalse(bridge.status()['connected'])
            with self.assertRaises(ValueError):
                bridge.send(frame())

    def test_reject_non_device_path(self):
        with patch('life_engine.device.ports', return_value=[]), patch('life_engine.device.serial'):
            with self.assertRaises(ValueError):
                DisplayBridge().connect('/tmp/not-a-device')


if __name__ == '__main__':
    unittest.main()
