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

let selectedFile = null;
let photoVersion = 0;
const detectText = document.querySelector('#detect-text');
let pendingUrl = null;

function cancelPendingPhoto() {
  if (pendingUrl) URL.revokeObjectURL(pendingUrl);
  pendingUrl = null;
  photoFeedback.textContent = '';
}

function showPhoto(file, image) {
  if (selectedFile) URL.revokeObjectURL(preview.src);
  selectedFile = file;
  photoVersion++;
  detectText.hidden = !file;
  detectText.disabled = false;
  localStatus.textContent = '点击检测后将照片发送至本地服务，仅检测文字。';
  regionLayer.replaceChildren();
  demoRegionPaths.clear();
  document.querySelectorAll('.detection-items').forEach(node => node.replaceChildren());
  for (const group of detectionGroups) group.hidden = Boolean(file) && group.dataset.category !== 'text';
  if (!file) {
    setSource('/static/visitor-demo.png', 1280, 960, '模拟访客证检测区域');
    loadDetections();
  }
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
  resetSelection();
  (file ? replacePhoto : choosePhoto).focus({ preventScroll: true });
}

choosePhoto.addEventListener('click', () => photoInput.click());
replacePhoto.addEventListener('click', () => photoInput.click());
clearPhoto.addEventListener('click', () => {
  cancelPendingPhoto();
  photoError.textContent = '';
  showPhoto(null);
});

photoInput.addEventListener('change', async () => {
  const [file] = photoInput.files;
  if (!file) return;
  photoInput.value = '';
  cancelPendingPhoto();
  photoError.textContent = '';
  const supported = file.type
    ? ['image/jpeg', 'image/png'].includes(file.type)
    : /\.(jpe?g|png)$/i.test(file.name);
  if (!supported) {
    photoError.textContent = '不支持该格式，请选择 JPG、JPEG 或 PNG 图片。';
    return;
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
    photoError.textContent = '无法读取图片，请检查文件是否损坏或重新选择。';
    return;
  }
  // 解码期间可能已换图或清除，只有最新的选择可以更新预览。
  if (pendingUrl !== url) return;
  pendingUrl = null;
  showPhoto(file, image);
  photoFeedback.textContent = '已加载本地图片';
});

const detectionStatus = document.querySelector('#detection-status');
const detectionGroups = document.querySelectorAll('.detection-group');
const demoResults = document.querySelectorAll('#detections .mock-label, .detection-status, #detection-status, .detection-list');
const localStatus = document.querySelector('#local-status');
const selectionCount = document.querySelector('#selection-count');
const clearSelection = document.querySelector('#clear-selection');
const selectedIds = new Set();
const parameterControls = document.querySelector('#controls fieldset');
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

const demoRegionPaths = new Map();
let resultVersion = 0;

// methodId 只标识前端选项，接入 A 时再映射到实际 method。
const redactionSettings = { methodId: 'solid', strength: 60 };

function updateSettings() {
  redactionSettings.methodId = methodInput.querySelector('input:checked').value;
  redactionSettings.strength = strengthInput.valueAsNumber;
  strengthValue.value = String(redactionSettings.strength);
  const progress = (redactionSettings.strength - 1) / 99;
  strengthInput.style.setProperty('--progress', `${progress * 100}%`);
}

function invalidateResult() {
  const hadResult = !resultPreview.hidden;
  resultVersion += 1;
  processingStatus.removeAttribute('data-error');
  resultPreview.hidden = true;
  resultEmpty.hidden = false;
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
    processingStatus.textContent = '请重新生成脱敏结果。';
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
  clearSelection.disabled = selectedIds.size === 0;
  parameterControls.disabled = selectedIds.size === 0;
  selectionHint.hidden = selectedIds.size > 0;
  if (selectedIds.size === 0) {
    selectionHint.textContent = selectedFile
      ? '检测后可在原图或列表中选择文字区域。'
      : '请先在示例图或列表中选择区域。';
    methodInput.querySelector('[value="solid"]').checked = true;
    strengthInput.value = strengthInput.defaultValue;
    updateSettings();
  }
  invalidateResult();
}

function resetSelection() {
  selectedIds.clear();
  syncSelection();
}

function toggleRegion(id) {
  if (!demoRegionPaths.has(id)) return;
  if (selectedIds.has(id)) {
    selectedIds.delete(id);
  } else {
    selectedIds.add(id);
  }
  syncSelection();
}

clearSelection.addEventListener('click', resetSelection);
syncSelection();
const scoreFormat = new Intl.NumberFormat(document.documentElement.lang, {
  style: 'percent',
  maximumFractionDigits: 1,
});

function createDetectionItem(detection, selectable) {
  const item = document.createElement('li');
  const row = document.createElement('label');
  row.className = 'detection-item';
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

  if (detection.category === 'face') {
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

function validCorners(points) {
  if (!Array.isArray(points) || points.length !== 4) return false;
  for (const point of points) {
    if (!Array.isArray(point) || point.length !== 2 || !point.every(Number.isFinite)) return false;
    const [x, y] = point;
    if (x < 0 || x > canvasSize.width || y < 0 || y > canvasSize.height) return false;
  }
  // 二维码沿轮廓依次转向，顺时针和逆时针都可直接绘制。
  const turns = points.map(([x, y], index) => {
    const [x2, y2] = points[(index + 1) % 4];
    const [x3, y3] = points[(index + 2) % 4];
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
  if (demoRegionPaths.has(id)) return;
  const group = svgElement('g', {
    class: category, 'data-region-id': id, role: 'button', tabindex: 0,
    'aria-label': id, 'aria-pressed': 'false',
  });
  let outline;
  let x;
  let y;
  const path = new Path2D();
  if (category === 'qr' && validCorners(corners)) {
    outline = svgElement('polygon', { points: corners.map(point => point.join(',')).join(' ') });
    path.moveTo(...corners[0]);
    for (const point of corners.slice(1)) path.lineTo(...point);
    path.closePath();
    x = Math.min(...corners.map(point => point[0]));
    y = Math.min(...corners.map(point => point[1])) - 60;
  } else {
    if (!validBox(bbox)) return;
    const [left, top, right, bottom] = bbox;
    outline = svgElement('rect', { x: left, y: top, width: right - left, height: bottom - top });
    path.rect(left, top, right - left, bottom - top);
    x = category === 'text' ? right + 8 : left;
    y = category === 'text' ? (top + bottom) / 2 - 28 : top - 60;
  }
  outline.classList.add('region-outline');
  x = Math.min(x, canvasSize.width - 142);
  y = Math.max(0, Math.min(y, canvasSize.height - 56));
  const badge = svgElement('rect', { x, y, width: 124, height: 48, rx: 10, fill: 'currentColor' });
  const label = svgElement('text', { x: x + 62, y: y + 36, class: 'region-label', 'text-anchor': 'middle' });
  label.textContent = id;
  const check = svgElement('path', {
    class: 'region-check', d: `M${x + 8} ${y + 24} l9 9 15 -18`,
  });
  group.append(outline, badge, label, check);
  group.addEventListener('click', () => toggleRegion(id));
  group.addEventListener('keydown', event => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    if (!event.repeat) toggleRegion(id);
  });
  regionLayer.append(group);
  demoRegionPaths.set(id, path);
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

generateResult.addEventListener('click', async () => {
  if (selectedIds.size === 0 || generateResult.disabled) return;
  const paths = [...selectedIds].map(id => demoRegionPaths.get(id));
  if (paths.some(path => !path)) return;
  invalidateResult();
  const version = resultVersion;
  generateResult.disabled = true;
  processingStatus.textContent = '正在生成脱敏结果…';
  try {
    const source = new Image();
    source.src = placeholder.querySelector('image').getAttribute('href');
    await source.decode();
    if (version !== resultVersion) return;
    if (source.naturalWidth !== canvasSize.width || source.naturalHeight !== canvasSize.height) {
      throw new Error('Unexpected demo image dimensions');
    }
    const result = renderDemoResult(source, paths, redactionSettings).toDataURL('image/png');
    resultPreview.src = result;
    if (result === 'data:,') throw new Error('Canvas export failed');
    downloadResult.download = selectedFile ? 'photoguard-redacted.png' : 'photoguard-demo-redacted.png';
    resultInfo.querySelector('span').textContent = `${source.naturalWidth} × ${source.naturalHeight} 像素`;
    downloadResult.href = result;
    resultEmpty.hidden = true;
    resultPreview.hidden = false;
    resultInfo.hidden = false;
    delete processingStatus.dataset.stale;
    processingStatus.textContent = '脱敏结果已生成。';
  } catch (error) {
    if (version !== resultVersion) return;
    processingStatus.dataset.error = 'true';
    processingStatus.textContent = '生成失败，请重试。';
    console.error('Failed to render demo result:', error);
  } finally {
    if (version === resultVersion) generateResult.disabled = false;
  }
});

function setSource(url, width, height, label) {
  const svg = regionLayer.ownerSVGElement;
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.setAttribute('aria-label', label);
  const image = svg.querySelector('image');
  image.setAttribute('href', url);
  image.setAttribute('width', width);
  image.setAttribute('height', height);
}

function renderDetections({image, detections}) {
    regionLayer.replaceChildren();
    demoRegionPaths.clear();
    const matchesDemo = image?.width === canvasSize.width && image?.height === canvasSize.height;

    for (const group of detectionGroups) {
      const results = detections.filter(detection => detection.category === group.dataset.category);
      const items = group.querySelector('.detection-items');
      group.querySelector('.detection-count').textContent = `${results.length} 项`;
      items.replaceChildren(...results.map(result => {
        const region = matchesDemo && drawRegion(result);
        return createDetectionItem(result, Boolean(region));
      }));
      items.hidden = results.length === 0;
    }

    syncSelection();
}

async function loadDetections() {
  const version = photoVersion;
  try {
    const response = await fetch('/api/mock/detections');
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (version !== photoVersion) return;
    renderDetections(data);
    detectionStatus.textContent = `共 ${data.detections.length} 个模拟区域`;
  } catch {
    if (version === photoVersion) detectionStatus.textContent = '模拟数据加载失败，请刷新页面重试。';
  }
}

detectText.addEventListener('click', async () => {
  if (!selectedFile || detectText.disabled) return;
  const version = ++photoVersion;
  detectText.disabled = true;
  resetSelection();
  regionLayer.replaceChildren();
  demoRegionPaths.clear();
  placeholder.hidden = true;
  preview.hidden = false;
  document.querySelector('.detection-list').hidden = true;
  localStatus.textContent = '正在检测文字，首次加载模型可能需要一些时间…';
  try {
    const response = await fetch('/api/v1/text/detections', {method: 'POST', body: selectedFile});
    const data = await response.json();
    if (version !== photoVersion) return;
    if (!response.ok) throw new Error(data.error);
    if (data.image.width !== preview.naturalWidth || data.image.height !== preview.naturalHeight)
      throw new Error('SIZE');
    setSource(preview.src, data.image.width, data.image.height, '敏感文字候选区域');
    renderDetections(data);
    document.querySelector('.detection-list').hidden = false;
    preview.hidden = true;
    placeholder.hidden = false;
    localStatus.textContent = data.detections.length
      ? `仅检测文字，发现 ${data.detections.length} 个候选，请核对原图。`
      : '未发现敏感文字候选，请核对原图。';
  } catch (error) {
    if (version !== photoVersion) return;
    const messages = {
      MODEL_UNAVAILABLE: '文字模型不可用，请检查本地配置。',
      INVALID_IMAGE: '请使用 1600 万像素以内的静态 JPG 或 PNG。',
      IMAGE_TOO_LARGE: '图片超过 16 MiB，请缩小后重试。',
      OCR_BUSY: '上一次检测尚未结束，请稍后重试。',
      OCR_TIMEOUT: '检测超时，请重试。',
      SIZE: '图像方向或尺寸不一致，无法显示选区。',
    };
    localStatus.textContent = messages[error.message] || '文字检测失败，请重试。';
  } finally {
    if (version === photoVersion) detectText.disabled = false;
  }
});

loadDetections();
