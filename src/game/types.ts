export type WeaponId = 'single' | 'double' | 'rifle56';

export interface WeaponDef {
  id: WeaponId;
  name: string;
  magSize: number;
  damage: number;
  range: number;
  cooldown: number;
  reloadTime: number;
  pellets: number;
  spread: number;
  price: number;
  desc: string;
}

export const WEAPONS: Record<WeaponId, WeaponDef> = {
  single: {
    id: 'single',
    name: '单管土铳',
    magSize: 1,
    damage: 44,
    range: 48,
    cooldown: 0.45,
    reloadTime: 1.0,
    pellets: 5,
    spread: 0.044,
    price: 0,
    desc: '老式单管猎铳，打雪兔野鸡够用，装填慢。',
  },
  double: {
    id: 'double',
    name: '双管猎枪',
    magSize: 2,
    damage: 66,
    range: 58,
    cooldown: 0.28,
    reloadTime: 1.15,
    pellets: 7,
    spread: 0.034,
    price: 85,
    desc: '经典双管猎枪，近中距两连喷，打野猪稳准狠。',
  },
  rifle56: {
    id: 'rifle56',
    name: '五六式半自动',
    magSize: 8,
    damage: 92,
    range: 105,
    cooldown: 0.23,
    reloadTime: 1.4,
    pellets: 1,
    spread: 0.007,
    price: 220,
    desc: '老猎手梦中情枪，弹道平直威力猛，专治黑风野猪王。',
  },
};

export type LootType = 'hare' | 'pheasant' | 'boar' | 'boarKing' | 'ginseng';

export interface LootMeta {
  type: LootType;
  name: string;
  price: number;
  weight: number;
}

export const LOOT_TABLE: Record<LootType, LootMeta> = {
  hare: { type: 'hare', name: '雪兔', price: 18, weight: 1 },
  pheasant: { type: 'pheasant', name: '七彩野鸡', price: 24, weight: 1 },
  boar: { type: 'boar', name: '东北大野猪', price: 78, weight: 2 },
  boarKing: { type: 'boarKing', name: '黑风野猪王', price: 260, weight: 3 },
  ginseng: { type: 'ginseng', name: '百年老山参', price: 150, weight: 1 },
};

export type VehicleKind = 'bicycle' | 'tractor';

export interface VehicleState {
  id: string;
  kind: VehicleKind;
  name: string;
  x: number;
  z: number;
  yaw: number;
  speed: number;
  steer: number;
  unlocked: boolean;
  cargo: LootType[];
  maxCargo: number;
  headlightOn: boolean;
}

export type AnimalKind = 'hare' | 'pheasant' | 'boar' | 'boarKing';

export interface AnimalEntity {
  id: string;
  kind: AnimalKind;
  name: string;
  x: number;
  z: number;
  yaw: number;
  vx: number;
  vz: number;
  hp: number;
  maxHp: number;
  state: 'wander' | 'flee' | 'alert' | 'charge' | 'downed' | 'collected';
  stateTimer: number;
  homeX: number;
  homeZ: number;
  radius: number;
  speed: number;
  attackCooldown: number;
  hitFlash: number;
  animPhase: number;
}

export interface GinsengSpot {
  id: string;
  x: number;
  z: number;
  collected: boolean;
  respawnTimer: number;
}

export interface BullyEntity {
  id: string;
  name: string;
  x: number;
  z: number;
  yaw: number;
  hp: number;
  maxHp: number;
  state: 'idle' | 'taunt' | 'charge' | 'fled';
  homeX: number;
  homeZ: number;
  attackCooldown: number;
  hitFlash: number;
  animPhase: number;
}

export type InteriorId = 'home' | 'coop' | 'oldHunter' | 'midMountainCabin';

export type MissionStage = 0 | 1 | 2 | 3 | 4 | 5;

export interface MissionInfo {
  stage: MissionStage;
  stepNum: number;
  totalSteps: number;
  actLabel: string;
  title: string;
  desc: string;
  beaconX: number;
  beaconZ: number;
  beaconColor: number;
  beaconLabel: string;
  targetInterior?: InteriorId | null;
}

export interface StoryChoice {
  id: string;
  label: string;
  sub?: string;
  style?: 'primary' | 'secondary';
}

export interface StoryLine {
  speaker: string;
  roleTag: string;
  text: string;
  useHunterPortrait?: boolean;
  choices?: StoryChoice[];
}

export interface StorySceneState {
  id: string;
  chapter: string;
  lines: StoryLine[];
  index: number;
}

export interface CircleCollider {
  x: number;
  z: number;
  r: number;
}

export interface BoxCollider {
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}

export interface SaveData {
  cash: number;
  reputation: number;
  missionStage: MissionStage;
  storyStep: number;
  hasGun: boolean;
  wifeTalkedIntro: boolean;
  coopInquired: boolean;
  bridgeCrossedIntro: boolean;
  unlockedWeapons: WeaponId[];
  currentWeapon: WeaponId;
  reserveAmmo: number;
  sweetPotatoes: number;
  tractorUnlocked: boolean;
  tractorCargoMax: number;
  houseUpgraded: boolean;
  totalHunted: number;
  totalEarned: number;
  medicineBought: boolean;
  elderVisited: boolean;
  ginsengSold: boolean;
  bullyIntroPlayed: boolean;
  bulliesDefeated: boolean;
  boarKingSlain: boolean;
  victoryShown: boolean;
}

export interface HudSnapshot {
  mode: 'title' | 'playing' | 'story' | 'shop' | 'paused' | 'wasted' | 'victory';
  zone: string;
  activeInterior: InteriorId | null;
  hasGun: boolean;
  cash: number;
  hp: number;
  maxHp: number;
  warmth: number;
  stamina: number;
  reputation: number;
  weaponName: string;
  weaponId: WeaponId;
  magAmmo: number;
  magSize: number;
  reserveAmmo: number;
  reloading: boolean;
  bag: LootType[];
  bagMax: number;
  sweetPotatoes: number;
  weatherText: string;
  isStorm: boolean;
  mission: MissionInfo;
  activeStory: StorySceneState | null;
  inVehicle: VehicleState | null;
  dogStatus: string;
  aiming: boolean;
  stance: 'stand' | 'crouch' | 'sprint' | 'air';
  scoped: boolean;
  scopeZoom: number;
  holdingBreath: boolean;
  scopeRange: number;
  scopeTargetName: string;
  pointerLocked: boolean;
  interactPrompt: string | null;
  memoryActive: boolean;
  totalHunted: number;
  totalEarned: number;
  houseUpgraded: boolean;
  tractorUnlocked: boolean;
  tractorCargo: LootType[];
  tractorCargoMax: number;
  unlockedWeapons: WeaponId[];
  medicineBought: boolean;
  playerX: number;
  playerZ: number;
  playerYaw: number;
}
