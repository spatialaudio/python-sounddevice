import unittest
from unittest.mock import patch
import numpy as np
import sounddevice as sd

class TestRecordingOutput(unittest.TestCase):
    def test_read_only_output_is_rejected_before_start(self):
        data = np.zeros((4, 1), dtype=np.float32)
        out = data.copy()
        out.flags.writeable = False

        for record in (sd.rec, lambda **kwargs: sd.playrec(data, **kwargs)):
            with self.subTest(function=record):
                with patch.object(sd._CallbackContext, "start_stream") as start:
                    with self.assertRaisesRegex(ValueError, "writable"):
                        record(out=out, blocking=True)
                    start.assert_not_called()

    def test_writable_strided_output_is_filled_in_place(self):
        source = np.arange(8, dtype=np.float32).reshape(4, 2)
        output = np.zeros((4, 4), dtype=np.float32)
        out = output[:, ::2]

        def start(ctx, cls, rate, channels, dtype, callback, blocking, **kwargs):
            if cls is sd.InputStream:
                callback(source, len(source), None, sd.CallbackFlags())
            else:
                played = np.empty_like(source)
                callback(source, played, len(source), None, sd.CallbackFlags())
                np.testing.assert_array_equal(played, source)

        for record in (sd.rec, lambda **kwargs: sd.playrec(source, **kwargs)):
            with self.subTest(function=record):
                output.fill(0)
                with patch.object(sd._CallbackContext, "start_stream", new=start):
                    self.assertIs(record(out=out, blocking=True), out)
                np.testing.assert_array_equal(out, source)
                np.testing.assert_array_equal(output[:, 1::2], 0)

if __name__ == "__main__":
    unittest.main()
