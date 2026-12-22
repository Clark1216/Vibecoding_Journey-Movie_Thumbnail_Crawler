'use strict';
const $ = id => document.getElementById(id);
const extensions = /\.(mp4|mkv|avi|mov|wmv|m4v|ts|m2ts|webm|flv|mpg|mpeg|vob)$/i;
let directory = null, stopping = false, busy = false;
let job;
function render() {
  $('count').textContent = `${job.processed} / ${job.total}`;
  for (const key of ['success', 'failed', 'skipped']) $(key).textContent = job[key];
  $('progress').value = job.total ? job.processed / job.total * 100 : 0;
}
function result(file, status, message) {
  job[status]++; job.processed++; render();
  const row = document.createElement('tr');
  [file, {success:'成功', failed:'失败', skipped:'跳过'}[status], message].forEach((text, i) => {
    const cell = document.createElement('td'); cell.textContent = text;
    if(i === 1) cell.className = status;
    row.appendChild(cell);
  });
  $('results').appendChild(row); $('empty').hidden = true;
}
function waitMedia(video, event, action) {
  return new Promise((resolve, reject) => {
    const cleanup = () => {clearTimeout(timer); video.removeEventListener(event, done); video.removeEventListener('error', failed);};
    const done = () => {cleanup(); resolve();};
    const failed = () => {cleanup(); reject(Error('浏览器无法解码此视频，或文件已损坏；可使用 Python 批处理入口。'));};
    const timer = setTimeout(() => {cleanup(); reject(Error('读取视频超时（60 秒），可能是编码不支持或文件损坏'));}, 60000);
    video.addEventListener(event, done, {once:true}); video.addEventListener('error', failed, {once:true});
    try {action();} catch(e) {cleanup(); reject(e);}
  });
}
async function screenshot(file, manual) {
  const video = document.createElement('video');
  video.preload = 'auto'; video.muted = true; video.playsInline = true;
  const url = URL.createObjectURL(file);
  try {
    await waitMedia(video, 'loadeddata', () => {video.src = url; video.load();});
    if(!Number.isFinite(video.duration)) throw Error('无法确定视频时长；请使用 Python 批处理入口');
    const start = manual ?? 300;
    if(video.duration <= start) throw Error(`视频过短（${video.duration.toFixed(2)} 秒），第 ${start} 秒没有可截取的画面`);
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth; canvas.height = video.videoHeight;
    const limit = Math.ceil(51200 * Math.sqrt(canvas.width * canvas.height / (1920 * 1080)));
    const rule = manual !== null ? "指定秒数" : canvas.width + '×' + canvas.height + ' · 阈值 ' + (limit/1024).toFixed(1) + ' KB';
    for(let at=start; at<video.duration; at+=5) {
      if(stopping) return null;
      const stamp = [Math.floor(at/3600), Math.floor(at/60)%60, at%60].map(n=>String(n).padStart(2,'0')).join(':');
      $('current').textContent = file.name + ' · 正在尝试 ' + stamp + ' · ' + rule;
      if(at !== 0) await waitMedia(video, 'seeked', () => {video.currentTime = at;});
      if(video.readyState < 2 || !video.videoWidth || Math.abs(video.currentTime-at)>.1) throw Error('无法解码画面');
      canvas.getContext('2d').drawImage(video, 0, 0);
      const blob = await new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error('JPG 编码失败')), 'image/jpeg', .92));
      if(!blob.size) throw Error('截图为空');
      if(manual !== null || blob.size > limit) return {blob, stamp: stamp + ' · ' + rule};
    }
    throw Error('已到片尾，未找到合格截图 · ' + rule);
  } finally {video.removeAttribute('src'); video.load(); URL.revokeObjectURL(url);}
}
async function exists(folder, name) {
  try {await folder.getFileHandle(name); return true;}
  catch(e) {if(e.name === 'NotFoundError') return false; throw e;}
}
async function scan(folder, prefix, recursive, files) {
  const entries = [];
  for await(const entry of folder.values()) {if(stopping) return; entries.push(entry);}
  entries.sort((a,b) => a.name.localeCompare(b.name));
  for(const entry of entries) {
    if(stopping) return;
    const name = prefix + entry.name;
    if(entry.kind === 'directory' && recursive) await scan(entry, name + '/', recursive, files);
    else if(entry.kind === 'file' && extensions.test(entry.name)) {
      files.push({handle:entry, folder, name}); $('current').textContent = `已发现 ${files.length} 个视频`;
    }
  }
}
$('pick').onclick = async () => {
  try {
    const selected = await window.showDirectoryPicker({mode:'readwrite', id:'framefive'});
    directory = selected; $('path').value = selected.name; $('start').disabled = false; $('error').textContent = '';
  } catch(e) {if(e.name !== 'AbortError') $('error').textContent = `无法选择目录：${e.message}`;}
};
$('stop').onclick = () => {stopping = true; $('stop').disabled = true; $('status').textContent = '将在当前截图处理完后停止';};
$('form').onsubmit = async event => {
  event.preventDefault(); if(!directory || busy) return;
  busy = true; stopping = false;
  for(const id of ['pick','start','recursive','mode','skip','overwrite']) $(id).disabled = true;
  $('stop').disabled = false; $('error').textContent = ''; $('results').replaceChildren(); $('empty').hidden = false;
  job = {total:0,processed:0,success:0,failed:0,skipped:0}; render();
  const manual = $('manual').checked ? $('seconds').valueAsNumber : null;
  const overwrite = $('overwrite').checked;
  try {
    $('status').textContent = '正在扫描'; $('progress').removeAttribute('value');
    const files = []; await scan(directory, '', $('recursive').checked, files);
    job.total = files.length; render();
    for(const item of files) {
      if(stopping) break;
      $('status').textContent = '正在生成'; $('current').textContent = `正在处理：${item.name}`;
      const output = item.handle.name.replace(/\.[^.]+$/, '.jpg');
      try {
        if(!overwrite && await exists(item.folder, output)) {result(item.name, 'skipped', '同名 JPG 已存在'); continue;}
        const shot = await screenshot(await item.handle.getFile(), manual);
        if(stopping || !shot) break;
        const {blob, stamp} = shot;
        if(!overwrite && await exists(item.folder, output)) {result(item.name, 'skipped', '同名 JPG 已存在'); continue;}
        const handle = await item.folder.getFileHandle(output, {create:true});
        const stream = await handle.createWritable();
        try {await stream.write(blob); await stream.close();}
        catch(e) {try {await stream.abort();} catch {} throw e;}
        result(item.name, 'success', `已保存 ${output} · ${stamp}`);
      } catch(e) {result(item.name, 'failed', e.name === 'NotAllowedError' ? '没有目录写入权限，请重新选择文件夹并允许修改' : e.message);}
    }
    $('status').textContent = stopping ? '已停止' : '任务完成';
    $('current').textContent = stopping ? `已处理 ${job.processed} 个，剩余 ${job.total-job.processed} 个未处理` : files.length ? '全部视频处理完成。' : '未找到视频文件。';
  } catch(e) {$('status').textContent = '任务中断'; $('error').textContent = `目录读取失败：${e.message}`;}
  finally {render(); busy = false; for(const id of ['pick','start','recursive','mode','skip','overwrite']) $(id).disabled = false; $('stop').disabled = true;}
};
if(!window.isSecureContext || !('showDirectoryPicker' in window)) {
  $('pick').disabled = true;
  $('error').textContent = '当前浏览器不支持本地文件夹读写。请用桌面版 Chrome 或 Edge 打开此 HTML；如浏览器策略禁用此功能，可使用 Python 批处理入口。';
}
window.addEventListener('beforeunload', event => {if(busy) {event.preventDefault(); event.returnValue = '';}});

$('mode').addEventListener('change', () => {
  const manual = $('manual').checked;
  $('timeBox').hidden = !manual;
  $('seconds').disabled = !manual;
  $('modeHint').textContent = manual
    ? '输入从视频开头算起的整数秒数，例如 90 表示 01:30。只截一次，不检查图片大小。'
    : '从 05:00 开始，每隔 5 秒尝试一次，保存首张超过自适应阈值的截图。';
});
