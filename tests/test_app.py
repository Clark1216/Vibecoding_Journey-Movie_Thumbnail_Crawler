from pathlib import Path
import tempfile
import time
import unittest

from thumbnail_engine import binaries, extract, run


class ThumbnailTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools = binaries()
        if not all(cls.tools.values()):
            raise unittest.SkipTest('FFmpeg required')
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        # Red before 300 seconds; blue at 300 seconds proves the seek point.
        cls.long = cls.root / '电影 long.mp4'
        run([cls.tools['ffmpeg'], '-v', 'error', '-f', 'lavfi', '-i', 'color=c=red:s=32x32:r=1:d=300',
             '-f', 'lavfi', '-i', 'color=c=blue:s=32x32:r=1:d=2', '-filter_complex',
             '[0:v][1:v]concat=n=2:v=1:a=0[v]', '-map', '[v]', '-c:v', 'mpeg4', str(cls.long)], 60)
        cls.short = cls.root / '短片.mp4'
        run([cls.tools['ffmpeg'], '-v', 'error', '-f', 'lavfi', '-i', 'color=s=32x32:r=1:d=2', '-c:v', 'mpeg4', str(cls.short)], 60)
        (cls.root / 'broken.mkv').write_bytes(b'not a video')

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_extraction_and_existing_output(self):
        status, _, target = extract(self.long, True, self.tools)
        self.assertEqual(status, 'success')
        self.assertTrue(target.read_bytes().startswith(b'\xff\xd8'))
        import subprocess
        pixels = subprocess.check_output([self.tools['ffmpeg'], '-v', 'error', '-i', str(target), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
        self.assertGreater(pixels[2], 200)
        self.assertLess(pixels[0], 30)
        original = target.read_bytes()
        self.assertEqual(extract(self.long, False, self.tools)[0], 'skipped')
        self.assertEqual(original, target.read_bytes())

    def test_short(self):
        with self.assertRaisesRegex(ValueError, '视频过短'):
            extract(self.short, True, self.tools)
        self.assertFalse(self.short.with_suffix('.jpg').exists())

    def test_batch_counts(self):
        import subprocess
        import sys
        completed = subprocess.run([sys.executable, 'batch_thumbnails.py', str(self.root), '--overwrite'], capture_output=True)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stdout.count(b'] success |'), 1)
        self.assertEqual(completed.stdout.count(b'] failed |'), 2)


if __name__ == '__main__':
    unittest.main()
