"""Build a self-contained HTML file using the existing visual design."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
template = (ROOT / 'templates/index.html').read_text(encoding='utf-8')
template = template.replace('<meta name="app-token" content="{{ token }}">', '')
start = template.index('<label for="path">')
end = template.index('<div class="options">', start)
template = template[:start] + '''<label for="path">本地视频文件夹</label><div class="input-row"><input id="path" type="text" placeholder="点击选择文件夹，允许读取和保存图片" readonly><button id="pick" type="button">选择文件夹</button><button id="start" disabled>开始生成 →</button><button id="stop" type="button" disabled>停止</button></div>
''' + template[end:]
template = template.replace('路径属于运行后端的电脑', '无需服务器 · 关闭页面会停止任务')
template = template.replace('本地处理，无需上传视频。支持 MP4、MKV、AVI、MOV、TS 等常见视频格式。', '离线 HTML · 视频不上传。请用桌面 Chrome / Edge 打开并授权文件夹读写。解码能力取决于浏览器；不支持的编码会记录失败，可改用 Python 批处理。')
template = template.split('</main><script>')[0] + '</main><script>\n' + (ROOT / 'offline.js').read_text(encoding='utf-8') + '\n</script></body></html>\n'
(ROOT / 'index.html').write_text(template, encoding='utf-8')
print('Created index.html')
