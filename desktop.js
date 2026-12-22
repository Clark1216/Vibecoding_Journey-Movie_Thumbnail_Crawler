'use strict';
const $ = id => document.getElementById(id);
let api, rendered = 0, submitting = false, connected = false;
function render(job) {
  const active = ['scanning','running','stopping'].includes(job.status);
  for(const id of ['pick','start','path','recursive','mode','skip','overwrite']) $(id).disabled = active || submitting;
  $('stop').disabled = !active || job.status === 'stopping';
  $('count').textContent = `${job.processed} / ${job.total}`;
  for(const key of ['success','failed','skipped']) $(key).textContent = job[key];
  $('status').textContent = {idle:'等待开始', scanning:'正在扫描', running:'正在生成', stopping:'正在停止', stopped:'已停止', done:'任务完成', error:'任务中断'}[job.status];
  if(job.status === 'scanning') $('progress').removeAttribute('value');
  else $('progress').value = job.total ? job.processed / job.total * 100 : job.status === 'done' ? 100 : 0;
  $('current').textContent = job.current || (job.status === 'done' ? job.total ? '全部视频处理完成。' : '未找到视频文件。' : job.status === 'stopping' ? '等待当前截图完成后停止。' : job.status === 'stopped' ? '任务已停止，已保存的图片保留。' : '');
  if(job.error) $('error').textContent = job.error;
  for(const item of job.results.slice(rendered)) {
    const row = document.createElement('tr');
    [item.file, {success:'成功',failed:'失败',skipped:'跳过'}[item.status], item.message].forEach((text,i) => {
      const cell = document.createElement('td'); cell.textContent = text;
      if(i === 1) cell.className = item.status;
      if(i === 2) cell.title = item.output;
      row.appendChild(cell);
    });
    $('results').appendChild(row);
  }
  rendered = job.results.length; $('empty').hidden = rendered > 0;
}
let sequence = 0;
async function poll(generation = sequence) {
  if(generation !== sequence) return;
  try {
    if(!submitting) {
      const snapshot = await api.get_progress();
      if(!submitting && generation === sequence) render(snapshot);
    }
  }
  catch(e) {$('error').textContent = `无法读取 Python 进度：${e.message || e}`;}
  if(generation === sequence) setTimeout(() => poll(generation), 250);
}
async function connect() {
  if(connected || !window.pywebview?.api) return;
  connected = true; api = window.pywebview.api;
  $('pick').disabled = false; $('start').disabled = false;
  $('error').textContent = '';
  try {const health = await api.health(); if(!Object.values(health.tools).every(Boolean)) $('error').textContent = '缺少 FFmpeg / ffprobe，请按 README 配置。';}
  catch(e) {$('error').textContent = String(e);}
  poll();
}
$('pick').onclick = async () => {try {const path = await api.choose_directory(); if(path) $('path').value = path;} catch(e) {$('error').textContent = String(e);}};
$('form').onsubmit = async event => {
  event.preventDefault(); if(submitting || !api) return;
  submitting = true; sequence++; $('start').disabled = true; $('error').textContent = '';
  $('status').textContent = '正在启动';
  $('current').textContent = '正在连接目录并扫描视频…';
  $('progress').removeAttribute('value');
  try {
    const response = await api.start_job($('path').value, $('recursive').checked, $('overwrite').checked, $('manual').checked ? $('seconds').valueAsNumber : null);
    if(!response.ok) throw Error(response.error);
    rendered = 0; $('results').replaceChildren(); $('empty').hidden = false;
  } catch(e) {$('error').textContent = e.message || String(e);}
  finally {submitting = false; poll();}
};
$('stop').onclick = async () => {try {await api.stop_job();} catch(e) {$('error').textContent = String(e);}};
$('pick').disabled = true; $('start').disabled = true;
$('error').textContent = '正在连接 Python… 若在普通浏览器中打开，请改用 start.bat 启动桌面应用。';
window.addEventListener('pywebviewready', connect);
connect();

$('mode').addEventListener('change', () => {
  const manual = $('manual').checked;
  $('timeBox').hidden = !manual;
  $('seconds').disabled = !manual;
  $('modeHint').textContent = manual
    ? '输入从视频开头算起的整数秒数，例如 90 表示 01:30。只截一次，不检查图片大小。'
    : '从 05:00 开始，每隔 5 秒尝试一次，保存首张超过自适应阈值的截图。';
});
