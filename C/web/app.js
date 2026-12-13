const navigationLinks = document.querySelectorAll('.top-bar nav a');

function updateCurrentSection() {
  const activeSection = window.location.hash || '#previews';

  for (const link of navigationLinks) {
    if (link.hash === activeSection) {
      link.setAttribute('aria-current', 'location');
    } else {
      link.removeAttribute('aria-current');
    }
  }
}

window.addEventListener('hashchange', updateCurrentSection);
updateCurrentSection();

const detectionStatus = document.querySelector('#detection-status');
const detectionGroups = document.querySelectorAll('.detection-group');
const scoreFormat = new Intl.NumberFormat(document.documentElement.lang, {
  style: 'percent',
  maximumFractionDigits: 1,
});

function createDetectionItem(detection) {
  const item = document.createElement('li');
  item.className = 'detection-item';

  const id = document.createElement('span');
  id.className = 'detection-id';
  id.textContent = detection.id;
  const details = document.createElement('div');
  details.className = 'detection-details';

  if (detection.category === 'face') {
    details.textContent = `检测分数 ${scoreFormat.format(detection.confidence)}`;
  } else if (detection.category === 'qr') {
    const [x1, y1, x2, y2] = detection.bbox;
    details.textContent = `区域 (${x1}, ${y1}) 至 (${x2}, ${y2})`;
  } else {
    const recognizedText = document.createElement('span');
    recognizedText.textContent = detection.text ?? '无识别文本';
    const metadata = document.createElement('span');
    metadata.className = 'detection-detail';
    metadata.textContent = [detection.detectionType, detection.matchReason].filter(Boolean).join(' · ');
    details.append(recognizedText);
    if (metadata.textContent) details.append(metadata);
  }

  item.append(id, details);
  return item;
}

async function loadDetections() {
  try {
    const response = await fetch('/api/mock/detections');
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const { detections } = await response.json();

    for (const group of detectionGroups) {
      const results = detections.filter(detection => detection.category === group.dataset.category);
      const items = group.querySelector('.detection-items');
      group.querySelector('.detection-count').textContent = `${results.length} 项`;
      items.replaceChildren(...results.map(createDetectionItem));
      items.hidden = results.length === 0;
    }

    detectionStatus.textContent = detections.length ? `共 ${detections.length} 个模拟区域` : '暂无模拟区域';
  } catch (error) {
    detectionStatus.textContent = '模拟数据加载失败，请刷新页面重试。';
    console.error('Failed to load mock detections:', error);
  }
}

loadDetections();
