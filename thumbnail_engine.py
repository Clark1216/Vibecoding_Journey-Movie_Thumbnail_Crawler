import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import uuid

EXTENSIONS = {'.mp4', '.mkv', '.avi', '.mov', '.wmv', '.m4v', '.ts', '.m2ts', '.webm', '.flv', '.mpg', '.mpeg', '.vob', '.rmvb', '.rm'}

def binaries():
    return {name: shutil.which(os.environ.get(name.upper() + '_PATH', name)) for name in ('ffmpeg', 'ffprobe')}


def run(command, timeout):
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout,
                            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[-1000:] or '视频工具执行失败')
    return result.stdout


def threshold_bytes(width, height):
    if not width or not height:
        return 50 * 1024
    return math.ceil(50 * 1024 * math.sqrt(width * height / (1920 * 1080)))


def extract(video, overwrite, executables, progress=None, cancelled=None, manual_seconds=None):
    if manual_seconds is not None and (type(manual_seconds) is not int or manual_seconds < 0):
        raise ValueError('指定秒数必须为非负整数')
    at = 300 if manual_seconds is None else manual_seconds
    target = video.with_suffix('.jpg')
    if target.exists() and not overwrite:
        return 'skipped', '同名 JPG 已存在', target
    info = json.loads(run([executables['ffprobe'], '-v', 'error', '-select_streams', 'V:0', '-show_entries',
                           'stream=width,height,duration:format=duration', '-of', 'json', str(video)], 60))
    streams = info.get('streams', [])
    if not streams:
        raise ValueError('没有可用的视频画面')
    width, height = streams[0].get('width'), streams[0].get('height')
    limit = threshold_bytes(width, height)
    resolution = f'{width}×{height}' if width and height else '分辨率未知'
    rule = f'{resolution} · 阈值 {limit / 1024:.1f} KB'
    if manual_seconds is not None:
        rule = f'{resolution} · 指定秒数'
    duration = streams[0].get('duration') or info.get('format', {}).get('duration')
    try:
        seconds = float(duration)
    except (TypeError, ValueError):
        seconds = None
    if seconds is not None and math.isfinite(seconds) and seconds <= at:
        raise ValueError(f'视频过短（{seconds:.2f} 秒），第 {at} 秒没有可截取的画面')
    temporary = target.with_name(f'.{target.stem}.{uuid.uuid4().hex}.tmp.jpg')
    try:
        while seconds is None or not math.isfinite(seconds) or at < seconds:
            if cancelled and cancelled():
                raise InterruptedError('已停止')
            stamp = f'{at//3600:02}:{at//60%60:02}:{at%60:02}'
            if progress:
                progress(f'{stamp} · {rule}')
            temporary.unlink(missing_ok=True)
            run([executables['ffmpeg'], '-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-ss', str(at),
                 '-i', str(video), '-map', '0:V:0', '-frames:v', '1', '-q:v', '2', '-update', '1', str(temporary)], 180)
            if cancelled and cancelled():
                raise InterruptedError('已停止')
            if not temporary.exists() or not temporary.stat().st_size:
                if manual_seconds is not None:
                    raise ValueError(f'{stamp} 没有可解码的画面')
                if seconds is None or not math.isfinite(seconds):
                    raise ValueError(f'已到片尾或无法解码，未找到合格截图（{rule}）')
            else:
                size = temporary.stat().st_size
                if manual_seconds is not None or size > limit:
                    break
            at += 5
        else:
            raise ValueError(f'已到片尾，未找到合格截图（{rule}）')
        if overwrite:
            os.replace(temporary, target)
        else:
            # Exclusive creation also protects images created while this task runs.
            try:
                with target.open('xb') as output:
                    try:
                        with temporary.open('rb') as source:
                            shutil.copyfileobj(source, output)
                    except Exception:
                        output.close()
                        target.unlink(missing_ok=True)
                        raise
            except FileExistsError:
                return 'skipped', '同名 JPG 已存在', target
        return 'success', f'已截取 {stamp} · {size / 1024:.2f} KB · {rule}', target
    finally:
        temporary.unlink(missing_ok=True)


