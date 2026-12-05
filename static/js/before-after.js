/* Drag to see the repair (spec 021, B1).

   Enhances each [data-ba] pair already on the page: the two photos are stacked
   in one frame and a handle reveals one over the other. A native range input
   carries the keyboard and assistive technology; pointer events on the frame
   carry mouse and touch. The figures and their captions stay in the page, so
   this adds a way to look and removes nothing (rule D-3). */
(function () {
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function enhance(root) {
    var before = root.querySelector('.gj-ba-before img');
    var after = root.querySelector('.gj-ba-after img');
    if (!before || !after) return;

    var stage = document.createElement('div');
    stage.className = 'gj-ba-stage';
    var w = +before.getAttribute('width'), h = +before.getAttribute('height');
    if (w && h) stage.style.aspectRatio = w + ' / ' + h;

    var top = after.cloneNode(true);
    top.className = 'gj-ba-top';
    var base = before.cloneNode(true);
    base.className = 'gj-ba-base';
    [base, top].forEach(function (img) { img.loading = 'eager'; img.setAttribute('aria-hidden', 'true'); img.alt = ''; });

    var tags = document.createElement('div');
    tags.className = 'gj-ba-labels';
    tags.setAttribute('aria-hidden', 'true');
    tags.innerHTML = '<span>Before</span><span>After</span>';

    var handle = document.createElement('div');
    handle.className = 'gj-ba-handle';
    handle.setAttribute('aria-hidden', 'true');

    var range = document.createElement('input');
    range.type = 'range'; range.min = '0'; range.max = '100'; range.step = '1'; range.value = '50';
    range.className = 'gj-ba-range';
    range.setAttribute('aria-label', 'Compare before and after: left shows before, right shows after');

    stage.appendChild(base); stage.appendChild(top); stage.appendChild(tags);
    stage.appendChild(handle); stage.appendChild(range);
    root.insertBefore(stage, root.firstChild);
    root.classList.add('is-live');

    function set(v) {
      v = Math.max(0, Math.min(100, v));
      range.value = String(Math.round(v));
      stage.style.setProperty('--pos', v + '%');
    }
    set(50);
    range.addEventListener('input', function () { set(+range.value); });

    function fromEvent(e) {
      var r = stage.getBoundingClientRect();
      set(((e.clientX - r.left) / r.width) * 100);
    }
    var dragging = false;
    stage.addEventListener('pointerdown', function (e) {
      if (e.button !== undefined && e.button !== 0) return;
      dragging = true;
      try { stage.setPointerCapture(e.pointerId); } catch (err) {}
      fromEvent(e);
      range.focus({ preventScroll: true });
    });
    stage.addEventListener('pointermove', function (e) { if (dragging) fromEvent(e); });
    ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(function (t) {
      stage.addEventListener(t, function () { dragging = false; });
    });

    /* One small sweep the first time the pair comes into view, so a reader can
       see it moves. Never under reduced motion; stopped by any touch. */
    if (!reduce && 'IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (es) {
        if (!es[0].isIntersecting) return;
        io.disconnect();
        var t0 = null;
        function step(ts) {
          if (dragging) return;
          if (t0 === null) t0 = ts;
          var p = Math.min((ts - t0) / 1100, 1);
          set(50 - 14 * Math.sin(p * Math.PI));
          if (p < 1) requestAnimationFrame(step);
        }
        requestAnimationFrame(step);
      }, { threshold: 0.6 });
      io.observe(stage);
    }
  }

  function ready(fn) { document.readyState !== 'loading' ? fn() : document.addEventListener('DOMContentLoaded', fn); }
  ready(function () { [].forEach.call(document.querySelectorAll('[data-ba]'), enhance); });
})();
