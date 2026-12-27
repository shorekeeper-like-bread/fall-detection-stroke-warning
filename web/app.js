'use strict';
const $ = id => document.getElementById(id);
const STATE = {
  BINH_THUONG: ['BÌNH THƯỜNG', '✔'], CANH_BAO_SOM: ['CẢNH BÁO SỚM', '!'], NGHI_NGA: ['NGHI NGÃ', '▼'],
  BAO_DONG: ['BÁO ĐỘNG KHẨN CẤP', '✖'], KHONG_GIAM_SAT: ['KHÔNG GIÁM SÁT', '■'],
};
const REASON = {
  nga_nhanh: 'Ngã nhanh', guc_cham: 'Gục xuống chậm', mat_dau: 'Mất dấu sau khi ngã', mo_hinh: 'Mô hình cắm thêm phát hiện',
  bat_dong: 'Ngã rồi nằm bất động', khong_dung_day: 'Còn cử động nhưng không tự đứng dậy được',
  loang_choang: 'Dáng đi bất thường: loạng choạng', lech_tay: 'Dáng đi bất thường: hai tay vung lệch nhau',
  lech_chan: 'Dáng đi bất thường: hai chân nhấc lệch nhau', ngoi_sup: 'Ngồi sụp xuống rất nhanh', nam_lau: 'Đang nằm, chưa rõ lý do',
};
const GAIT = ['loang_choang', 'lech_tay', 'lech_chan'];
const SOURCE = {
  chua_chon: 'Chưa chọn camera', dang_mo: 'Đang mở camera', dang_chay: 'Đang chạy', tam_dung: 'Đang tạm dừng',
  mat_tin_hieu: 'Mất hình từ camera', dang_noi_lai: 'Đang kết nối lại', qua_toi: 'Hình quá tối hoặc ống kính bị che',
};
const ENDED = { dung_day: 'người đó đã đứng dậy', nguoi_dung: 'đã có người kiểm tra', doi_nguon: 'đổi nguồn hình hoặc video lặp lại', tat_may: 'chương trình bị tắt' };
const CLIP = { dang_ghi: 'Đang lưu clip', san_sang: 'Xem clip', loi: 'Không lưu được clip' };
const ZONE = { nghi: 'Vùng giường/sofa', bo_qua: 'Vùng bỏ qua' };
const say = (map, code) => map[code] ?? String(code ?? '');
const number = (x, digits = 1) => x == null ? '–' : x.toLocaleString('vi-VN', { minimumFractionDigits: digits, maximumFractionDigits: digits });
const text = (el, s) => { if (el.textContent !== s) el.textContent = s; };
const make = (tag, className, content) => {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (content != null) el.textContent = content;
  return el;
};

let config = null, last = null, lastAt = 0, eventsRev = -1, configRev = -1;

// ------------------------------------------------------------------ gọi máy chủ
async function api(method, path, body) {
  const init = { method };
  if (body !== undefined) { init.body = JSON.stringify(body); init.headers = { 'Content-Type': 'application/json' }; }
  let r;
  try { r = await fetch(path, init); } catch { throw new Error('Không liên lạc được với chương trình.'); }
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new Error(data?.loi ?? `Lỗi ${r.status}`);
  return data;
}
function toast(message) {                                // ở lại tới khi bấm Đóng: người lớn tuổi đọc chậm
  $('toast-text').textContent = message;
  $('toast').showPopover();
  document.ariaNotify?.(message);
}
// Bấm nút: khóa nút trong lúc chờ, lỗi thì hiện lời nhắn của máy chủ.
function on(id, event, action) {
  $(id).addEventListener(event, async e => {
    const button = $(id) instanceof HTMLButtonElement ? $(id) : null;
    if (button) button.disabled = true;
    try { await action(e); } catch (error) { toast(error.message); } finally { if (button) button.disabled = false; }
  });
}

// ------------------------------------------------------------------ còi: một bộ dao động chạy liên tục, chỉ mở hoặc khóa âm lượng
let audio = null, volume = null, sounding = false, testUntil = 0;
function startAudio() {
  if (!audio) {
    audio = new AudioContext();
    volume = new GainNode(audio, { gain: 0 });
    const tone = new OscillatorNode(audio, { type: 'square', frequency: 900 });
    const wobble = new OscillatorNode(audio, { frequency: 1 });
    const depth = new GainNode(audio, { gain: 300 });
    wobble.connect(depth).connect(tone.frequency);
    tone.connect(volume).connect(audio.destination);
    tone.start(); wobble.start();
    audio.onstatechange = showAudio;
  }
  return audio.resume().then(showAudio);
}
const audible = () => audio?.state === 'running';
function setSiren(should) {
  sounding = should;
  if (audio && performance.now() > testUntil) volume.gain.setTargetAtTime(should ? 0.5 : 0, audio.currentTime, 0.02);
}
function showAudio() { $('blocked').hidden = $('start').open || audible(); }

// ------------------------------------------------------------------ số đo 10 lần mỗi giây
let socket;
function connect() {
  socket = new WebSocket(`ws://${location.host}/ws/telemetry`);
  let told = 0;
  socket.onopen = () => { if (!$('video').hidden) showVideo(true); loadConfig(); };
  socket.onmessage = e => {
    last = JSON.parse(e.data);
    lastAt = performance.now();
    $('lost').hidden = true;
    render(last);
    if (lastAt - told > 1000) { told = lastAt; socket.send(JSON.stringify({ audio: audible() })); }   // trả lời trong onmessage vì tab ẩn thì setInterval bị bóp lại
  };
  socket.onclose = () => setTimeout(connect, 1000);
}
setInterval(() => {
  if (performance.now() - lastAt < 3000) return;
  $('lost').hidden = false;
  $('lost-quiet').hidden = !sounding;                    // chương trình chết giữa lúc báo động: còi kêu tiếp cho tới khi có người tắt
  document.body.dataset.state = 'KHONG_GIAM_SAT';
  text($('state-name'), STATE.KHONG_GIAM_SAT[0]);
  text($('state-icon'), STATE.KHONG_GIAM_SAT[1]);
  text($('state-why'), 'Mất kết nối với chương trình');
  document.title = 'MẤT KẾT NỐI · Cảnh báo té ngã';
}, 1000);

function showVideo(yes) {
  $('video').hidden = !yes;
  if (yes) $('video').src = `/api/video_feed?${Date.now()}`;
  else $('video').removeAttribute('src');
}
$('video').onerror = () => setTimeout(() => { if (!$('video').hidden) showVideo(true); }, 2000);

function why(d) {
  const worst = d.persons.find(p => p.state === d.overall);
  if (d.overall === 'KHONG_GIAM_SAT') {
    if (d.ai.status === 'dang_khoi_dong') return 'Đang khởi động AI, chờ một chút';
    if (d.ai.status === 'loi') return d.ai.message || 'Phần nhận diện đang bị dừng';
    return say(SOURCE, d.source.status);
  }
  if (d.overall === 'BINH_THUONG') return d.persons.length ? `Đang theo dõi ${d.persons.length} người` : 'Chưa thấy ai trong hình';
  return worst ? `Người ${worst.no}: ${say(REASON, worst.reason)}` : '';
}

function meter(name, value, max, limit, shown) {
  text($(`m-${name}`), shown);
  $(`b-${name}`).style.width = `${100 * Math.min(1, Math.max(0, value ?? 0) / max)}%`;
  if (limit != null) {
    $(`t-${name}`).style.left = `${100 * Math.min(1, limit / max)}%`;
    $(`b-${name}`).classList.toggle('over', name === 'fps' ? last.perf.low_fps : value >= limit);
  }
}

function render(d) {
  const [name, icon] = STATE[d.overall] ?? [d.overall, '?'];
  document.body.dataset.state = d.overall;
  text($('state-name'), name);
  text($('state-icon'), icon);
  text($('state-why'), why(d));
  document.title = `${name} · Cảnh báo té ngã`;

  const s = d.source, stuck = ['dang_mo', 'mat_tin_hieu', 'dang_noi_lai', 'qua_toi'].includes(s.status);
  text($('fact-camera'), s.type ? `${s.label} · ${say(SOURCE, s.status)}` : SOURCE.chua_chon);
  text($('fact-fps'), s.type ? `${number(d.perf.fps_ai, 0)} (camera ${number(d.perf.fps_in, 0)}), trễ ${number(d.perf.latency_ms, 0)} ms` : '–');
  text($('fact-device'), d.perf.device || '–');
  $('empty').hidden = Boolean(s.type);
  $('trouble').hidden = !stuck;
  if (stuck) text($('trouble'), `${say(SOURCE, s.status)}${s.tries ? ` (lần ${s.tries})` : ''}. ${s.message}`);
  if ($('video').hidden === Boolean(s.type)) showVideo(Boolean(s.type));
  if ($('video').naturalWidth) $('frame').style.setProperty('--ratio', $('video').naturalWidth / $('video').naturalHeight);
  $('pause').disabled = s.type !== 'file';
  text($('pause'), s.paused ? 'Phát tiếp' : 'Tạm dừng');
  $('disk').hidden = !d.disk_full;

  const order = ['BAO_DONG', 'NGHI_NGA', 'CANH_BAO_SOM', 'BINH_THUONG'];
  const p = [...d.persons].sort((a, b) => b.visible - a.visible || order.indexOf(a.state) - order.indexOf(b.state) || a.no - b.no)[0];
  meter('theta', p?.theta, 180, null, p?.theta == null ? '–' : `${number(p.theta, 0)}°`);
  meter('fall', p?.v_roi, 5, config?.v_fall, number(p?.v_roi == null ? null : Math.max(0, p.v_roi)));
  text($('s-fall'), `Vạch đứng là ngưỡng ngã. Cao nhất 10 giây qua: ${number(p?.v_roi_max10s)}`);
  meter('sway', p?.sway, 0.2, config?.sway_warn, number(p?.sway == null ? null : 100 * p.sway));
  meter('fps', d.perf.fps_ai, 30, 8, number(d.perf.fps_ai, 0));
  text($('s-fps'), d.perf.low_fps ? 'Máy xử lý quá chậm, có thể bỏ sót cú ngã' : 'Hình mỗi giây, cần từ 8 trở lên');
  text($('who'), !p ? '' : `Số đo của Người ${p.no}.${p.profile_ready ? '' : ' Đang học chiều cao: cần đứng thẳng hoặc ngồi yên, thấy cả người khoảng 1 giây.'}`);
  $('gait').hidden = !d.persons.some(q => q.state === 'CANH_BAO_SOM' && GAIT.includes(q.reason));

  renderAlerts(d.persons.filter(q => q.state === 'BAO_DONG' || q.state === 'NGHI_NGA'));
  if (config) $('siren-off').hidden = config.siren_on;
  setSiren(d.alarm.active && config?.siren_on !== false);
  if (d.events_rev !== eventsRev) { eventsRev = d.events_rev; loadEvents(); }
  if (d.config_rev !== configRev) { configRev = d.config_rev; loadConfig(); }
}

const more = content => {
  const el = make('span', 'more', content);
  el.ariaLive = 'off';                                   // số đếm lùi đổi mỗi giây, đừng bắt trình đọc màn hình đọc từng số
  return el;
};
let alertKey = '';
function renderAlerts(people) {
  const key = people.map(p => `${p.no}${p.state}`).join();
  if (key !== alertKey) {                                // dựng lại nút khi danh sách đổi, không phải 10 lần mỗi giây, để cú bấm không bị hụt
    alertKey = key;
    if (people.length && $('player').open) $('player').close();     // hộp thoại đang mở sẽ khóa luôn nút của người vừa ngã
    $('alerts').replaceChildren(...people.map(p => {
      const box = make('div', `alert ${p.state}`), words = make('div'), red = p.state === 'BAO_DONG';
      words.append(make('b', '', red ? `NGƯỜI ${p.no} CẦN GIÚP ĐỠ` : `Người ${p.no} có thể đã ngã`), more(red ? `${say(REASON, p.reason)}. Cần giúp thì gọi 115.` : ''));
      const button = make('button', '', red ? 'Đã kiểm tra' : 'Không sao');
      button.onclick = () => api('POST', `/api/persons/${p.no}/ack`).catch(e => toast(e.message));
      box.append(words, button);
      return box;
    }));
  }
  people.forEach((p, i) => {
    if (p.state === 'NGHI_NGA') text($('alerts').children[i].querySelector('.more'), `Báo động sau ${Math.ceil(p.countdown_s ?? 0)} giây nếu không đứng dậy.`);
  });
}

// ------------------------------------------------------------------ cấu hình
const SHOW = { v_fall: v => number(v), immobile_seconds: v => `${number(v)} giây`, sway_level: v => `mức ${v}`, sharpness: v => v ? `mức ${v}` : 'tắt' };
// Làm nét ngay trên trình duyệt: làm ở luồng AI thì máy bận bị tụt mất vài hình mỗi giây, dễ sót cú ngã.
function sharpen() {
  const a = Number($('sharpness').value) * 0.08;
  $('kernel').setAttribute('kernelMatrix', `0 ${-a} 0 ${-a} ${1 + 4 * a} ${-a} 0 ${-a} 0`);
  for (const id of ['video', 'clip']) $(id).style.filter = a ? 'url(#sharpen)' : '';
}
let addressFilled = false;
async function loadConfig() {
  try { config = await api('GET', '/api/config'); } catch { return; }
  for (const id in SHOW) {
    if (document.activeElement !== $(id) || !$(id).matches(':active')) $(id).value = config[id];
    text($(`o-${id}`), SHOW[id](Number($(id).value)));
  }
  sharpen();
  $('siren_on').checked = config.siren_on;
  $('loop').checked = config.loop;
  if (config.source?.type === 'url' && !addressFilled) { $('app').value = ''; $('address').value = config.source.value; }
  addressFilled = true;
  $('zones').replaceChildren(...config.zones.map((z, i) => {
    const row = make('div', 'row'), remove = make('button', '', 'Xóa');
    remove.setAttribute('aria-label', `Xóa ${say(ZONE, z.kind)} ${i + 1}`);
    remove.onclick = () => saveZones(config.zones.filter((_, k) => k !== i));
    row.append(make('span', '', `${i + 1}. ${say(ZONE, z.kind)}`), remove);
    return row;
  }));
}
for (const id in SHOW) {
  $(id).oninput = () => text($(`o-${id}`), SHOW[id](Number($(id).value)));
  on(id, 'change', () => api('PATCH', '/api/config', { [id]: Number($(id).value) }));
}
$('sharpness').addEventListener('input', sharpen);
on('siren_on', 'change', () => api('PATCH', '/api/config', { siren_on: $('siren_on').checked }));
on('defaults', 'click', () => api('POST', '/api/config/reset'));
on('try', 'click', async () => {
  await startAudio();
  testUntil = performance.now() + 2000;
  volume.gain.setTargetAtTime(0.5, audio.currentTime, 0.02);
  await new Promise(done => setTimeout(done, 2050));
  setSiren(sounding);
});

// ------------------------------------------------------------------ nguồn hình
const TABS = ['url', 'usb', 'file'];
function openTab(name, focus) {
  for (const t of TABS) {
    $(`tab-${t}`).setAttribute('aria-selected', t === name);
    $(`tab-${t}`).tabIndex = t === name ? 0 : -1;
    $(`pane-${t}`).hidden = t !== name;
  }
  if (focus) $(`tab-${name}`).focus();
  if (name === 'file') loadVideos();
}
for (const [i, t] of TABS.entries()) {
  $(`tab-${t}`).onclick = () => openTab(t);
  $(`tab-${t}`).onkeydown = e => {
    const step = { ArrowRight: 1, ArrowLeft: 2 }[e.key];
    if (step) openTab(TABS[(i + step) % 3], true);
  };
}
const setSource = (type, value) => api('POST', '/api/source', { type, value, rotate: config?.source?.type === type && config.source.value === value ? config.source.rotate : 0 });

$('app').onchange = () => { $('address').placeholder = $('app').value ? '192.168.1.5' : 'rtsp://192.168.1.5:554/...'; };
$('pane-url').onsubmit = async e => {
  e.preventDefault();
  const typed = $('address').value.trim(), button = e.submitter ?? $('pane-url').querySelector('button');
  const url = typed.includes('://') ? typed : `http://${typed}${/:\d+/.test(typed) || !$('app').value ? '' : `:${$('app').value}`}`;
  button.disabled = true;
  try { await setSource('url', url); } catch (error) { toast(error.message); } finally { button.disabled = false; }
};
on('scan', 'click', async () => {
  $('found').textContent = 'Đang quét, mất vài giây…';
  const { found, busy } = await api('GET', '/api/cameras/scan').catch(e => { $('found').textContent = ''; throw e; });
  $('found').replaceChildren(...found.map(c => {
    const button = make('button', '', `Webcam số ${c.index} (${c.width}×${c.height}): bấm để dùng`);
    button.onclick = () => setSource('usb', c.index).catch(e => toast(e.message));
    return button;
  }));
  if (busy != null) $('found').append(make('p', 'note', `Webcam số ${busy} đang được dùng.`));
  if (!found.length && busy == null) $('found').append(make('p', '', 'Không thấy webcam nào. Kiểm tra dây cắm rồi quét lại.'));
});
async function loadVideos() {
  try {
    const names = await api('GET', '/api/videos');
    $('videos').replaceChildren(...names.map(name => {
      const button = make('button', '', name);
      button.onclick = () => setSource('file', name).catch(e => toast(e.message));
      return button;
    }));
  } catch (e) { toast(e.message); }
}
function upload(file) {
  if (!file) return;
  const request = new XMLHttpRequest();                  // fetch chưa báo được tiến độ gửi
  request.open('PUT', `/api/videos/${encodeURIComponent(file.name.replaceAll('/', '_'))}`);
  request.upload.onprogress = e => { $('progress').value = e.loaded / e.total; };
  request.onloadend = async () => {
    $('progress').hidden = true;
    let data = null;
    try { data = JSON.parse(request.responseText); } catch { /* mất kết nối thì không có nội dung */ }
    if (request.status !== 200) return toast(data?.loi ?? 'Gửi file không thành công.');
    loadVideos();
    setSource('file', data.name).catch(e => toast(e.message));
  };
  $('progress').value = 0;
  $('progress').hidden = false;
  request.send(file);
}
$('file').onchange = () => { upload($('file').files[0]); $('file').value = ''; };
$('drop').ondragover = e => { e.preventDefault(); $('drop').classList.add('over'); };
$('drop').ondragleave = () => $('drop').classList.remove('over');
$('drop').ondrop = e => { e.preventDefault(); $('drop').classList.remove('over'); upload(e.dataTransfer.files[0]); };
on('pause', 'click', () => api('POST', '/api/playback', { paused: !last?.source.paused }));
on('loop', 'change', () => api('POST', '/api/playback', { loop: $('loop').checked }));
on('stop', 'click', () => api('POST', '/api/source/stop'));
on('rotate', 'click', async () => {
  if (!last?.source.type) throw new Error('Chọn camera trước rồi mới xoay hình.');
  const zones = config.zones.length > 0;
  await api('PATCH', '/api/config', { rotate: ((config.source?.rotate ?? 0) + 90) % 360 });
  if (zones) toast('Đã xoay hình. Các vùng đã vẽ có thể lệch chỗ, hãy xem lại.');
});

// ------------------------------------------------------------------ vẽ vùng
let points = [], kind = null;
const HELP = {
  nghi: 'Bấm lần lượt các góc giường hoặc sofa trên hình, sát mép, đừng trùm ra sàn. Ngã bên trong vùng này sẽ KHÔNG được báo.',
  bo_qua: 'Bấm lần lượt các góc của tivi, gương hoặc cửa sổ. Người trong vùng này bị bỏ qua hoàn toàn.',
};
const saveZones = zones => api('PATCH', '/api/config', { zones }).catch(e => toast(e.message));
function draw(newKind) {
  if (newKind && !last?.source.type) return toast('Chọn camera trước rồi mới vẽ vùng.');
  kind = newKind; points = [];
  $('drawing').hidden = $('ink').toggleAttribute('hidden', !kind);
  if (kind) { text($('drawing-title'), `${ZONE[kind]}.`); text($('drawing-help'), HELP[kind]); $('drawing').scrollIntoView({ block: 'nearest' }); }
  showInk();
}
function showInk() {
  $('shape').setAttribute('points', points.map(p => p.join()).join(' '));
  $('draw-done').disabled = points.length < 3;
}
$('ink').onclick = e => {
  const box = $('ink').getBoundingClientRect(), unit = x => Math.min(1, Math.max(0, Number(x.toFixed(4))));
  if (points.length < 30) points.push([unit((e.clientX - box.left) / box.width), unit((e.clientY - box.top) / box.height)]);
  showInk();
};
$('zone-rest').onclick = () => draw('nghi');
$('zone-skip').onclick = () => draw('bo_qua');
$('draw-undo').onclick = () => { points.pop(); showInk(); };
$('draw-cancel').onclick = () => draw(null);
$('draw-done').onclick = () => { saveZones([...config.zones, { kind, points }]); draw(null); };

// ------------------------------------------------------------------ nhật ký
const clock = iso => new Date(iso).toLocaleString('vi-VN', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' });
async function loadEvents() {
  let events;
  try { events = await api('GET', '/api/events?limit=100'); } catch { eventsRev = -1; return; }
  $('no-events').hidden = events.length > 0;
  $('events').replaceChildren(...events.map(e => {
    const row = make('li'), ready = e.clip_status === 'san_sang', item = make(ready ? 'button' : 'div', 'item');
    const times = e.count > 1 ? ` (${e.count} lần liên tiếp)` : '';
    item.append(make('span', '', clock(e.alarm_at)), make('span', `badge ${e.level}`, say(STATE, e.level)[0]),
      make('span', '', `Người ${e.person_no}: ${say(REASON, e.reason)}${times}`), make('span', '', e.clip_status ? say(CLIP, e.clip_status) : ''));
    if (ready) item.onclick = () => play(e);
    row.append(item);
    return row;
  }));
}
function play(e) {
  text($('player-title'), `${clock(e.fall_at ?? e.alarm_at)} · Người ${e.person_no}: ${say(REASON, e.reason)}`);
  text($('player-info'), `Nguồn: ${e.source}. ${e.ended_at ? `Kết thúc lúc ${clock(e.ended_at)}, ${say(ENDED, e.ended_by)}.` : 'Đang báo động.'}`);
  $('clip').src = `/api/events/${encodeURIComponent(e.id)}/clip`;
  $('player').showModal();
  $('clip').play().catch(() => {});
}
$('player-close').onclick = () => $('player').close();
$('player').onclose = () => { $('clip').pause(); $('clip').removeAttribute('src'); $('clip').load(); };
on('folder', 'click', () => api('POST', '/api/open-alerts-folder'));

// ------------------------------------------------------------------ bắt đầu
$('start').oncancel = e => e.preventDefault();           // phải bấm nút thì trình duyệt mới cho còi kêu
$('start-button').onclick = () => { $('start').close(); startAudio(); };
$('blocked').onclick = startAudio;
$('lost-quiet').onclick = () => { setSiren(false); $('lost-quiet').hidden = true; };
$('start').showModal();
connect();
