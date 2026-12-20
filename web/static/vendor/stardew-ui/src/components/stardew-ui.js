/**
 * Stardew-Inspired Pixel UI Framework — Lightweight JS Enhancers
 * Zero external dependencies. Safe for Vanilla HTML/JS or any bundler (Vite).
 */

let soundHandler = null;

/**
 * Register a sound callback triggered by interactive UI events:
 * ('click' | 'tab' | 'hover' | 'open' | 'close' | 'select')
 */
export function setSdvSoundHandler(fn) {
  soundHandler = typeof fn === 'function' ? fn : null;
}

export function playSdvSound(eventName) {
  if (soundHandler) soundHandler(eventName);
}

/**
 * Optional built-in retro chiptune Web Audio blip handler for demos.
 */
export function createRetroBlipSound() {
  let ctx = null;
  const tones = {
    click: [520, 0.045, 'square'],
    tab: [660, 0.055, 'triangle'],
    select: [740, 0.05, 'square'],
    open: [440, 0.08, 'triangle'],
    close: [320, 0.06, 'square'],
  };
  return (name) => {
    const spec = tones[name];
    if (!spec) return;
    try {
      ctx = ctx || new (window.AudioContext || window.webkitAudioContext)();
      if (ctx.state === 'suspended') void ctx.resume();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = spec[2];
      osc.frequency.value = spec[0];
      gain.gain.setValueAtTime(0.06, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + spec[1]);
      osc.connect(gain).connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + spec[1]);
    } catch {
      // Ignore blocked autoplay audio context errors
    }
  };
}

/**
 * Cozy Stardew-inspired wooden tap, parchment page rustle & warm chime SFX preset.
 * Recommended default over createRetroBlipSound() for comfortable long reading sessions.
 */
export function createCozyWoodSound() {
  let ctx = null;
  let noiseBuf = null;

  const ensureCtx = () => {
    ctx = ctx || new (window.AudioContext || window.webkitAudioContext)();
    if (ctx.state === 'suspended') void ctx.resume();
    if (!noiseBuf) {
      const len = Math.floor(ctx.sampleRate * 0.09);
      noiseBuf = ctx.createBuffer(1, len, ctx.sampleRate);
      const data = noiseBuf.getChannelData(0);
      for (let i = 0; i < len; i++) data[i] = Math.random() * 2 - 1;
    }
    return ctx;
  };

  const playTone = (ac, freqStart, freqEnd, dur, vol, type = 'triangle', delay = 0) => {
    const t = ac.currentTime + delay;
    const osc = ac.createOscillator();
    const g = ac.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freqStart, t);
    if (freqEnd !== freqStart) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(40, freqEnd), t + dur);
    }
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(vol, t + 0.006);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    osc.connect(g).connect(ac.destination);
    osc.start(t);
    osc.stop(t + dur + 0.01);
  };

  const playPaper = (ac, dur, vol, centerHz = 1650) => {
    const t = ac.currentTime;
    const src = ac.createBufferSource();
    src.buffer = noiseBuf;
    const filter = ac.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.value = centerHz;
    filter.Q.value = 1.4;
    const g = ac.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(vol, t + 0.008);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    src.connect(filter).connect(g).connect(ac.destination);
    src.start(t);
    src.stop(t + dur + 0.01);
  };

  return (name) => {
    if (!name || name === 'none') return;
    try {
      const ac = ensureCtx();
      switch (name) {
        case 'click':
          playTone(ac, 360, 190, 0.055, 0.11, 'triangle');
          playPaper(ac, 0.03, 0.025, 2200);
          break;
        case 'tab':
          playPaper(ac, 0.065, 0.045, 1800);
          playTone(ac, 440, 560, 0.05, 0.065, 'sine', 0.01);
          break;
        case 'select':
          playTone(ac, 523.25, 659.25, 0.075, 0.08, 'triangle');
          break;
        case 'open':
          playPaper(ac, 0.075, 0.05, 1500);
          playTone(ac, 392, 523.25, 0.09, 0.075, 'sine', 0.015);
          break;
        case 'close':
          playTone(ac, 392, 261.63, 0.07, 0.07, 'triangle');
          break;
        case 'reveal':
          playTone(ac, 523.25, 523.25, 0.14, 0.08, 'triangle', 0);
          playTone(ac, 659.25, 659.25, 0.16, 0.075, 'triangle', 0.07);
          playTone(ac, 783.99, 783.99, 0.22, 0.07, 'sine', 0.14);
          break;
        default:
          playTone(ac, 340, 220, 0.045, 0.08, 'triangle');
      }
    } catch {
      // Ignore blocked autoplay audio context errors
    }
  };
}

/**
 * Set integer pixel scale (2, 3, or 4) on a root element.
 */
export function setSdvScale(scale, root = document.documentElement) {
  const valid = [2, 3, 4].includes(Number(scale)) ? String(scale) : '3';
  root.setAttribute('data-sdv-scale', valid);
}

/**
 * Wire accessible WoodTabs ([data-sdv-tabs]).
 */
export function initSdvTabs(root = document) {
  root.querySelectorAll('[data-sdv-tabs]').forEach((group) => {
    const tabList = group.querySelector('[role="tablist"]');
    const tabs = [...group.querySelectorAll('[role="tab"]')];
    const panels = [...group.querySelectorAll('[role="tabpanel"]')];

    const syncScrollHint = () => {
      if (!tabList) return;
      const canScrollRight = tabList.scrollWidth - tabList.clientWidth - tabList.scrollLeft > 4;
      group.classList.toggle('has-scroll-right', canScrollRight);
    };

    const centerTab = (targetTab) => {
      if (!tabList || tabList.scrollWidth <= tabList.clientWidth + 2) return;
      const targetLeft = targetTab.offsetLeft + targetTab.offsetWidth / 2 - tabList.clientWidth / 2;
      const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
      tabList.scrollTo({ left: Math.max(0, targetLeft), behavior: reduced ? 'auto' : 'smooth' });
      window.setTimeout(syncScrollHint, 280);
    };

    if (tabList) {
      tabList.addEventListener('scroll', syncScrollHint, { passive: true });
      window.addEventListener('resize', syncScrollHint, { passive: true });
      window.requestAnimationFrame(syncScrollHint);
    }

    const activate = (targetTab, shouldFocus = false) => {
      tabs.forEach((tab) => {
        const active = tab === targetTab;
        tab.setAttribute('aria-selected', String(active));
        tab.tabIndex = active ? 0 : -1;
      });
      const targetId = targetTab.getAttribute('aria-controls');
      panels.forEach((panel) => {
        panel.hidden = panel.id !== targetId;
      });
      centerTab(targetTab);
      if (shouldFocus) targetTab.focus();
    };

    tabs.forEach((tab, idx) => {
      tab.addEventListener('click', () => {
        activate(tab);
        playSdvSound('tab');
      });
      tab.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
          e.preventDefault();
          const dir = e.key === 'ArrowRight' ? 1 : -1;
          const next = tabs[(idx + dir + tabs.length) % tabs.length];
          activate(next, true);
          playSdvSound('tab');
        }
      });
    });
  });
}

/**
 * Wire sound hooks onto all .sdv-btn buttons (respects data-sdv-sound="click").
 */
export function initSdvButtons(root = document) {
  root.addEventListener('click', (e) => {
    const btn = e.target.closest('.sdv-btn:not(:disabled), .sdv-close-btn, .sdv-dialog__choice');
    if (!btn) return;
    const ev = btn.dataset.sdvSound || (btn.classList.contains('sdv-close-btn') ? 'close' : 'click');
    playSdvSound(ev);
  });
}

/**
 * Wire floating pixel tooltip for any element with [data-tooltip-name].
 */
export function initSdvTooltip(tooltipEl, root = document) {
  if (!tooltipEl) return;
  const nameEl = tooltipEl.querySelector('[data-tt-name]');
  const catEl = tooltipEl.querySelector('[data-tt-category]');
  const descEl = tooltipEl.querySelector('[data-tt-desc]');
  const priceEl = tooltipEl.querySelector('[data-tt-price]');
  const metaWrap = tooltipEl.querySelector('[data-tt-meta]');

  const position = (clientX, clientY) => {
    const pad = 16;
    const rect = tooltipEl.getBoundingClientRect();
    let x = clientX + pad;
    let y = clientY + pad;
    if (x + rect.width > window.innerWidth - 8) x = clientX - rect.width - pad;
    if (y + rect.height > window.innerHeight - 8) y = clientY - rect.height - pad;
    tooltipEl.style.left = `${Math.max(8, Math.round(x))}px`;
    tooltipEl.style.top = `${Math.max(8, Math.round(y))}px`;
  };

  const show = (target, cx, cy) => {
    nameEl.textContent = target.dataset.tooltipName || '';
    catEl.textContent = target.dataset.tooltipCategory || '';
    descEl.textContent = target.dataset.tooltipDesc || '';
    if (target.dataset.tooltipPrice) {
      priceEl.textContent = target.dataset.tooltipPrice;
      metaWrap.hidden = false;
    } else {
      metaWrap.hidden = true;
    }
    tooltipEl.hidden = false;
    position(cx, cy);
  };

  const hide = () => {
    tooltipEl.hidden = true;
  };

  root.addEventListener('pointerover', (e) => {
    const target = e.target.closest('[data-tooltip-name]');
    if (target) show(target, e.clientX, e.clientY);
  });
  root.addEventListener('pointermove', (e) => {
    if (!tooltipEl.hidden) position(e.clientX, e.clientY);
  });
  root.addEventListener('pointerout', (e) => {
    if (e.target.closest('[data-tooltip-name]')) hide();
  });
  root.addEventListener('focusin', (e) => {
    const target = e.target.closest('[data-tooltip-name]');
    if (!target) return;
    const r = target.getBoundingClientRect();
    show(target, r.right, r.top);
  });
  root.addEventListener('focusout', (e) => {
    if (e.target.closest('[data-tooltip-name]')) hide();
  });
}

let activeModalRef = null;
const modalReturnFocus = new WeakMap();

/**
 * Programmatically open any .sdv-modal-backdrop so Close X, backdrop click & Escape always work.
 */
export function openSdvModal(modal, trigger = document.activeElement) {
  if (!modal) return;
  if (trigger && typeof trigger.focus === 'function') {
    modalReturnFocus.set(modal, trigger);
  }
  activeModalRef = modal;
  modal.hidden = false;
  playSdvSound('open');
  const focusable = modal.querySelector('button, [href], input, select, [tabindex="0"]');
  if (focusable) focusable.focus();
}

/**
 * Programmatically close a .sdv-modal-backdrop (or the currently active modal if omitted).
 */
export function closeSdvModal(modal = activeModalRef) {
  const target = modal || document.querySelector('.sdv-modal-backdrop:not([hidden])');
  if (!target) return;
  target.hidden = true;
  if (activeModalRef === target) activeModalRef = null;
  playSdvSound('close');
  const returnEl = modalReturnFocus.get(target);
  if (returnEl && document.contains(returnEl)) {
    returnEl.focus();
  }
}

/**
 * Wire accessible LetterModal ([data-sdv-modal-open="id"] / [data-sdv-modal-close]).
 * Works reliably for both declarative triggers and programmatically opened modals.
 */
export function initSdvModals(root = document) {
  root.addEventListener('click', (e) => {
    const openBtn = e.target.closest('[data-sdv-modal-open]');
    if (openBtn) {
      const modal = document.getElementById(openBtn.dataset.sdvModalOpen);
      if (modal) openSdvModal(modal, openBtn);
      return;
    }
    const closeBtn = e.target.closest('[data-sdv-modal-close]');
    if (closeBtn) {
      const parentModal = closeBtn.closest('.sdv-modal-backdrop') || activeModalRef;
      closeSdvModal(parentModal);
      return;
    }
    if (e.target.classList?.contains('sdv-modal-backdrop') && !e.target.hidden) {
      closeSdvModal(e.target);
    }
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      const openModal = activeModalRef && !activeModalRef.hidden
        ? activeModalRef
        : document.querySelector('.sdv-modal-backdrop:not([hidden])');
      if (openModal) closeSdvModal(openModal);
    }
  });
}

const toastTimers = new WeakMap();

/**
 * Display a crisp centered RPG toast (.sdv-toast) and auto-hide cleanly.
 */
export function showSdvToast(toastEl, message, durationMs = 2600) {
  if (!toastEl) return;
  toastEl.textContent = message;
  toastEl.hidden = false;
  const prev = toastTimers.get(toastEl);
  if (prev) window.clearTimeout(prev);
  toastTimers.set(
    toastEl,
    window.setTimeout(() => {
      toastEl.hidden = true;
    }, durationMs)
  );
}

/**
 * Update a horizontal or vertical ProgressBar / EnergyBar (0..100).
 */
export function updateSdvBar(fillEl, pct, { vertical = false } = {}) {
  const clamped = Math.max(0, Math.min(100, Math.round(pct)));
  fillEl.dataset.empty = String(clamped === 0);
  if (vertical) {
    fillEl.style.height = `${clamped}%`;
  } else {
    fillEl.style.width = `${clamped}%`;
  }
  fillEl.classList.remove('sdv-bar-fill--green', 'sdv-bar-fill--gold', 'sdv-bar-fill--red');
  if (clamped <= 25) {
    fillEl.classList.add('sdv-bar-fill--red');
  } else if (clamped <= 55) {
    fillEl.classList.add('sdv-bar-fill--gold');
  } else {
    fillEl.classList.add('sdv-bar-fill--green');
  }
}
