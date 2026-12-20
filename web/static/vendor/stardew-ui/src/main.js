import './styles/tokens.css';
import './styles/nine-slice.css';
import './styles/components.css';
import './styles/themes.css';
import './styles/motion.css';
import './styles/print.css';
import './styles/showcase.css';

import {
  createCozyWoodSound,
  createRetroBlipSound,
  initSdvButtons,
  initSdvModals,
  initSdvTabs,
  initSdvTooltip,
  openSdvModal,
  playSdvSound,
  setSdvScale,
  setSdvSoundHandler,
  showSdvToast,
  updateSdvBar,
} from './components/stardew-ui.js';

/**
 * Crisp 10x10 inline pixel-art item SVG helper (zero anti-aliasing, 100% original).
 */
function pixelSvg(rows, palette) {
  const rects = [];
  rows.forEach((row, y) => {
    [...row].forEach((ch, x) => {
      if (ch !== '.' && palette[ch]) {
        rects.push(`<rect x="${x}" y="${y}" width="1" height="1" fill="${palette[ch]}"/>`);
      }
    });
  });
  return `<svg class="sdv-slot__icon" viewBox="0 0 ${rows[0].length} ${rows.length}" shape-rendering="crispEdges" aria-hidden="true">${rects.join('')}</svg>`;
}

const ICONS = {
  strawberry: pixelSvg(
    [
      '...GOGG...',
      '..GGOGGG..',
      '..ORRRRO..',
      '.ORhRRyRO.',
      '.ORRyrRRO.',
      '.ORyRRrRO.',
      '..ORrRRO..',
      '..ORyrRO..',
      '...ORRO...',
      '....OO....',
    ],
    { O: '#44121C', G: '#48B221', R: '#D43200', r: '#FF303A', h: '#FF8066', y: '#FFE5BA' }
  ),
  pumpkin: pixelSvg(
    [
      '....OG....',
      '...OGG....',
      '..OOOOOO..',
      '.OOBGGbOO.',
      'OOBBGGbBOO',
      'OOBBGGbBOO',
      'OOBBGGbBOO',
      '.OOBmmbOO.',
      '..OOOOOO..',
      '..........',
    ],
    { O: '#44121C', G: '#528B2E', B: '#FA9305', b: '#DC7B05', m: '#B14E05' }
  ),
  wateringCan: pixelSvg(
    [
      '....OOOO..',
      '...O....O.',
      '.OO.OOOOO.',
      'OWOOBBBBOO',
      '.OOBhBBBOO',
      '..OBBBBBOO',
      '..OBBmmBOO',
      '..OOOOOOO.',
      '..........',
      '..........',
    ],
    { O: '#44121C', W: '#63A8FF', B: '#4877BA', h: '#CFE8FF', m: '#305288' }
  ),
  honey: pixelSvg(
    [
      '...OOOO...',
      '..OHHHHO..',
      '...OOOO...',
      '..OGGGGO..',
      '.OGhGGgGO.',
      '.OGGGGgGO.',
      '.OGGgggGO.',
      '.OGggggGO.',
      '..OOOOOO..',
      '..........',
    ],
    { O: '#44121C', H: '#FFF0BA', G: '#F7BA00', h: '#FFE5BA', g: '#DC7B05' }
  ),
  seeds: pixelSvg(
    [
      '..OOOOOO..',
      '.OPPPPPPO.',
      '.OPGGGGPO.',
      '.OPGyyGPO.',
      '.OPGyyGPO.',
      '.OPGGGGPO.',
      '.OPPPPPPO.',
      '.OPmmmmPO.',
      '..OOOOOO..',
      '..........',
    ],
    { O: '#44121C', P: '#FFE4B3', G: '#528B2E', y: '#F7BA00', m: '#D68F54' }
  ),
  fish: pixelSvg(
    [
      '..........',
      '....OOOO..',
      '..OOBBBBO.',
      '.OBhBBwBO.',
      'OOBBBBBBOO',
      'OBOBBBmBO.',
      'O.OOBmmO..',
      '....OOOO..',
      '..........',
      '..........',
    ],
    { O: '#44121C', B: '#4877BA', h: '#63A8FF', w: '#FFF0BA', m: '#2D4F85' }
  ),
  wood: pixelSvg(
    [
      '..........',
      '..OOOOOO..',
      '.OLMMMMMO.',
      'OLPMMMMMMO',
      'OLPMMMMMMO',
      '.OLDDDDDO.',
      '..OOOOOO..',
      '..........',
      '..........',
      '..........',
    ],
    { O: '#44121C', L: '#DC7B05', P: '#FFD284', M: '#B14E05', D: '#853605' }
  ),
  starfruit: pixelSvg(
    [
      '....OO....',
      '...OGGO...',
      '.OOGhGGOO.',
      'OGGhGGGGBO',
      '.OGGGGGBO.',
      '..OGGGBO..',
      '.OGGBOGBO.',
      '.OGBO.OBO.',
      '..OO...OO.',
      '..........',
    ],
    { O: '#44121C', G: '#F7BA00', h: '#FFF0BA', B: '#FA9305' }
  ),
};

const INVENTORY_ITEMS = [
  {
    id: 'watering-can',
    name: 'Bình Tưới Đồng',
    category: 'Công cụ',
    desc: 'Tưới cùng lúc 3 ô đất thẳng hàng. Chứa đủ nước cho 40 lượt tưới.',
    price: '',
    count: '',
    icon: ICONS.wateringCan,
  },
  {
    id: 'strawberry',
    name: 'Dâu Tây Mùa Xuân',
    category: 'Trái cây • Phẩm chất Vàng',
    desc: 'Ngọt thanh mọng nước, thu hoạch được nhiều lần trong suốt Mùa Xuân.',
    price: '180g',
    count: '24',
    quality: true,
    icon: ICONS.strawberry,
  },
  {
    id: 'pumpkin',
    name: 'Bí Ngô Hoàng Kim',
    category: 'Rau củ • Mùa Thu',
    desc: 'Giống bí quý được thương lái ưa chuộng. Có thể nấu súp hoặc ủ nước ép.',
    price: '320g',
    count: '6',
    icon: ICONS.pumpkin,
  },
  {
    id: 'honey',
    name: 'Mật Ong Hoa Rừng',
    category: 'Thủ công mỹ nghệ',
    desc: 'Mật ong nguyên chất thơm dịu, khôi phục nhanh năng lượng khi làm đồng.',
    price: '200g',
    count: '12',
    quality: true,
    icon: ICONS.honey,
  },
  {
    id: 'seeds',
    name: 'Gói Hạt Giống Dâu',
    category: 'Hạt giống',
    desc: 'Gieo trồng vào Mùa Xuân. Mất 8 ngày để trưởng thành và ra quả.',
    price: '100g',
    count: '35',
    icon: ICONS.seeds,
  },
  {
    id: 'fish',
    name: 'Cá Chép Hồ Sương',
    category: 'Thủy sản',
    desc: 'Loài cá phổ biến ở hồ núi, dễ câu ngay cả với cần câu tre.',
    price: '75g',
    count: '9',
    icon: ICONS.fish,
  },
  {
    id: 'wood',
    name: 'Gỗ Sồi Chắc',
    category: 'Tài nguyên',
    desc: 'Vật liệu bền bỉ để đóng khung bảng gỗ, chuồng trại và rương chứa đồ.',
    price: '4g',
    count: '99',
    icon: ICONS.wood,
  },
  {
    id: 'starfruit',
    name: 'Khế Sao Huyền Thoại',
    category: 'Trái cây quý (Chưa mở khóa)',
    desc: 'Cần Nông trại cấp 5 để mở khóa công thức ươm hạt Khế Sao.',
    price: '750g',
    count: '',
    locked: true,
    icon: ICONS.starfruit,
  },
  // 4 empty slots to complete a crisp 12-slot row
  null,
  null,
  null,
  null,
];

function renderInventoryGrid() {
  const grid = document.getElementById('inventory-grid');
  const statusEl = document.getElementById('slot-status');
  if (!grid) return;

  grid.innerHTML = '';
  INVENTORY_ITEMS.forEach((item, idx) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'sdv-9slice sdv-frame-slot sdv-slot sdv-slot--interactive';
    if (idx === 1) btn.classList.add('is-selected');

    if (item) {
      if (item.locked) btn.classList.add('sdv-slot--locked');
      btn.setAttribute('aria-label', `${item.name}${item.count ? ` (${item.count})` : ''}`);
      btn.dataset.tooltipName = item.name;
      btn.dataset.tooltipCategory = item.category;
      btn.dataset.tooltipDesc = item.desc;
      if (item.price) btn.dataset.tooltipPrice = item.price;
      btn.innerHTML = `
        ${item.icon}
        ${item.quality ? '<span class="sdv-icon sdv-icon--star sdv-slot__quality" aria-hidden="true"></span>' : ''}
        ${item.count ? `<span class="sdv-slot__count">${item.count}</span>` : ''}
      `;
    } else {
      btn.setAttribute('aria-label', `Ô túi trống ${idx + 1}`);
      btn.dataset.tooltipName = `Ô trống #${idx + 1}`;
      btn.dataset.tooltipCategory = 'Túi đồ nông trại';
      btn.dataset.tooltipDesc = 'Bấm để chọn vị trí lưu vật phẩm mới.';
    }

    btn.addEventListener('click', () => {
      grid.querySelectorAll('.sdv-slot').forEach((s) => s.classList.remove('is-selected'));
      btn.classList.add('is-selected');
      playSdvSound('select');
      if (statusEl) {
        statusEl.textContent = item
          ? `Đang chọn: ${item.name}${item.count ? ` (x${item.count})` : ''}${item.locked ? ' — Trạng thái chưa mở khóa' : ''}`
          : `Đang chọn: Ô trống #${idx + 1}`;
      }
    });

    grid.appendChild(btn);
  });
}

function initShowcaseInteractions() {
  // 1. Scale switcher (2x / 3x / 4x integer scale verification)
  const scaleBtns = document.querySelectorAll('[data-set-scale]');
  scaleBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      const sc = btn.dataset.setScale;
      setSdvScale(sc);
      scaleBtns.forEach((b) => {
        const active = b === btn;
        b.classList.toggle('sdv-frame-btn-amber', active);
        b.classList.toggle('sdv-frame-btn', !active);
        b.setAttribute('aria-pressed', String(active));
      });
    });
  });

  // 2. Sound hook toggle (defaults to v2.0 Cozy Wood & Paper SFX)
  const soundToggle = document.getElementById('sound-toggle');
  const soundIcon = document.getElementById('sound-toggle-icon');
  const soundLabel = document.getElementById('sound-toggle-label');
  const presetLabel = document.getElementById('audio-preset-label');
  const presetSwitchBtn = document.getElementById('btn-switch-audio-preset');
  const toastEl = document.getElementById('sdv-toast');

  const cozySound = createCozyWoodSound();
  const retroSound = createRetroBlipSound();
  let useCozyPreset = true;
  let soundOn = false;

  const syncAudioHandler = () => {
    setSdvSoundHandler(soundOn ? (useCozyPreset ? cozySound : retroSound) : null);
  };

  if (soundToggle) {
    soundToggle.addEventListener('click', () => {
      soundOn = !soundOn;
      syncAudioHandler();
      soundToggle.classList.toggle('sdv-frame-btn-amber', soundOn);
      soundToggle.classList.toggle('sdv-frame-btn', !soundOn);
      soundToggle.setAttribute('aria-pressed', String(soundOn));
      if (soundIcon) {
        soundIcon.classList.toggle('sdv-icon--sound-wave', soundOn);
        soundIcon.classList.toggle('sdv-icon--sound-off', !soundOn);
      }
      if (soundLabel) {
        soundLabel.textContent = soundOn
          ? useCozyPreset
            ? 'Âm gỗ: BẬT'
            : 'Chiptune: BẬT'
          : 'Âm gỗ: TẮT';
      }
      if (soundOn) playSdvSound('select');
      showSdvToast(toastEl, soundOn ? 'Đã bật hiệu ứng âm thanh Cozy Wood & Paper!' : 'Đã tắt âm thanh');
    });
  }

  presetSwitchBtn?.addEventListener('click', () => {
    useCozyPreset = !useCozyPreset;
    syncAudioHandler();
    if (presetLabel) {
      presetLabel.textContent = useCozyPreset
        ? 'Cozy Wood & Paper (khuyên dùng)'
        : 'Retro Chiptune Blip (v0.1.0)';
    }
    presetSwitchBtn.textContent = useCozyPreset
      ? 'Đổi sang Retro Chiptune Blip'
      : 'Đổi sang Cozy Wood & Paper';
    if (soundLabel && soundOn) {
      soundLabel.textContent = useCozyPreset ? 'Âm gỗ: BẬT' : 'Chiptune: BẬT';
    }
    if (soundOn) playSdvSound('select');
    showSdvToast(toastEl, `Đã chuyển preset sang ${useCozyPreset ? 'Cozy Wood' : 'Retro Blip'}`);
  });

  // 2b. Theme backdrop switcher (day / dusk / night from themes.css)
  const themeBtns = document.querySelectorAll('[data-set-theme]');
  themeBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      const next = btn.dataset.setTheme || 'dusk';
      document.documentElement.setAttribute('data-sdv-theme', next);
      themeBtns.forEach((b) => {
        const active = b === btn;
        b.classList.toggle('sdv-frame-btn-amber', active);
        b.classList.toggle('sdv-frame-btn', !active);
        b.setAttribute('aria-pressed', String(active));
      });
    });
  });

  // 2c. v2.0 Toast, Programmatic Modal & SFX buttons
  document.getElementById('btn-demo-toast')?.addEventListener('click', () => {
    showSdvToast(toastEl, '★ RPG Toast căn giữa sắc nét — tự ẩn sau 2.6 giây!');
  });

  document.getElementById('btn-demo-prog-modal')?.addEventListener('click', (e) => {
    openSdvModal(document.getElementById('letter-modal'), e.currentTarget);
  });

  document.querySelectorAll('[data-sfx-test]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const ev = btn.dataset.sfxTest;
      if (!soundOn) {
        showSdvToast(toastEl, 'Hãy bấm nút "Âm gỗ: TẮT" ở trên để bật âm thanh trước nhé!');
        return;
      }
      playSdvSound(ev);
    });
  });

  document.getElementById('btn-demo-print')?.addEventListener('click', () => {
    window.print();
  });

  // 3. Energy & XP interactive bars
  let energy = 82;
  const energyVert = document.getElementById('energy-vertical-fill');
  const energyVertVal = document.getElementById('energy-vertical-val');
  const energyHoriz = document.getElementById('energy-horiz-fill');
  const energyHorizVal = document.getElementById('energy-horiz-val');

  const syncEnergy = () => {
    if (energyVert) updateSdvBar(energyVert, energy, { vertical: true });
    if (energyHoriz) updateSdvBar(energyHoriz, energy, { vertical: false });
    if (energyVertVal) energyVertVal.textContent = `${energy}%`;
    if (energyHorizVal) energyHorizVal.textContent = `${energy} / 100`;
  };
  syncEnergy();

  document.getElementById('btn-work')?.addEventListener('click', () => {
    energy = Math.max(0, energy - 18);
    syncEnergy();
  });
  document.getElementById('btn-eat')?.addEventListener('click', () => {
    energy = Math.min(100, energy + 25);
    syncEnergy();
  });

  // 4. Interactive Dialogue Box choices
  const dialogText = document.getElementById('dialog-text');
  const goldVal = document.getElementById('hud-gold');
  let gold = 1450;

  document.querySelectorAll('[data-dialog-action]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const act = btn.dataset.dialogAction;
      if (act === 'buy') {
        if (gold >= 100) {
          gold -= 100;
          if (goldVal) goldVal.textContent = `${gold.toLocaleString('vi-VN')}g`;
          dialogText.textContent =
            'Cảm ơn bạn! Đã giao 1 gói Hạt Giống Dâu Tây (-100g). Nhớ tưới nước mỗi sáng nhé!';
        } else {
          dialogText.textContent = 'Ôi, túi tiền không đủ 100g rồi! Hãy bán thêm nông sản đã nhé.';
        }
      } else if (act === 'quest') {
        dialogText.textContent =
          'Bí quyết giữ viền 9-slice sắc nét: dùng tỷ lệ nguyên 2x/3x/4x và image-rendering: pixelated!';
      } else {
        dialogText.textContent =
          'Chào mừng đến gian hàng Hạt Giống Mùa Xuân! Bạn muốn mua Dâu Tây (100g) hay nghe mẹo làm vườn?';
      }
    });
  });

  // 5. Farm form live preview
  const farmInput = document.getElementById('farm-name');
  const seasonSelect = document.getElementById('farm-season');
  const summaryEl = document.getElementById('form-summary');
  const syncForm = () => {
    if (!summaryEl) return;
    const fname = farmInput?.value.trim() || 'Thung Lũng Hoàng Hôn';
    const season = seasonSelect?.value || 'Mùa Xuân';
    summaryEl.textContent = `Nông trại "${fname}" — Đang gieo trồng vụ ${season}.`;
  };
  farmInput?.addEventListener('input', syncForm);
  seasonSelect?.addEventListener('change', syncForm);
  syncForm();

  // 6. Demo Close X button on main dashboard panel (toast feedback instead of hiding forever)
  document.getElementById('demo-close-btn')?.addEventListener('click', () => {
    const slotStatus = document.getElementById('slot-status');
    if (slotStatus) {
      slotStatus.textContent = 'Đã bấm nút Đóng (X) gắn ngoài khung — đúng vị trí gutter theo DESIGN.md!';
    }
  });
}

// Boot everything cleanly
initSdvTabs();
initSdvButtons();
initSdvModals();
initSdvTooltip(document.getElementById('sdv-tooltip'));
renderInventoryGrid();
initShowcaseInteractions();
