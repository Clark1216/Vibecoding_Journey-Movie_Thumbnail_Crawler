"""Run explicitly on Windows: real WebView2 / JS bridge / FFmpeg integration."""
import json
from pathlib import Path
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import webview
from desktop_api import DesktopApi
from thumbnail_engine import binaries, run

root = Path(__file__).resolve().parents[1]
api = DesktopApi()
outcomes = []
temporary = tempfile.TemporaryDirectory()
folder = Path(temporary.name)
run([binaries()['ffmpeg'], '-v', 'error', '-f', 'lavfi', '-i', 'color=c=red:s=640x360:r=1:d=305', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=1:d=2,noise=alls=90:allf=t', '-filter_complex', '[0:v][1:v]concat=n=2:v=1:a=0[v]', '-map','[v]', '-c:v','mpeg4','-q:v','2',str(folder/'long.mp4')],60)
run([binaries()['ffmpeg'], '-v', 'error', '-f', 'lavfi', '-i', 'color=s=32x32:r=1:d=2', '-c:v', 'mpeg4', str(folder/'short.mp4')], 60)
window = webview.create_window('FrameFive smoke test', html=(root/'desktop.html').read_text(encoding='utf-8'), js_api=api, hidden=True)
api._window = window


def check():
    try:
        if not window.events.loaded.wait(20):
            raise RuntimeError('WebView2 load timeout')
        done = threading.Event()
        def finished(value):
            outcomes.append(value)
            done.set()
        script = '''(async () => {
          document.getElementById('path').value = PATH;
          document.getElementById('form').requestSubmit();
          const deadline = Date.now() + 20000;
          while(Date.now() < deadline) {
            await new Promise(r => setTimeout(r, 250));
            const job = await window.pywebview.api.get_progress();
            if(['done','error'].includes(job.status)) {
              await new Promise(r => setTimeout(r, 700));
              return {job, rows:document.querySelectorAll('#results tr').length, count:document.getElementById('count').textContent};
            }
          }
          return {error:'Bridge task timeout'};
        })()'''.replace('PATH', json.dumps(str(folder)))
        if '--manual' in sys.argv:
            script = script.replace("document.getElementById('form').requestSubmit();", '''
              document.getElementById('manual').click();
              document.getElementById('seconds').value = '1';
              document.getElementById('form').requestSubmit();
            ''')
        window.evaluate_js(script, callback=finished)
        if not done.wait(30):
            raise RuntimeError('Bridge callback timeout')
    except Exception as error:
        outcomes.append({'error':str(error)})
    finally:
        window.destroy()


webview.start(check, gui='edgechromium', http_server=False)
print(json.dumps(outcomes, ensure_ascii=True))
try:
    assert outcomes and 'job' in outcomes[0], outcomes
    result = outcomes[0]
    assert result['job']['status'] == 'done', result
    manual = '--manual' in sys.argv
    if manual:
        assert all('00:00:01' in row['message'] for row in result['job']['results'])
        assert (folder/'short.jpg').is_file()
    assert (result['job']['success'], result['job']['failed'], result['rows'], result['count']) == (1 + int(manual), 1 - int(manual), 2, '2 / 2'), result
    assert (folder/'long.jpg').read_bytes().startswith(b'\xff\xd8')
finally:
    temporary.cleanup()
