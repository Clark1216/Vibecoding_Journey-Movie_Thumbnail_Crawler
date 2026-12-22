"""Python + FFmpeg batch processor; no server or third-party Python packages."""
import argparse
from pathlib import Path
from thumbnail_engine import EXTENSIONS, binaries, extract


def main():
    parser = argparse.ArgumentParser(description='自动选图或指定截图秒数，保存为同名 JPG')
    parser.add_argument('path', type=Path)
    parser.add_argument('--overwrite', action='store_true')
    parser.add_argument('--no-recursive', action='store_true')
    parser.add_argument('--seconds', type=int, help='指定截图秒数，省略时自动选图')
    args = parser.parse_args()
    if args.seconds is not None and args.seconds < 0:
        parser.error('秒数不能为负数')
    if not args.path.is_dir():
        parser.error('目录不存在')
    tools = binaries()
    if not all(tools.values()):
        parser.error('需要 FFmpeg 和 ffprobe，请加入 PATH')
    files = sorted(p for p in (args.path.glob('*') if args.no_recursive else args.path.rglob('*'))
                   if p.is_file() and not p.is_symlink() and p.suffix.lower() in EXTENSIONS)
    counts = dict(success=0, failed=0, skipped=0)
    for i, file in enumerate(files, 1):
        try:
            status, message, _ = extract(file, args.overwrite, tools, manual_seconds=args.seconds)
        except Exception as error:
            status, message = 'failed', str(error)
        counts[status] += 1
        print(f'[{i}/{len(files)}] {status} | {file.relative_to(args.path)} | {message}', flush=True)
    print(f"总数 {len(files)} | 成功 {counts['success']} | 失败 {counts['failed']} | 跳过 {counts['skipped']}")
    return 1 if counts['failed'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
