/* Drag to see the repair (spec 021, B1). Enhances each [data-ba] pair: both
   photos in one frame, a handle between them. A native range input carries
   the keyboard; pointer events carry mouse and touch. The figures and captions
   stay in the page, so nothing is removed (rule D-3).

   Only a pair whose two photos share a shape is stacked: where they differ,
   the reveal line would cut across mismatched framing, so those stay side by
   side (362 of 848 on 2026-12-17; 486 get the frame). */
(function () {
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var SAME_SHAPE = 0.05;   /* aspect ratios within 5% of each other */

  function ratio(img) {
    var w = +img.getAttribute('width'), h = +img.getAttribute('height');
    return w && h ? w / h : 0;
  }

  function enhance(root) {
    var before = root.querySelector('.gj-ba-before img');
    var after = root.querySelector('.gj-ba-after img');
    if (!before || !after) return;
    var rb = ratio(before), ra = ratio(after);
    if (!rb || !ra || Math.abs(rb - ra) / rb > SAME_SHAPE) return;

    var stage = document.createElement('div');
    stage.className = 'gj-ba-stage';
    stage.style.setProperty('--ar', String(rb));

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

    var touched = false;   /* any reader input ends the hint sweep for good */
    function set(v) {
      v = Math.max(0, Math.min(100, v));
      range.value = String(Math.round(v));
      stage.style.setProperty('--pos', v + '%');
    }
    set(50);
    /* Only a change of value ends the sweep; Tab or Shift passing through does not. */
    range.addEventListener('input', function () { touched = true; set(+range.value); });

    /* The ring on the frame, without relying on :has(): on keyboard focus, and
       on the first key after a mouse put focus there. */
    range.addEventListener('focus', function () {
      var kb = true;
      try { kb = range.matches(':focus-visible'); } catch (err) {}
      stage.classList.toggle('is-focus', kb);
    });
    range.addEventListener('keydown', function () { stage.classList.add('is-focus'); });
    range.addEventListener('blur', function () { stage.classList.remove('is-focus'); });

    function fromEvent(e) {
      var r = stage.getBoundingClientRect();
      set(((e.clientX - r.left) / r.width) * 100);
    }
    /* Mouse and pen move the handle at once. A finger only once it moves
       sideways: a vertical swipe over the photo is the reader scrolling, and
       must not move the comparison. */
    var dragging = false, start = null;
    stage.addEventListener('pointerdown', function (e) {
      if (e.button !== undefined && e.button !== 0) return;
      if (e.pointerType === 'touch') { start = { x: e.clientX, y: e.clientY, id: e.pointerId }; return; }
      touched = true; dragging = true;
      e.preventDefault();   /* else the press's default moves focus back to the page */
      try { stage.setPointerCapture(e.pointerId); } catch (err) {}
      fromEvent(e);
      range.focus({ preventScroll: true });
    });
    stage.addEventListener('pointermove', function (e) {
      if (!dragging && start && e.pointerId === start.id) {
        var dx = Math.abs(e.clientX - start.x), dy = Math.abs(e.clientY - start.y);
        if (dy > dx && dy > 8) { start = null; return; }            /* a scroll */
        if (dx > 8 && dx > dy) {
          touched = true; dragging = true; start = null;
          try { stage.setPointerCapture(e.pointerId); } catch (err) {}
        }
      }
      if (dragging) fromEvent(e);
    });
    /* A finger lifted where it landed is a tap: the handle goes there. */
    stage.addEventListener('pointerup', function (e) {
      if (start && e.pointerId === start.id) { touched = true; fromEvent(e); }
    });
    ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(function (t) {
      stage.addEventListener(t, function () { dragging = false; start = null; });
    });

    /* One small sweep the first time the pair comes into view, so a reader can
       see it moves. Never under reduced motion; ended by any input. */
    if (!reduce && 'IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (es) {
        if (!es[0].isIntersecting) return;
        io.disconnect();
        var t0 = null;
        function step(ts) {
          if (touched) return;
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
