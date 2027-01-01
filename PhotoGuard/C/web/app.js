const photoInput = document.querySelector('#photo-input');
const choosePhoto = document.querySelector('#choose-photo');
const replacePhoto = document.querySelector('#replace-photo');
const clearPhoto = document.querySelector('#clear-photo');
const placeholder = document.querySelector('#photo-placeholder');
const preview = document.querySelector('#photo-preview');
const photoInfo = document.querySelector('#local-info');
const demoInfo = document.querySelector('#demo-info');
const photoName = document.querySelector('#photo-name');
const photoSize = document.querySelector('#photo-size');
const photoError = document.querySelector('#photo-error');

const photoFeedback = document.querySelector('#photo-feedback');

const detectButton = document.querySelector('#detect');
const detectScope = document.querySelector('#detect-scope');
const strengthControl = document.querySelector('#text-strength-control');
const exampleSelect = document.querySelector('#example');
const configNote = document.querySelector('#config-note');
let detectionToken = null;
let photoVersion = 0;
let selectedFile = null;
let pendingUrl = null;
let photoRequest;
let resultRequest;
let mockRequest;

function beginChange() {
  photoVersion++;
  invalidateResult();
  photoRequest?.abort();
  photoRequest = new AbortController();
  cancelPendingPhoto();
  photoError.textContent = '';
  detectScope.disabled = false;
  detectButton.disabled = false;
  if (selectedFile && !detectionToken) {
    localStatus.textContent = '可手动框选，生成时图片将发送到本机服务。';
  }
}

function signalFor(controller, timeout = 90000) {
  return AbortSignal.any([controller.signal, AbortSignal.timeout(timeout)]);
}

async function checkResponse(response) {
  if (response.ok) return;
  const error = await response.json().catch(() => null);
  throw new Error(typeof error?.detail === 'string' ? error.detail : '服务暂时不可用，请重试。');
}

function cancelPendingPhoto() {
  if (pendingUrl) URL.revokeObjectURL(pendingUrl);
  pendingUrl = null;
  photoFeedback.textContent = '';
}

function releaseDetection(token) {
  if (!token) return;
  // A closed or offline tab may not finish this request. The server also expires records.
  fetch('/api/detect', {
    method: 'DELETE', headers: { 'X-Detection': token }, keepalive: true,
  }).catch(() => {});
}

window.addEventListener('pagehide', event => {
  if (!event.persisted) releaseDetection(detectionToken);
});

function showPhoto(file, image, sample = null) {
  setDrawing(false);
  manualBoxes.clear();
  nextBox = 1;
  candidates = [];
  setTextStrength(null, [], sample ? 'B 模拟样例使用固定结果。选择照片并本机检测后可切换。' : undefined);
  drawButton.disabled = !file;
  clearInspection();
  resultsScroll.scrollTo({ top: 0, behavior: 'instant' });
  photoView.reset();
  releaseDetection(detectionToken);
  overlapPanel.replaceChildren();
  overlapPanel.hidden = true;
  mockRequest?.abort();
  placeholder.querySelector('image').removeAttribute('href');
  detectionToken = null;
  document.querySelector('#detect-tools').hidden = !file;
  detectScope.value = 'all';
  strengthControl.hidden = false;
  detectButton.textContent = '本机检测';
  detectButton.disabled = false;
  localStatus.textContent = '仅在浏览器中预览。点击检测后将照片发送至本地服务。';
  regionLayer.replaceChildren();
  regionPaths.clear();
  for (const group of detectionGroups) group.querySelector('.detection-items').replaceChildren();
  if (selectedFile) URL.revokeObjectURL(preview.src);
  selectedFile = file;
  if (file) {
    preview.src = image.src;
    photoName.textContent = file.name;
    photoSize.textContent = `${image.naturalWidth} × ${image.naturalHeight} 像素`;
  } else {
    preview.removeAttribute('src');
    photoName.textContent = '';
    photoSize.textContent = '';
  }
  placeholder.hidden = Boolean(file);
  demoInfo.hidden = Boolean(file);
  preview.hidden = !file;
  photoInfo.hidden = !file;
  clearPhoto.hidden = !file;
  for (const element of demoResults) element.hidden = Boolean(file);
  localStatus.hidden = !file;
  setMode(Boolean(file));
  if (file) {
    configureImage(image.src, image.naturalWidth, image.naturalHeight);
    placeholder.hidden = false;
    preview.hidden = true;
    placeholder.querySelector('svg').setAttribute('aria-label','原图与隐私区域');
    document.querySelector('.detection-list').hidden = false;
    localStatus.textContent = '可直接框选。点击检测或生成时，图片将发送到本机服务。';
    displayDetections({image:canvasSize, detections:[]});
  }
  resetSelection();
  demoInfo.querySelector('strong').textContent = sample ? 'B 文字模拟' : '访客证示例';
  demoInfo.querySelector('p').textContent = sample ? sample.image.width + ' × ' + sample.image.height + ' px' : '1280 × 960 px';
  if (sample) {
    configureImage(image.src, sample.image.width, sample.image.height);
    regionLayer.ownerSVGElement.setAttribute('aria-label', 'B 模拟文字区域');
    localStatus.hidden = false;
    localStatus.textContent = '虚构样例，未运行 OCR。' + (sample.text_detection === 'ordinary'
      ? '有普通文字，无敏感候选。' : sample.text_detection === 'no_text' ? '样例无文字。' : '可选择文字框模拟脱敏。');
    displayDetections(sample);
    syncSelection();
  } else if (!file) loadDetections();
  (file ? replacePhoto : choosePhoto).focus({ preventScroll: true });
}

choosePhoto.addEventListener('click', () => photoInput.click());
replacePhoto.addEventListener('click', () => photoInput.click());
clearPhoto.addEventListener('click', () => {
  beginChange();
  showPhoto(null);
});

photoInput.addEventListener('change', async () => {
  const [file] = photoInput.files;
  photoInput.value = '';
  if (file) openFile(file);
});

async function openFile(file, example = null) {
  beginChange();
  if (file.size > 20 * 1024 * 1024) {
    photoError.textContent = '图片不能超过 20 MiB，请压缩后重试。';
    return;
  }
  const supported = file.type
    ? ['image/jpeg', 'image/png', 'image/webp'].includes(file.type)
    : /\.(jpe?g|png|webp)$/i.test(file.name);
  if (!supported) {
    photoError.textContent = '不支持该格式，请选择 JPG、JPEG、PNG 或静态 WebP 图片。';
    return;
  }

  detectButton.disabled = true;
  if (file.type === 'image/webp' || /[.]webp$/i.test(file.name)) {
    const version = photoVersion;
    try {
      // WebP 动画标志位于 VP8X 扩展头的第一个字节。
      const header = new Uint8Array(await file.slice(0, 21).arrayBuffer());
      if (version !== photoVersion) return;
      if (String.fromCharCode(...header.slice(8,16)) === 'WEBPVP8X' && (header[20] & 2)) {
        detectButton.disabled = false;
        photoError.textContent = '暂不支持动态 WebP，请选择静态图片。';
        return;
      }
    } catch {
      if (version !== photoVersion) return;
      detectButton.disabled = false;
      photoError.textContent = '无法读取 WebP 图片，请重新选择。';
      return;
    }
  }
  const url = URL.createObjectURL(file);
  pendingUrl = url;
  photoFeedback.textContent = '正在读取本地图片…';
  const image = new Image();
  image.src = url;
  try {
    await image.decode();
  } catch {
    if (pendingUrl !== url) return;
    cancelPendingPhoto();
    detectButton.disabled = false;
    photoError.textContent = '无法读取图片，请检查文件是否损坏或重新选择。';
    return;
  }
  // 解码期间可能已换图或清除，只有最新的选择可以更新预览。
  if (pendingUrl !== url) return;
  if (image.naturalWidth * image.naturalHeight > 24000000) {
    cancelPendingPhoto();
    detectButton.disabled = false;
    photoError.textContent = '图片超过 2400 万像素，请缩小后重试。';
    return;
  }
  pendingUrl = null;
  showPhoto(file, image);
  photoFeedback.textContent = example ? '已加载样例图片' : '已加载本地图片';
  // Sample images exercise A's current detector. Historical replay remains
  // available through the API, but the UI should not present stale boxes.
  if (example) await detectPhoto();
}

document.querySelector('#replay').addEventListener('click', async () => {
  beginChange();
  detectButton.disabled = true;
  const version = photoVersion;
  const name = exampleSelect.value;
  try {
    if (name === 'dense' || name.startsWith('b-')) {
      let sample;
      if (name === 'dense') {
        sample = denseSample();
      } else {
        const response = await fetch('/api/mock/text/' + name.slice(2), { signal: signalFor(photoRequest) });
        await checkResponse(response);
        sample = await response.json();
      }
      const image = new Image();
      image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(sample.svg);
      await image.decode();
      if (version !== photoVersion) return;
      if (image.naturalWidth !== sample.image.width || image.naturalHeight !== sample.image.height) throw new Error();
      showPhoto(null, image, sample);
      return;
    }
    const response = await fetch('/api/examples/' + name, { signal: signalFor(photoRequest) });
    if (!response.ok) throw new Error();
    const blob = await response.blob();
    if (version !== photoVersion) return;
    const file = new File([blob], name + (name === 'exif' ? '.jpg' : '.png'), { type: blob.type });
    await openFile(file, name);
  } catch {
    if (version === photoVersion) photoError.textContent = '样例加载失败，请检查本地服务。';
  } finally {
    if (version === photoVersion) detectButton.disabled = false;
  }
});

detectButton.addEventListener('click', () => detectPhoto());

async function detectPhoto() {
  const version = photoVersion;
  detectButton.disabled = true;
  photoError.textContent = '';
  const scope = detectScope.value;
  detectScope.disabled = true;
  const target = {all: '人脸、二维码和文字', visual: '人脸和二维码', text: '文字'}[scope];
  const started = performance.now();
  localStatus.textContent = '正在本机检测' + target + '，首次加载模型可能较慢。';
  const timer = setInterval(() => {
    if (version !== photoVersion) return;
    const seconds = Math.floor((performance.now() - started) / 1000);
    localStatus.textContent = `正在检测${target} · 已用 ${seconds} 秒。请稍候，可换图取消。`;
  }, 1000);
  try {
    const response = await fetch(scope === 'all' ? '/api/detect' : '/api/detect?scope=' + scope, {
      // B 的独立 OCR 最长等待 180 秒，另留时间给 A 和上传。
      method: 'POST', body: selectedFile, signal: signalFor(photoRequest, 240000),
    });
    await checkResponse(response);
    const data = await response.json();
    if (version !== photoVersion) return releaseDetection(data.token);
    if (!data.token || !data.image || !Array.isArray(data.detections)) {
      releaseDetection(data.token);
      throw new Error('检测响应不完整，请重试。');
    }
    if (preview.naturalWidth !== data.image.width || preview.naturalHeight !== data.image.height) {
      releaseDetection(data.token);
      throw new Error('图片方向或尺寸不一致，请转换为 PNG 后重试。');
    }
    releaseDetection(detectionToken);
    // 重新检测后自动编号可能变化，仅保留用户画的选区。
    for (const id of selectedIds) if (!manualBoxes.has(id)) selectedIds.delete(id);
    detectionToken = data.token;
    configureImage(preview.src, data.image.width, data.image.height);
    placeholder.hidden = false;
    preview.hidden = true;
    for (const element of demoResults) element.hidden = false;
    const checkedText = ['ready', 'ordinary', 'no_text'].includes(data.text_detection);
    detectButton.textContent = '重新检测';
    strengthControl.hidden = scope === 'visual';
    const messages = {
      skipped: '未检测文字，请人工复核。',
      ready: '发现敏感文字候选，请人工复核。',
      ordinary: '识别到文字，未命中敏感规则，请人工复核。',
      no_text: '未识别到文字，请人工复核。',
      unavailable: 'B 文字模型或依赖未就绪，请手动复核文字。',
      failed: '文字检测失败，请手动复核文字。',
    };
    localStatus.textContent = (messages[data.text_detection] || '未执行文字检测，请人工复核。')
      + (data.downscaled ? ' 文字检测使用缩略图，导出保留原尺寸。请放大检查细小文字。' : '');
    photoFeedback.textContent = '';
    setMode(true);
    document.querySelector('.detection-status').textContent = target;
    if (scope === 'text') {
      configNote.textContent = '未检测人脸和二维码，分享前请人工复核。';
    } else if (checkedText) {
      configNote.textContent = '纯色固定为黑色。分享前请人工复核。';
    }
    setTextStrength(data.text_strength, data.detections, checkedText
      ? '当前检测未返回文字强度档位。' : '文字检测未完成，重新检测后可切换。');
    if (textStrength) changeTextStrength();
    else {
      displayDetections(data);
      syncSelection();
    }
  } catch (error) {
    if (version !== photoVersion) return;
    photoFeedback.textContent = '';
    localStatus.textContent = '可手动框选，生成时图片将发送到本机服务。';
    photoError.textContent = error.name === 'TimeoutError' ? '检测超时，请重试或手动框选。'
      : error.name === 'Error' ? error.message : '检测服务无响应或返回异常，请重试。';
  } finally {
    clearInterval(timer);
    if (version === photoVersion) {
      detectButton.disabled = false;
      detectScope.disabled = false;
    }
  }
}

const detectionStatus = document.querySelector('#detection-status');
const detectionGroups = document.querySelectorAll('.detection-group');
const demoResults = document.querySelectorAll('#detections .mock-label, .detection-status, #detection-status, .detection-list');
const localStatus = document.querySelector('#local-status');
const selectionCount = document.querySelector('#selection-count');
const selectAll = document.querySelector('#select-all');
const clearSelection = document.querySelector('#clear-selection');
const selectedIds = new Set();
const textStrengthInput = document.querySelector('#text-strength');
const textStrengthHint = document.querySelector('#text-strength-hint');
const textStrengthSteps = document.querySelector('#text-strength-steps');
const defaultTextStrengthCount = Number(textStrengthInput.max);
const pendingTextStrengthHint = textStrengthHint.textContent;
const hiddenTextSelections = new Set();
let textStrength = null;
const methodInput = document.querySelector('#redaction-method');
const strengthInput = document.querySelector('#redaction-strength');
const strengthValue = document.querySelector('#strength-value');
const selectionHint = document.querySelector('#selection-hint');
const generateResult = document.querySelector('#generate-result');
const resultPreview = document.querySelector('#result-preview');
const resultEmpty = document.querySelector('.viewfinder-result .empty-state');
const resultInfo = document.querySelector('#result-info');
const downloadResult = document.querySelector('#download-result');
const processingStatus = document.querySelector('#processing-status');
const downloadFeedback = document.querySelector('#download-feedback');

// 浏览器接管保存后，页面无法得知文件是否已写入磁盘。
downloadResult.addEventListener('click', event => {
  if (!downloadResult.hasAttribute('href') || resultPreview.hidden) {
    event.preventDefault();
    downloadFeedback.textContent = '下载失败，请重新生成结果。';
    return;
  }
  downloadFeedback.textContent = '正在请求下载…';
  const version = resultVersion;
  setTimeout(() => {
    if (version !== resultVersion) return;
    downloadFeedback.textContent = event.defaultPrevented
      ? '下载请求已取消，请重试。'
      : '已发起下载，请在浏览器中查看进度。';
  }, 180);
});

const regionPaths = new Map();
let resultVersion = 0;

function setMode(usingA) {
  document.querySelector('.mock-label').textContent = usingA ? '本地检测' : '模拟数据';
  document.querySelector('.detection-status').textContent = usingA ? '待检测' : '示例图';
  generateResult.lastChild.textContent = selectedFile ? '生成脱敏结果' : '生成模拟结果';
  document.querySelector('#result-title').lastChild.textContent = usingA ? '脱敏结果' : '模拟脱敏结果';
  resultPreview.alt = usingA ? '脱敏结果' : '模拟脱敏后的示例图';
  downloadResult.download = usingA ? 'photoguard-redacted.png' : 'photoguard-demo-redacted.png';
  configNote.hidden = !usingA;
  configNote.textContent = usingA ? '纯色固定为黑色。未检测文字，分享前请人工复核。' : '';
}

function configureImage(src, width, height) {
  const svg = regionLayer.ownerSVGElement;
  svg.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
  svg.setAttribute('aria-label', selectedFile ? '本机检测区域' : '模拟访客证检测区域');
  const image = svg.querySelector('image');
  image.setAttribute('width', width);
  image.setAttribute('height', height);
  image.setAttribute('href', src);
  resultInfo.querySelector('span').textContent = width + ' × ' + height + ' 像素';
}

const redactionSettings = { methodId: 'solid', strength: 60 };

function updateSettings() {
  redactionSettings.methodId = methodInput.querySelector('input:checked').value;
  redactionSettings.strength = strengthInput.valueAsNumber;
  strengthValue.value = String(redactionSettings.strength);
  const progress = (redactionSettings.strength - 1) / 99;
  strengthInput.style.setProperty('--progress', `${progress * 100}%`);
}

function invalidateResult() {
  resultRequest?.abort();
  const hadResult = !resultPreview.hidden;
  resultVersion += 1;
  processingStatus.removeAttribute('data-error');
  resultPreview.hidden = true;
  resultEmpty.hidden = false;
  if (resultPreview.src.startsWith('blob:')) URL.revokeObjectURL(resultPreview.src);
  resultPreview.removeAttribute('src');
  resultInfo.hidden = true;
  downloadResult.removeAttribute('href');
  downloadFeedback.textContent = '';
  generateResult.disabled = selectedIds.size === 0;
  if (selectedIds.size === 0) {
    delete processingStatus.dataset.stale;
    processingStatus.textContent = '';
  } else if (hadResult || processingStatus.dataset.stale === 'true') {
    processingStatus.dataset.stale = 'true';
    processingStatus.textContent = '请重新生成结果。';
  } else {
    processingStatus.textContent = '';
  }
}

function changeSettings() {
  updateSettings();
  invalidateResult();
}

methodInput.addEventListener('change', changeSettings);
strengthInput.addEventListener('input', changeSettings);

const overlapPanel = document.querySelector('#overlaps');

function textRegionOverlap(a, b) {
  const [l,t,r,v] = a.bbox;
  const [x,y,u,w] = b.bbox;
  if (!(l < u && x < r && t < w && y < v)) return false;
  const angled = (region) => region.category === 'text' && validCorners(region.corners, true);
  if (!angled(a) && !angled(b)) return true;
  const points = (region) => {
    if (angled(region)) return region.corners;
    const [left, top, right, bottom] = region.bbox;
    return [[left,top], [right,top], [right,bottom], [left,bottom]];
  };
  const p = points(a), q = points(b);
  // Convex regions intersect when no edge normal separates them.
  return [p,q].every(poly => poly.every(([px,py], i) => {
    const [nx,ny] = poly[(i+1) % poly.length];
    const dx = nx-px, dy = ny-py;
    const project = (shape) => shape.map(([sx,sy]) => sx*dy - sy*dx);
    const m = project(p), n = project(q);
    return Math.min(...m) < Math.max(...n) && Math.min(...n) < Math.max(...m);
  }));
}

// 相交关系可以传递，但不推断物体数量。
function buildOverlapPanel(detections) {
  overlapPanel.replaceChildren();
  overlapPanel.hidden = true;
  if (!selectedFile) return;
  const pending = detections.filter(r => regionPaths.has(r.id) &&
    (r.category !== 'qr' || !validCorners(r.corners)));
  while (pending.length) {
    const group = [pending.shift()];
    for (const current of group) {
      for (let i = pending.length - 1; i >= 0; i--) {
        if (textRegionOverlap(current, pending[i])) group.push(...pending.splice(i, 1));
      }
    }
    if (group.length < 2) continue;
    const ids = group.map(item => item.id).sort();
    const section = document.createElement('section');
    for (const id of ids) {
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.regionId = id;
      button.textContent = id;
      button.setAttribute('aria-label', '切换区域 ' + id);
      button.addEventListener('click', () => toggleRegion(id));
      section.append(button);
    }
    overlapPanel.append(section);
  }
  if (overlapPanel.childElementCount) {
    overlapPanel.prepend('点击编号单独选择。重叠部分随选中框遮挡。');
    overlapPanel.hidden = false;
  }
}

function syncSelection() {
  for (const control of document.querySelectorAll('[data-region-id]')) {
    const checked = selectedIds.has(control.dataset.regionId);
    if (control instanceof HTMLInputElement) {
      control.checked = checked;
    } else {
      control.setAttribute('aria-pressed', String(checked));
    }
  }
  selectionCount.textContent = `已选择 ${selectedIds.size} 个区域`;
  selectAll.disabled = regionPaths.size === selectedIds.size;
  clearSelection.disabled = selectedIds.size === 0 && hiddenTextSelections.size === 0;
  selectionHint.hidden = selectedIds.size > 0;
  if (selectedIds.size === 0) {
    selectionHint.textContent = detectionToken ? (regionPaths.size ? '请在图片或列表中选择区域。' : '未检测到候选区域，可手动框选。') : selectedFile
      ? '可手动框选，或先进行本机检测。'
      : '可先设置方式和强度，选中区域后即可生成。';
  }
  invalidateResult();
}

function resetSelection() {
  selectedIds.clear();
  hiddenTextSelections.clear();
  syncSelection();
}

function setTextStrength(catalog, detections, pendingHint = pendingTextStrengthHint) {
  textStrength = catalog ? {catalog, detections} : null;
  hiddenTextSelections.clear();
  const count = catalog?.levels.length ?? defaultTextStrengthCount;
  textStrengthInput.max = count;
  textStrengthInput.value = textStrengthInput.defaultValue;
  textStrengthInput.disabled = !catalog;
  textStrengthHint.hidden = Boolean(catalog);
  textStrengthHint.textContent = pendingHint;
  textStrengthSteps.style.setProperty('--step-count', count);
  const buttons = [];
  for (let step = 1; step <= count; step++) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = `${step} 档`;
    button.disabled = !catalog;
    button.addEventListener('click', () => {
      textStrengthInput.valueAsNumber = step;
      changeTextStrength();
    });
    buttons.push(button);
  }
  textStrengthSteps.replaceChildren(...buttons);
  updateTextStrengthControl();
}

function updateTextStrengthControl() {
  const step = textStrengthInput.valueAsNumber;
  const count = Number(textStrengthInput.max);
  textStrengthInput.setAttribute('aria-valuetext', `${step} 档`);
  textStrengthInput.style.setProperty('--progress', `${100 * (step - 1) / Math.max(1, count - 1)}%`);
  for (const [index, button] of [...textStrengthSteps.children].entries()) {
    button.setAttribute('aria-pressed', String(index + 1 === step));
  }
}

function changeTextStrength() {
  updateTextStrengthControl();
  const visible = new Set();
  for (const level of textStrength.catalog.levels.slice(0, textStrengthInput.valueAsNumber)) {
    for (const id of level.addedIds) visible.add(id);
  }
  const detections = textStrength.detections.filter(({id, category}) => {
    if (category !== 'text') return true;
    if (visible.has(id)) {
      if (hiddenTextSelections.delete(id)) selectedIds.add(id);
      return true;
    }
    if (selectedIds.delete(id)) hiddenTextSelections.add(id);
    return false;
  });
  displayDetections({ image: canvasSize, detections });
  syncSelection();
}

textStrengthInput.addEventListener('input', changeTextStrength);

function toggleRegion(id) {
  if (!regionPaths.has(id)) return;
  if (selectedIds.has(id)) {
    selectedIds.delete(id);
  } else {
    selectedIds.add(id);
  }
  syncSelection();
}

selectAll.addEventListener('click', () => {
  for (const id of regionPaths.keys()) selectedIds.add(id);
  syncSelection();
});
clearSelection.addEventListener('click', resetSelection);
updateSettings();
syncSelection();
const scoreFormat = new Intl.NumberFormat(document.documentElement.lang, {
  style: 'percent',
  maximumFractionDigits: 1,
});

const resultsScroll = document.querySelector('.results-scroll');
const regionTip = document.querySelector('#region-tip');
let inspection = null;

function clearInspection(frame) {
  if (!inspection || (frame && inspection.frame !== frame)) return;
  inspection.frame.classList.remove('inspect');
  inspection.row.classList.remove('inspect');
  regionTip.hidden = true;
  inspection = null;
}

function positionTip() {
  if (!inspection) return;
  const box = inspection.frame.getBoundingClientRect();
  const view = regionTip.parentElement.getBoundingClientRect();
  regionTip.hidden = box.right <= view.left || box.left >= view.right ||
    box.bottom <= view.top || box.top >= view.bottom;
  if (regionTip.hidden) return;
  const { offsetWidth: w, offsetHeight: h } = regionTip;
  let x = (box.left + box.right - w) / 2 - view.left;
  let y = box.top - view.top - h - 4;
  if (inspection.frame.classList.contains('text') &&
      (view.right - box.right >= w + 6 || box.left - view.left >= w + 6)) {
    x = view.right - box.right >= w + 6 ? box.right - view.left + 4 : box.left - view.left - w - 4;
    y = (box.top + box.bottom - h) / 2 - view.top;
  } else if (y < 0) {
    y = box.bottom - view.top + 4;
  }
  regionTip.style.left = Math.max(2, Math.min(x, view.width - w - 2)) + 'px';
  regionTip.style.top = Math.max(2, Math.min(y, view.height - h - 2)) + 'px';
}

function inspectRegion(frame, row) {
  clearInspection();
  inspection = { frame, row };
  frame.classList.add('inspect');
  row.classList.add('inspect');
  regionTip.className = frame.classList[0];
  regionTip.textContent = frame.dataset.regionId;
  positionTip();
}

new ResizeObserver(positionTip).observe(regionTip.parentElement);
new MutationObserver(positionTip).observe(placeholder, { attributes: true, attributeFilter: ['style'] });

function revealRow(item) {
  // Scroll this panel only. scrollIntoView would also move the document.
  const panel = resultsScroll.getBoundingClientRect();
  const row = item.getBoundingClientRect();
  const offset = (resultsScroll.clientHeight - row.height) / 2;
  resultsScroll.scrollTo({
    top: resultsScroll.scrollTop + row.top - panel.top - offset,
    behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
  });
}

function denseSample() {
  const names = '林星禾 周知夏 陈雨桐 江明远 叶清和 苏晓宁 宋云舒 何思齐 方景行 李可欣 张予安 沈泊舟 赵星遥 许若溪 杨亦辰 温思远 徐佳宁 高晨曦 汪云帆 夏听雨 王明月 唐书言 罗青山 陆一鸣'.split(' ');
  const detections = [];
  let svg = `<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="960" font-family="Microsoft YaHei, sans-serif" fill="#203940">
    <rect width="1280" height="960" fill="#fafcfb"/>
    <text x="68" y="84" font-size="40" font-weight="bold">开放日 · 志愿者排班表</text>
    <text x="1212" y="80" text-anchor="end" fill="#217567" font-size="24">交互样例　/　全部为虚构数据</text>`;
  for (const [i, text] of names.entries()) {
    const x = i < 12 ? 68 : 660;
    const y = 218 + (i % 12) * 56;
    if (i % 12 === 0) {
      svg += `<rect x="${x}" y="128" width="552" height="62" rx="6" fill="#165d56"/>
        <text y="168" font-size="25" fill="white"><tspan x="${x+24}">${i ? '下午' : '上午'}</tspan><tspan x="${x+170}">姓名</tspan><tspan x="${x+350}">岗位</tspan></text>`;
    }
    const id = 'T' + String(i+1).padStart(4,'0');
    detections.push({ id, category:'text', text, detectionType:'姓名', matchReason:'模拟排班表',
      bbox:[x+161,y-20,x+262,y+21] });
    svg += `<rect x="${x}" y="${y-28}" width="552" height="56" fill="${i%2 ? '#e9f3f0' : '#fff'}"/>
      <text y="${y+10}" font-size="27"><tspan x="${x+24}">${i+1}</tspan><tspan x="${x+170}">${text}</tspan><tspan x="${x+350}">${['入口引导','来宾签到','展区讲解','物资发放'][i%4]}</tspan></text>`;
  }
  svg += '<text x="68" y="922" font-size="22" fill="#486861">试一试　点击右下角的姓名，查看列表中的对应项。</text></svg>';
  return { svg, image:{ width:1280, height:960 }, detections };
}

function createDetectionItem(detection, selectable) {
  const item = document.createElement('li');
  const row = document.createElement('label');
  row.className = 'detection-item';
  if (selectable) {
    const frame = regionLayer.querySelector('[data-region-id="' + CSS.escape(detection.id) + '"]');
    const highlight = () => inspectRegion(frame, row);
    for (const element of [item, frame]) {
      element.addEventListener('pointerenter', e => { if (e.pointerType !== 'touch') highlight(); });
      element.addEventListener('pointerleave', () => clearInspection(frame));
      element.addEventListener('focusin', highlight);
      element.addEventListener('focusout', () => clearInspection(frame));
    }
    const activate = () => {
      toggleRegion(detection.id);
      highlight();
      revealRow(item);
    };
    frame.addEventListener('click', activate);
    frame.addEventListener('keydown', event => {
      if (event.key !== 'Enter' && event.key !== ' ') return;
      event.preventDefault();
      if (!event.repeat) activate();
    });
  }
  const checkbox = document.createElement('input');
  checkbox.type = 'checkbox';
  checkbox.dataset.regionId = detection.id;
  checkbox.disabled = !selectable;
  checkbox.addEventListener('change', () => toggleRegion(detection.id));

  const id = document.createElement('span');
  id.className = 'detection-id';
  id.textContent = detection.id;
  const details = document.createElement('span');
  details.className = 'detection-details';

  if (detection.category === 'manual') {
    const [l,t,r,b] = detection.bbox;
    details.textContent = (r-l) + ' × ' + (b-t) + ' px';
  } else if (detection.category === 'face') {
    details.textContent = `检测分数 ${scoreFormat.format(detection.confidence)}`;
  } else if (detection.category === 'qr' && validBox(detection.bbox)) {
    const [x1, y1, x2, y2] = detection.bbox;
    details.textContent = `区域 (${x1}, ${y1}) 至 (${x2}, ${y2})`;
  } else if (detection.category === 'qr') {
    details.textContent = '边界框坐标无效';
  } else {
    const recognizedText = document.createElement('span');
    recognizedText.textContent = detection.text ?? '无识别文本';
    const metadata = document.createElement('span');
    metadata.className = 'detection-detail';
    metadata.textContent = [detection.detectionType, detection.matchReason].filter(Boolean).join(' · ');
    details.append(recognizedText);
    if (metadata.textContent) details.append(metadata);
  }
  if (detection.merged_candidates > 1) {
    const merged = document.createElement('span');
    merged.className = 'detection-detail';
    merged.textContent = `已合并 ${detection.merged_candidates} 个候选框`;
    details.append(merged);
  }

  // 缩略图沿用示例图的像素坐标，方形裁切保留区域上下文。
  if (selectable && validBox(detection.bbox)) {
    const [left, top, right, bottom] = detection.bbox;
    const side = Math.min(Math.max(right - left, bottom - top) * 1.15, canvasSize.height, canvasSize.width);
    const x = Math.max(0, Math.min((left + right - side) / 2, canvasSize.width - side));
    const y = Math.max(0, Math.min((top + bottom - side) / 2, canvasSize.height - side));
    const thumb = svgElement('svg', {
      class: 'crop', viewBox: [x, y, side, side].join(' '), 'aria-hidden': 'true',
    });
    thumb.append(placeholder.querySelector('image').cloneNode());
    row.append(thumb);
  }
  row.append(id, details, checkbox);
  item.append(row);
  if (selectable && validBox(detection.bbox)) {
    const locate = document.createElement('button');
    locate.type = 'button';
    locate.className = 'locate';
    locate.title = '定位 ' + detection.id;
    locate.setAttribute('aria-label', locate.title);
    locate.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/><path d="M12 1v5m0 12v5M1 12h5m12 0h5"/></svg>';
    locate.addEventListener('click', () => photoView.locate(detection.bbox));
    item.append(locate);
  }
  if (detection.category === 'manual') {
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'remove-box';
    remove.textContent = '删除';
    remove.setAttribute('aria-label', '删除 ' + detection.id);
    remove.onclick = () => {
      manualBoxes.delete(detection.id);
      selectedIds.delete(detection.id);
      refreshBoxes();
    };
    item.append(remove);
  }
  return item;
}

const regionLayer = document.querySelector('#mock-regions');
const canvasSize = regionLayer.ownerSVGElement.viewBox.baseVal;

function validBox(box) {
  if (!Array.isArray(box) || box.length !== 4 || !box.every(Number.isInteger)) return false;
  const [left, top, right, bottom] = box;
  return left >= 0 && left < right && right <= canvasSize.width
    && top >= 0 && top < bottom && bottom <= canvasSize.height;
}

function validCorners(points, polygon = false) {
  if (!Array.isArray(points) || (polygon ? points.length < 3 || points.length > 8 : points.length !== 4)) return false;
  for (const point of points) {
    if (!Array.isArray(point) || point.length !== 2 || !point.every(Number.isFinite)) return false;
    const [x, y] = point;
    if (x < 0 || x > canvasSize.width || y < 0 || y > canvasSize.height) return false;
  }
  // 二维码沿轮廓依次转向，顺时针和逆时针都可直接绘制。
  const turns = points.map(([x, y], index) => {
    const [x2, y2] = points[(index + 1) % points.length];
    const [x3, y3] = points[(index + 2) % points.length];
    return (x2 - x) * (y3 - y) - (y2 - y) * (x3 - x);
  });
  return turns.every(value => value > 0) || turns.every(value => value < 0);
}

function svgElement(tag, attributes) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}


function drawRegion({ category, id, bbox, corners }) {
  if (regionPaths.has(id)) return;
  const group = svgElement('g', {
    class: category, 'data-region-id': id, role: 'button', tabindex: 0,
    'aria-label': id, 'aria-pressed': 'false',
  });
  let outline;
  const path = new Path2D();
  if ((category === 'qr' || category === 'text') && validCorners(corners, category === 'text')) {
    outline = svgElement('polygon', { points: corners.map(point => point.join(',')).join(' ') });
    path.moveTo(...corners[0]);
    for (const point of corners.slice(1)) path.lineTo(...point);
    path.closePath();
  } else {
    if (!validBox(bbox)) return;
    const [left, top, right, bottom] = bbox;
    outline = svgElement('rect', { x: left, y: top, width: right - left, height: bottom - top });
    path.rect(left, top, right - left, bottom - top);
  }
  outline.classList.add('region-outline');
  group.append(outline);
  regionLayer.append(group);
  regionPaths.set(id, path);
  return group;
}

function createCanvas(width, height) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  return canvas;
}

function renderDemoResult(source, paths, { methodId, strength }) {
  const { naturalWidth: width, naturalHeight: height } = source;
  const canvas = createCanvas(width, height);
  const context = canvas.getContext('2d');
  context.drawImage(source, 0, 0);

  let effect;
  if (methodId === 'mosaic') {
    const block = 2 + Math.round(strength * 0.38);
    effect = createCanvas(Math.ceil(width / block), Math.ceil(height / block));
    effect.getContext('2d').drawImage(source, 0, 0, effect.width, effect.height);
    context.imageSmoothingEnabled = false;
  } else if (methodId === 'gaussian-blur') {
    effect = createCanvas(width, height);
    const blurred = effect.getContext('2d');
    const radius = 1 + (strength - 1) * 24 / 99;
    blurred.filter = `blur(${radius}px)`;
    blurred.drawImage(source, 0, 0);
  } else {
    const shade = Math.round(92 * (1 - strength / 100));
    context.fillStyle = `rgb(${shade}, ${shade}, ${shade})`;
  }

  for (const path of paths) {
    context.save();
    context.clip(path);
    if (effect) {
      context.drawImage(effect, 0, 0, width, height);
    } else {
      context.fillRect(0, 0, width, height);
    }
    context.restore();
  }
  return canvas;
}

async function requestResult() {
  resultRequest = new AbortController();
  const params = new URLSearchParams({
    method: redactionSettings.methodId === 'gaussian-blur' ? 'blur' : redactionSettings.methodId,
    strength: redactionSettings.strength,
  });
  if (textStrength) params.set('text_level', textStrength.catalog.levels[textStrengthInput.valueAsNumber - 1].id);
  for (const id of selectedIds) params.append('selected', id);
  const headers = {};
  if (detectionToken) headers['X-Detection'] = detectionToken;
  if (manualBoxes.size) headers['X-Manual'] = JSON.stringify([...manualBoxes.values()].map(({id,bbox}) => [id,...bbox]));
  const response = await fetch('/api/redact?' + params, {
    method: 'POST', headers, body: selectedFile,
    signal: signalFor(resultRequest),
  });
  await checkResponse(response);
  const blob = await response.blob();
  if (blob.type !== 'image/png') throw new Error('返回的图片格式异常，请重新生成。');
  return blob;
}

generateResult.addEventListener('click', async () => {
  if (selectedIds.size === 0 || generateResult.disabled) return;
  const paths = [...selectedIds].map(id => regionPaths.get(id));
  if (paths.some(path => !path)) return;
  invalidateResult();
  const version = resultVersion;
  generateResult.disabled = true;
  processingStatus.textContent = '正在生成结果…';
  try {
    let result;
    if (selectedFile) {
      const blob = await requestResult();
      if (version !== resultVersion) return;
      result = URL.createObjectURL(blob);
      const output = new Image();
      output.src = result;
      try {
        await output.decode();
        if (output.naturalWidth !== canvasSize.width || output.naturalHeight !== canvasSize.height) {
          throw new Error('结果尺寸不正确，请重新生成。');
        }
      } catch (error) {
        URL.revokeObjectURL(result);
        throw error;
      }
      if (version !== resultVersion) {
        URL.revokeObjectURL(result);
        return;
      }
    } else {
      const source = new Image();
      source.src = placeholder.querySelector('image').getAttribute('href');
      await source.decode();
      if (version !== resultVersion) return;
      if (source.naturalWidth !== canvasSize.width || source.naturalHeight !== canvasSize.height) {
        throw new Error('Unexpected demo image dimensions');
      }
      result = renderDemoResult(source, paths, redactionSettings).toDataURL('image/png');
    }
    resultPreview.src = result;
    downloadResult.href = result;
    resultEmpty.hidden = true;
    resultPreview.hidden = false;
    resultInfo.hidden = false;
    delete processingStatus.dataset.stale;
    processingStatus.textContent = selectedFile ? '脱敏完成，请核对后下载。' : '模拟结果已生成。';
  } catch (error) {
    if (version !== resultVersion) return;
    processingStatus.dataset.error = 'true';
    processingStatus.textContent = selectedFile && error.name === 'Error' ? error.message : '生成失败，请重试。';
    if (!detectionToken) console.error('Failed to render demo result:', error);
  } finally {
    if (version === resultVersion) generateResult.disabled = false;
  }
});

function displayDetections({ image, detections }) {
  candidates = detections;
  drawButton.disabled = false;
  const combined = [...detections, ...manualBoxes.values()];
  clearInspection();
  regionLayer.replaceChildren();
  regionPaths.clear();
  const matchesDemo = image?.width === canvasSize.width && image?.height === canvasSize.height;

  for (const group of detectionGroups) {
    const results = combined.filter(detection => detection.category === group.dataset.category);
    group.hidden = group.dataset.category === 'manual' ? !manualBoxes.size :
      Boolean(selectedFile) && !detectionToken;
    const items = group.querySelector('.detection-items');
    group.querySelector('.detection-count').textContent = `${results.length} 项`;
    items.replaceChildren(...results.map(result => {
      const region = matchesDemo && drawRegion(result);
      return createDetectionItem(result, Boolean(region));
    }));
    items.hidden = results.length === 0;
  }
  buildOverlapPanel(combined);
  selectAll.disabled = regionPaths.size === selectedIds.size;
  const kind = detectionToken ? '候选' : '模拟';
  detectionStatus.textContent = detections.length ? `共 ${detections.length} 个${kind}区域` : `暂无${kind}区域`;
}

async function loadDetections() {
  const controller = new AbortController();
  mockRequest = controller;
  configureImage('/static/visitor-demo.png', 1280, 960);
  detectionStatus.textContent = '正在加载模拟数据…';
  try {
    const response = await fetch('/api/mock/detections', { signal: signalFor(controller) });
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (!controller.signal.aborted && !selectedFile) displayDetections(data);
  } catch {
    if (!controller.signal.aborted && !selectedFile) detectionStatus.textContent = '模拟数据加载失败，请刷新页面重试。';
  }
}

const manualBoxes = new Map();
let nextBox = 1;
let candidates = [];
const drawButton = document.querySelector('#draw-box');
const drawTip = document.querySelector('#draw-tip');
const pane = document.querySelector('.viewfinder-original');
const drawingSvg = regionLayer.ownerSVGElement;
let draft = null;

function refreshBoxes() {
  displayDetections({image:canvasSize, detections:candidates});
  syncSelection();
}

function cancelDraft() {
  if (!draft) return;
  draft.rect.remove();
  const id = draft.pointer;
  draft = null;
  if (pane.hasPointerCapture(id)) pane.releasePointerCapture(id);
}

function setDrawing(active) {
  cancelDraft();
  pane.classList.toggle('drawing', active);
  drawButton.setAttribute('aria-pressed', String(active));
  drawButton.textContent = active ? '结束框选' : '手动框选';
  drawTip.textContent = active ? '在原图拖动，可连续添加。按 Esc 退出。' : '可补充漏检区域，画好后自动选中。';
}
drawButton.onclick = () => setDrawing(!pane.classList.contains('drawing'));
document.addEventListener('keydown', e => {
  if (e.key !== 'Escape') return;
  clearInspection();
  if (pane.classList.contains('drawing')) setDrawing(false);
});

function originalPoint(e) {
  const transform = drawingSvg.getScreenCTM();
  if (!transform) return null;
  return new DOMPoint(e.clientX,e.clientY).matrixTransform(transform.inverse());
}
pane.addEventListener('pointerdown', e => {
  if (!pane.classList.contains('drawing')) return;
  e.stopImmediatePropagation();
  if (!e.isPrimary || e.button !== 0 || draft) return;
  const start = originalPoint(e);
  if (!start || start.x<0 || start.y<0 || start.x>=canvasSize.width || start.y>=canvasSize.height) return;
  e.preventDefault();
  pane.setPointerCapture(e.pointerId);
  const rect = svgElement('rect', {class:'draft'});
  drawingSvg.append(rect);
  draft = {start, rect, pointer:e.pointerId, x:e.clientX, y:e.clientY};
}, true);

function bounds(e) {
  const end = originalPoint(e);
  if (!end) return null;
  const {start} = draft;
  return [Math.max(0,Math.floor(Math.min(start.x,end.x))),
          Math.max(0,Math.floor(Math.min(start.y,end.y))),
          Math.min(canvasSize.width,Math.ceil(Math.max(start.x,end.x))),
          Math.min(canvasSize.height,Math.ceil(Math.max(start.y,end.y)))];
}
pane.addEventListener('pointermove', e => {
  if (draft?.pointer !== e.pointerId) return;
  const box = bounds(e);
  if (!box) return;
  const [x,y,r,b] = box;
  for (const [key,value] of Object.entries({x,y,width:r-x,height:b-y})) draft.rect.setAttribute(key,value);
});
pane.addEventListener('pointerup', e => {
  if (draft?.pointer !== e.pointerId) return;
  const bbox = bounds(e);
  const tiny = Math.abs(e.clientX-draft.x)<3 || Math.abs(e.clientY-draft.y)<3;
  cancelDraft();
  if (tiny || !validBox(bbox)) {
    drawTip.textContent = '请拖出矩形，较小的区域可先放大。';
    return;
  }
  if (manualBoxes.size >= 100) {
    drawTip.textContent = '最多保留 100 个手动区域，请先删除多余区域。';
    return;
  }
  const id = 'M' + String(nextBox++).padStart(3,'0');
  manualBoxes.set(id,{id,category:'manual',bbox});
  selectedIds.add(id);
  refreshBoxes();
  const added = resultsScroll.querySelector('input[data-region-id="' + id + '"]');
  if (added) revealRow(added.closest('li'));
  drawTip.textContent = id + ' 已选中，可继续框选或点击结束框选。';
});
for (const type of ['pointercancel','lostpointercapture']) {
  pane.addEventListener(type, e => { if (draft?.pointer === e.pointerId) cancelDraft(); });
}
pane.addEventListener('wheel', e => {
  if (draft) { e.preventDefault(); e.stopImmediatePropagation(); }
}, {capture:true,passive:false});
window.addEventListener('blur',cancelDraft);
if (new URLSearchParams(location.search).get('sample') === 'dense') {
  exampleSelect.value = 'dense';
  document.querySelector('#replay').click();
} else {
  loadDetections();
}

const warmupNotice = document.querySelector('#warmup');
async function watchWarmup() {
  if (!warmupNotice || warmupNotice.hidden) return;
  try {
    const response = await fetch('/health', { cache: 'no-store' });
    if (response.ok && (await response.json()).models !== 'loading') {
      warmupNotice.hidden = true;
      return;
    }
  } catch {
    warmupNotice.textContent = '正在重新连接本地服务…';
  }
  setTimeout(watchWarmup, 1500);
}
watchWarmup();
