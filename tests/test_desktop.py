import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from desktop_api import DesktopApi


class DesktopTests(unittest.TestCase):
    def test_validation(self):
        api = DesktopApi()
        self.assertFalse(api.start_job('')['ok'])
        self.assertFalse(api.start_job('does-not-exist')['ok'])

    def test_stop_and_reject_overlapping_job(self):
        api = DesktopApi()
        entered, release = threading.Event(), threading.Event()
        def slow_extract(*args):
            entered.set()
            release.wait(5)
            return 'success', 'ok', Path('test.jpg')
        with tempfile.TemporaryDirectory() as folder:
            for name in ['a.mp4', 'b.mp4']:
                (Path(folder) / name).touch()
            with patch('desktop_api.binaries', return_value={'ffmpeg':'ffmpeg', 'ffprobe':'ffprobe'}), patch('desktop_api.extract', side_effect=slow_extract):
                self.assertTrue(api.start_job(folder)['ok'])
                self.assertTrue(entered.wait(5))
                try:
                    self.assertFalse(api.start_job(folder)['ok'])
                    self.assertFalse(api._on_closing())
                finally:
                    release.set()
                api._thread.join(5)
            job = api.get_progress()
            self.assertEqual(job['status'], 'stopped')
            self.assertEqual((job['total'], job['processed'], job['success']), (2, 1, 1))
            self.assertTrue(api._on_closing())

    def test_nested_scan_and_failure_continues(self):
        api = DesktopApi()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'a.mp4').touch()
            (root/'sub').mkdir()
            (root/'sub'/'b.RMVB').touch()
            def fake_extract(video, *args):
                if video.name == 'a.mp4':
                    raise ValueError('视频过短')
                return 'skipped', '同名 JPG 已存在', video.with_suffix('.jpg')
            with patch('desktop_api.binaries', return_value={'ffmpeg':'x', 'ffprobe':'x'}), patch('desktop_api.extract', side_effect=fake_extract):
                self.assertTrue(api.start_job(folder)['ok'])
                api._thread.join(5)
                job = api.get_progress()
                self.assertEqual((job['status'], job['processed'], job['failed'], job['skipped']), ('done', 2, 1, 1))
                self.assertTrue(api.start_job(folder, recursive=False)['ok'])
                api._thread.join(5)
                self.assertEqual(api.get_progress()['total'], 1)
