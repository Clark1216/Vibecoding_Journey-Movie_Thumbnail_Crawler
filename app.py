from pathlib import Path

from desktop_api import DesktopApi


def main():
    import webview
    api = DesktopApi()
    html = Path(__file__).with_name('desktop.html').read_text(encoding='utf-8')
    window = webview.create_window('FrameFive · 视频缩略图', html=html, js_api=api,
                                   width=1120, height=850, min_size=(720, 600),
                                   background_color='#0c1018')
    api._window = window
    window.events.closing += api._on_closing
    webview.start(gui='edgechromium', http_server=False)

if __name__ == "__main__":
    main()
