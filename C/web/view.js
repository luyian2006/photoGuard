// Offsets are fractions of the 4:3 viewport, shared by the two panes.
const photoView = (() => {
  const panes = document.querySelectorAll('.viewfinder');
  const original = panes[0];
  const layers = document.querySelectorAll('#photo-placeholder,#photo-preview,#result-preview');
  const plus = document.querySelector('#zoom-in');
  const minus = document.querySelector('#zoom-out');
  const fit = document.querySelector('#zoom-fit');
  const value = document.querySelector('#zoom-value');
  const limit = 8;
  let scale = 1, x = 0, y = 0;

  function dimensions() {
    const image = document.querySelector('#photo-preview');
    if (!image.hidden && image.naturalWidth) return [image.naturalWidth, image.naturalHeight];
    const box = document.querySelector('#photo-placeholder svg').viewBox.baseVal;
    return [box.width, box.height];
  }

  function draw() {
    const [w,h] = dimensions();
    const ratio = w / h * 0.75;
    const clamp = (v, size) => {
      const edge = Math.max(0, (scale * size - 1) / 2);
      return Math.min(edge, Math.max(-edge, v));
    };
    x = clamp(x, Math.min(1, ratio));
    y = clamp(y, Math.min(1, 1 / ratio));
    for (const layer of layers) {
      layer.style.transform = scale === 1 ? '' :
        'translate(' + x * 100 + '%, ' + y * 100 + '%) scale(' + scale + ')';
    }
    for (const pane of panes) pane.classList.toggle('zoomed', scale > 1);
    value.value = Math.round(scale * 100) + '%';
    plus.disabled = scale >= limit;
    minus.disabled = fit.disabled = scale === 1;
  }

  function zoom(next, px = 0, py = 0) {
    const old = scale;
    scale = Math.max(1, Math.min(limit, next));
    x = px + (x - px) * scale / old;
    y = py + (y - py) * scale / old;
    draw();
  }

  function reset() { zoom(1); }
  plus.onclick = () => zoom(scale * 1.25);
  minus.onclick = () => zoom(scale / 1.25);
  fit.onclick = reset;

  for (const pane of panes) {
    pane.tabIndex = 0;
    pane.setAttribute('role', 'group');
    pane.setAttribute('aria-label', (pane === original ? '原图' : '结果') + '，加减键缩放，方向键移动，0 复位');
    pane.addEventListener('keydown', e => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      switch (e.key) {
        case '+': case '=': plus.click(); break;
        case '-': minus.click(); break;
        case '0': reset(); break;
        case 'ArrowLeft': x += .08; break;
        case 'ArrowRight': x -= .08; break;
        case 'ArrowUp': y += .08; break;
        case 'ArrowDown': y -= .08; break;
        default: return;
      }
      e.preventDefault();
      draw();
    });
    pane.addEventListener('wheel', e => {
      if (e.ctrlKey || e.metaKey || !e.deltaY) return;
      if (scale === 1 && e.deltaY > 0) return;
      e.preventDefault();
      const box = pane.getBoundingClientRect();
      zoom(scale * (e.deltaY > 0 ? .8 : 1.25),
        (e.clientX - box.left) / box.width - .5, (e.clientY - box.top) / box.height - .5);
    }, { passive: false });

    let drag, moved = false;
    pane.addEventListener('dragstart', e => e.preventDefault());
    pane.addEventListener('pointerdown', e => {
      if (!e.isPrimary || e.button !== 0) return;
      moved = false;
      if (scale > 1) drag = { id: e.pointerId, left: e.clientX, top: e.clientY, x, y };
    });
    pane.addEventListener('pointermove', e => {
      if (drag?.id !== e.pointerId || !e.buttons) return;
      const dx = e.clientX - drag.left, dy = e.clientY - drag.top;
      if (!moved && Math.hypot(dx, dy) < 5) return;
      moved = true;
      pane.setPointerCapture(e.pointerId);
      pane.classList.add('dragging');
      x = drag.x + dx / pane.clientWidth;
      y = drag.y + dy / pane.clientHeight;
      draw();
    });
    function end(e) {
      if (drag?.id !== e.pointerId) return;
      drag = null;
      pane.classList.remove('dragging');
    }
    for (const type of ['pointerup','pointercancel','lostpointercapture']) pane.addEventListener(type, end);
    pane.addEventListener('click', e => {
      if (moved && e.detail) e.stopPropagation();
    }, true);
  }

  function locate([l,t,r,b]) {
    const [w,h] = dimensions();
    const ratio = w / h * .75;
    const fw = Math.min(1,ratio), fh = Math.min(1,1/ratio);
    scale = Math.max(1, Math.min(limit, .66 * w / (r-l) / fw, .66 * h / (b-t) / fh));
    x = (.5 - (l+r) / (2*w)) * fw * scale;
    y = (.5 - (t+b) / (2*h)) * fh * scale;
    draw();
    original.scrollIntoView({ block: 'nearest' });
  }
  reset();
  return { reset, locate };
})();
