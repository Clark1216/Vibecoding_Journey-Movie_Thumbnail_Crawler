# FrameFive · 电影和电视剧缩略图批量生成工具

FrameFive 是一款 Windows 桌面应用，用于为电影和电视剧批量生成缩略图。选择本地文件夹或 NAS 共享目录后，可以让程序自动选图，也可以指定整批视频的截图秒数。程序将同名 JPG 保存到视频所在的文件夹。例如，`寻秦记 S01E01.rmvb` 会生成 `寻秦记 S01E01.jpg`。

处理整季电视剧时，你可以实时查看进度、成功数、失败数和跳过数。程序默认跳过已有缩略图的视频，方便以后只为新增剧集补图。自动模式遇到时长不超过 5 分钟的视频，程序会显示失败原因并继续处理下一集。

## 截图模式

- **指定秒数** 对整批视频使用同一个时间点。输入非负整数，0 表示开头，90 表示 1 分 30 秒。只截图一次，不检查文件大小。指定秒数达到或超过视频时长时，该视频记录失败，保留已有图片。命令行可用 `--seconds 90`。
- **自动（默认）** 使用下面的自适应阈值和重试规则。两种模式都支持跳过或覆盖同名 JPG。

### 自动模式如何选择截图

程序从 `00:05:00` 开始，按 `00:05:05`、`00:05:10` 的顺序继续尝试，直到 JPG 文件大小**严格大于**阈值。大小恰好等于阈值时也会重试。界面显示当前时间点、视频分辨率和阈值。

以 1080p 的 50 KB 为基准，按像素数比例的平方根缩放。桌面版和浏览器版都按字节向上取整，1 KB 按 1,024 字节计算。

```text
阈值（字节） = ceil(51200 × √((宽 × 高) / (1920 × 1080)))
```

| 视频分辨率 | 阈值（约） |
| --- | ---: |
| 512 × 384 | 15.4 KB |
| 1280 × 720 | 33.3 KB |
| 1920 × 1080 | 50 KB |
| 3840 × 2160 | 100 KB |

例如，720p 的阈值向上取整后为 34,134 字节，截图至少需要 34,135 字节才能通过。Python 无法读取分辨率时使用 50 KB。文件大小只能粗略反映画面细节，无法保证排除所有单色画面。

## 使用

1. 双击 `start.bat`。首次启动自动在项目 .venv 安装 requirements.txt。
2. 输入本地目录路径，或点击「选择文件夹」。
3. 选择「自动」或「指定秒数」。例如，想为每集截取开头 1 分 30 秒的画面，选择「指定秒数」并输入 `90`。
4. 选择是否包含子文件夹。遇到同名 JPG 时，「跳过 Skip」（默认）保留已有图片，「覆盖 Overwrite」会在新图生成成功后替换旧图。
5. 点击「开始生成」查看进度。指定时间超出视频时长或自动模式到片尾仍没有合格截图时记录失败，即使选择「覆盖」也会保留原图。

需要 Python 3.10+、FFmpeg、ffprobe 和 Windows Microsoft Edge WebView2 Runtime。FFmpeg / ffprobe 应位于 PATH，也可设置 FFMPEG_PATH / FFPROBE_PATH 指定完整路径。

默认跳过已有 JPG。自动模式下视频不超过 300 秒报告过短；损坏、无视频轨、权限不足和超时会记录失败并继续后续文件。读取信息超时 60 秒，截图超时 180 秒。

一次执行一个任务。「停止」等待当前截图完成。任务进行中关闭窗口会先请求停止；待停止后再次关闭，避免中断图片写入。任务状态保存在内存中，重新启动不保留；已生成图片仍在原目录。

同目录下同名不同扩展名的视频对应同一个 JPG，覆盖模式下后处理的结果生效。

## 入口和文件

- `start.bat` / `python app.py`：正式桌面入口。
- `desktop.html`：桌面 HTML 界面，须由 pywebview 加载；普通浏览器无法调用 Python。
- `desktop.js`：通过 window.pywebview.api 调用 Python，读取任务进度。
- `desktop_api.py`：文件夹选择、后台任务、停止及进度接口。
- `thumbnail_engine.py`：FFmpeg 截图逻辑。
- `batch_thumbnails.py`：可选命令行入口，例如 `python batch_thumbnails.py "D:\Movies"`，加上 `--seconds 90` 可指定秒数，支持 `--overwrite` 和 `--no-recursive`。
- `index.html` / `offline.js`：保留的旧版纯浏览器入口，与 Python 不相连，不是本次桌面应用入口。

手动安装和启动：

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```

修改 desktop.js 后执行 `python build_desktop.py` 重新生成内嵌脚本的 desktop.html。程序以 html 字符串加载页面，未设置本地 URL，不触发 pywebview 的本地 HTTP 服务器。

## 命令行示例

以下命令为每个视频截取第 90 秒的画面，默认跳过已有 JPG。省略 `--seconds 90` 即使用自动模式。

```powershell
python batch_thumbnails.py "D:\Movies" --seconds 90
```

## 验证

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
node --check desktop.js
.venv\Scripts\python.exe tests\smoke_webview.py
.venv\Scripts\python.exe tests\smoke_webview.py --manual
```

自动化测试覆盖第 0 秒和第 1 秒截图、指定秒数越界、从第 300 秒重试到第 305 秒、自适应阈值与覆盖失败时保留原图、短视频失败、跳过/覆盖、批处理统计、子目录、停止及防止重复任务。smoke_webview.py 使用隐藏的真实 WebView2 窗口，从 HTML 表单调用 Python 并检查截图文件、失败信息和界面统计。
