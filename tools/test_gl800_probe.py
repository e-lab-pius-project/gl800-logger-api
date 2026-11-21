import io
import struct
import unittest

from gl800_probe import read_sample


class OneResponseTests(unittest.TestCase):
    def test_fragmented_header_and_samples_keep_signed_raw_values(self):
        payload = struct.pack(">20h", 12000, -612, 0x7FFE, *([0] * 17)) + bytes(26)
        chunks = io.BytesIO(b"#6000066" + payload)
        result = read_sample(lambda size: chunks.read(min(size, 3)), 20)
        self.assertEqual(result["payload_bytes"], 66)
        self.assertEqual(result["analog_raw"][:3], (12000, -612, 0x7FFE))

    def test_excess_length_is_rejected_before_reading_payload(self):
        stream = io.BytesIO(b"#6999999")
        with self.assertRaises(ValueError):
            read_sample(stream.read, 20)
        self.assertEqual(stream.tell(), 8)

    def test_truncated_frame_is_rejected(self):
        stream = io.BytesIO(b"#6000066" + bytes(65))
        with self.assertRaises(EOFError):
            read_sample(stream.read, 20)

    def test_maximum_terminal_configuration(self):
        stream = io.BytesIO(b"#6000448" + bytes(448))
        self.assertEqual(len(read_sample(stream.read, 200)["analog_raw"]), 200)


if __name__ == "__main__":
    unittest.main()
