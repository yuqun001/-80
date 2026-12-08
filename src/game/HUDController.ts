import { GameEngine } from './GameEngine';
import { HudSnapshot, LOOT_TABLE, WEAPONS, WeaponId } from './types';

const WEAPON_SVGS: Record<WeaponId, string> = {
  single: `<svg viewBox="0 0 96 28" fill="none" xmlns="http://www.w3.org/2000/svg">
    <path d="M4 22L22 15L38 14L40 18L28 20L10 25Z" fill="#9a5c2e" stroke="#14110f" stroke-width="1.4"/>
    <rect x="34" y="10" width="56" height="4.5" rx="1" fill="#d0d6dc" stroke="#14110f" stroke-width="1.3"/>
    <rect x="36" y="14" width="22" height="4" rx="1" fill="#824c24"/>
    <rect x="86" y="7" width="3" height="3" fill="#f5cf73"/>
  </svg>`,
  double: `<svg viewBox="0 0 96 28" fill="none" xmlns="http://www.w3.org/2000/svg">
    <path d="M4 23L23 15L39 14L41 19L27 21L9 26Z" fill="#a8622f" stroke="#14110f" stroke-width="1.4"/>
    <rect x="34" y="8" width="56" height="3.8" rx="1" fill="#d7dde3" stroke="#14110f" stroke-width="1.2"/>
    <rect x="34" y="12.2" width="56" height="3.8" rx="1" fill="#aeb6bf" stroke="#14110f" stroke-width="1.2"/>
    <rect x="37" y="15.5" width="24" height="4.2" rx="1" fill="#854a22"/>
    <rect x="86" y="5.5" width="3" height="3" fill="#f5cf73"/>
  </svg>`,
  rifle56: `<svg viewBox="0 0 96 28" fill="none" xmlns="http://www.w3.org/2000/svg">
    <path d="M3 22L21 15L34 15L36 20L18 22L6 25Z" fill="#9c5928" stroke="#14110f" stroke-width="1.4"/>
    <rect x="30" y="9" width="28" height="7" rx="1" fill="#4f565e" stroke="#14110f" stroke-width="1.3"/>
    <rect x="57" y="10.5" width="36" height="3.5" rx="1" fill="#cfd6de" stroke="#14110f" stroke-width="1.2"/>
    <path d="M45 16L52 16L55 25L47 25Z" fill="#3b4046" stroke="#14110f" stroke-width="1.2"/>
    <rect x="56" y="14" width="22" height="2.4" fill="#d4a64a"/>
    <rect x="88" y="6.5" width="2.8" height="4" fill="#f5cf73"/>
  </svg>`,
};

export class HUDController {
  private engine: GameEngine;

  // Screens & Modals
  private titleScreen = document.getElementById('title-screen')!;
  private hud = document.getElementById('hud')!;
  private storyOverlay = document.getElementById('story-overlay')!;
  private storyChapter = document.getElementById('story-chapter')!;
  private storyPortrait = document.getElementById('story-portrait') as HTMLImageElement;
  private storySpeaker = document.getElementById('story-speaker')!;
  private storyRole = document.getElementById('story-role')!;
  private storyText = document.getElementById('story-text')!;
  private storyChoices = document.getElementById('story-choices')!;
  private storyNextHint = document.getElementById('story-next-hint')!;
  private shopModal = document.getElementById('shop-modal')!;
  private pauseModal = document.getElementById('pause-modal')!;
  private wastedModal = document.getElementById('wasted-modal')!;
  private victoryModal = document.getElementById('victory-modal')!;

  // HUD Elements
  private zoneText = document.getElementById('zone-text')!;
  private missionAct = document.getElementById('mission-act')!;
  private missionTitle = document.getElementById('mission-title')!;
  private missionDesc = document.getElementById('mission-desc')!;
  private missionProgressFill = document.getElementById('mission-progress-fill');
  private hudCash = document.getElementById('hud-cash')!;
  private hudWeaponSvg = document.getElementById('hud-weapon-svg')!;
  private hudWeaponName = document.getElementById('hud-weapon-name')!;
  private hudAmmo = document.getElementById('hud-ammo')!;
  private hudStars = document.getElementById('hud-stars')!;
  private barHp = document.getElementById('bar-hp')!;
  private barWarmth = document.getElementById('bar-warmth')!;
  private barStamina = document.getElementById('bar-stamina')!;
  private hudStance = document.getElementById('hud-stance')!;
  private hudWeather = document.getElementById('hud-weather')!;
  private hudBag = document.getElementById('hud-bag')!;
  private hudFood = document.getElementById('hud-food')!;
  private scopeOverlay = document.getElementById('scope-overlay')!;
  private scopeZoomEl = document.getElementById('scope-zoom')!;
  private scopeRangeEl = document.getElementById('scope-range')!;
  private scopeBreathEl = document.getElementById('scope-breath')!;
  private crosshair = document.getElementById('crosshair')!;
  private hitMarker = document.getElementById('hit-marker')!;
  private interactPrompt = document.getElementById('interact-prompt')!;
  private pointerHint = document.getElementById('pointer-hint')!;
  private vehicleHud = document.getElementById('vehicle-hud')!;
  private vehicleName = document.getElementById('vehicle-name')!;
  private vehicleSpeed = document.getElementById('vehicle-speed')!;
  private vehicleCargo = document.getElementById('vehicle-cargo')!;
  private dogStatusText = document.getElementById('dog-status-text')!;

  // Banners & Subtitles
  private bigBanner = document.getElementById('big-banner')!;
  private bigBannerTitle = document.getElementById('big-banner-title')!;
  private bigBannerSub = document.getElementById('big-banner-sub')!;
  private subtitleBox = document.getElementById('subtitle-box')!;
  private subtitleAvatar = document.getElementById('subtitle-avatar') as HTMLImageElement;
  private subtitleSpeaker = document.getElementById('subtitle-speaker')!;
  private subtitleText = document.getElementById('subtitle-text')!;

  // Shop elements
  private shopCash = document.getElementById('shop-cash')!;
  private shopLootSummary = document.getElementById('shop-loot-summary')!;
  private shopItemsEl = document.getElementById('shop-items')!;
  private btnSellAll = document.getElementById('btn-sell-all') as HTMLButtonElement;

  private bannerTimer: number | null = null;
  private subtitleTimer: number | null = null;
  private hitTimer: number | null = null;
  private lastWeaponSvgId: WeaponId | null = null;
  private lastStoryRenderKey = '';

  constructor(engine: GameEngine) {
    this.engine = engine;
    this.bindUI();
    this.setupTouchControls();

    const continueBtn = document.getElementById('btn-continue')!;
    if (this.engine.hasSave()) {
      continueBtn.classList.remove('hidden');
    }
  }

  private bindUI(): void {
    document.getElementById('btn-start')!.addEventListener('click', () => {
      this.engine.startNewGame();
    });

    document.getElementById('btn-continue')!.addEventListener('click', () => {
      this.engine.continueGame();
    });

    const controlsCard = document.getElementById('title-controls-card')!;
    document.getElementById('btn-controls-toggle')!.addEventListener('click', () => {
      controlsCard.classList.toggle('hidden');
    });

    document.getElementById('btn-hud-memory')!.addEventListener('click', () => {
      this.engine.triggerRebirthMemory();
    });

    const muteBtn = document.getElementById('btn-hud-mute')!;
    muteBtn.addEventListener('click', () => {
      const next = !this.engine.audio.isMuted();
      this.engine.audio.setMuted(next);
      muteBtn.textContent = next ? '静音' : '音效';
    });

    document.getElementById('btn-hud-pause')!.addEventListener('click', () => {
      this.engine.setMode('paused');
    });

    document.getElementById('btn-shop-close')!.addEventListener('click', () => {
      this.engine.setMode('playing');
    });

    this.btnSellAll.addEventListener('click', () => {
      this.engine.sellAllLoot();
    });

    document.getElementById('btn-resume')!.addEventListener('click', () => {
      this.engine.setMode('playing');
    });

    document.getElementById('btn-restart')!.addEventListener('click', () => {
      this.engine.startNewGame();
    });

    document.getElementById('btn-respawn')!.addEventListener('click', () => {
      this.engine.respawnAtHome();
    });

    document.getElementById('btn-wasted-restart')!.addEventListener('click', () => {
      this.engine.startNewGame();
    });

    document.getElementById('btn-keep-playing')!.addEventListener('click', () => {
      this.engine.setMode('playing');
    });

    document.getElementById('btn-victory-restart')!.addEventListener('click', () => {
      this.engine.startNewGame();
    });

    this.storyOverlay.addEventListener('click', (e) => {
      if ((e.target as HTMLElement).closest('button')) return;
      this.engine.advanceStory();
    });

    document.getElementById('btn-story-skip')!.addEventListener('click', () => {
      this.engine.skipStory();
    });
  }

  private setupTouchControls(): void {
    const touchRoot = document.getElementById('touch-controls')!;
    const isCoarse = window.matchMedia?.('(pointer: coarse)').matches || 'ontouchstart' in window;
    if (!isCoarse) return;
    touchRoot.classList.remove('hidden');

    const stickZone = document.getElementById('touch-stick-zone')!;
    const knob = document.getElementById('touch-stick-knob')!;
    let originX = 0;
    let originY = 0;
    let activeId: number | null = null;

    stickZone.addEventListener('touchstart', (e) => {
      const t = e.changedTouches[0];
      activeId = t.identifier;
      const rect = stickZone.getBoundingClientRect();
      originX = rect.left + rect.width / 2;
      originY = rect.top + rect.height / 2;
    });

    stickZone.addEventListener('touchmove', (e) => {
      for (const t of Array.from(e.changedTouches)) {
        if (t.identifier !== activeId) continue;
        const maxR = 36;
        const dx = Math.max(-maxR, Math.min(maxR, t.clientX - originX));
        const dy = Math.max(-maxR, Math.min(maxR, t.clientY - originY));
        knob.style.transform = `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px))`;
        this.engine.setTouchMove(dx / maxR, dy / maxR);
      }
    });

    const resetStick = () => {
      activeId = null;
      knob.style.transform = 'translate(-50%, -50%)';
      this.engine.setTouchMove(0, 0);
    };
    stickZone.addEventListener('touchend', resetStick);
    stickZone.addEventListener('touchcancel', resetStick);

    document.getElementById('tbtn-fire')!.addEventListener('touchstart', (e) => {
      e.preventDefault();
      this.engine.fireAction();
    });
    let aimOn = false;
    document.getElementById('tbtn-aim')!.addEventListener('touchstart', (e) => {
      e.preventDefault();
      aimOn = !aimOn;
      this.engine.setTouchAim(aimOn);
    });
    document.getElementById('tbtn-jump')?.addEventListener('touchstart', (e) => {
      e.preventDefault();
      this.engine.triggerJump();
    });
    document.getElementById('tbtn-crouch')?.addEventListener('touchstart', (e) => {
      e.preventDefault();
      this.engine.toggleCrouch();
    });
    document.getElementById('tbtn-interact')!.addEventListener('touchstart', (e) => {
      e.preventDefault();
      this.engine.triggerInteract();
    });
    document.getElementById('tbtn-vehicle')!.addEventListener('touchstart', (e) => {
      e.preventDefault();
      this.engine.toggleVehicle();
    });
    document.getElementById('tbtn-dog')!.addEventListener('touchstart', (e) => {
      e.preventDefault();
      this.engine.commandDog();
    });
    document.getElementById('tbtn-memory')!.addEventListener('touchstart', (e) => {
      e.preventDefault();
      this.engine.triggerRebirthMemory();
    });
  }

  public update(snap: HudSnapshot): void {
    this.titleScreen.classList.toggle('hidden', snap.mode !== 'title');
    this.hud.classList.toggle('hidden', snap.mode === 'title' || snap.mode === 'story');
    this.storyOverlay.classList.toggle('hidden', snap.mode !== 'story');
    this.shopModal.classList.toggle('hidden', snap.mode !== 'shop');
    this.pauseModal.classList.toggle('hidden', snap.mode !== 'paused');
    this.wastedModal.classList.toggle('hidden', snap.mode !== 'wasted');
    this.victoryModal.classList.toggle('hidden', snap.mode !== 'victory');

    if (snap.mode === 'story' && snap.activeStory) {
      const key = `${snap.activeStory.id}:${snap.activeStory.index}`;
      if (key !== this.lastStoryRenderKey) {
        this.lastStoryRenderKey = key;
        const line = snap.activeStory.lines[snap.activeStory.index];
        this.storyChapter.textContent = snap.activeStory.chapter;
        this.storySpeaker.textContent = line.speaker;
        this.storyRole.textContent = line.roleTag;
        this.storyText.textContent = line.text;
        this.storyPortrait.classList.toggle('hidden', !line.useHunterPortrait);

        if (line.choices && line.choices.length > 0) {
          this.storyChoices.classList.remove('hidden');
          this.storyNextHint.classList.add('hidden');
          this.storyChoices.innerHTML = '';
          line.choices.forEach((ch) => {
            const btn = document.createElement('button');
            btn.className = `story-choice-btn ${ch.style === 'secondary' ? 'secondary' : ''}`;
            btn.innerHTML = `<span class="choice-label">${ch.label}</span>${ch.sub ? `<span class="choice-sub">${ch.sub}</span>` : ''}`;
            btn.addEventListener('click', (ev) => {
              ev.stopPropagation();
              this.engine.selectStoryChoice(ch.id);
            });
            this.storyChoices.appendChild(btn);
          });
        } else {
          this.storyChoices.classList.add('hidden');
          this.storyNextHint.classList.remove('hidden');
        }
      }
      return;
    } else {
      this.lastStoryRenderKey = '';
    }

    if (snap.mode === 'title') return;

    this.zoneText.textContent = snap.zone;
    this.missionAct.textContent = snap.mission.actLabel;
    this.missionTitle.textContent = snap.mission.title;
    this.missionDesc.textContent = snap.mission.desc;
    if (this.missionProgressFill) {
      const pct = Math.max(8, Math.min(100, (snap.mission.stepNum / Math.max(1, snap.mission.totalSteps)) * 100));
      this.missionProgressFill.style.width = `${pct}%`;
    }

    this.hudCash.textContent = `¥${String(snap.cash).padStart(5, '0')}`;
    if (this.lastWeaponSvgId !== snap.weaponId) {
      this.lastWeaponSvgId = snap.weaponId;
      this.hudWeaponSvg.innerHTML = WEAPON_SVGS[snap.weaponId];
    }
    this.hudWeaponSvg.style.opacity = snap.hasGun ? '1' : '0.28';
    this.hudWeaponName.textContent = snap.hasGun ? snap.weaponName : '未持枪';
    this.hudAmmo.textContent = !snap.hasGun
      ? '去东墙取枪'
      : snap.reloading
        ? '装弹中'
        : `${snap.magAmmo}/${snap.reserveAmmo}`;
    this.hudStars.textContent = '★'.repeat(snap.reputation) + '☆'.repeat(Math.max(0, 5 - snap.reputation));

    this.barHp.style.width = `${Math.max(0, Math.min(100, (snap.hp / snap.maxHp) * 100))}%`;
    this.barWarmth.style.width = `${Math.max(0, Math.min(100, snap.warmth))}%`;
    this.barStamina.style.width = `${Math.max(0, Math.min(100, snap.stamina))}%`;

    const stanceLabels: Record<HudSnapshot['stance'], string> = {
      stand: '站立',
      crouch: '蹲伏潜行',
      sprint: '全力奔跑',
      air: '腾空跳跃',
    };
    this.hudStance.textContent = snap.inVehicle ? '驾车中' : stanceLabels[snap.stance];
    this.hudStance.classList.toggle('is-crouch', !snap.inVehicle && snap.stance === 'crouch');
    this.hudStance.classList.toggle('is-sprint', !snap.inVehicle && snap.stance === 'sprint');

    this.hudWeather.textContent = snap.weatherText;
    this.hudBag.textContent = `背篓 ${snap.bag.length}/${snap.bagMax}`;
    this.hudFood.textContent = `红薯×${snap.sweetPotatoes} [Q]`;
    this.dogStatusText.textContent = snap.dogStatus;

    // Optical rifle scope overlay
    const showScope = snap.scoped && snap.mode === 'playing' && !snap.inVehicle;
    this.scopeOverlay.classList.toggle('hidden', !showScope);
    this.scopeOverlay.classList.toggle('holding-breath', showScope && snap.holdingBreath);
    if (showScope) {
      this.scopeZoomEl.textContent = `${snap.scopeZoom.toFixed(1)}× 光学镜`;
      this.scopeRangeEl.textContent = snap.scopeTargetName
        ? `锁定：${snap.scopeTargetName} · ${snap.scopeRange}m`
        : snap.scopeRange > 0
          ? `测距 ${snap.scopeRange}m`
          : '测距 -- m';
      this.scopeRangeEl.classList.toggle('locked', Boolean(snap.scopeTargetName));
      this.scopeBreathEl.textContent = snap.holdingBreath
        ? '● 屏息稳枪中'
        : snap.stance === 'crouch'
          ? '蹲姿稳枪 · Shift 屏息 · 滚轮调倍'
          : 'Shift 屏息稳枪 · C 蹲稳 · 滚轮调倍';
    }

    this.crosshair.classList.toggle('aiming', snap.aiming && !showScope);
    this.crosshair.classList.toggle('driving', Boolean(snap.inVehicle) || showScope || Boolean(snap.activeInterior) || !snap.hasGun);
    this.pointerHint.textContent = snap.activeInterior
      ? '室内安全区 · 走近人物 / 物品 / 南墙木门按 [E] 交互或推门出屋'
      : '点击锁视角 · 右键/V 开瞄准镜 · 靠近屋门按 [E] 推门进屋 · Shift 跑 · 空格 跳 · C 蹲';
    this.pointerHint.classList.toggle('hidden', (snap.pointerLocked && !snap.activeInterior) || snap.mode !== 'playing' || showScope);

    if (snap.interactPrompt && snap.mode === 'playing') {
      this.interactPrompt.textContent = snap.interactPrompt;
      this.interactPrompt.classList.remove('hidden');
    } else {
      this.interactPrompt.classList.add('hidden');
    }

    if (snap.inVehicle) {
      this.vehicleHud.classList.remove('hidden');
      this.vehicleName.textContent = snap.inVehicle.name;
      const kmh = Math.round(Math.abs(snap.inVehicle.speed) * 2.8);
      this.vehicleSpeed.textContent = `${kmh} km/h`;
      this.vehicleCargo.textContent = `车斗 ${snap.inVehicle.cargo.length}/${snap.inVehicle.maxCargo}`;
    } else {
      this.vehicleHud.classList.add('hidden');
    }

    if (snap.mode === 'shop') {
      this.renderShop(snap);
    }

    if (snap.mode === 'paused' || snap.mode === 'victory') {
      const statsHtml = `
        <span>累计猎获：${snap.totalHunted} 只</span>
        <span>累计收入：¥${snap.totalEarned}</span>
        <span>屯里名声：${snap.reputation} ★</span>
        <span>住房：${snap.houseUpgraded ? '红砖大瓦房' : '旧土坯房'}</span>
      `;
      document.getElementById('pause-stats')!.innerHTML = statsHtml;
      document.getElementById('victory-stats')!.innerHTML = statsHtml;
    }
  }

  private renderShop(snap: HudSnapshot): void {
    this.shopCash.textContent = `¥${snap.cash}`;

    const { items, totalValue } = this.engine.getAllSellableLoot();
    if (items.length === 0) {
      this.shopLootSummary.textContent = '背篓与车斗里暂时没有猎物或山货，进山打猎再来吧。';
      this.btnSellAll.disabled = true;
      this.btnSellAll.textContent = '暂无山货可卖';
    } else {
      const counts = new Map<string, number>();
      items.forEach((t) => counts.set(t, (counts.get(t) || 0) + 1));
      const detail = Array.from(counts.entries())
        .map(([k, n]) => `${LOOT_TABLE[k as keyof typeof LOOT_TABLE].name}×${n}`)
        .join('、');
      this.shopLootSummary.textContent = `${detail}（共 ${items.length} 件，可结 ¥${totalValue} 大团结）`;
      this.btnSellAll.disabled = false;
      this.btnSellAll.textContent = `一键卖货（+¥${totalValue}）`;
    }

    const catalog: Array<{
      id: string;
      name: string;
      price: number;
      desc: string;
      owned: boolean;
      thumb?: string;
    }> = [
      {
        id: 'medicine',
        name: '退烧特效药（主线急需）',
        price: 25,
        desc: '供销社紧俏西药，给发高烧的闺女退烧救命。',
        owned: snap.medicineBought,
      },
      {
        id: 'ammo',
        name: '猎枪子弹 ×12',
        price: 15,
        desc: '通用猎枪弹与步枪弹，进深山打大货必备。',
        owned: false,
      },
      {
        id: 'potato',
        name: '热乎烤红薯 ×3',
        price: 12,
        desc: '按 [Q] 随时吃，回血 +38、回体温 +48，顶暴风雪神器。',
        owned: false,
      },
      {
        id: 'double',
        name: WEAPONS.double.name,
        price: WEAPONS.double.price,
        desc: WEAPONS.double.desc,
        owned: snap.unlockedWeapons.includes('double'),
      },
      {
        id: 'rifle56',
        name: WEAPONS.rifle56.name,
        price: WEAPONS.rifle56.price,
        desc: WEAPONS.rifle56.desc,
        owned: snap.unlockedWeapons.includes('rifle56'),
        thumb: './assets/boar-card.png',
      },
      {
        id: 'tractor',
        name: '东方红手扶拖拉机钥匙',
        price: 120,
        desc: '提前解锁门口手扶拖拉机（也可卖老山参免费获得）。',
        owned: snap.tractorUnlocked,
        thumb: './assets/tractor-card.png',
      },
      {
        id: 'cargo',
        name: '拖拉机加高木栏车斗',
        price: 70,
        desc: '拖拉机载货上限提升至 12 件，一趟拉满整林子野猪。',
        owned: snap.tractorCargoMax >= 12,
      },
      {
        id: 'house',
        name: '红砖大瓦房全套建材',
        price: 280,
        desc: '推倒旧土坯房，原地盖起全靠山屯最气派的红砖大瓦房！',
        owned: snap.houseUpgraded,
      },
    ];

    this.shopItemsEl.innerHTML = '';
    for (const item of catalog) {
      const card = document.createElement('div');
      card.className = `shop-card ${item.owned ? 'owned' : ''}`;
      const thumbHtml = item.thumb
        ? `<img src="${item.thumb}" alt="${item.name}" class="shop-thumb" />`
        : '';
      card.innerHTML = `
        <div>
          ${thumbHtml}
          <div class="shop-card-top">
            <span class="shop-card-name">${item.name}</span>
            <span class="shop-card-price">${item.owned ? '已拥有' : `¥${item.price}`}</span>
          </div>
          <div class="shop-card-desc">${item.desc}</div>
        </div>
        <button class="shop-card-btn" ${item.owned || snap.cash < item.price ? 'disabled' : ''}>
          ${item.owned ? '已完成' : snap.cash < item.price ? '大团结不够' : `购买（¥${item.price}）`}
        </button>
      `;
      const btn = card.querySelector('button')!;
      btn.addEventListener('click', () => {
        this.engine.buyShopItem(item.id);
      });
      this.shopItemsEl.appendChild(card);
    }
  }

  public showBanner(title: string, sub: string): void {
    this.bigBannerTitle.textContent = title;
    this.bigBannerSub.textContent = sub;
    this.bigBanner.classList.remove('hidden');
    if (this.bannerTimer) window.clearTimeout(this.bannerTimer);
    this.bannerTimer = window.setTimeout(() => {
      this.bigBanner.classList.add('hidden');
    }, 3800);
  }

  public showSubtitle(speaker: string, text: string, duration = 4.5): void {
    this.subtitleSpeaker.textContent = speaker;
    this.subtitleText.textContent = text;
    this.subtitleAvatar.classList.toggle('hidden', !speaker.includes('陈大山') && !speaker.includes('前世'));
    this.subtitleBox.classList.remove('hidden');
    if (this.subtitleTimer) window.clearTimeout(this.subtitleTimer);
    this.subtitleTimer = window.setTimeout(() => {
      this.subtitleBox.classList.add('hidden');
    }, duration * 1000);
  }

  public flashHitMarker(kill: boolean): void {
    this.hitMarker.style.borderColor = kill ? '#ffd447' : '#ff5744';
    this.hitMarker.classList.remove('hidden');
    if (this.hitTimer) window.clearTimeout(this.hitTimer);
    this.hitTimer = window.setTimeout(() => {
      this.hitMarker.classList.add('hidden');
    }, kill ? 220 : 120);
  }

  public showWasted(reason: string): void {
    document.getElementById('wasted-reason')!.textContent = reason;
  }
}
