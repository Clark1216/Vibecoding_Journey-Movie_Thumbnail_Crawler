"""Thread-safe Python API exposed to the bundled HTML, without HTTP."""
import copy
import os
from pathlib import Path
import subprocess
import threading

from thumbnail_engine import EXTENSIONS, binaries, extract


class DesktopApi:
    def __init__(self):
        self._window = None
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread = None
        self._job = self._empty()

    @staticmethod
    def _empty():
        return dict(status='idle', total=0, processed=0, success=0, failed=0,
                    skipped=0, current='', error='', results=[])

    def health(self):
        return dict(tools={name: bool(path) for name, path in binaries().items()})

    def choose_directory(self):
        import webview
        selected = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return selected[0] if selected else None

    def get_progress(self):
        with self._lock:
            return copy.deepcopy(self._job)

    def start_job(self, path, recursive=True, overwrite=False, manual_seconds=None):
        try:
            if not isinstance(path, str) or not path.strip():
                raise ValueError('请输入或选择视频文件夹')
            if not isinstance(recursive, bool) or not isinstance(overwrite, bool):
                raise ValueError('选项格式错误')
            if manual_seconds is not None and (type(manual_seconds) is not int or manual_seconds < 0):
                raise ValueError('指定秒数必须为非负整数')
            raw = path.strip().strip('"').strip()
            if raw.startswith('\\\\'):
                raw = '\\\\' + raw.lstrip('\\')
            if not raw or not Path(raw).expanduser().is_absolute():
                raise ValueError('请输入完整的本地或网络共享目录路径')
            root = Path(raw).expanduser()
            tools = binaries()
            if not all(tools.values()):
                raise ValueError('未找到 FFmpeg / ffprobe，请加入 PATH 或配置 FFMPEG_PATH、FFPROBE_PATH')
            with self._lock:
                if self._job['status'] in ('scanning', 'running', 'stopping'):
                    raise ValueError('已有任务正在执行')
                self._stop.clear()
                self._job = self._empty()
                self._job.update(status='scanning', current=f'正在读取目录 {root}')
                self._thread = threading.Thread(target=self._work, args=(root, recursive, overwrite, tools, manual_seconds), daemon=False)
                self._thread.start()
            return dict(ok=True)
        except Exception as error:
            return dict(ok=False, error=str(error))

    def stop_job(self):
        with self._lock:
            if self._job['status'] in ('scanning', 'running', 'stopping'):
                self._stop.set()
                self._job['status'] = 'stopping'
        return dict(ok=True)

    def _set(self, **values):
        with self._lock:
            self._job.update(values)

    def _on_closing(self):
        with self._lock:
            if self._job['status'] in ('scanning', 'running', 'stopping'):
                self.stop_job()
                self._job['error'] = '正在停止任务，请等待当前截图处理完成后再关闭窗口。'
                return False
        return True

    def _work(self, root, recursive, overwrite, tools, manual_seconds):
        try:
            files = []
            def scan_error(error):
                raise OSError(f'目录无法读取，请检查路径和访问权限。{error}') from error
            for folder, dirs, names in os.walk(root, onerror=scan_error):
                if self._stop.is_set():
                    break
                dirs.sort()
                if not recursive:
                    dirs.clear()
                for name in sorted(names):
                    if self._stop.is_set():
                        break
                    video = Path(folder) / name
                    if video.suffix.lower() in EXTENSIONS and not video.is_symlink():
                        files.append(video)
                self._set(total=len(files), current=f'已发现 {len(files)} 个视频')
            for video in files:
                with self._lock:
                    if self._stop.is_set():
                        break
                    self._job.update(status='running', current=str(video.relative_to(root)))
                try:
                    def report(stamp):
                        self._set(current=f'{video.relative_to(root)} · 正在尝试 {stamp}')
                    status, message, output = extract(video, overwrite, tools, report, self._stop.is_set, manual_seconds)
                except InterruptedError:
                    if self._stop.is_set():
                        break
                    raise
                except subprocess.TimeoutExpired:
                    status, message, output = 'failed', '处理超时（读取信息 60 秒 / 截图 180 秒）', None
                except Exception as error:
                    status, message, output = 'failed', str(error), None
                with self._lock:
                    self._job[status] += 1
                    self._job['processed'] += 1
                    self._job['results'].append(dict(file=str(video.relative_to(root)), status=status,
                                                     message=message, output=str(output) if output else ''))
            self._set(status='stopped' if self._stop.is_set() else 'done', current='')
        except Exception as error:
            self._set(status='error', error=str(error), current='')
