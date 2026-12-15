from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build():
    html = (ROOT / 'index.html').read_text(encoding='utf-8').split('</main><script>')[0]
    html = html.replace(' readonly', '').replace('点击选择文件夹，允许读取和保存图片', '输入本地路径，或点击选择文件夹')
    html = html.replace('关闭页面会停止任务', 'Python + FFmpeg 处理')
    start = html.index('<footer>')
    end = html.index('</footer>', start)
    html = html[:start] + '<footer>桌面应用 · HTML 界面通过 pywebview 调用 Python，由 FFmpeg 截图。视频不上传，无需 localhost。' + html[end:]
    html += '</main><script>\n' + (ROOT / 'desktop.js').read_text(encoding='utf-8') + '\n</script></body></html>\n'
    (ROOT / 'desktop.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    build()
