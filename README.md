# FrameFive · 电影和电视剧缩略图批量生成工具

FrameFive 是一款 Windows 桌面应用，用于为电影和电视剧批量生成缩略图。选择本地文件夹或 NAS 共享目录后，程序会截取每个视频在 `00:05:00` 时的画面，并将同名 JPG 保存到视频所在的文件夹。例如，`寻秦记 S01E01.rmvb` 会生成 `寻秦记 S01E01.jpg`。

处理整季电视剧时，你可以实时查看进度、成功数、失败数和跳过数。程序默认跳过已有缩略图的视频，方便以后只为新增剧集补图。遇到时长不足 5 分钟的视频，程序会显示失败原因并继续处理下一集。

## 使用

1. 双击 `start.bat`。首次启动自动在项目 .venv 安装 requirements.txt。
2. 输入本地目录路径，或点击「选择文件夹」。
3. 选择包含子文件夹、是否覆盖已有 JPG，点击「开始生成」。
4. 视频第 00:05:00 帧以原始画面尺寸保存为同目录同名 JPG，界面显示进度、成功/失败/跳过和具体原因。

需要 Python 3.10+、FFmpeg、ffprobe 和 Windows Microsoft Edge WebView2 Runtime。本机已安装 Python 依赖并通过实际 WebView2 桥接测试。FFmpeg / ffprobe 应位于 PATH，也可设置 FFMPEG_PATH / FFPROBE_PATH 指定完整路径。

默认跳过已有 JPG。视频不超过 300 秒报告过短；损坏、无视频轨、权限不足和超时会记录失败并继续后续文件。读取信息超时 60 秒，截图超时 180 秒。

一次执行一个任务。「停止」等待当前视频完成。任务进行中关闭窗口会先请求停止；待停止后再次关闭，避免中断图片写入。任务状态保存在内存中，重新启动不保留；已生成图片仍在原目录。

同目录下同名不同扩展名的视频对应同一个 JPG，覆盖模式下后处理的结果生效。

## 入口和文件

- `start.bat` / `python app.py`：正式桌面入口。
- `desktop.html`：桌面 HTML 界面，须由 pywebview 加载；普通浏览器无法调用 Python。
- `desktop.js`：通过 window.pywebview.api 调用 Python，读取任务进度。
- `desktop_api.py`：文件夹选择、后台任务、停止及进度接口。
- `thumbnail_engine.py`：FFmpeg 截图逻辑。
- `batch_thumbnails.py`：可选命令行入口，例如 `python batch_thumbnails.py "D:\Movies"`，支持 --overwrite / --no-recursive。
- `index.html` / `offline.js`：保留的旧版纯浏览器入口，与 Python 不相连，不是本次桌面应用入口。

手动安装和启动：

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```

修改 desktop.js 后执行 `python build_desktop.py` 重新生成内嵌脚本的 desktop.html。程序以 html 字符串加载页面，未设置本地 URL，不触发 pywebview 的本地 HTTP 服务器。

## 验证

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
node --check desktop.js
.venv\Scripts\python.exe tests\smoke_webview.py
```

自动化测试覆盖真实第 300 秒截图、短视频失败、跳过/覆盖、批处理统计、子目录、停止及防止重复任务。smoke_webview.py 使用隐藏的真实 WebView2 窗口，从 HTML 表单调用 Python 并检查截图文件、失败信息和界面统计。
