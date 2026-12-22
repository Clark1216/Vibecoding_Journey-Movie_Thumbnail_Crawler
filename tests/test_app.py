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
        cls.long = cls.root / '电影 long.mp4'
        run([binaries()['ffmpeg'], '-v', 'error', '-f', 'lavfi', '-i', 'color=c=red:s=640x360:r=1:d=305', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=1:d=2,noise=alls=90:allf=t', '-filter_complex', '[0:v][1:v]concat=n=2:v=1:a=0[v]', '-map','[v]', '-c:v','mpeg4','-q:v','2',str(cls.long)],60)
        cls.short = cls.root / '短片.mp4'
        run([cls.tools['ffmpeg'], '-v', 'error', '-f', 'lavfi', '-i', 'color=s=32x32:r=1:d=2', '-c:v', 'mpeg4', str(cls.short)], 60)
        (cls.root / 'broken.mkv').write_bytes(b'not a video')

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_extraction_and_existing_output(self):
        status, message, target = extract(self.long, True, self.tools)
        self.assertEqual(status, 'success')
        self.assertTrue(target.read_bytes().startswith(b'\xff\xd8'))
        self.assertIn('00:05:05', message)
        self.assertGreater(target.stat().st_size, 51200)
        original = target.read_bytes()
        self.assertEqual(extract(self.long, False, self.tools)[0], 'skipped')
        self.assertEqual(original, target.read_bytes())

    def test_threshold_and_preserve_existing(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / 'flat.mp4'
            target = video.with_suffix('.jpg')
            target.write_bytes(b'original')
            attempts = []
            def simulate(cmd, timeout):
                if '-ss' not in cmd:
                    return '{"streams":[{"duration":"311"}]}'
                attempts.append(cmd[cmd.index('-ss')+1])
                Path(cmd[-1]).write_bytes(bytes(51200))
            with patch('thumbnail_engine.run', side_effect=simulate):
                with self.assertRaisesRegex(ValueError, '50.0 KB'):
                    extract(video, True, self.tools)
            self.assertEqual(attempts, ['300','305','310'])
            self.assertEqual(target.read_bytes(), b'original')
            self.assertEqual(list(Path(folder).iterdir()), [target])

    def test_threshold_rounds_up_to_bytes(self):
        from thumbnail_engine import threshold_bytes
        self.assertEqual(threshold_bytes(1280, 720), 34134)
        self.assertEqual(threshold_bytes(1920, 1080), 51200)

    def test_low_resolution_accepts_smaller_frame(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / 'episode.rmvb'
            def simulate(cmd, timeout):
                if '-ss' not in cmd:
                    return '{"streams":[{"width":512,"height":384,"duration":"306"}]}'
                at = cmd[cmd.index('-ss')+1]
                Path(cmd[-1]).write_bytes(bytes(3000 if at == '300' else 23979))
            with patch('thumbnail_engine.run', side_effect=simulate):
                status, message, target = extract(video, False, self.tools)
            self.assertEqual(status, 'success')
            self.assertIn('00:05:05', message)
            self.assertIn('15.4 KB', message)
            self.assertEqual(target.stat().st_size, 23979)

    def test_manual_seconds(self):
        for at in (0, 1):
            status, message, target = extract(self.short, True, self.tools, manual_seconds=at)
            self.assertEqual(status, 'success')
            self.assertIn(f'00:00:0{at}', message)
            self.assertLess(target.stat().st_size, 1024)
        original = target.read_bytes()
        for invalid in (2, -1, 0.5):
            with self.assertRaises(ValueError):
                extract(self.short, True, self.tools, manual_seconds=invalid)
        self.assertEqual(target.read_bytes(), original)
        target.unlink()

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
