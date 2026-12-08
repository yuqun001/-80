import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import {
  AnimalEntity,
  AnimalKind,
  BullyEntity,
  GinsengSpot,
  HudSnapshot,
  InteriorId,
  LOOT_TABLE,
  LootType,
  MissionInfo,
  MissionStage,
  SaveData,
  StorySceneState,
  VehicleState,
  WEAPONS,
  WeaponId,
} from './types';
import { createRetroTextures, RetroTexturePack } from './Textures';
import { AudioEngine } from './AudioEngine';
import { buildWorld, getTerrainHeight, getZoneName, LANDMARKS, WORLD_HALF, WorldHandles } from './WorldBuilder';
import { buildInteriors, InteriorPack } from './InteriorBuilder';
import {
  AnimalRig,
  createAnimalMesh,
  createBeaconMesh,
  createBicycleMesh,
  createDogMesh,
  createGinsengMesh,
  createHunterMesh,
  createNpcMesh,
  createTractorMesh,
  DogRig,
  HunterRig,
  NpcRig,
  VehicleRig,
} from './Entities';
import { MinimapRenderer } from './Minimap';
import {
  loadEnvironmentGlbPack,
  upgradeAnimalWithGlb,
  upgradeBicycleWithGlb,
  upgradeDogWithGlb,
  upgradeHunterWithGlb,
  upgradeNpcWithGlb,
  upgradeTractorWithGlb,
} from './ModelLoader';
import { STORY_SCRIPTS } from './StoryData';

const SAVE_KEY = 'linhai_1983_save_v3';

interface Particle {
  mesh: THREE.Mesh;
  vx: number;
  vy: number;
  vz: number;
  life: number;
  maxLife: number;
  scaleGrow: number;
}

interface Tracer {
  line: THREE.Line;
  life: number;
}

export interface EngineCallbacks {
  onHudUpdate: (snap: HudSnapshot) => void;
  onBanner: (title: string, sub: string) => void;
  onSubtitle: (speaker: string, text: string, duration?: number) => void;
  onHitMarker: (kill: boolean) => void;
  onWasted: (reason: string) => void;
  onVictory: () => void;
}

export class GameEngine {
  private container: HTMLElement;
  private callbacks: EngineCallbacks;
  private renderer: THREE.WebGLRenderer;
  private scene: THREE.Scene;
  private camera: THREE.PerspectiveCamera;
  private textures: RetroTexturePack;
  private world: WorldHandles;
  private interiors: InteriorPack;
  private activeInterior: InteriorId | null = null;
  private outdoorReturnPos = { x: LANDMARKS.home.doorX + 3.2, z: LANDMARKS.home.doorZ + 1.5, yaw: Math.PI / 2 };
  private midCabinLooted = false;
  public audio: AudioEngine;
  private minimap: MinimapRenderer | null = null;

  private rngState = 19830519;

  // Player & Camera state
  private mode: HudSnapshot['mode'] = 'title';
  private playerX = LANDMARKS.home.doorX + 3.8;
  private playerZ = LANDMARKS.home.doorZ + 2.5;
  private playerYaw = Math.PI;
  private playerYOffset = 0;
  private playerVelY = 0;
  private isGrounded = true;
  private crouching = false;
  private isSprintingNow = false;
  private playerAnim = 0;
  private footstepTimer = 0;
  private cameraYaw = Math.PI;
  private cameraPitch = 0.24;
  private recoilPitch = 0;
  private scopeToggled = false;
  private scopeBlend = 0;
  private readonly scopeZoomLevels = [2.5, 4.0, 6.0];
  private scopeZoomIdx = 1;
  private holdingBreath = false;
  private scopeRange = 0;
  private scopeTargetName = '';
  private pointerLocked = false;
  private draggingLook = false;
  private lastDragX = 0;
  private lastDragY = 0;

  // Story Cutscene State
  private activeStory: StorySceneState | null = null;
  private storyOnFinish: (() => void) | null = null;
  private bullyBonusReward = 60;

  // Stats & Progression
  private hp = 100;
  private readonly maxHp = 100;
  private warmth = 100;
  private stamina = 100;
  private cash = 12;
  private reputation = 1;
  private missionStage: MissionStage = 0;
  private hasGun = false;
  private wifeTalkedIntro = false;
  private coopInquired = false;
  private bridgeCrossedIntro = false;
  private unlockedWeapons: WeaponId[] = ['single'];
  private currentWeapon: WeaponId = 'single';
  private magAmmo = 1;
  private reserveAmmo = 18;
  private shootCooldown = 0;
  private reloadTimer = 0;
  private bag: LootType[] = [];
  private readonly bagMax = 4;
  private sweetPotatoes = 2;
  private tractorUnlocked = false;
  private tractorCargoMax = 8;
  private houseUpgraded = false;
  private totalHunted = 0;
  private totalEarned = 0;
  private medicineBought = false;
  private elderVisited = false;
  private ginsengSold = false;
  private bullyIntroPlayed = false;
  private bulliesDefeated = false;
  private boarKingSlain = false;
  private victoryShown = false;

  // Weather & Rebirth Vision
  private elapsedTime = 0;
  private weatherTimer = 55;
  private isStorm = false;
  private memoryTimer = 0;

  // Entities & Meshes
  private hunterRig: HunterRig;
  private dogRig: DogRig;
  private dogX = LANDMARKS.home.doorX + 5.8;
  private dogZ = LANDMARKS.home.doorZ + 3.5;
  private dogYaw = 0;
  private dogMode: 'follow' | 'attack' = 'follow';
  private dogTargetId: string | null = null;
  private dogAttackTimer = 0;
  private dogAnim = 0;

  private vehicles: VehicleState[] = [];
  private vehicleRigs = new Map<string, VehicleRig>();
  private activeVehicleId: string | null = null;
  private exhaustTimer = 0;

  private animals: AnimalEntity[] = [];
  private animalRigs = new Map<string, AnimalRig>();
  private ginsengSpots: GinsengSpot[] = [];
  private ginsengMeshes = new Map<string, THREE.Group>();
  private bullies: BullyEntity[] = [];
  private bullyRigs = new Map<string, NpcRig>();

  private wifeNpc: NpcRig;
  private clerkNpc: NpcRig;
  private elderNpc: NpcRig;
  private dealerNpc: NpcRig;
  private missionBeacon: THREE.Group;
  private coopBeacon: THREE.Group;
  private marketBeacon: THREE.Group;
  private memoryBeam: THREE.Group;

  // Snow & VFX
  private skyDome!: THREE.Mesh;
  private sunLight!: THREE.DirectionalLight;
  private sunTarget!: THREE.Object3D;
  private envRenderTarget: THREE.WebGLRenderTarget | null = null;
  private snowPoints!: THREE.Points;
  private particles: Particle[] = [];
  private tracers: Tracer[] = [];
  private muzzleLight: THREE.PointLight;
  private muzzleFlashTimer = 0;

  // Input state
  private keys = new Set<string>();
  private mouseFireDown = false;
  private mouseAimDown = false;
  private touchMoveX = 0;
  private touchMoveY = 0;
  private touchAim = false;

  private rafId = 0;
  private lastFrameTime = 0;
  private hudThrottle = 0;
  private currentInteractAction: (() => void) | null = null;
  private currentInteractLabel: string | null = null;
  private wastedTimer = 0;
  private disposed = false;

  constructor(container: HTMLElement, callbacks: EngineCallbacks) {
    this.container = container;
    this.callbacks = callbacks;
    this.audio = new AudioEngine();

    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(container.clientWidth || window.innerWidth, container.clientHeight || window.innerHeight);
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.02;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    container.appendChild(this.renderer.domElement);

    // Grounded 1983 Winter Overcast-Daylight Atmosphere & Aerial Perspective
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#c2ccd4');
    this.scene.fog = new THREE.FogExp2('#c4cdd4', 0.0029);

    // Subtle PBR Environment IBL so gun steel, brass, ice, and wet snow respond realistically
    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.envRenderTarget = pmrem.fromScene(new RoomEnvironment(), 0.04);
    this.scene.environment = this.envRenderTarget.texture;
    pmrem.dispose();

    // Procedural Winter Cloud-Streaked Sky Dome
    this.skyDome = this.createWinterSkyDome();
    this.scene.add(this.skyDome);

    this.camera = new THREE.PerspectiveCamera(
      60,
      (container.clientWidth || window.innerWidth) / Math.max(1, container.clientHeight || window.innerHeight),
      0.2,
      780,
    );

    const hemi = new THREE.HemisphereLight('#d6e2ec', '#6e767d', 0.88);
    this.scene.add(hemi);

    const sun = new THREE.DirectionalLight('#fff0d9', 1.95);
    sun.position.set(58, 76, 48);
    sun.castShadow = true;
    sun.shadow.mapSize.width = 2048;
    sun.shadow.mapSize.height = 2048;
    sun.shadow.camera.near = 10;
    sun.shadow.camera.far = 220;
    const d = 56;
    sun.shadow.camera.left = -d;
    sun.shadow.camera.right = d;
    sun.shadow.camera.top = d;
    sun.shadow.camera.bottom = -d;
    sun.shadow.bias = -0.00045;
    sun.shadow.normalBias = 0.032;
    this.sunTarget = new THREE.Object3D();
    this.scene.add(this.sunTarget);
    sun.target = this.sunTarget;
    this.sunLight = sun;
    this.scene.add(sun);

    this.textures = createRetroTextures();
    this.world = buildWorld(this.textures);
    this.scene.add(this.world.group);
    this.interiors = buildInteriors(this.textures);
    this.scene.add(this.interiors.root);

    // Hunter & Loyal Dog
    this.hunterRig = createHunterMesh(this.textures);
    this.scene.add(this.hunterRig.root);
    this.dogRig = createDogMesh();
    this.scene.add(this.dogRig.root);

    this.muzzleLight = new THREE.PointLight('#ffbb44', 0, 14);
    this.scene.add(this.muzzleLight);

    // Story NPCs stationed inside their authentic 1983 rooms (except Open-Air Railway Black-Market Old Liu!)
    this.wifeNpc = createNpcMesh(this.textures, 'wife');
    if (this.interiors.rooms.home.npcAnchor) {
      this.wifeNpc.root.position.copy(this.interiors.rooms.home.npcAnchor);
      this.wifeNpc.root.rotation.y = this.interiors.rooms.home.npcYaw ?? 0;
    }
    this.wifeNpc.root.visible = false;
    this.scene.add(this.wifeNpc.root);

    this.clerkNpc = createNpcMesh(this.textures, 'clerk');
    if (this.interiors.rooms.coop.npcAnchor) {
      this.clerkNpc.root.position.copy(this.interiors.rooms.coop.npcAnchor);
      this.clerkNpc.root.rotation.y = this.interiors.rooms.coop.npcYaw ?? 0;
    }
    this.clerkNpc.root.visible = false;
    this.scene.add(this.clerkNpc.root);

    this.elderNpc = createNpcMesh(this.textures, 'elder');
    if (this.interiors.rooms.oldHunter.npcAnchor) {
      this.elderNpc.root.position.copy(this.interiors.rooms.oldHunter.npcAnchor);
      this.elderNpc.root.rotation.y = this.interiors.rooms.oldHunter.npcYaw ?? 0;
    }
    this.elderNpc.root.visible = false;
    this.scene.add(this.elderNpc.root);

    this.dealerNpc = createNpcMesh(this.textures, 'dealer');
    this.dealerNpc.root.position.set(LANDMARKS.blackMarket.doorX + 2.2, getTerrainHeight(LANDMARKS.blackMarket.doorX + 2.2, LANDMARKS.blackMarket.doorZ) + 0.65, LANDMARKS.blackMarket.doorZ);
    this.dealerNpc.root.rotation.y = -Math.PI / 2;
    this.scene.add(this.dealerNpc.root);

    // Beacons
    this.missionBeacon = createBeaconMesh(0xf6c945);
    this.scene.add(this.missionBeacon);

    this.coopBeacon = createBeaconMesh(0xe04234);
    this.coopBeacon.position.set(LANDMARKS.coop.doorX, getTerrainHeight(LANDMARKS.coop.doorX, LANDMARKS.coop.doorZ), LANDMARKS.coop.doorZ);
    this.scene.add(this.coopBeacon);

    this.marketBeacon = createBeaconMesh(0xb768f0);
    this.marketBeacon.position.set(LANDMARKS.blackMarket.doorX, getTerrainHeight(LANDMARKS.blackMarket.doorX, LANDMARKS.blackMarket.doorZ), LANDMARKS.blackMarket.doorZ);
    this.scene.add(this.marketBeacon);

    this.memoryBeam = createBeaconMesh(0xffe96b);
    this.memoryBeam.scale.set(1.5, 2.8, 1.5);
    this.memoryBeam.visible = false;
    this.scene.add(this.memoryBeam);

    this.setupSnowfall();
    this.initEntities();
    this.updateFollowShadow();
    this.loadBlenderAssets();
    this.bindEvents();
    this.installPlaytestBridge();

    this.lastFrameTime = performance.now();
    this.loop(this.lastFrameTime);
  }

  public attachMinimap(canvas: HTMLCanvasElement, northEl: HTMLElement | null): void {
    this.minimap = new MinimapRenderer(canvas, northEl);
  }

  private createWinterSkyDome(): THREE.Mesh {
    const geo = new THREE.SphereGeometry(680, 32, 20);
    const mat = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      fog: false,
      uniforms: {
        uZenith: { value: new THREE.Color('#6f859c') },
        uMid: { value: new THREE.Color('#a8b6c2') },
        uHorizon: { value: new THREE.Color('#cfd6dc') },
        uSunDir: { value: new THREE.Vector3(58, 76, 48).normalize() },
      },
      vertexShader: `
        varying vec3 vWorldDir;
        void main() {
          vWorldDir = normalize(position);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform vec3 uZenith;
        uniform vec3 uMid;
        uniform vec3 uHorizon;
        uniform vec3 uSunDir;
        varying vec3 vWorldDir;

        float hash(vec2 p) {
          return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
        }
        float noise(vec2 p) {
          vec2 i = floor(p);
          vec2 f = fract(p);
          f = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
            mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x),
            f.y
          );
        }
        float fbm(vec2 p) {
          float v = 0.0;
          float a = 0.52;
          for (int i = 0; i < 4; i++) {
            v += a * noise(p);
            p = p * 2.05 + vec2(13.2, 7.8);
            a *= 0.5;
          }
          return v;
        }
        void main() {
          vec3 d = normalize(vWorldDir);
          float h = clamp(d.y, 0.0, 1.0);
          vec3 baseSky = mix(uHorizon, uMid, smoothstep(0.0, 0.24, h));
          baseSky = mix(baseSky, uZenith, smoothstep(0.20, 0.85, h));

          // Layered overcast winter cloud streaks matching realistic daylight sky
          vec2 uv = d.xz / (d.y + 0.22);
          float clouds = fbm(uv * vec2(1.1, 2.2) + vec2(1.7, -0.9));
          float wisps = fbm(uv * vec2(2.8, 4.4) - vec2(0.5, 2.1));
          float cloudMask = smoothstep(0.36, 0.78, clouds * 0.72 + wisps * 0.28) * smoothstep(0.02, 0.20, h);
          vec3 cloudDark = vec3(0.62, 0.66, 0.70);
          vec3 cloudBright = vec3(0.92, 0.93, 0.94);
          vec3 cloudCol = mix(cloudDark, cloudBright, smoothstep(0.35, 0.80, wisps));
          vec3 col = mix(baseSky, cloudCol, cloudMask * 0.74);

          // Subtle diffused winter sun bloom through cloud cover
          float sunDot = max(0.0, dot(d, uSunDir));
          col += vec3(1.0, 0.94, 0.84) * (pow(sunDot, 22.0) * 0.24 + pow(sunDot, 160.0) * 0.35);

          // Clean horizon atmospheric mist blend
          col = mix(uHorizon, col, smoothstep(0.0, 0.14, h));
          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    return new THREE.Mesh(geo, mat);
  }

  private updateFollowShadow(): void {
    // Snap shadow center to shadow-map texel grid so shadows stay crisp and never shimmer
    const snap = 112 / 2048;
    const sx = Math.round(this.playerX / snap) * snap;
    const sz = Math.round(this.playerZ / snap) * snap;
    const sy = getTerrainHeight(sx, sz);
    this.sunTarget.position.set(sx, sy, sz);
    this.sunTarget.updateMatrixWorld();
    this.sunLight.position.set(sx + 58, sy + 76, sz + 48);
    this.skyDome.position.set(this.playerX, 0, this.playerZ);
  }

  private loadBlenderAssets(): void {
    void upgradeHunterWithGlb(this.hunterRig, this.currentWeapon, this.bag.length).then(() => {
      this.hunterRig.gunGroup.visible = this.hasGun;
    });
    void upgradeDogWithGlb(this.dogRig);
    void upgradeNpcWithGlb(this.wifeNpc, 'wife');
    void upgradeNpcWithGlb(this.clerkNpc, 'clerk');
    void upgradeNpcWithGlb(this.elderNpc, 'elder');
    void upgradeNpcWithGlb(this.dealerNpc, 'dealer');
    void loadEnvironmentGlbPack().then((envPack) => {
      if (!this.disposed) {
        this.world.applyEnvironmentPack(envPack);
      }
    });
  }

  public hasSave(): boolean {
    try {
      return Boolean(localStorage.getItem(SAVE_KEY));
    } catch {
      return false;
    }
  }

  private rand(): number {
    this.rngState = (this.rngState * 1664525 + 1013904223) >>> 0;
    return this.rngState / 4294967296;
  }

  private setupSnowfall(): void {
    const count = 1100;
    const positions = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      positions[i * 3] = (this.rand() - 0.5) * 180;
      positions[i * 3 + 1] = this.rand() * 40;
      positions[i * 3 + 2] = (this.rand() - 0.5) * 180;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    this.snowPoints = new THREE.Points(
      geo,
      new THREE.PointsMaterial({ color: '#f4f8fc', size: 0.38, transparent: true, opacity: 0.78 }),
    );
    this.scene.add(this.snowPoints);
  }

  private initEntities(): void {
    this.vehicleRigs.forEach((v) => this.scene.remove(v.root));
    this.vehicleRigs.clear();
    this.animalRigs.forEach((a) => this.scene.remove(a.root));
    this.animalRigs.clear();
    this.ginsengMeshes.forEach((g) => this.scene.remove(g));
    this.ginsengMeshes.clear();
    this.bullyRigs.forEach((b) => this.scene.remove(b.root));
    this.bullyRigs.clear();

    // 1. Vehicles
    this.vehicles = [
      {
        id: 'bike-1',
        kind: 'bicycle',
        name: '永久牌二八大杠',
        x: LANDMARKS.home.doorX + 6.5,
        z: LANDMARKS.home.doorZ - 3.5,
        yaw: Math.PI / 2,
        speed: 0,
        steer: 0,
        unlocked: true,
        cargo: [],
        maxCargo: 3,
        headlightOn: false,
      },
      {
        id: 'tractor-1',
        kind: 'tractor',
        name: '东方红手扶拖拉机',
        x: LANDMARKS.coop.doorX - 6.0,
        z: LANDMARKS.coop.doorZ - 8.5,
        yaw: Math.PI,
        speed: 0,
        steer: 0,
        unlocked: this.tractorUnlocked,
        cargo: [],
        maxCargo: this.tractorCargoMax,
        headlightOn: true,
      },
    ];

    this.vehicles.forEach((v) => {
      const rig = v.kind === 'tractor' ? createTractorMesh(this.textures) : createBicycleMesh();
      rig.root.position.set(v.x, getTerrainHeight(v.x, v.z), v.z);
      rig.root.rotation.y = v.yaw;
      this.scene.add(rig.root);
      this.vehicleRigs.set(v.id, rig);
      if (v.kind === 'tractor') {
        void upgradeTractorWithGlb(rig, v.cargo.length);
      } else {
        void upgradeBicycleWithGlb(rig, v.cargo.length);
      }
    });

    // 2. Rich 560m Wildlife Ecosystem (24 animals upgraded with Blender GLBs!)
    this.animals = [];
    const spawnAnimal = (id: string, kind: AnimalKind, x: number, z: number) => {
      const spec: Record<AnimalKind, { name: string; hp: number; r: number; spd: number }> = {
        hare: { name: '雪兔', hp: 34, r: 0.68, spd: 8.0 },
        pheasant: { name: '七彩野鸡', hp: 34, r: 0.68, spd: 6.8 },
        boar: { name: '东北大野猪', hp: 120, r: 1.2, spd: 9.2 },
        boarKing: { name: '黑风野猪王', hp: 340, r: 1.85, spd: 10.2 },
      };
      const s = spec[kind];
      const entity: AnimalEntity = {
        id,
        kind,
        name: s.name,
        x,
        z,
        yaw: this.rand() * Math.PI * 2,
        vx: 0,
        vz: 0,
        hp: s.hp,
        maxHp: s.hp,
        state: 'wander',
        stateTimer: 1 + this.rand() * 3,
        homeX: x,
        homeZ: z,
        radius: s.r,
        speed: s.spd,
        attackCooldown: 0,
        hitFlash: 0,
        animPhase: this.rand() * 6,
      };
      this.animals.push(entity);
      const rig = createAnimalMesh(kind, this.textures);
      rig.root.position.set(x, getTerrainHeight(x, z), z);
      this.scene.add(rig.root);
      this.animalRigs.set(id, rig);
      void upgradeAnimalWithGlb(rig, kind);
    };

    // Mountain Shallow Birch Slopes (North across the Timber Bridge!): 14 Snow Hares & Ring-Necked Pheasants
    // All hunting wildlife lives properly in the mountains north of the frozen river, never inside the village!
    const smallGameCoords: Array<[AnimalKind, number, number]> = [
      ['hare', -48, -94],
      ['hare', -72, -104],
      ['hare', -96, -112],
      ['hare', -126, -98],
      ['hare', -62, -128],
      ['hare', -114, -134],
      ['hare', -154, -108],
      ['pheasant', -38, -106],
      ['pheasant', -84, -92],
      ['pheasant', -108, -124],
      ['pheasant', -52, -138],
      ['pheasant', -140, -128],
      ['pheasant', 36, -102],
      ['pheasant', 58, -118],
    ];
    smallGameCoords.forEach(([kind, x, z], i) => spawnAnimal(`small-${i}`, kind, x, z));

    // Northern Deep Pine Mountain Ridges: 9 Wild Boars + Boss Black-Wind Boar King below Watchtower
    const boarCoords: Array<[number, number]> = [
      [-68, -148],
      [-18, -146],
      [26, -142],
      [66, -136],
      [-92, -168],
      [-10, -182],
      [42, -176],
      [108, -162],
      [-74, -204],
    ];
    boarCoords.forEach(([x, z], i) => spawnAnimal(`boar-${i}`, 'boar', x, z));
    spawnAnimal('boar-king', 'boarKing', LANDMARKS.boarKingLair.x, LANDMARKS.boarKingLair.z);

    // 3. Century Wild Ginseng Spots across Ginseng Valley & Deep Highlands
    this.ginsengSpots = [
      { id: 'ginseng-1', x: LANDMARKS.ginsengPrimary.x, z: LANDMARKS.ginsengPrimary.z, collected: false, respawnTimer: 0 },
      { id: 'ginseng-2', x: 96, z: -172, collected: false, respawnTimer: 0 },
      { id: 'ginseng-3', x: -112, z: -138, collected: false, respawnTimer: 0 },
      { id: 'ginseng-4', x: 14, z: -214, collected: false, respawnTimer: 0 },
      { id: 'ginseng-5', x: -148, z: -98, collected: false, respawnTimer: 0 },
    ];
    this.ginsengSpots.forEach((spot) => {
      const m = createGinsengMesh();
      m.position.set(spot.x, getTerrainHeight(spot.x, spot.z), spot.z);
      this.scene.add(m);
      this.ginsengMeshes.set(spot.id, m);
    });

    // 4. Bully Zhao Laosan & 2 Cronies at Northern Logging Yard
    const bullyDefs: Array<[string, string, number, number, 'bully' | 'thug']> = [
      ['bully-boss', '村霸赵老三', LANDMARKS.bullyYard.x - 4, LANDMARKS.bullyYard.z + 2, 'bully'],
      ['bully-1', '赵家打手甲', LANDMARKS.bullyYard.x, LANDMARKS.bullyYard.z - 3, 'thug'],
      ['bully-2', '赵家打手乙', LANDMARKS.bullyYard.x, LANDMARKS.bullyYard.z + 5, 'thug'],
    ];
    this.bullies = bullyDefs.map(([id, name, x, z, role]) => {
      const rig = createNpcMesh(this.textures, role);
      rig.root.position.set(x, getTerrainHeight(x, z), z);
      this.scene.add(rig.root);
      this.bullyRigs.set(id, rig);
      void upgradeNpcWithGlb(rig, role);
      return {
        id,
        name,
        x,
        z,
        yaw: -Math.PI / 2,
        hp: id === 'bully-boss' ? 125 : 80,
        maxHp: id === 'bully-boss' ? 125 : 80,
        state: this.bulliesDefeated ? 'fled' : 'idle',
        homeX: x,
        homeZ: z,
        attackCooldown: 0,
        hitFlash: 0,
        animPhase: 0,
      };
    });
  }

  // ===== Cinematic Short-Drama Story System =====
  public playStory(scriptId: string, onFinish?: () => void): void {
    const script = STORY_SCRIPTS[scriptId];
    if (!script) {
      onFinish?.();
      return;
    }
    if (document.pointerLockElement) document.exitPointerLock?.();
    this.audio.updateTractorEngine(false, 0, this.isStorm);
    this.activeStory = {
      id: script.id,
      chapter: script.chapter,
      lines: script.lines,
      index: 0,
    };
    this.storyOnFinish = onFinish || null;
    this.mode = 'story';
    this.audio.playPickup();
    this.emitHud();
  }

  public advanceStory(): void {
    if (this.mode !== 'story' || !this.activeStory) return;
    const curLine = this.activeStory.lines[this.activeStory.index];
    if (curLine.choices && curLine.choices.length > 0) return; // Must pick a choice!

    if (this.activeStory.index + 1 < this.activeStory.lines.length) {
      this.activeStory.index += 1;
      this.audio.playPickup();
      this.emitHud();
      return;
    }

    const done = this.storyOnFinish;
    this.activeStory = null;
    this.storyOnFinish = null;
    this.mode = 'playing';
    done?.();
    this.emitHud();
  }

  public skipStory(): void {
    if (this.mode !== 'story' || !this.activeStory) return;
    // Jump directly to a choice line if one exists, otherwise finish story
    const choiceIdx = this.activeStory.lines.findIndex(
      (l, idx) => idx >= this.activeStory!.index && l.choices && l.choices.length > 0,
    );
    if (choiceIdx >= 0) {
      this.activeStory.index = choiceIdx;
      this.emitHud();
      return;
    }
    const done = this.storyOnFinish;
    this.activeStory = null;
    this.storyOnFinish = null;
    this.mode = 'playing';
    done?.();
    this.emitHud();
  }

  public selectStoryChoice(choiceId: string): void {
    if (this.mode !== 'story') return;

    if (choiceId === 'bm_expose' || choiceId === 'bm_safe') {
      const price = choiceId === 'bm_expose' ? 220 : 150;
      // Consume 1 ginseng from bag or vehicles
      const bagIdx = this.bag.indexOf('ginseng');
      if (bagIdx >= 0) {
        this.bag.splice(bagIdx, 1);
      } else {
        for (const v of this.vehicles) {
          const vi = v.cargo.indexOf('ginseng');
          if (vi >= 0) {
            v.cargo.splice(vi, 1);
            this.vehicleRigs.get(v.id)?.updateCargoVisual(v.cargo.length);
            break;
          }
        }
      }
      this.cash += price;
      this.totalEarned += price;
      this.ginsengSold = true;
      this.tractorUnlocked = true;
      const tractor = this.vehicles.find((v) => v.kind === 'tractor');
      if (tractor) tractor.unlocked = true;
      this.reputation = Math.max(this.reputation, choiceId === 'bm_expose' ? 3 : 2);
      this.missionStage = 3;
      this.audio.playCash();
      this.audio.playMissionChord();
      this.saveProgress();

      const nextScript = choiceId === 'bm_expose' ? 'act3_after_expose' : 'act3_after_safe';
      this.playStory(nextScript, () => {
        this.callbacks.onBanner(
          choiceId === 'bm_expose' ? '凭前世行情大赚 ¥220！' : '成交 ¥150 · 喜提拖拉机',
          '供销社门口【东方红手扶拖拉机】已解锁！前往屯北伐木场收拾赵老三！',
        );
      });
      return;
    }

    if (choiceId === 'bully_intimidate' || choiceId === 'bully_fight') {
      this.bullyIntroPlayed = true;
      this.activeStory = null;
      this.storyOnFinish = null;
      this.mode = 'playing';

      if (choiceId === 'bully_intimidate') {
        this.audio.playGunshot(true);
        this.bullyBonusReward = 90;
        this.bullies.forEach((b) => {
          if (b.state !== 'fled') {
            b.hp = Math.max(25, Math.round(b.hp * 0.55));
            b.state = 'charge';
          }
        });
        this.callbacks.onSubtitle('陈大山', '砰！朝天一枪震碎你们狗胆！大黑，咬他们！', 4);
      } else {
        this.bullyBonusReward = 60;
        this.bullies.forEach((b) => {
          if (b.state !== 'fled') b.state = 'charge';
        });
      }
      this.commandDog();
      this.saveProgress();
      this.emitHud();
    }
  }

  private getCurrentFloorY(x: number, z: number): number {
    if (this.activeInterior) {
      return this.interiors.rooms[this.activeInterior].origin.y;
    }
    return getTerrainHeight(x, z);
  }

  private setOutdoorVisibility(visible: boolean): void {
    this.world.group.visible = visible;
    this.skyDome.visible = visible;
    this.snowPoints.visible = visible;
    this.dogRig.root.visible = visible;
    this.dealerNpc.root.visible = visible;
    this.coopBeacon.visible = visible;
    this.marketBeacon.visible = visible;
    this.memoryBeam.visible = visible && this.memoryTimer > 0;
    this.vehicleRigs.forEach((v) => {
      v.root.visible = visible;
    });
    this.animalRigs.forEach((a) => {
      a.root.visible = visible;
    });
    this.bullyRigs.forEach((b) => {
      b.root.visible = visible;
    });
    this.ginsengMeshes.forEach((g) => {
      g.visible = visible;
    });
  }

  public enterInterior(id: InteriorId, silent = false): void {
    const room = this.interiors.rooms[id];
    if (!room) return;
    if (this.activeVehicleId) {
      this.activeVehicleId = null;
      this.audio.updateTractorEngine(false, 0, this.isStorm);
    }

    // Record clean outdoor exit position right in front of that house's doorway
    if (id === 'home') {
      this.outdoorReturnPos = { x: LANDMARKS.home.doorX + 2.5, z: LANDMARKS.home.doorZ + 0.5, yaw: Math.PI / 2 };
    } else if (id === 'coop') {
      this.outdoorReturnPos = { x: LANDMARKS.coop.doorX - 2.4, z: LANDMARKS.coop.doorZ + 0.5, yaw: -Math.PI / 2 };
    } else if (id === 'oldHunter') {
      this.outdoorReturnPos = { x: LANDMARKS.oldHunter.doorX + 2.4, z: LANDMARKS.oldHunter.doorZ + 0.4, yaw: Math.PI / 2 };
    } else {
      this.outdoorReturnPos = { x: LANDMARKS.midMountainCabin.x - 4.8, z: LANDMARKS.midMountainCabin.z + 4.8, yaw: -Math.PI * 0.65 };
    }

    this.activeInterior = id;
    this.interiors.setActive(id);
    this.setOutdoorVisibility(false);

    // Show only the NPC who belongs inside this house
    this.wifeNpc.root.visible = id === 'home';
    this.clerkNpc.root.visible = id === 'coop';
    this.elderNpc.root.visible = id === 'oldHunter';

    this.scene.background = new THREE.Color('#1c1510');
    (this.scene.fog as THREE.FogExp2).density = 0;

    this.playerX = room.origin.x + room.spawnX;
    this.playerZ = room.origin.z + room.spawnZ;
    this.playerYOffset = 0;
    this.playerVelY = 0;
    this.isGrounded = true;
    this.crouching = false;
    this.scopeToggled = false;
    this.mouseAimDown = false;
    this.scopeBlend = 0;
    this.playerYaw = room.spawnYaw;
    this.cameraYaw = room.spawnYaw + Math.PI;
    this.cameraPitch = 0.16;

    this.hunterRig.root.visible = true;
    this.hunterRig.root.position.set(this.playerX, room.origin.y, this.playerZ);
    this.hunterRig.root.rotation.y = this.playerYaw;

    // Snap camera immediately inside room so there is no sweep from outdoor world
    this.camera.position.set(this.playerX, room.origin.y + 1.9, this.playerZ + 1.2);
    this.camera.lookAt(this.playerX, room.origin.y + 1.45, this.playerZ - 2.5);

    if (!silent) {
      this.audio.playFootstep();
      this.audio.playPickup();
      this.callbacks.onSubtitle('系统', `推门进入【${room.title.replace('室内 · ', '')}】`, 2.4);
    }
    this.emitHud();
  }

  public exitInterior(): void {
    if (!this.activeInterior) return;
    this.activeInterior = null;
    this.interiors.setActive(null);
    this.setOutdoorVisibility(true);
    this.wifeNpc.root.visible = false;
    this.clerkNpc.root.visible = false;
    this.elderNpc.root.visible = false;

    this.scene.background = new THREE.Color('#c2ccd4');
    (this.scene.fog as THREE.FogExp2).density = this.isStorm ? 0.0115 : 0.0029;

    this.playerX = this.outdoorReturnPos.x;
    this.playerZ = this.outdoorReturnPos.z;
    this.playerYaw = this.outdoorReturnPos.yaw;
    this.cameraYaw = this.outdoorReturnPos.yaw + Math.PI;
    this.cameraPitch = 0.22;
    this.playerYOffset = 0;
    this.playerVelY = 0;
    this.isGrounded = true;

    // Reunite loyal dog Dahei right outside the door
    this.dogX = this.playerX + Math.sin(this.playerYaw + 0.6) * 2.4;
    this.dogZ = this.playerZ + Math.cos(this.playerYaw + 0.6) * 2.4;

    const py = getTerrainHeight(this.playerX, this.playerZ);
    this.hunterRig.root.position.set(this.playerX, py, this.playerZ);
    this.hunterRig.root.rotation.y = this.playerYaw;
    this.camera.position.set(
      this.playerX + Math.sin(this.cameraYaw) * 5.2,
      py + 2.4,
      this.playerZ + Math.cos(this.cameraYaw) * 5.2,
    );

    this.audio.playFootstep();
    this.audio.playPickup();
    this.emitHud();
  }

  public startNewGame(): void {
    this.audio.unlock();
    this.resetStateToFresh();
    this.saveProgress();
    // Begin step-by-step story right INSIDE Chen's warm adobe home beside Xiaohua!
    this.enterInterior('home', true);
    const room = this.interiors.rooms.home;
    this.playerX = room.origin.x + 0.4;
    this.playerZ = room.origin.z + 0.4;
    this.playerYaw = -2.45;
    this.cameraYaw = -2.45 + Math.PI;
    this.hunterRig.root.position.set(this.playerX, room.origin.y, this.playerZ);
    this.hunterRig.root.rotation.y = this.playerYaw;
    this.playStory('intro_rebirth', () => {
      this.callbacks.onBanner('序幕 · 1983 腊月炕头', '先走到屋里炕边找【媳妇秀兰】按 [E] 查看小花病情');
    });
  }

  public continueGame(): void {
    this.audio.unlock();
    this.loadProgress();
    this.mode = 'playing';
    if (!this.wifeTalkedIntro || !this.hasGun) {
      this.enterInterior('home', true);
    }
    this.callbacks.onBanner('回到 1983 靠山屯', '继续你的林海雪原故事线');
    this.emitHud();
  }

  public resetStateToFresh(): void {
    this.hp = this.maxHp;
    this.warmth = 100;
    this.stamina = 100;
    this.cash = 12;
    this.reputation = 1;
    this.missionStage = 0;
    this.hasGun = false;
    this.wifeTalkedIntro = false;
    this.coopInquired = false;
    this.bridgeCrossedIntro = false;
    this.midCabinLooted = false;
    this.unlockedWeapons = ['single'];
    this.currentWeapon = 'single';
    this.magAmmo = WEAPONS.single.magSize;
    this.reserveAmmo = 18;
    this.bag = [];
    this.sweetPotatoes = 2;
    this.tractorUnlocked = false;
    this.tractorCargoMax = 8;
    this.houseUpgraded = false;
    this.totalHunted = 0;
    this.totalEarned = 0;
    this.medicineBought = false;
    this.elderVisited = false;
    this.ginsengSold = false;
    this.bullyIntroPlayed = false;
    this.bulliesDefeated = false;
    this.boarKingSlain = false;
    this.victoryShown = false;
    this.activeStory = null;
    this.storyOnFinish = null;
    this.activeVehicleId = null;

    if (this.activeInterior) {
      this.activeInterior = null;
      this.interiors.setActive(null);
      this.setOutdoorVisibility(true);
    }
    this.wifeNpc.root.visible = false;
    this.clerkNpc.root.visible = false;
    this.elderNpc.root.visible = false;
    this.interiors.setHomeGunTaken(false);
    this.interiors.setXiaohuaCured(false);
    this.interiors.setHomeUpgraded(false);

    this.playerX = LANDMARKS.home.doorX + 3.2;
    this.playerZ = LANDMARKS.home.doorZ + 1.5;
    this.playerYaw = Math.PI;
    this.cameraYaw = Math.PI;
    this.cameraPitch = 0.24;
    this.dogX = this.playerX + 2.2;
    this.dogZ = this.playerZ + 1.2;
    this.dogMode = 'follow';
    this.dogTargetId = null;
    this.isStorm = false;
    this.weatherTimer = 55;
    this.memoryTimer = 0;

    this.hunterRig.setWeaponVisual(this.currentWeapon);
    this.hunterRig.gunGroup.visible = false;
    this.world.setHouseUpgraded(false);
    this.initEntities();
    this.emitHud();
  }

  private saveProgress(): void {
    const data: SaveData = {
      cash: this.cash,
      reputation: this.reputation,
      missionStage: this.missionStage,
      storyStep: this.getMissionInfo().stepNum,
      hasGun: this.hasGun,
      wifeTalkedIntro: this.wifeTalkedIntro,
      coopInquired: this.coopInquired,
      bridgeCrossedIntro: this.bridgeCrossedIntro,
      unlockedWeapons: this.unlockedWeapons,
      currentWeapon: this.currentWeapon,
      reserveAmmo: this.reserveAmmo,
      sweetPotatoes: this.sweetPotatoes,
      tractorUnlocked: this.tractorUnlocked,
      tractorCargoMax: this.tractorCargoMax,
      houseUpgraded: this.houseUpgraded,
      totalHunted: this.totalHunted,
      totalEarned: this.totalEarned,
      medicineBought: this.medicineBought,
      elderVisited: this.elderVisited,
      ginsengSold: this.ginsengSold,
      bullyIntroPlayed: this.bullyIntroPlayed,
      bulliesDefeated: this.bulliesDefeated,
      boarKingSlain: this.boarKingSlain,
      victoryShown: this.victoryShown,
    };
    try {
      localStorage.setItem(SAVE_KEY, JSON.stringify(data));
    } catch {
      // ignore storage quota errors
    }
  }

  private loadProgress(): void {
    try {
      const raw = localStorage.getItem(SAVE_KEY);
      if (!raw) {
        this.resetStateToFresh();
        return;
      }
      const data = JSON.parse(raw) as Partial<SaveData>;
      this.resetStateToFresh();
      this.cash = data.cash ?? 12;
      this.reputation = data.reputation ?? 1;
      this.missionStage = data.missionStage ?? 0;
      this.hasGun = data.hasGun ?? this.missionStage > 0;
      this.wifeTalkedIntro = data.wifeTalkedIntro ?? this.missionStage > 0;
      this.coopInquired = data.coopInquired ?? this.missionStage > 0;
      this.bridgeCrossedIntro = data.bridgeCrossedIntro ?? this.missionStage > 0;
      this.unlockedWeapons = data.unlockedWeapons?.length ? data.unlockedWeapons : ['single'];
      this.currentWeapon = data.currentWeapon ?? 'single';
      this.magAmmo = WEAPONS[this.currentWeapon].magSize;
      this.reserveAmmo = data.reserveAmmo ?? 18;
      this.sweetPotatoes = data.sweetPotatoes ?? 2;
      this.tractorUnlocked = Boolean(data.tractorUnlocked);
      this.tractorCargoMax = data.tractorCargoMax ?? 8;
      this.houseUpgraded = Boolean(data.houseUpgraded);
      this.totalHunted = data.totalHunted ?? 0;
      this.totalEarned = data.totalEarned ?? 0;
      this.medicineBought = Boolean(data.medicineBought);
      this.elderVisited = Boolean(data.elderVisited);
      this.ginsengSold = Boolean(data.ginsengSold);
      this.bullyIntroPlayed = Boolean(data.bullyIntroPlayed);
      this.bulliesDefeated = Boolean(data.bulliesDefeated);
      this.boarKingSlain = Boolean(data.boarKingSlain);
      this.victoryShown = Boolean(data.victoryShown);

      this.hunterRig.setWeaponVisual(this.currentWeapon);
      this.hunterRig.gunGroup.visible = this.hasGun;
      this.interiors.setHomeGunTaken(this.hasGun);
      this.interiors.setXiaohuaCured(this.missionStage >= 1);
      this.interiors.setHomeUpgraded(this.houseUpgraded);
      this.world.setHouseUpgraded(this.houseUpgraded);
      this.initEntities();
    } catch {
      this.resetStateToFresh();
    }
  }

  public setMode(mode: HudSnapshot['mode']): void {
    this.mode = mode;
    if (mode !== 'playing') {
      this.mouseAimDown = false;
      this.scopeToggled = false;
      this.scopeBlend = 0;
      this.holdingBreath = false;
      this.hunterRig.root.visible = true;
      if (document.pointerLockElement) {
        document.exitPointerLock?.();
      }
    }
    this.emitHud();
  }

  public respawnAtHome(): void {
    this.hp = this.maxHp;
    this.warmth = 100;
    this.stamina = 100;
    this.bag = [];
    this.activeVehicleId = null;
    this.playerYOffset = 0;
    this.playerVelY = 0;
    this.isGrounded = true;
    this.crouching = false;
    this.scopeToggled = false;
    this.scopeBlend = 0;
    this.hunterRig.root.visible = true;
    this.enterInterior('home', true);
    this.mode = 'playing';
    this.callbacks.onSubtitle('陈大山', '幸好屯里老乡及时把咱抬回自家热炕头……缓过劲了，推门接着干！', 4.5);
    this.emitHud();
  }

  private hasGinsengInInventory(): boolean {
    return this.bag.includes('ginseng') || this.vehicles.some((v) => v.cargo.includes('ginseng'));
  }

  public getMissionInfo(): MissionInfo {
    const ginsengSpot = this.ginsengSpots.find((g) => !g.collected) || this.ginsengSpots[0];
    const boarKing = this.animals.find((a) => a.kind === 'boarKing');
    const totalSteps = 12;

    // Step 1: Prologue — Wake up inside Chen's home, talk to Xiulan by the kang
    if (this.missionStage === 0 && !this.wifeTalkedIntro) {
      return {
        stage: 0,
        stepNum: 1,
        totalSteps,
        actLabel: '序幕 · 第 1/12 步',
        title: '炕头探病：询问秀兰',
        desc: '在屋里走到炕边，按 [E] 与【媳妇秀兰】交谈，查看发高烧的小花。',
        beaconX: LANDMARKS.home.doorX,
        beaconZ: LANDMARKS.home.doorZ,
        beaconColor: 0xf6c945,
        beaconLabel: '屋内炕边 · 媳妇秀兰',
        targetInterior: 'home',
      };
    }

    // Step 2: Act 1 — Pick up heirloom single-barrel shotgun from wall gun rack inside home
    if (this.missionStage === 0 && !this.hasGun) {
      return {
        stage: 0,
        stepNum: 2,
        totalSteps,
        actLabel: '第一章 · 第 2/12 步',
        title: '东墙取枪：单管土铳',
        desc: '走到屋里东墙【木枪架】旁按 [E]，取下祖传单管土铳与 18 发猎弹。',
        beaconX: LANDMARKS.home.doorX,
        beaconZ: LANDMARKS.home.doorZ,
        beaconColor: 0xf6c945,
        beaconLabel: '屋内东墙 · 木枪架',
        targetInterior: 'home',
      };
    }

    // Step 3: Act 1 — Exit home, walk into State Supply Coop and ask Clerk Wang about medicine price
    if (this.missionStage === 0 && !this.coopInquired) {
      return {
        stage: 0,
        stepNum: 3,
        totalSteps,
        actLabel: '第一章 · 第 3/12 步',
        title: '进供销社问退烧药价',
        desc: this.activeInterior === 'home'
          ? '走到南墙木门按 [E] 推门出屋，去对面【靠山屯国营供销社】推门进屋找老王问药价。'
          : this.activeInterior === 'coop'
            ? '走到柜台前按 [E] 与售货员【老王】交谈，打听退烧西药和山货收购价。'
            : '穿过村中大路到东侧【靠山屯国营供销社】，在门口按 [E] 推门进屋问药价。',
        beaconX: LANDMARKS.coop.doorX,
        beaconZ: LANDMARKS.coop.doorZ,
        beaconColor: 0xf6c945,
        beaconLabel: '国营供销社（推门进入）',
        targetInterior: 'coop',
      };
    }

    // Step 4-6: Act 2 — Hunt in Mountain Birch Hills -> Buy Medicine inside Coop -> Deliver inside Home
    if (this.missionStage === 0) {
      if (this.medicineBought) {
        return {
          stage: 0,
          stepNum: 6,
          totalSteps,
          actLabel: '第二章 · 第 6/12 步',
          title: '回屋送退烧药救小花',
          desc: this.activeInterior === 'home'
            ? '走到炕边按 [E]，把退烧特效药交给【媳妇秀兰】给小花服下！'
            : '退烧药买到了！快回【陈家院子】推门进屋，走到炕边把药交给秀兰！',
          beaconX: LANDMARKS.home.doorX,
          beaconZ: LANDMARKS.home.doorZ,
          beaconColor: 0x56d970,
          beaconLabel: '回陈家屋里送药',
          targetInterior: 'home',
        };
      }
      if (this.cash >= 25 || this.bag.length > 0 || this.vehicles.some((v) => v.cargo.length > 0)) {
        return {
          stage: 0,
          stepNum: 5,
          totalSteps,
          actLabel: '第二章 · 第 5/12 步',
          title: '回供销社卖山货买药',
          desc: this.activeInterior === 'coop'
            ? '在柜台前按 [E] 卖掉猎物，花 ¥25 买下【小花退烧特效药】！'
            : '带着猎物回村东【靠山屯国营供销社】推门进屋，卖山货买退烧药（¥25）！',
          beaconX: LANDMARKS.coop.doorX,
          beaconZ: LANDMARKS.coop.doorZ,
          beaconColor: 0xf6c945,
          beaconLabel: '供销社卖货买药',
          targetInterior: 'coop',
        };
      }
      return {
        stage: 0,
        stepNum: 4,
        totalSteps,
        actLabel: '第二章 · 第 4/12 步',
        title: '过冰河木桥进山首猎',
        desc: this.activeInterior
          ? '先推门出屋，骑二八大杠沿村中大路向北过【冰河木桥】，去北山白桦林打 2 只雪兔或野鸡！'
          : '沿村中大路向北过【冰河木桥】，进西北【北山白桦林猎场】打 2 只雪兔或野鸡（右键/V 开瞄准镜，C 蹲行潜近）。',
        beaconX: LANDMARKS.birchWoods.x,
        beaconZ: LANDMARKS.birchWoods.z,
        beaconColor: 0xf6c945,
        beaconLabel: '北山·白桦林猎场',
        targetInterior: null,
      };
    }

    // Step 7: Act 3 — Visit Old Hunter Uncle Zhang INSIDE his notched-log cabin
    if (this.missionStage === 1) {
      return {
        stage: 1,
        stepNum: 7,
        totalSteps,
        actLabel: '第三章 · 第 7/12 步',
        title: '进木屋拜访老猎户张大爷',
        desc: this.activeInterior === 'oldHunter'
          ? '走到木桌火炉旁按 [E]，向【老猎户张大爷】讨教深山规矩与老参谷下落。'
          : '去屯西【老猎户张大爷木屋】，推门进屋向张大爷讨教深山狩猎与老参谷秘辛。',
        beaconX: LANDMARKS.oldHunter.doorX,
        beaconZ: LANDMARKS.oldHunter.doorZ,
        beaconColor: 0x6ce5a3,
        beaconLabel: '老猎户张大爷木屋',
        targetInterior: 'oldHunter',
      };
    }

    // Step 8 & 9: Act 4 — Harvest Century Ginseng under Ancient Pine -> Confront Old Liu at Forest Railway Black Market
    if (this.missionStage === 2) {
      if (this.hasGinsengInInventory()) {
        return {
          stage: 2,
          stepNum: 9,
          totalSteps,
          actLabel: '第四章 · 第 9/12 步',
          title: '林铁黑市交锋 · 出售老山参',
          desc: '带着百年老山参去东郊【森林小火车站黑市】紫色光柱找老刘交锋变现，喜提东方红拖拉机！',
          beaconX: LANDMARKS.blackMarket.doorX,
          beaconZ: LANDMARKS.blackMarket.doorZ,
          beaconColor: 0xc47dff,
          beaconLabel: '东郊林铁黑市站台',
          targetInterior: null,
        };
      }
      return {
        stage: 2,
        stepNum: 8,
        totalSteps,
        actLabel: '第四章 · 第 8/12 步',
        title: '过桥进山 · 古松老参谷采参',
        desc: '过冰河木桥进深山（冷了可推门进半山木屋烤火），按 [Tab] 触发记忆去东山百年古松下采挖【百年老山参】！',
        beaconX: ginsengSpot.x,
        beaconZ: ginsengSpot.z,
        beaconColor: 0xffe44d,
        beaconLabel: '百年古松·老参谷',
        targetInterior: null,
      };
    }

    // Step 10: Act 5 — Logging Yard Showdown with Bully Zhao Laosan
    if (this.missionStage === 3) {
      return {
        stage: 3,
        stepNum: 10,
        totalSteps,
        actLabel: '第五章 · 第 10/12 步',
        title: '伐木场硬刚村霸赵老三',
        desc: '去供销社门口按 [F] 开上东方红拖拉机，驶向屯北【赵老三大院与伐木场】正面立威！',
        beaconX: LANDMARKS.bullyYard.x - 4,
        beaconZ: LANDMARKS.bullyYard.z + 2,
        beaconColor: 0xe645c6,
        beaconLabel: '屯北·赵老三伐木场',
        targetInterior: null,
      };
    }

    // Step 11 & 12: Act 6 — Hunt Black-Wind Boar King & Build Red-Brick Grand House
    if (this.missionStage === 4) {
      if (!this.boarKingSlain && boarKing) {
        return {
          stage: 4,
          stepNum: 11,
          totalSteps,
          actLabel: '第六章 · 第 11/12 步',
          title: '黑风岭除害 · 猎杀野猪王',
          desc: '建议在供销社换双管枪/五六半，开拖拉机杀入北山【黑风岭瞭望塔】下，合力击倒黑风野猪王！',
          beaconX: boarKing.x,
          beaconZ: boarKing.z,
          beaconColor: 0xff3b2f,
          beaconLabel: '黑风岭·野猪王老巢',
          targetInterior: null,
        };
      }
      if (!this.houseUpgraded) {
        return {
          stage: 4,
          stepNum: 12,
          totalSteps,
          actLabel: '第六章 · 第 12/12 步',
          title: '衣锦还乡 · 翻盖红砖大瓦房',
          desc: '进【国营供销社】柜台卖货攒够 ¥280 买【红砖大瓦房建材】，让妻女住进全屯头号大瓦房！',
          beaconX: LANDMARKS.coop.doorX,
          beaconZ: LANDMARKS.coop.doorZ,
          beaconColor: 0x56d970,
          beaconLabel: '供销社置办红砖大瓦房',
          targetInterior: 'coop',
        };
      }
    }

    return {
      stage: 5,
      stepNum: 12,
      totalSteps,
      actLabel: '终章 · 自由猎王模式',
      title: '1983 靠山屯传奇 · 驰骋大林海',
      desc: '红砖大瓦房已落成！随时推门回家烤火、进供销社交易、开拖拉机进北山继续你的 1983 猎王传奇。',
      beaconX: LANDMARKS.home.doorX,
      beaconZ: LANDMARKS.home.doorZ,
      beaconColor: 0x56d970,
      beaconLabel: '陈氏红砖大瓦房',
      targetInterior: null,
    };
  }

  public getAllSellableLoot(): { items: LootType[]; totalValue: number } {
    const all: LootType[] = [...this.bag];
    this.vehicles.forEach((v) => {
      if (v.unlocked) all.push(...v.cargo);
    });
    const totalValue = all.reduce((sum, t) => sum + LOOT_TABLE[t].price, 0);
    return { items: all, totalValue };
  }

  public sellAllLoot(): number {
    const { items, totalValue } = this.getAllSellableLoot();
    if (items.length === 0) return 0;

    const hadGinseng = items.includes('ginseng');
    this.bag = [];
    this.vehicles.forEach((v) => {
      v.cargo = [];
      this.vehicleRigs.get(v.id)?.updateCargoVisual(0);
    });

    this.cash += totalValue;
    this.totalEarned += totalValue;
    this.audio.playCash();

    // If player sells ginseng at Supply Coop during Stage 2, still gracefully unlock tractor & progress!
    if (hadGinseng && this.missionStage === 2 && !this.ginsengSold) {
      this.ginsengSold = true;
      this.tractorUnlocked = true;
      const tractor = this.vehicles.find((v) => v.kind === 'tractor');
      if (tractor) tractor.unlocked = true;
      this.reputation = Math.max(this.reputation, 3);
      this.missionStage = 3;
      this.audio.playMissionChord();
      this.callbacks.onBanner('老山参出手 · 喜提东方红拖拉机！', '供销社门口拖拉机已解锁，去屯北伐木场收拾赵老三！');
    } else {
      this.callbacks.onSubtitle('收购站老王', `好山货！总共给你现结 ¥${totalValue} 大团结，数好咯！`, 4);
    }

    this.saveProgress();
    this.emitHud();
    return totalValue;
  }

  public buyShopItem(itemId: string): boolean {
    if (itemId === 'medicine') {
      if (this.medicineBought || this.cash < 25) return false;
      this.cash -= 25;
      this.medicineBought = true;
      this.audio.playCash();
      this.callbacks.onSubtitle('陈大山', '退烧药买着了！赶紧骑车回自家院门给秀兰！', 4.5);
    } else if (itemId === 'ammo') {
      if (this.cash < 15) return false;
      this.cash -= 15;
      this.reserveAmmo += 12;
      this.audio.playCash();
    } else if (itemId === 'potato') {
      if (this.cash < 12) return false;
      this.cash -= 12;
      this.sweetPotatoes += 3;
      this.audio.playCash();
    } else if (itemId === 'double') {
      if (this.unlockedWeapons.includes('double') || this.cash < WEAPONS.double.price) return false;
      this.cash -= WEAPONS.double.price;
      this.unlockedWeapons.push('double');
      this.switchWeapon('double');
      this.reserveAmmo += 10;
      this.audio.playMissionChord();
      this.callbacks.onSubtitle('陈大山', '双管猎枪到手！进北山老林碰见野猪群也不虚了！', 4.5);
    } else if (itemId === 'rifle56') {
      if (this.unlockedWeapons.includes('rifle56') || this.cash < WEAPONS.rifle56.price) return false;
      this.cash -= WEAPONS.rifle56.price;
      this.unlockedWeapons.push('rifle56');
      this.switchWeapon('rifle56');
      this.reserveAmmo += 24;
      this.audio.playMissionChord();
      this.callbacks.onSubtitle('陈大山', '五六式半自动！全靠山屯独一份的硬家伙！', 4.5);
    } else if (itemId === 'tractor') {
      if (this.tractorUnlocked || this.cash < 120) return false;
      this.cash -= 120;
      this.tractorUnlocked = true;
      const tractor = this.vehicles.find((v) => v.kind === 'tractor');
      if (tractor) tractor.unlocked = true;
      this.audio.playMissionChord();
      this.callbacks.onSubtitle('陈大山', '东方红手扶拖拉机钥匙到手！出门按 F 突突突飙雪原！', 5);
    } else if (itemId === 'cargo') {
      if (this.tractorCargoMax >= 12 || this.cash < 70) return false;
      this.cash -= 70;
      this.tractorCargoMax = 12;
      const tractor = this.vehicles.find((v) => v.kind === 'tractor');
      if (tractor) tractor.maxCargo = 12;
      this.audio.playCash();
    } else if (itemId === 'house') {
      if (this.houseUpgraded || this.cash < 280) return false;
      this.cash -= 280;
      this.houseUpgraded = true;
      this.reputation = 5;
      this.world.setHouseUpgraded(true);
      this.interiors.setHomeUpgraded(true);
      this.audio.playMissionChord();
      if (this.missionStage === 4 && this.boarKingSlain) {
        this.missionStage = 5;
      }
      if (!this.victoryShown) {
        this.victoryShown = true;
        if (this.activeInterior) this.exitInterior();
        this.saveProgress();
        this.playStory('act6_victory', () => {
          this.mode = 'victory';
          this.callbacks.onVictory();
        });
        return true;
      }
    } else {
      return false;
    }

    this.saveProgress();
    this.emitHud();
    return true;
  }

  public switchWeapon(id: WeaponId): void {
    if (!this.unlockedWeapons.includes(id)) return;
    if (this.currentWeapon === id) return;
    this.currentWeapon = id;
    this.magAmmo = Math.min(WEAPONS[id].magSize, this.reserveAmmo > 0 ? WEAPONS[id].magSize : 0);
    this.reloadTimer = 0;
    this.hunterRig.setWeaponVisual(id);
    this.emitHud();
  }

  public eatSweetPotato(): void {
    if (this.mode !== 'playing' || this.sweetPotatoes <= 0) return;
    this.sweetPotatoes -= 1;
    this.hp = Math.min(this.maxHp, this.hp + 38);
    this.warmth = Math.min(100, this.warmth + 48);
    this.stamina = 100;
    this.audio.playPickup();
    this.callbacks.onSubtitle('陈大山', '热乎烤红薯下肚，浑身暖和了！', 2.8);
    this.emitHud();
  }

  public triggerRebirthMemory(): void {
    if (this.mode !== 'playing') return;
    this.memoryTimer = 12;
    this.audio.playMemoryPulse();
    const g = this.ginsengSpots.find((s) => !s.collected);
    if (g) {
      this.callbacks.onSubtitle('前世记忆涌现', '“83年腊月，过冰河往东北秘坳老红松下有一窝百年老山参！”（金色光柱已亮起）', 5.2);
    } else {
      this.callbacks.onSubtitle('前世记忆涌现', '雪原风向与黑风岭野猪王行踪已在雷达上显现！', 3.5);
    }
    this.emitHud();
  }

  public commandDog(): void {
    if (this.mode !== 'playing') return;
    this.audio.playDogBark();
    let bestId: string | null = null;
    let bestDist = 48;
    this.animals.forEach((a) => {
      if (a.state === 'downed' || a.state === 'collected') return;
      const d = Math.hypot(a.x - this.playerX, a.z - this.playerZ);
      if (d < bestDist) {
        bestDist = d;
        bestId = `animal:${a.id}`;
      }
    });
    this.bullies.forEach((b) => {
      if (b.state === 'fled') return;
      const d = Math.hypot(b.x - this.playerX, b.z - this.playerZ);
      if (d < bestDist) {
        bestDist = d;
        bestId = `bully:${b.id}`;
      }
    });

    if (bestId) {
      this.dogMode = 'attack';
      this.dogTargetId = bestId;
      this.dogAttackTimer = 10;
      this.callbacks.onSubtitle('陈大山', '大黑，上！咬住它别让跑了！', 2.4);
    } else {
      this.dogMode = 'follow';
      this.dogTargetId = null;
      this.callbacks.onSubtitle('陈大山', '大黑，跟紧咱！', 2);
    }
  }

  public toggleVehicle(): void {
    if (this.mode !== 'playing') return;
    if (this.activeVehicleId) {
      const v = this.vehicles.find((item) => item.id === this.activeVehicleId);
      if (v) {
        v.speed *= 0.25;
        this.playerX = v.x + Math.cos(v.yaw) * 2.2;
        this.playerZ = v.z - Math.sin(v.yaw) * 2.2;
        this.clampAndCollidePlayer();
      }
      this.activeVehicleId = null;
      this.audio.updateTractorEngine(false, 0, this.isStorm);
      this.emitHud();
      return;
    }

    let nearest: VehicleState | null = null;
    let bestDist = 5.0;
    for (const v of this.vehicles) {
      const d = Math.hypot(v.x - this.playerX, v.z - this.playerZ);
      if (d < bestDist) {
        bestDist = d;
        nearest = v;
      }
    }
    if (!nearest) return;
    if (!nearest.unlocked) {
      this.callbacks.onSubtitle(
        '陈大山',
        '这台东方红手扶拖拉机还没拿到钥匙——卖掉百年老山参（或在供销社花 ¥120）就能开走！',
        4.5,
      );
      return;
    }

    this.activeVehicleId = nearest.id;
    let moved = 0;
    while (this.bag.length > 0 && nearest.cargo.length < nearest.maxCargo) {
      const item = this.bag.pop()!;
      nearest.cargo.push(item);
      moved++;
    }
    this.vehicleRigs.get(nearest.id)?.updateCargoVisual(nearest.cargo.length);
    if (nearest.kind === 'bicycle') this.audio.playBikeBell();
    if (moved > 0) {
      this.callbacks.onSubtitle('陈大山', `把背篓里的 ${moved} 件山货稳稳装进了车斗！`, 2.8);
    }
    this.emitHud();
  }

  public triggerInteract(): void {
    if (this.mode === 'story') {
      this.advanceStory();
      return;
    }
    if (this.mode !== 'playing') return;
    this.currentInteractAction?.();
  }

  public setTouchMove(x: number, y: number): void {
    this.touchMoveX = x;
    this.touchMoveY = y;
  }

  public setTouchAim(aim: boolean): void {
    this.touchAim = aim;
  }

  public fireAction(): void {
    if (this.mode === 'story') {
      this.advanceStory();
      return;
    }
    if (this.mode !== 'playing') return;
    if (this.activeVehicleId) {
      const v = this.vehicles.find((item) => item.id === this.activeVehicleId);
      if (v?.kind === 'bicycle') this.audio.playBikeBell();
      return;
    }
    this.tryShoot();
  }

  private tryShoot(): void {
    if (!this.hasGun) {
      this.callbacks.onSubtitle('陈大山', '手里还没拿枪呢！先去陈家屋里东墙【木枪架】按 [E] 取下猎枪！', 3.0);
      return;
    }
    if (this.activeInterior) {
      this.callbacks.onSubtitle('陈大山', '屋里不能开枪！出门到山林里再端枪打猎。', 2.4);
      return;
    }
    if (this.shootCooldown > 0 || this.reloadTimer > 0) return;
    const w = WEAPONS[this.currentWeapon];
    if (this.magAmmo <= 0) {
      if (this.reserveAmmo > 0) {
        this.reloadTimer = w.reloadTime;
      } else {
        this.callbacks.onSubtitle('陈大山', '子弹打光了！回供销社补充猎枪子弹吧！', 3);
      }
      return;
    }

    this.magAmmo -= 1;
    this.shootCooldown = w.cooldown;
    this.recoilPitch += w.id === 'rifle56' ? 0.03 : 0.052;
    this.audio.playGunshot(w.id !== 'single');

    const muzzleWorld = new THREE.Vector3();
    this.hunterRig.muzzlePoint.getWorldPosition(muzzleWorld);
    this.muzzleLight.position.copy(muzzleWorld);
    this.muzzleLight.intensity = 18;
    this.muzzleFlashTimer = 0.06;

    const raycaster = new THREE.Raycaster();
    raycaster.setFromCamera(new THREE.Vector2(0, 0), this.camera);
    const scopedShot = this.scopeBlend > 0.55;
    const shotOrigin = scopedShot ? raycaster.ray.origin.clone() : muzzleWorld.clone();
    const aimPoint = raycaster.ray.origin.clone().add(raycaster.ray.direction.clone().multiplyScalar(w.range));
    this.playerYaw = this.cameraYaw + Math.PI;

    let hitSomething = false;
    let killedSomething = false;
    const perPelletDamage = w.damage / Math.max(1, w.pellets * 0.65);

    for (let p = 0; p < w.pellets; p++) {
      const dir = aimPoint.clone().sub(shotOrigin).normalize();
      const spreadScale = scopedShot
        ? w.spread * (this.holdingBreath ? 0.03 : this.crouching ? 0.07 : 0.14)
        : this.isAiming()
          ? w.spread * 0.45
          : this.crouching
            ? w.spread * 0.72
            : w.spread;
      dir.x += (this.rand() - 0.5) * spreadScale;
      dir.y += (this.rand() - 0.5) * spreadScale;
      dir.z += (this.rand() - 0.5) * spreadScale;
      dir.normalize();

      let bestDist = w.range;
      let hitAnimal: AnimalEntity | null = null;
      let hitBully: BullyEntity | null = null;

      for (const a of this.animals) {
        if (a.state === 'downed' || a.state === 'collected') continue;
        const ay = getTerrainHeight(a.x, a.z) + (a.kind === 'hare' || a.kind === 'pheasant' ? 0.45 : 0.9);
        const center = new THREE.Vector3(a.x, ay, a.z);
        const toTarget = center.clone().sub(shotOrigin);
        const proj = toTarget.dot(dir);
        if (proj < 0 || proj > bestDist) continue;
        const closest = shotOrigin.clone().add(dir.clone().multiplyScalar(proj));
        if (closest.distanceTo(center) <= a.radius + 0.5) {
          bestDist = proj;
          hitAnimal = a;
          hitBully = null;
        }
      }

      for (const b of this.bullies) {
        if (b.state === 'fled') continue;
        const by = getTerrainHeight(b.x, b.z) + 1.05;
        const center = new THREE.Vector3(b.x, by, b.z);
        const toTarget = center.clone().sub(shotOrigin);
        const proj = toTarget.dot(dir);
        if (proj < 0 || proj > bestDist) continue;
        const closest = shotOrigin.clone().add(dir.clone().multiplyScalar(proj));
        if (closest.distanceTo(center) <= 0.95) {
          bestDist = proj;
          hitBully = b;
          hitAnimal = null;
        }
      }

      const endPoint = muzzleWorld.clone().add(dir.clone().multiplyScalar(bestDist));
      this.spawnTracer(muzzleWorld, endPoint);

      if (hitAnimal) {
        hitSomething = true;
        if (this.damageAnimal(hitAnimal, perPelletDamage)) killedSomething = true;
        this.spawnBurst(endPoint, '#d9483b', 3);
      } else if (hitBully) {
        hitSomething = true;
        if (this.damageBully(hitBully, perPelletDamage)) killedSomething = true;
        this.spawnBurst(endPoint, '#f0c259', 3);
      } else if (p === 0) {
        this.spawnBurst(endPoint, '#eef4fa', 3);
      }
    }

    this.spawnBurst(muzzleWorld, '#cfd4d8', 4);
    if (hitSomething) {
      this.audio.playHit();
      this.callbacks.onHitMarker(killedSomething);
    }

    this.animals.forEach((a) => {
      if (a.state === 'downed' || a.state === 'collected') return;
      const d = Math.hypot(a.x - this.playerX, a.z - this.playerZ);
      if (d < 36) {
        if (a.kind === 'boar' || a.kind === 'boarKing') {
          a.state = 'charge';
          a.stateTimer = 8;
        } else {
          a.state = 'flee';
          a.stateTimer = 4.5;
        }
      }
    });

    if (this.magAmmo === 0 && this.reserveAmmo > 0) {
      this.reloadTimer = w.reloadTime;
    }
    this.emitHud();
  }

  private damageAnimal(a: AnimalEntity, amount: number): boolean {
    if (a.state === 'downed' || a.state === 'collected') return false;
    a.hp -= amount;
    a.hitFlash = 0.16;
    if (a.kind === 'boar' || a.kind === 'boarKing') {
      a.state = 'charge';
      a.stateTimer = 10;
      this.audio.playBoarGrunt();
    } else {
      a.state = 'flee';
      a.stateTimer = 4;
    }
    if (a.hp <= 0) {
      a.hp = 0;
      a.state = 'downed';
      a.stateTimer = 180;
      this.totalHunted += 1;
      if (a.kind === 'boarKing') {
        this.boarKingSlain = true;
        this.reputation = Math.max(this.reputation, 4);
        this.audio.playMissionChord();
        this.saveProgress();
        this.playStory('act5_boar_king_slain', () => {
          this.callbacks.onBanner('黑风野猪王伏诛！', '快上前按 [E] 收取野猪王，回供销社卖钱盖红砖大瓦房！');
        });
      }
      return true;
    }
    return false;
  }

  private damageBully(b: BullyEntity, amount: number): boolean {
    if (b.state === 'fled') return false;
    b.hp -= amount;
    b.hitFlash = 0.16;
    b.state = 'charge';
    this.bullies.forEach((other) => {
      if (other.state === 'idle' || other.state === 'taunt') other.state = 'charge';
    });

    if (b.hp <= 0) {
      b.state = 'fled';
      this.callbacks.onSubtitle(b.name, '哎哟妈呀！陈大山动真格的了，快跑啊！', 3);
      if (this.bullies.every((item) => item.state === 'fled') && !this.bulliesDefeated) {
        this.bulliesDefeated = true;
        const reward = this.bullyBonusReward;
        this.cash += reward;
        this.totalEarned += reward;
        this.reputation = Math.max(this.reputation, 4);
        if (this.missionStage === 3) this.missionStage = 4;
        this.audio.playMissionChord();
        this.saveProgress();
        this.playStory('act4_cleared', () => {
          this.callbacks.onBanner(`全屯立威 · 获赔 ¥${reward}`, '北上【黑风岭护林瞭望塔】，围猎黑风野猪王！');
        });
      }
      return true;
    }
    return false;
  }

  private spawnTracer(start: THREE.Vector3, end: THREE.Vector3): void {
    const geo = new THREE.BufferGeometry().setFromPoints([start, end]);
    const mat = new THREE.LineBasicMaterial({ color: '#ffea9c', transparent: true, opacity: 0.85 });
    const line = new THREE.Line(geo, mat);
    this.scene.add(line);
    this.tracers.push({ line, life: 0.08 });
  }

  private spawnBurst(pos: THREE.Vector3, color: string, count: number): void {
    for (let i = 0; i < count; i++) {
      const mesh = new THREE.Mesh(
        new THREE.BoxGeometry(0.18, 0.18, 0.18),
        new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.85 }),
      );
      mesh.position.copy(pos);
      this.scene.add(mesh);
      this.particles.push({
        mesh,
        vx: (this.rand() - 0.5) * 4,
        vy: 1.4 + this.rand() * 2.5,
        vz: (this.rand() - 0.5) * 4,
        life: 0.35 + this.rand() * 0.25,
        maxLife: 0.6,
        scaleGrow: 0.8,
      });
    }
  }

  private spawnSmokePuff(pos: THREE.Vector3, color = '#9da4ab', scale = 0.26): void {
    const mesh = new THREE.Mesh(
      new THREE.DodecahedronGeometry(scale, 0),
      new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.52 }),
    );
    mesh.position.copy(pos);
    this.scene.add(mesh);
    this.particles.push({
      mesh,
      vx: (this.rand() - 0.5) * 0.6,
      vy: 1.5 + this.rand() * 0.9,
      vz: (this.rand() - 0.5) * 0.6,
      life: 0.9,
      maxLife: 0.9,
      scaleGrow: 1.8,
    });
  }

  private isAiming(): boolean {
    return (
      (this.mouseAimDown || this.scopeToggled || this.touchAim) &&
      !this.activeVehicleId &&
      !this.activeInterior &&
      this.hasGun &&
      this.mode === 'playing'
    );
  }

  public triggerJump(): void {
    if (this.mode !== 'playing') return;
    if (this.activeVehicleId) {
      const v = this.vehicles.find((item) => item.id === this.activeVehicleId);
      if (v?.kind === 'bicycle') this.audio.playBikeBell();
      return;
    }
    if (!this.isGrounded || this.stamina < 8) return;
    this.isGrounded = false;
    this.playerVelY = this.activeInterior ? 5.2 : 7.4;
    this.crouching = false;
    this.scopeToggled = false;
    this.stamina = Math.max(0, this.stamina - 8);
    this.audio.playFootstep();
    if (!this.activeInterior) {
      const py = getTerrainHeight(this.playerX, this.playerZ);
      this.spawnSmokePuff(new THREE.Vector3(this.playerX, py + 0.12, this.playerZ), '#e6edf2', 0.36);
    }
  }

  public toggleCrouch(): void {
    if (this.mode !== 'playing' || this.activeVehicleId) return;
    if (!this.isGrounded) return;
    this.crouching = !this.crouching;
    this.emitHud();
  }

  public toggleScope(): void {
    if (this.mode !== 'playing' || this.activeVehicleId) return;
    this.scopeToggled = !this.scopeToggled;
    this.emitHud();
  }

  public cycleScopeZoom(delta = 1): void {
    if (!this.isAiming()) return;
    const next = THREE.MathUtils.clamp(this.scopeZoomIdx + delta, 0, this.scopeZoomLevels.length - 1);
    if (next !== this.scopeZoomIdx) {
      this.scopeZoomIdx = next;
      this.emitHud();
    }
  }

  private loop = (now: number): void => {
    if (this.disposed) return;
    this.rafId = requestAnimationFrame(this.loop);
    const dt = Math.min(0.05, Math.max(0.001, (now - this.lastFrameTime) / 1000));
    this.lastFrameTime = now;
    this.stepSimulation(dt);
    this.renderFrame();
  };

  public stepSimulation(dt: number): void {
    this.elapsedTime += dt;
    this.updateSnowAndParticles(dt);

    if (this.mode === 'title') {
      const ang = this.elapsedTime * 0.15;
      this.camera.position.set(Math.cos(ang) * 52, 20, 92 + Math.sin(ang) * 44);
      this.camera.lookAt(0, 3.5, 92);
      return;
    }

    if (this.mode === 'story') {
      // Gentle cinematic close-up orbit around player during short-drama cutscenes (indoor-safe!)
      this.hunterRig.updateLocomotion?.(dt, 'idle', 0, 0);
      const py = this.getCurrentFloorY(this.playerX, this.playerZ);
      const ang = this.playerYaw + Math.PI * 0.72 + Math.sin(this.elapsedTime * 0.35) * 0.16;
      const r = this.activeInterior ? 2.15 : 3.8;
      let cx = this.playerX + Math.sin(ang) * r;
      let cz = this.playerZ + Math.cos(ang) * r;
      if (this.activeInterior) {
        const room = this.interiors.rooms[this.activeInterior];
        cx = THREE.MathUtils.clamp(cx, room.origin.x - room.halfW + 0.1, room.origin.x + room.halfW - 0.1);
        cz = THREE.MathUtils.clamp(cz, room.origin.z - room.halfD + 0.1, room.origin.z + room.halfD - 0.1);
      }
      this.camera.position.set(cx, py + (this.activeInterior ? 1.72 : 2.05), cz);
      this.camera.lookAt(this.playerX, py + 1.42, this.playerZ);
      return;
    }

    if (this.mode === 'wasted') {
      this.wastedTimer += dt;
      const py = getTerrainHeight(this.playerX, this.playerZ);
      const ang = this.cameraYaw + this.wastedTimer * 0.35;
      this.camera.position.set(this.playerX + Math.sin(ang) * 9, py + 6.5 + this.wastedTimer * 1.1, this.playerZ + Math.cos(ang) * 9);
      this.camera.lookAt(this.playerX, py + 0.8, this.playerZ);
      return;
    }

    if (this.mode === 'victory') {
      const ang = this.elapsedTime * 0.32;
      const hx = LANDMARKS.home.x;
      const hz = LANDMARKS.home.z;
      this.camera.position.set(hx + Math.cos(ang) * 22, 10.5, hz + Math.sin(ang) * 22);
      this.camera.lookAt(hx, 3.5, hz);
      this.updateFollowShadow();
      return;
    }

    if (this.mode !== 'playing') return;

    if (this.shootCooldown > 0) this.shootCooldown -= dt;
    if (this.memoryTimer > 0) this.memoryTimer = Math.max(0, this.memoryTimer - dt);
    if (this.muzzleFlashTimer > 0) {
      this.muzzleFlashTimer -= dt;
      if (this.muzzleFlashTimer <= 0) this.muzzleLight.intensity = 0;
    }
    if (this.reloadTimer > 0) {
      this.reloadTimer -= dt;
      if (this.reloadTimer <= 0) {
        const w = WEAPONS[this.currentWeapon];
        const take = Math.min(w.magSize - this.magAmmo, this.reserveAmmo);
        this.magAmmo += take;
        this.reserveAmmo -= take;
      }
    }
    if (this.mouseFireDown && !this.activeVehicleId) this.tryShoot();

    this.weatherTimer -= dt;
    if (this.weatherTimer <= 0) {
      this.isStorm = !this.isStorm;
      this.weatherTimer = this.isStorm ? 22 : 58;
      if (this.isStorm) {
        this.callbacks.onSubtitle('寒潮预警', '大兴安岭刮起白毛风了！靠村里火堆或按 [Q] 吃烤红薯回温！', 5);
      }
    }
    const fog = this.scene.fog as THREE.FogExp2;
    if (this.activeInterior) {
      fog.density = 0;
      this.warmth = Math.min(100, this.warmth + dt * 22);
      this.hp = Math.min(this.maxHp, this.hp + dt * 6);
    } else {
      fog.density += ((this.isStorm ? 0.0115 : 0.0029) - fog.density) * Math.min(1, dt * 1.4);

      const nearFire =
        Math.hypot(this.playerX - -21, this.playerZ - 100) < 9.5 ||
        Math.hypot(this.playerX - 21, this.playerZ - 88) < 9.5 ||
        Math.hypot(this.playerX - -60, this.playerZ - 74) < 9.5 ||
        Math.hypot(this.playerX - 132, this.playerZ - 84) < 9.5 ||
        Math.hypot(this.playerX - LANDMARKS.home.doorX, this.playerZ - LANDMARKS.home.doorZ) < 10;

      if (nearFire) {
        this.warmth = Math.min(100, this.warmth + dt * 18);
        this.hp = Math.min(this.maxHp, this.hp + dt * 5);
      } else {
        const inDeepNorth = this.playerZ < -90;
        const drain = (this.isStorm ? 2.8 : 0.45) + (inDeepNorth ? 0.45 : 0);
        this.warmth = Math.max(0, this.warmth - dt * drain);
        if (this.warmth <= 0) {
          this.applyPlayerDamage(dt * 8.5, '暴风雪冻透了军大衣，体力耗尽倒在雪地里。');
        }
      }
    }

    if (this.activeVehicleId) {
      this.updateDriving(dt);
    } else {
      this.updateOnFoot(dt);
      this.audio.updateTractorEngine(false, 0, this.isStorm);
    }

    // Step 4 story beat: first time crossing the Wooden River Bridge into the mountains!
    if (!this.activeInterior && this.coopInquired && !this.bridgeCrossedIntro && this.playerZ < -64) {
      this.bridgeCrossedIntro = true;
      this.saveProgress();
      this.playStory('step4_cross_bridge');
      return;
    }

    if (!this.activeInterior) {
      this.updateDog(dt);
      this.updateAnimals(dt);
      this.updateBullies(dt);
      this.updateGinseng(dt);
    }
    this.updateBeacons(dt);
    this.updateInteractPrompt();
    this.updateCamera(dt);
    if (!this.activeInterior) {
      this.updateFollowShadow();
    }

    this.hudThrottle += dt;
    if (this.hudThrottle >= 0.08) {
      this.hudThrottle = 0;
      this.emitHud();
      this.minimap?.render({
        playerX: this.activeInterior ? this.outdoorReturnPos.x : this.playerX,
        playerZ: this.activeInterior ? this.outdoorReturnPos.z : this.playerZ,
        cameraYaw: this.cameraYaw,
        playerYaw: this.playerYaw,
        dogX: this.dogX,
        dogZ: this.dogZ,
        vehicles: this.vehicles,
        animals: this.animals,
        bullies: this.bullies,
        ginsengSpots: this.ginsengSpots,
        mission: this.getMissionInfo(),
        memoryActive: this.memoryTimer > 0,
      });
    }
  }

  private updateOnFoot(dt: number): void {
    let moveForward = 0;
    let moveRight = 0;
    if (this.keys.has('KeyW') || this.keys.has('ArrowUp')) moveForward += 1;
    if (this.keys.has('KeyS') || this.keys.has('ArrowDown')) moveForward -= 1;
    if (this.keys.has('KeyD') || this.keys.has('ArrowRight')) moveRight += 1;
    if (this.keys.has('KeyA') || this.keys.has('ArrowLeft')) moveRight -= 1;

    moveForward += -this.touchMoveY;
    moveRight += this.touchMoveX;

    const len = Math.hypot(moveForward, moveRight);
    const shiftHeld = this.keys.has('ShiftLeft') || this.keys.has('ShiftRight');
    const aimingNow = this.isAiming();

    // While scoped/aiming, Shift acts as Hold Breath (屏息稳枪)! Otherwise Shift triggers GTA Sprint!
    this.holdingBreath = aimingNow && shiftHeld && this.stamina > 4;
    const sprinting = !aimingNow && shiftHeld && len > 0.1 && this.stamina > 6 && this.isGrounded;
    if (sprinting && this.crouching) {
      this.crouching = false;
    }
    this.isSprintingNow = sprinting;

    if (sprinting) this.stamina = Math.max(0, this.stamina - dt * 20);
    else if (this.holdingBreath) this.stamina = Math.max(0, this.stamina - dt * 14);
    else this.stamina = Math.min(100, this.stamina + dt * 16);

    const speed = aimingNow
      ? (this.crouching ? 2.4 : 3.6)
      : sprinting
        ? 10.6
        : this.crouching
          ? 3.4
          : 6.4;

    if (len > 0.05) {
      const nf = moveForward / Math.max(1, len);
      const nr = moveRight / Math.max(1, len);
      const fwdX = -Math.sin(this.cameraYaw);
      const fwdZ = -Math.cos(this.cameraYaw);
      const rightX = Math.cos(this.cameraYaw);
      const rightZ = -Math.sin(this.cameraYaw);

      const vx = (fwdX * nf + rightX * nr) * speed;
      const vz = (fwdZ * nf + rightZ * nr) * speed;
      this.playerX += vx * dt;
      this.playerZ += vz * dt;
      this.clampAndCollidePlayer();

      const targetYaw = aimingNow ? this.cameraYaw + Math.PI : Math.atan2(vx, vz);
      this.playerYaw = this.lerpAngle(this.playerYaw, targetYaw, Math.min(1, dt * 12));

      this.playerAnim += dt * (sprinting ? 14 : this.crouching ? 6.5 : 9.5);
      if (this.isGrounded) {
        this.footstepTimer -= dt;
        if (this.footstepTimer <= 0) {
          this.audio.playFootstep();
          this.footstepTimer = sprinting ? 0.27 : this.crouching ? 0.56 : 0.40;
        }
      }
    } else {
      if (aimingNow) {
        this.playerYaw = this.lerpAngle(this.playerYaw, this.cameraYaw + Math.PI, Math.min(1, dt * 14));
      }
      this.playerAnim = 0;
    }

    // Jump vertical physics & snow landing cushion
    if (!this.isGrounded || this.playerYOffset > 0) {
      this.playerVelY -= 20.5 * dt;
      this.playerYOffset += this.playerVelY * dt;
      if (this.playerYOffset <= 0) {
        this.playerYOffset = 0;
        this.playerVelY = 0;
        this.isGrounded = true;
        this.audio.playFootstep();
        if (!this.activeInterior) {
          const landY = getTerrainHeight(this.playerX, this.playerZ);
          this.spawnSmokePuff(new THREE.Vector3(this.playerX, landY + 0.1, this.playerZ), '#e6edf2', 0.42);
        }
      }
    }

    const py = this.getCurrentFloorY(this.playerX, this.playerZ) + this.playerYOffset;
    this.hunterRig.root.visible = this.scopeBlend <= 0.55;
    this.hunterRig.gunGroup.visible = this.hasGun;
    this.hunterRig.root.position.set(this.playerX, py, this.playerZ);
    this.hunterRig.root.rotation.y = this.playerYaw;

    const aimingAnim = aimingNow || this.shootCooldown > 0;
    const movingNow = len > 0.05;
    if (this.hunterRig.updateLocomotion) {
      let animState: import('./Entities').HunterAnimState;
      if (!this.isGrounded) {
        animState = 'jump';
      } else if (this.crouching) {
        animState = aimingAnim ? 'crouchAim' : movingNow ? 'crouchWalk' : 'crouchIdle';
      } else if (aimingAnim) {
        animState = movingNow ? 'aimWalk' : 'aimIdle';
      } else if (movingNow) {
        animState = sprinting ? 'run' : 'walk';
      } else {
        animState = 'idle';
      }
      this.hunterRig.updateLocomotion(dt, animState, movingNow ? speed * Math.min(1, len) : 0, this.cameraPitch);
    } else {
      const swing = Math.sin(this.playerAnim) * 0.62;
      this.hunterRig.leftLeg.rotation.x = swing;
      this.hunterRig.rightLeg.rotation.x = -swing;
      if (aimingAnim) {
        this.hunterRig.rightArm.rotation.x = -1.26 + this.cameraPitch * 0.55;
        this.hunterRig.leftArm.rotation.x = -1.02;
        this.hunterRig.gunGroup.rotation.x = 1.20;
      } else {
        this.hunterRig.leftArm.rotation.x = -swing * 0.55;
        this.hunterRig.rightArm.rotation.x = -0.24 + swing * 0.22;
        this.hunterRig.gunGroup.rotation.x = 0.22;
      }
    }
  }

  private updateDriving(dt: number): void {
    const v = this.vehicles.find((item) => item.id === this.activeVehicleId);
    const rig = v ? this.vehicleRigs.get(v.id) : null;
    if (!v || !rig) {
      this.activeVehicleId = null;
      return;
    }

    let throttle = 0;
    let steerInput = 0;
    if (this.keys.has('KeyW') || this.keys.has('ArrowUp')) throttle += 1;
    if (this.keys.has('KeyS') || this.keys.has('ArrowDown')) throttle -= 1;
    if (this.keys.has('KeyA') || this.keys.has('ArrowLeft')) steerInput += 1;
    if (this.keys.has('KeyD') || this.keys.has('ArrowRight')) steerInput -= 1;

    throttle += -this.touchMoveY;
    steerInput += -this.touchMoveX;

    const handbrake = this.keys.has('Space');
    const boost = this.keys.has('ShiftLeft') || this.keys.has('ShiftRight');

    // Tuned for exhilarating cruising across the huge 560m map!
    const maxSpeed = v.kind === 'tractor' ? (boost ? 25.5 : 20.5) : boost ? 17.5 : 14.0;
    const accel = v.kind === 'tractor' ? 14.5 : 12.5;
    const turnRate = v.kind === 'tractor' ? 1.95 : 2.5;

    if (throttle > 0.05) {
      v.speed = Math.min(maxSpeed, v.speed + accel * throttle * dt);
    } else if (throttle < -0.05) {
      v.speed = Math.max(-7.5, v.speed + accel * 1.15 * throttle * dt);
    } else {
      v.speed *= Math.pow(0.24, dt);
      if (Math.abs(v.speed) < 0.08) v.speed = 0;
    }

    if (handbrake) v.speed *= Math.pow(0.08, dt);

    if (Math.abs(v.speed) > 0.25) {
      const dirSign = v.speed >= 0 ? 1 : -1;
      const driftMul = handbrake ? 1.48 : 1;
      v.yaw += steerInput * turnRate * driftMul * dirSign * dt * Math.min(1, Math.abs(v.speed) / 4);
    }

    const vx = Math.sin(v.yaw) * v.speed;
    const vz = Math.cos(v.yaw) * v.speed;
    const prevX = v.x;
    const prevZ = v.z;
    v.x = THREE.MathUtils.clamp(v.x + vx * dt, -WORLD_HALF + 6, WORLD_HALF - 6);
    v.z = THREE.MathUtils.clamp(v.z + vz * dt, -WORLD_HALF + 6, WORLD_HALF - 6);
    const hitObs = this.resolveCollisions(v, v.kind === 'tractor' ? 1.55 : 0.85);
    if (hitObs && Math.abs(v.speed) > 4.5) {
      v.speed *= -0.32;
      v.x = prevX + (v.x - prevX) * 0.4;
      v.z = prevZ + (v.z - prevZ) * 0.4;
      this.audio.playHit();
    }

    if (v.kind === 'tractor' && Math.abs(v.speed) > 9) {
      this.animals.forEach((a) => {
        if (a.state === 'downed' || a.state === 'collected') return;
        const d = Math.hypot(a.x - v.x, a.z - v.z);
        if (d < a.radius + 1.65) {
          this.damageAnimal(a, 58);
          a.x += Math.sin(v.yaw) * 2.4;
          a.z += Math.cos(v.yaw) * 2.4;
        }
      });
    }

    const vy = getTerrainHeight(v.x, v.z);
    rig.root.position.set(v.x, vy, v.z);
    rig.root.rotation.y = v.yaw;
    const frontY = getTerrainHeight(v.x + Math.sin(v.yaw) * 1.4, v.z + Math.cos(v.yaw) * 1.4);
    rig.root.rotation.x = THREE.MathUtils.clamp((vy - frontY) * 0.35, -0.28, 0.28);

    rig.wheels.forEach((wheel) => {
      wheel.rotation.x += v.speed * dt * 1.65;
    });

    const seatWorld = new THREE.Vector3();
    rig.seatPoint.getWorldPosition(seatWorld);
    this.hunterRig.root.visible = true;
    this.hunterRig.root.position.set(
      seatWorld.x,
      seatWorld.y - (this.hunterRig.updateLocomotion ? 0.64 : 0.78),
      seatWorld.z,
    );
    this.hunterRig.root.rotation.y = v.yaw;
    if (this.hunterRig.updateLocomotion) {
      this.hunterRig.updateLocomotion(dt, 'sitDrive', Math.abs(v.speed), 0);
    } else {
      this.hunterRig.leftLeg.rotation.x = -1.05;
      this.hunterRig.rightLeg.rotation.x = -1.05;
      this.hunterRig.leftArm.rotation.x = -1.02;
      this.hunterRig.rightArm.rotation.x = -1.02;
    }

    this.playerX = v.x;
    this.playerZ = v.z;
    this.playerYaw = v.yaw;

    if (!this.draggingLook && Math.abs(v.speed) > 1.5) {
      this.cameraYaw = this.lerpAngle(this.cameraYaw, v.yaw + Math.PI, Math.min(1, dt * 1.8));
    }

    if (v.kind === 'tractor') {
      const ratio = Math.min(1, Math.abs(v.speed) / maxSpeed);
      this.audio.updateTractorEngine(true, ratio, this.isStorm);
      this.exhaustTimer -= dt;
      if (this.exhaustTimer <= 0) {
        const ep = new THREE.Vector3();
        rig.exhaustPoint.getWorldPosition(ep);
        this.spawnSmokePuff(ep, '#5a5f66', 0.22 + ratio * 0.14);
        this.exhaustTimer = 0.14 - ratio * 0.06;
      }
    } else {
      this.audio.updateTractorEngine(false, 0, this.isStorm);
    }
  }

  private updateDog(dt: number): void {
    let targetX = this.playerX - Math.cos(this.playerYaw) * 2.4;
    let targetZ = this.playerZ + Math.sin(this.playerYaw) * 2.4;
    let runSpeed = this.activeVehicleId ? 21 : 10.5;

    if (this.dogMode === 'attack' && this.dogTargetId) {
      this.dogAttackTimer -= dt;
      if (this.dogAttackTimer <= 0) {
        this.dogMode = 'follow';
        this.dogTargetId = null;
      } else if (this.dogTargetId.startsWith('animal:')) {
        const a = this.animals.find((item) => item.id === this.dogTargetId!.slice(7));
        if (!a || a.state === 'downed' || a.state === 'collected') {
          this.dogMode = 'follow';
          this.dogTargetId = null;
        } else {
          targetX = a.x;
          targetZ = a.z;
          runSpeed = 13.5;
          if (Math.hypot(a.x - this.dogX, a.z - this.dogZ) < a.radius + 1.1 && this.rand() < dt * 2.3) {
            this.damageAnimal(a, 15);
            this.audio.playDogBark();
          }
        }
      } else if (this.dogTargetId.startsWith('bully:')) {
        const b = this.bullies.find((item) => item.id === this.dogTargetId!.slice(6));
        if (!b || b.state === 'fled') {
          this.dogMode = 'follow';
          this.dogTargetId = null;
        } else {
          targetX = b.x;
          targetZ = b.z;
          runSpeed = 13.5;
          if (Math.hypot(b.x - this.dogX, b.z - this.dogZ) < 1.9 && this.rand() < dt * 2.5) {
            this.damageBully(b, 22);
            this.audio.playDogBark();
          }
        }
      }
    }

    const dx = targetX - this.dogX;
    const dz = targetZ - this.dogZ;
    const dist = Math.hypot(dx, dz);
    if (dist > 55) {
      this.dogX = targetX;
      this.dogZ = targetZ;
    } else if (dist > 1.35) {
      const spd = Math.min(runSpeed, dist * 3.6);
      this.dogX += (dx / dist) * spd * dt;
      this.dogZ += (dz / dist) * spd * dt;
      this.dogYaw = this.lerpAngle(this.dogYaw, Math.atan2(dx, dz), Math.min(1, dt * 10));
      this.dogAnim += dt * 16;
    }

    this.dogRig.root.position.set(this.dogX, getTerrainHeight(this.dogX, this.dogZ), this.dogZ);
    this.dogRig.root.rotation.y = this.dogYaw;
    const legSwing = dist > 1.35 ? Math.sin(this.dogAnim) * 0.62 : 0;
    this.dogRig.legs.forEach((leg, i) => {
      leg.rotation.x = i % 2 === 0 ? legSwing : -legSwing;
    });
    if (this.dogRig.tail) {
      this.dogRig.tail.rotation.z = Math.sin(this.elapsedTime * 12) * 0.35;
    }
  }

  private updateAnimals(dt: number): void {
    for (const a of this.animals) {
      const rig = this.animalRigs.get(a.id);
      if (!rig) continue;

      if (a.state === 'collected') {
        rig.root.visible = false;
        a.stateTimer -= dt;
        if (a.stateTimer <= 0 && a.kind !== 'boarKing') {
          a.x = a.homeX + (this.rand() - 0.5) * 18;
          a.z = a.homeZ + (this.rand() - 0.5) * 18;
          a.hp = a.maxHp;
          a.state = 'wander';
          rig.root.visible = true;
          rig.root.rotation.z = 0;
        }
        continue;
      }

      if (a.hitFlash > 0) {
        a.hitFlash -= dt;
        rig.materials.forEach((m) => m.emissive.setHex(a.hitFlash > 0 ? 0x701c14 : 0x000000));
      }

      if (a.state === 'downed') {
        rig.root.rotation.z = Math.PI / 2;
        rig.root.position.set(a.x, getTerrainHeight(a.x, a.z) + 0.25, a.z);
        continue;
      }

      if (a.attackCooldown > 0) a.attackCooldown -= dt;
      const distPlayer = Math.hypot(this.playerX - a.x, this.playerZ - a.z);
      const stealthMult = this.crouching && !this.activeVehicleId ? 0.52 : 1.0;

      if (a.kind === 'boar' || a.kind === 'boarKing') {
        const aggroDist = (a.kind === 'boarKing' ? 28 : 18) * stealthMult;
        if (distPlayer < aggroDist && a.state !== 'charge') {
          a.state = 'charge';
          a.stateTimer = 9;
          this.audio.playBoarGrunt();
        }
      } else if (distPlayer < 13 * stealthMult && a.state !== 'flee') {
        a.state = 'flee';
        a.stateTimer = 4.5;
      }

      let moveSpd = 0;
      if (a.state === 'charge') {
        a.stateTimer -= dt;
        const dx = this.playerX - a.x;
        const dz = this.playerZ - a.z;
        const d = Math.hypot(dx, dz) || 1;
        a.yaw = Math.atan2(dx, dz);
        moveSpd = a.speed;
        if (d < a.radius + 1.3 && a.attackCooldown <= 0) {
          a.attackCooldown = 1.35;
          const dmg = a.kind === 'boarKing' ? 28 : 16;
          this.applyPlayerDamage(this.activeVehicleId ? dmg * 0.45 : dmg, `被狂暴的${a.name}拱翻在雪地里！`);
          this.audio.playBoarGrunt();
        }
        if (a.stateTimer <= 0 && distPlayer > 36) a.state = 'wander';
      } else if (a.state === 'flee') {
        a.stateTimer -= dt;
        a.yaw = Math.atan2(a.x - this.playerX, a.z - this.playerZ);
        moveSpd = a.speed;
        if (a.stateTimer <= 0) a.state = 'wander';
      } else {
        a.stateTimer -= dt;
        if (a.stateTimer <= 0) {
          a.stateTimer = 2 + this.rand() * 3.5;
          if (Math.hypot(a.homeX - a.x, a.homeZ - a.z) > 26) {
            a.yaw = Math.atan2(a.homeX - a.x, a.homeZ - a.z);
          } else {
            a.yaw = this.rand() * Math.PI * 2;
          }
        }
        moveSpd = a.speed * 0.28;
      }

      a.x = THREE.MathUtils.clamp(a.x + Math.sin(a.yaw) * moveSpd * dt, -WORLD_HALF + 10, WORLD_HALF - 10);
      a.z = THREE.MathUtils.clamp(a.z + Math.cos(a.yaw) * moveSpd * dt, -WORLD_HALF + 10, WORLD_HALF - 10);

      const ay = getTerrainHeight(a.x, a.z);
      a.animPhase += dt * (moveSpd * 1.9);
      const hop = a.kind === 'hare' ? Math.abs(Math.sin(a.animPhase)) * 0.36 : 0;
      rig.root.position.set(a.x, ay + hop, a.z);
      rig.root.rotation.y = a.yaw;
      rig.root.rotation.z = 0;

      const legSwing = Math.sin(a.animPhase) * 0.56;
      rig.legs.forEach((leg, idx) => {
        leg.rotation.x = idx % 2 === 0 ? legSwing : -legSwing;
      });
    }
  }

  private updateBullies(dt: number): void {
    const activeAct = this.missionStage >= 3 && !this.bulliesDefeated;
    for (const b of this.bullies) {
      const rig = this.bullyRigs.get(b.id);
      if (!rig) continue;

      if (b.state === 'fled') {
        rig.root.visible = false;
        continue;
      }
      rig.root.visible = true;

      if (b.hitFlash > 0) {
        b.hitFlash -= dt;
        rig.materials.forEach((m) => m.emissive.setHex(b.hitFlash > 0 ? 0x702010 : 0x000000));
      }

      const d = Math.hypot(this.playerX - b.x, this.playerZ - b.z);
      if (activeAct && !this.bullyIntroPlayed && d < 20 && b.id === 'bully-boss') {
        this.bullyIntroPlayed = true;
        this.playStory('act4_bully_confront');
        return;
      }

      if (b.attackCooldown > 0) b.attackCooldown -= dt;
      if (b.state === 'charge') {
        const dx = this.playerX - b.x;
        const dz = this.playerZ - b.z;
        const len = Math.hypot(dx, dz) || 1;
        b.yaw = Math.atan2(dx, dz);
        if (len > 1.75) {
          b.x += (dx / len) * 5.4 * dt;
          b.z += (dz / len) * 5.4 * dt;
          b.animPhase += dt * 9;
        } else if (b.attackCooldown <= 0) {
          b.attackCooldown = 1.4;
          this.applyPlayerDamage(11, '被赵老三一伙抡扁担放倒在伐木场！');
        }
      }

      rig.root.position.set(b.x, getTerrainHeight(b.x, b.z), b.z);
      rig.root.rotation.y = b.yaw;
      rig.rightArm.rotation.x = b.state === 'charge' ? -0.9 + Math.sin(b.animPhase) * 0.7 : 0;
    }
  }

  private updateGinseng(dt: number): void {
    for (const spot of this.ginsengSpots) {
      const m = this.ginsengMeshes.get(spot.id);
      if (!m) continue;
      if (spot.collected) {
        m.visible = false;
        spot.respawnTimer -= dt;
        if (spot.respawnTimer <= 0) {
          spot.collected = false;
          m.visible = true;
        }
      } else {
        m.visible = true;
        const ring = m.getObjectByName('ginseng-ring');
        if (ring) {
          const pulse = this.memoryTimer > 0 ? 1.6 + Math.sin(this.elapsedTime * 7) * 0.45 : 1 + Math.sin(this.elapsedTime * 3) * 0.12;
          ring.scale.setScalar(pulse);
        }
      }
    }
  }

  private updateBeacons(dt: number): void {
    const m = this.getMissionInfo();
    if (this.activeInterior) {
      const room = this.interiors.rooms[this.activeInterior];
      this.missionBeacon.scale.set(0.42, 0.24, 0.42);
      // Point gold beacon directly to the next indoor story target or exit door!
      let bx = room.origin.x + room.doorX;
      let bz = room.origin.z + room.doorZ;
      if (this.activeInterior === 'home') {
        if (!this.wifeTalkedIntro || (this.missionStage === 0 && this.medicineBought)) {
          bx = room.origin.x + room.spots.wife.x;
          bz = room.origin.z + room.spots.wife.z;
        } else if (!this.hasGun) {
          bx = room.origin.x + room.spots.gunRack.x;
          bz = room.origin.z + room.spots.gunRack.z;
        }
      } else if (this.activeInterior === 'coop' && m.targetInterior === 'coop') {
        bx = room.origin.x + room.spots.counter.x;
        bz = room.origin.z + room.spots.counter.z;
      } else if (this.activeInterior === 'oldHunter' && m.targetInterior === 'oldHunter') {
        bx = room.origin.x + room.spots.elder.x;
        bz = room.origin.z + room.spots.elder.z;
      }
      this.missionBeacon.position.set(bx, room.origin.y + 0.05, bz);
      this.missionBeacon.rotation.y += dt * 1.8;
      return;
    }

    this.missionBeacon.scale.set(1, 1, 1);
    this.missionBeacon.position.set(m.beaconX, getTerrainHeight(m.beaconX, m.beaconZ), m.beaconZ);
    this.missionBeacon.rotation.y += dt * 1.4;
    this.coopBeacon.rotation.y -= dt * 1.2;
    this.marketBeacon.rotation.y += dt * 1.1;

    const firstGinseng = this.ginsengSpots.find((s) => !s.collected);
    if (this.memoryTimer > 0 && firstGinseng) {
      this.memoryBeam.visible = true;
      this.memoryBeam.position.set(firstGinseng.x, getTerrainHeight(firstGinseng.x, firstGinseng.z), firstGinseng.z);
      this.memoryBeam.rotation.y += dt * 3;
    } else {
      this.memoryBeam.visible = false;
    }
  }

  private updateInteractPrompt(): void {
    this.currentInteractAction = null;
    this.currentInteractLabel = null;

    // ===== INDOOR INTERACTIONS (4 Enterable 1983 Rooms!) =====
    if (this.activeInterior) {
      const room = this.interiors.rooms[this.activeInterior];
      const rx = this.playerX - room.origin.x;
      const rz = this.playerZ - room.origin.z;

      // Exit door back to Kaoshan Village / Mountain Road
      if (Math.hypot(rx - room.doorX, rz - room.doorZ) < 1.85) {
        if (this.activeInterior === 'home' && !this.wifeTalkedIntro) {
          this.currentInteractLabel = '[E] 推门出屋（先到炕边问问秀兰小花病情吧）';
        } else {
          this.currentInteractLabel = '[E] 推门出屋 · 回到靠山屯雪地';
        }
        this.currentInteractAction = () => this.exitInterior();
        return;
      }

      if (this.activeInterior === 'home') {
        // 1. Kang / Wife Xiulan bedside interaction
        const sWife = room.spots.wife;
        if (Math.hypot(rx - sWife.x, rz - sWife.z) < sWife.radius) {
          if (!this.wifeTalkedIntro) {
            this.currentInteractLabel = '[E] 炕边与媳妇秀兰交谈 · 查看小花病情';
            this.currentInteractAction = () => {
              this.wifeTalkedIntro = true;
              this.saveProgress();
              this.playStory('step1_wife_bedside', () => {
                this.callbacks.onBanner('第一章 · 扛枪问药', '先到屋里东墙【木枪架】按 [E] 取下祖传单管土铳！');
              });
            };
            return;
          }
          if (this.missionStage === 0 && this.medicineBought) {
            this.currentInteractLabel = '[E] 把退烧特效药交给媳妇秀兰救小花！';
            this.currentInteractAction = () => {
              this.missionStage = 1;
              this.reputation = Math.max(this.reputation, 2);
              this.hp = this.maxHp;
              this.warmth = 100;
              this.interiors.setXiaohuaCured(true);
              this.audio.playMissionChord();
              this.saveProgress();
              this.playStory('act1_cured', () => {
                this.callbacks.onBanner('第二章完成 · 小花退烧！', '推门去屯西【老猎户张大爷木屋】进屋拜师学艺！');
              });
            };
            return;
          }
          this.currentInteractLabel = '[E] 与媳妇秀兰说话 · 看看小花';
          this.currentInteractAction = () => {
            if (this.missionStage === 0 && !this.hasGun) {
              this.callbacks.onSubtitle('媳妇秀兰', '东墙枪架上单管土铳擦好了，先拿上枪再去供销社问药价吧！', 3.6);
            } else if (this.missionStage === 0) {
              this.callbacks.onSubtitle('媳妇秀兰', '小花还烧着呢，进山打猎千万当心野兽，早点买药回来！', 3.6);
            } else {
              this.callbacks.onSubtitle('媳妇秀兰', '小花退烧后胃口好多了！灶上留着热汤，累了随时回家烤火。', 3.6);
            }
          };
          return;
        }

        // 2. East Wall Gun Rack (Pick up heirloom shotgun!)
        const sGun = room.spots.gunRack;
        if (Math.hypot(rx - sGun.x, rz - sGun.z) < sGun.radius) {
          if (!this.hasGun) {
            this.currentInteractLabel = '[E] 从木枪架取下【单管土铳】与 18 发猎弹';
            this.currentInteractAction = () => {
              this.hasGun = true;
              this.hunterRig.gunGroup.visible = true;
              this.interiors.setHomeGunTaken(true);
              this.audio.playPickup();
              this.audio.playMissionChord();
              this.saveProgress();
              this.playStory('step2_take_gun', () => {
                this.callbacks.onBanner('装备单管土铳', '推门出屋，去对面【靠山屯国营供销社】推门进屋问药价！');
              });
            };
            return;
          }
          this.currentInteractLabel = '[E] 检查屋里木枪架（弹药已装满）';
          this.currentInteractAction = () => {
            this.magAmmo = WEAPONS[this.currentWeapon].magSize;
            this.audio.playPickup();
            this.callbacks.onSubtitle('陈大山', '检查了下枪膛和弹药，妥妥的，出门打猎去！', 2.8);
            this.emitHud();
          };
          return;
        }

        // 3. Brick Cooking Stove (Hot soup & rest)
        const sStove = room.spots.stove;
        if (Math.hypot(rx - sStove.x, rz - sStove.z) < sStove.radius) {
          this.currentInteractLabel = '[E] 喝一碗热汤烤烤火（回满血量、体温与体力）';
          this.currentInteractAction = () => {
            this.hp = this.maxHp;
            this.warmth = 100;
            this.stamina = 100;
            this.audio.playPickup();
            this.callbacks.onSubtitle('陈大山', '咕嘟咕嘟一碗热酸菜汤下肚，浑身暖烘烘的！', 3.0);
            this.emitHud();
          };
          return;
        }
        return;
      }

      if (this.activeInterior === 'coop') {
        const sCounter = room.spots.counter;
        if (Math.hypot(rx - sCounter.x, rz - sCounter.z) < sCounter.radius) {
          if (!this.coopInquired && this.missionStage === 0) {
            this.currentInteractLabel = '[E] 柜台找售货员老王打听【退烧西药】与山货价';
            this.currentInteractAction = () => {
              this.coopInquired = true;
              this.saveProgress();
              this.playStory('step3_coop_inquire', () => {
                this.callbacks.onBanner('第二章 · 过桥进山打猎', '走出供销社，沿村中大路向北过【冰河木桥】进白桦林打猎！');
              });
            };
            return;
          }
          this.currentInteractLabel = '[E] 供销社柜台 · 卖山货 / 买药与猎具';
          this.currentInteractAction = () => this.setMode('shop');
          return;
        }
        return;
      }

      if (this.activeInterior === 'oldHunter') {
        const sElder = room.spots.elder;
        if (Math.hypot(rx - sElder.x, rz - sElder.z) < sElder.radius) {
          this.currentInteractLabel = '[E] 火炉旁与老猎户张大爷长谈';
          this.currentInteractAction = () => {
            if (this.missionStage === 1 && !this.elderVisited) {
              this.elderVisited = true;
              this.missionStage = 2;
              this.reserveAmmo += 15;
              this.reputation = Math.max(this.reputation, 2);
              this.audio.playMissionChord();
              this.saveProgress();
              this.playStory('act2_elder', () => {
                this.callbacks.onBanner('第三章完成 · 获赠 15 发猎弹', '过北边木桥按 [Tab] 唤醒记忆，去东山百年古松下采【百年老山参】！');
              });
            } else if (this.missionStage === 0) {
              this.callbacks.onSubtitle('老猎户张大爷', '先紧着把你家小花的退烧药买了送回去！闺女退了烧再来我屋里唠深山老林的事儿。', 4.2);
            } else {
              this.callbacks.onSubtitle('老猎户张大爷', '北边黑风岭瞭望塔下野猪王皮糙肉厚，去供销社换双管枪或五六半再上！', 4.2);
            }
          };
          return;
        }
        const sFire = room.spots.fire;
        if (Math.hypot(rx - sFire.x, rz - sFire.z) < sFire.radius) {
          this.currentInteractLabel = '[E] 在张大爷火炉边烤火暖身';
          this.currentInteractAction = () => {
            this.warmth = 100;
            this.stamina = 100;
            this.audio.playPickup();
            this.callbacks.onSubtitle('老猎户张大爷', '多烤会儿，外头零下二十多度呢！', 2.8);
            this.emitHud();
          };
          return;
        }
        return;
      }

      if (this.activeInterior === 'midMountainCabin') {
        if (Math.hypot(rx - room.spots.stove.x, rz - room.spots.stove.z) < room.spots.stove.radius) {
          this.currentInteractLabel = '[E] 护林炉边烤火休整（满温满力回血）';
          this.currentInteractAction = () => {
            this.warmth = 100;
            this.stamina = 100;
            this.hp = Math.min(this.maxHp, this.hp + 40);
            this.audio.playPickup();
            this.callbacks.onSubtitle('陈大山', '深山里这口暖炉真救命，烤暖和了继续进山！', 3.0);
            this.emitHud();
          };
          return;
        }
        if (Math.hypot(rx - room.spots.crate.x, rz - room.spots.crate.z) < room.spots.crate.radius) {
          this.currentInteractLabel = this.midCabinLooted
            ? '[E] 护林补给木箱（已取完应急物资）'
            : '[E] 搜寻护林补给箱（+4 发猎弹 & +1 烤红薯）';
          this.currentInteractAction = () => {
            if (this.midCabinLooted) {
              this.callbacks.onSubtitle('陈大山', '应急箱里已经空了，留给后来护林员吧。', 2.4);
              return;
            }
            this.midCabinLooted = true;
            this.reserveAmmo += 4;
            this.sweetPotatoes += 1;
            this.audio.playPickup();
            this.callbacks.onSubtitle('陈大山', '在护林补给箱里找到 4 发猎枪弹和 1 块烤红薯！', 3.4);
            this.emitHud();
          };
          return;
        }
        if (Math.hypot(rx - room.spots.map.x, rz - room.spots.map.z) < room.spots.map.radius) {
          this.currentInteractLabel = '[E] 查看墙上《北山护林巡山图》';
          this.currentInteractAction = () => {
            this.callbacks.onSubtitle('护林巡山图', '西坡：白桦林雪兔野鸡 · 东谷：冰瀑百年古松老参谷 · 北峰：黑风岭瞭望塔野猪王！', 5.0);
          };
          return;
        }
        return;
      }
      return;
    }

    // ===== OUTDOOR ENTERABLE DOORWAYS =====
    // 1. Enter State Supply Coop Interior
    if (Math.hypot(this.playerX - LANDMARKS.coop.doorX, this.playerZ - LANDMARKS.coop.doorZ) < 6.8) {
      this.currentInteractLabel = '[E] 推门进入 · 靠山屯国营供销社（室内柜台）';
      this.currentInteractAction = () => this.enterInterior('coop');
      return;
    }

    // 2. Enter Old Hunter Uncle Zhang's Log Cabin Interior
    if (Math.hypot(this.playerX - LANDMARKS.oldHunter.doorX, this.playerZ - LANDMARKS.oldHunter.doorZ) < 6.2) {
      this.currentInteractLabel = '[E] 推门进屋 · 老猎户张大爷木屋';
      this.currentInteractAction = () => this.enterInterior('oldHunter');
      return;
    }

    // 3. Enter Chen Family Home Interior
    if (Math.hypot(this.playerX - LANDMARKS.home.doorX, this.playerZ - LANDMARKS.home.doorZ) < 6.0) {
      this.currentInteractLabel = this.houseUpgraded
        ? '[E] 推门进屋 · 陈氏红砖大瓦房'
        : '[E] 推门进屋 · 陈家土坯房（看秀兰与小花）';
      this.currentInteractAction = () => this.enterInterior('home');
      return;
    }

    // 4. Enter Mid-Mountain Forestry Rest Cabin Interior
    if (Math.hypot(this.playerX - LANDMARKS.midMountainCabin.x, this.playerZ - LANDMARKS.midMountainCabin.z) < 7.2) {
      this.currentInteractLabel = '[E] 推门进屋 · 半山护林歇脚木屋（烤火补给）';
      this.currentInteractAction = () => this.enterInterior('midMountainCabin');
      return;
    }

    // 5. East Forest Railway Black-Market Dealer Old Liu (Open-Air Freight Platform!)
    if (Math.hypot(this.playerX - LANDMARKS.blackMarket.doorX, this.playerZ - LANDMARKS.blackMarket.doorZ) < 7.5) {
      const hasGinseng = this.hasGinsengInInventory();
      if (hasGinseng && !this.ginsengSold) {
        this.currentInteractLabel = '[E] 找黑市老刘交易【百年老山参】（触发短剧交锋）';
        this.currentInteractAction = () => {
          this.playStory('act3_blackmarket');
        };
        return;
      }
      if (hasGinseng) {
        this.currentInteractLabel = '[E] 黑市老刘高价收【百年老山参】（+¥190）';
        this.currentInteractAction = () => {
          const bagIdx = this.bag.indexOf('ginseng');
          if (bagIdx >= 0) this.bag.splice(bagIdx, 1);
          else {
            for (const v of this.vehicles) {
              const vi = v.cargo.indexOf('ginseng');
              if (vi >= 0) {
                v.cargo.splice(vi, 1);
                this.vehicleRigs.get(v.id)?.updateCargoVisual(v.cargo.length);
                break;
              }
            }
          }
          this.cash += 190;
          this.totalEarned += 190;
          this.audio.playCash();
          this.callbacks.onSubtitle('黑市老刘', '陈老弟又挖到好参了！按最高黑市价 ¥190 现结给你！', 4);
          this.saveProgress();
          this.emitHud();
        };
        return;
      }
      this.currentInteractLabel = '[E] 与林铁黑市老刘搭话';
      this.currentInteractAction = () => {
        this.callbacks.onSubtitle('黑市老刘', '小兄弟，北山老参谷要是挖着百年老山参，千万别卖供销社，拿来林铁货栈我高价收！', 4.5);
      };
      return;
    }

    if (this.activeVehicleId) {
      this.currentInteractLabel = '[F] 下车  ·  [Shift] 加速  ·  [空格] 手刹/铃铛';
      return;
    }

    // 5. Downed animals nearby -> Collect
    for (const a of this.animals) {
      if (a.state !== 'downed') continue;
      if (Math.hypot(a.x - this.playerX, a.z - this.playerZ) < 3.8) {
        const meta = LOOT_TABLE[a.kind];
        this.currentInteractLabel = `[E] 拾取 ${meta.name}（约 ¥${meta.price}）`;
        this.currentInteractAction = () => {
          this.collectLoot(a.kind, () => {
            a.state = 'collected';
            a.stateTimer = 45;
          });
        };
        return;
      }
    }

    // 6. Ginseng nearby -> Harvest
    for (const spot of this.ginsengSpots) {
      if (spot.collected) continue;
      if (Math.hypot(spot.x - this.playerX, spot.z - this.playerZ) < 3.6) {
        this.currentInteractLabel = '[E] 采挖 百年老山参（林铁黑市可卖高价！）';
        this.currentInteractAction = () => {
          this.collectLoot('ginseng', () => {
            spot.collected = true;
            spot.respawnTimer = 95;
            this.callbacks.onSubtitle('陈大山', '五品叶百年老山参！快带去东郊【森林小火车黑市站】找老刘出手！', 5.5);
          });
        };
        return;
      }
    }

    // 7. Vehicle prompt
    for (const v of this.vehicles) {
      if (Math.hypot(v.x - this.playerX, v.z - this.playerZ) < 4.8) {
        this.currentInteractLabel = v.unlocked
          ? `[F] 驾驶 ${v.name}（车斗 ${v.cargo.length}/${v.maxCargo}）`
          : `${v.name}（未解锁：黑市卖老山参免费得钥匙，或供销社 ¥120 购）`;
        return;
      }
    }
  }

  private collectLoot(type: LootType, onSuccess: () => void): void {
    const nearbyVehicle = this.vehicles.find(
      (v) => v.unlocked && v.cargo.length < v.maxCargo && Math.hypot(v.x - this.playerX, v.z - this.playerZ) < 10.5,
    );

    if (this.bag.length < this.bagMax) {
      this.bag.push(type);
      onSuccess();
      this.audio.playPickup();
      this.emitHud();
      return;
    }

    if (nearbyVehicle) {
      nearbyVehicle.cargo.push(type);
      this.vehicleRigs.get(nearbyVehicle.id)?.updateCargoVisual(nearbyVehicle.cargo.length);
      onSuccess();
      this.audio.playPickup();
      this.callbacks.onSubtitle('陈大山', `背篓满了，顺手直接扔进了【${nearbyVehicle.name}】车斗！`, 3.2);
      this.emitHud();
      return;
    }

    this.callbacks.onSubtitle('陈大山', '随身背篓装满了！把拖拉机开近点装车，或者先回供销社卖货！', 3.5);
  }

  private applyPlayerDamage(amount: number, reason: string): void {
    if (this.mode !== 'playing') return;
    this.hp = Math.max(0, this.hp - amount);
    this.recoilPitch += 0.04;
    if (this.hp <= 0) {
      this.mode = 'wasted';
      this.wastedTimer = 0;
      this.audio.updateTractorEngine(false, 0, this.isStorm);
      if (document.pointerLockElement) document.exitPointerLock?.();
      this.callbacks.onWasted(reason);
      this.emitHud();
    }
  }

  private clampAndCollidePlayer(): void {
    if (this.activeInterior) {
      const room = this.interiors.rooms[this.activeInterior];
      let rx = THREE.MathUtils.clamp(this.playerX - room.origin.x, -room.halfW, room.halfW);
      let rz = THREE.MathUtils.clamp(this.playerZ - room.origin.z, -room.halfD, room.halfD);
      const radius = 0.42;
      for (const b of room.colliders) {
        const closestX = THREE.MathUtils.clamp(rx, b.minX, b.maxX);
        const closestZ = THREE.MathUtils.clamp(rz, b.minZ, b.maxZ);
        const dx = rx - closestX;
        const dz = rz - closestZ;
        const dSq = dx * dx + dz * dz;
        if (dSq < radius * radius) {
          if (dSq > 0.0001) {
            const d = Math.sqrt(dSq);
            rx = closestX + (dx / d) * radius;
            rz = closestZ + (dz / d) * radius;
          } else {
            const dl = Math.abs(rx - b.minX);
            const dr = Math.abs(b.maxX - rx);
            const dt = Math.abs(rz - b.minZ);
            const db = Math.abs(b.maxZ - rz);
            const m = Math.min(dl, dr, dt, db);
            if (m === dl) rx = b.minX - radius;
            else if (m === dr) rx = b.maxX + radius;
            else if (m === dt) rz = b.minZ - radius;
            else rz = b.maxZ + radius;
          }
        }
      }
      this.playerX = room.origin.x + THREE.MathUtils.clamp(rx, -room.halfW, room.halfW);
      this.playerZ = room.origin.z + THREE.MathUtils.clamp(rz, -room.halfD, room.halfD);
      return;
    }
    this.playerX = THREE.MathUtils.clamp(this.playerX, -WORLD_HALF + 5, WORLD_HALF - 5);
    this.playerZ = THREE.MathUtils.clamp(this.playerZ, -WORLD_HALF + 5, WORLD_HALF - 5);
    const pos = { x: this.playerX, z: this.playerZ };
    this.resolveCollisions(pos, 0.55);
    this.playerX = pos.x;
    this.playerZ = pos.z;
  }

  private resolveCollisions(pos: { x: number; z: number }, radius: number): boolean {
    let collided = false;
    for (const c of this.world.circleColliders) {
      const dx = pos.x - c.x;
      const dz = pos.z - c.z;
      const minD = radius + c.r;
      const dSq = dx * dx + dz * dz;
      if (dSq < minD * minD && dSq > 0.0001) {
        const d = Math.sqrt(dSq);
        pos.x = c.x + (dx / d) * minD;
        pos.z = c.z + (dz / d) * minD;
        collided = true;
      }
    }
    for (const b of this.world.boxColliders) {
      const closestX = THREE.MathUtils.clamp(pos.x, b.minX, b.maxX);
      const closestZ = THREE.MathUtils.clamp(pos.z, b.minZ, b.maxZ);
      const dx = pos.x - closestX;
      const dz = pos.z - closestZ;
      const dSq = dx * dx + dz * dz;
      if (dSq < radius * radius) {
        if (dSq > 0.0001) {
          const d = Math.sqrt(dSq);
          pos.x = closestX + (dx / d) * radius;
          pos.z = closestZ + (dz / d) * radius;
        } else {
          const dl = Math.abs(pos.x - b.minX);
          const dr = Math.abs(b.maxX - pos.x);
          const dt = Math.abs(pos.z - b.minZ);
          const db = Math.abs(b.maxZ - pos.z);
          const m = Math.min(dl, dr, dt, db);
          if (m === dl) pos.x = b.minX - radius;
          else if (m === dr) pos.x = b.maxX + radius;
          else if (m === dt) pos.z = b.minZ - radius;
          else pos.z = b.maxZ + radius;
        }
        collided = true;
      }
    }
    return collided;
  }

  private updateCamera(dt: number): void {
    this.recoilPitch *= Math.pow(0.015, dt);
    const driving = Boolean(this.activeVehicleId);
    const aiming = this.isAiming();

    // Smooth optical scope blend (0 = 3rd person, 1 = 1st-person optical rifle scope!)
    const targetScope = aiming ? 1 : 0;
    this.scopeBlend += (targetScope - this.scopeBlend) * Math.min(1, dt * 13);
    if (Math.abs(this.scopeBlend - targetScope) < 0.005) this.scopeBlend = targetScope;

    const py = this.getCurrentFloorY(this.playerX, this.playerZ) + this.playerYOffset;
    const zoom = this.scopeZoomLevels[this.scopeZoomIdx] ?? 4.0;
    const scopeFov = zoom >= 5.5 ? 10.2 : zoom >= 3.5 ? 15.5 : 25.0;

    if (this.scopeBlend > 0.55 && !driving) {
      // True 1st-person optical rifle scope view with organic figure-8 breathing sway & Hold Breath stabilization!
      this.hunterRig.root.visible = false;
      const swayStrength = this.holdingBreath ? 0.0005 : this.crouching ? 0.0024 : 0.0052;
      const swayYaw = Math.sin(this.elapsedTime * 1.45) * swayStrength;
      const swayPitch = Math.sin(this.elapsedTime * 2.90) * swayStrength * 0.72;

      const pitch = THREE.MathUtils.clamp(this.cameraPitch - this.recoilPitch + swayPitch, -0.58, 0.72);
      const yaw = this.cameraYaw + swayYaw;
      const sinY = Math.sin(yaw);
      const cosY = Math.cos(yaw);

      const eyeY = py + (this.crouching ? 1.24 : 1.66);
      const eyeX = this.playerX - sinY * 0.25;
      const eyeZ = this.playerZ - cosY * 0.25;
      this.camera.position.set(eyeX, eyeY, eyeZ);

      const lookDist = 45;
      const cosP = Math.cos(pitch);
      this.camera.lookAt(
        eyeX - sinY * cosP * lookDist,
        eyeY - Math.sin(pitch) * lookDist,
        eyeZ - cosY * cosP * lookDist,
      );

      if (Math.abs(this.camera.fov - scopeFov) > 0.1) {
        this.camera.fov += (scopeFov - this.camera.fov) * Math.min(1, dt * 16);
        this.camera.updateProjectionMatrix();
      }

      // Live optical rangefinder readout for wildlife & enemies under crosshair
      this.updateScopeRangefinder();
      return;
    }

    if (!driving) {
      this.hunterRig.root.visible = true;
    }
    this.scopeRange = 0;
    this.scopeTargetName = '';

    const pitch = THREE.MathUtils.clamp(this.cameraPitch - this.recoilPitch, -0.35, 0.72);
    const crouchCamDrop = !driving && this.crouching ? 0.42 : 0;
    const indoor = this.activeInterior !== null;
    const dist = indoor ? 2.45 : driving ? 7.8 : aiming ? 2.2 : 5.3;
    const height = indoor ? 1.88 - crouchCamDrop : driving ? 3.25 : (aiming ? 1.84 : 2.38) - crouchCamDrop;
    const shoulderOffset = indoor ? 0.16 : aiming ? 0.62 : 0.28;

    const sinY = Math.sin(this.cameraYaw);
    const cosY = Math.cos(this.cameraYaw);
    const rightX = cosY;
    const rightZ = -sinY;

    let targetCamX = this.playerX + sinY * dist * Math.cos(pitch) + rightX * shoulderOffset;
    let targetCamZ = this.playerZ + cosY * dist * Math.cos(pitch) + rightZ * shoulderOffset;
    let targetCamY: number;
    if (this.activeInterior) {
      const room = this.interiors.rooms[this.activeInterior];
      targetCamX = THREE.MathUtils.clamp(targetCamX, room.origin.x - room.halfW - 0.12, room.origin.x + room.halfW + 0.12);
      targetCamZ = THREE.MathUtils.clamp(targetCamZ, room.origin.z - room.halfD - 0.12, room.origin.z + room.halfD + 0.12);
      targetCamY = THREE.MathUtils.clamp(py + height + Math.sin(pitch) * dist * 0.6, room.origin.y + 0.9, room.origin.y + 2.72);
    } else {
      const terrainUnderCam = getTerrainHeight(targetCamX, targetCamZ);
      targetCamY = Math.max(terrainUnderCam + 0.75, py + height + Math.sin(pitch) * dist);
    }

    const smooth = Math.min(1, dt * (aiming ? 18 : 11));
    this.camera.position.x += (targetCamX - this.camera.position.x) * smooth;
    this.camera.position.y += (targetCamY - this.camera.position.y) * smooth;
    this.camera.position.z += (targetCamZ - this.camera.position.z) * smooth;

    const lookDist = aiming ? 24 : 11;
    const lookX = this.playerX - sinY * lookDist + rightX * (aiming ? 0.45 : 0);
    const lookY = py + (aiming ? 1.62 : 1.56) - crouchCamDrop - Math.sin(pitch) * lookDist * 0.5;
    const lookZ = this.playerZ - cosY * lookDist + rightZ * (aiming ? 0.45 : 0);
    this.camera.lookAt(lookX, lookY, lookZ);

    const desiredFov = aiming ? 38 : driving ? 69 : this.isSprintingNow ? 66 : 62;
    if (Math.abs(this.camera.fov - desiredFov) > 0.2) {
      this.camera.fov += (desiredFov - this.camera.fov) * Math.min(1, dt * 11);
      this.camera.updateProjectionMatrix();
    }
  }

  private updateScopeRangefinder(): void {
    const raycaster = new THREE.Raycaster();
    raycaster.setFromCamera(new THREE.Vector2(0, 0), this.camera);
    const origin = raycaster.ray.origin;
    const dir = raycaster.ray.direction;

    let bestDist = 140;
    let foundName = '';

    for (const a of this.animals) {
      if (a.state === 'downed' || a.state === 'collected') continue;
      const ay = getTerrainHeight(a.x, a.z) + (a.kind === 'hare' || a.kind === 'pheasant' ? 0.45 : 0.9);
      const c = new THREE.Vector3(a.x, ay, a.z);
      const proj = c.clone().sub(origin).dot(dir);
      if (proj < 1 || proj > bestDist) continue;
      const closest = origin.clone().add(dir.clone().multiplyScalar(proj));
      if (closest.distanceTo(c) <= a.radius + 0.75) {
        bestDist = proj;
        foundName = a.name;
      }
    }
    for (const b of this.bullies) {
      if (b.state === 'fled') continue;
      const c = new THREE.Vector3(b.x, getTerrainHeight(b.x, b.z) + 1.05, b.z);
      const proj = c.clone().sub(origin).dot(dir);
      if (proj < 1 || proj > bestDist) continue;
      const closest = origin.clone().add(dir.clone().multiplyScalar(proj));
      if (closest.distanceTo(c) <= 1.2) {
        bestDist = proj;
        foundName = b.name;
      }
    }

    if (foundName) {
      this.scopeRange = Math.round(bestDist);
      this.scopeTargetName = foundName;
    } else {
      // Approximate terrain intersection along scope ray
      let terrainDist = 0;
      for (let d = 6; d <= 130; d += 4) {
        const px = origin.x + dir.x * d;
        const py = origin.y + dir.y * d;
        const pz = origin.z + dir.z * d;
        if (py <= getTerrainHeight(px, pz) + 0.25) {
          terrainDist = d;
          break;
        }
      }
      this.scopeRange = terrainDist;
      this.scopeTargetName = '';
    }
  }

  private updateSnowAndParticles(dt: number): void {
    const posAttr = this.snowPoints.geometry.attributes.position as THREE.BufferAttribute;
    const windX = this.isStorm ? 12 : 1.8;
    const fallY = this.isStorm ? 9.5 : 3.2;

    for (let i = 0; i < posAttr.count; i++) {
      let x = posAttr.getX(i) + windX * dt;
      let y = posAttr.getY(i) - fallY * dt;
      let z = posAttr.getZ(i) + (this.isStorm ? 4 : 0.6) * dt;
      if (y < 0) y = 36;
      if (x > 90) x -= 180;
      if (z > 90) z -= 180;
      posAttr.setXYZ(i, x, y, z);
    }
    posAttr.needsUpdate = true;
    this.snowPoints.position.set(this.playerX, 0, this.playerZ);

    if (this.rand() < dt * 2.5 && this.world.chimneyPositions.length > 0) {
      const c = this.world.chimneyPositions[Math.floor(this.rand() * this.world.chimneyPositions.length)];
      if (Math.hypot(c.x - this.playerX, c.z - this.playerZ) < 120) {
        this.spawnSmokePuff(c, '#d7dde3', 0.34);
      }
    }

    for (let i = this.particles.length - 1; i >= 0; i--) {
      const p = this.particles[i];
      p.life -= dt;
      if (p.life <= 0) {
        this.scene.remove(p.mesh);
        p.mesh.geometry.dispose();
        (p.mesh.material as THREE.Material).dispose();
        this.particles.splice(i, 1);
        continue;
      }
      p.mesh.position.x += p.vx * dt;
      p.mesh.position.y += p.vy * dt;
      p.mesh.position.z += p.vz * dt;
      const ratio = p.life / p.maxLife;
      p.mesh.scale.setScalar(1 + (1 - ratio) * p.scaleGrow);
      (p.mesh.material as THREE.MeshBasicMaterial).opacity = ratio * 0.7;
    }

    for (let i = this.tracers.length - 1; i >= 0; i--) {
      const t = this.tracers[i];
      t.life -= dt;
      if (t.life <= 0) {
        this.scene.remove(t.line);
        t.line.geometry.dispose();
        (t.line.material as THREE.Material).dispose();
        this.tracers.splice(i, 1);
      }
    }
  }

  private renderFrame(): void {
    this.renderer.render(this.scene, this.camera);
  }

  private lerpAngle(a: number, b: number, t: number): number {
    let diff = ((b - a + Math.PI) % (Math.PI * 2)) - Math.PI;
    if (diff < -Math.PI) diff += Math.PI * 2;
    return a + diff * t;
  }

  public getSnapshot(): HudSnapshot {
    const w = WEAPONS[this.currentWeapon];
    const activeVeh = this.vehicles.find((v) => v.id === this.activeVehicleId) || null;
    const tractor = this.vehicles.find((v) => v.kind === 'tractor');
    return {
      mode: this.mode,
      zone: this.activeInterior
        ? this.interiors.rooms[this.activeInterior].title
        : getZoneName(this.playerX, this.playerZ),
      activeInterior: this.activeInterior,
      hasGun: this.hasGun,
      cash: this.cash,
      hp: Math.round(this.hp),
      maxHp: this.maxHp,
      warmth: Math.round(this.warmth),
      stamina: Math.round(this.stamina),
      reputation: this.reputation,
      weaponName: w.name,
      weaponId: w.id,
      magAmmo: this.magAmmo,
      magSize: w.magSize,
      reserveAmmo: this.reserveAmmo,
      reloading: this.reloadTimer > 0,
      bag: [...this.bag],
      bagMax: this.bagMax,
      sweetPotatoes: this.sweetPotatoes,
      weatherText: this.isStorm ? '白毛风暴雪 · -28°C' : '晴冷落日 · -14°C',
      isStorm: this.isStorm,
      mission: this.getMissionInfo(),
      activeStory: this.activeStory ? { ...this.activeStory } : null,
      inVehicle: activeVeh ? { ...activeVeh, cargo: [...activeVeh.cargo] } : null,
      dogStatus: this.dogMode === 'attack' ? '大黑：扑猎追击中！' : '大黑：跟随中 [G] 扑猎',
      aiming: this.isAiming(),
      stance: !this.isGrounded ? 'air' : this.crouching ? 'crouch' : this.isSprintingNow ? 'sprint' : 'stand',
      scoped: this.scopeBlend > 0.55 && !this.activeVehicleId,
      scopeZoom: this.scopeZoomLevels[this.scopeZoomIdx] ?? 4.0,
      holdingBreath: this.holdingBreath,
      scopeRange: this.scopeRange,
      scopeTargetName: this.scopeTargetName,
      pointerLocked: this.pointerLocked,
      interactPrompt: this.currentInteractLabel,
      memoryActive: this.memoryTimer > 0,
      totalHunted: this.totalHunted,
      totalEarned: this.totalEarned,
      houseUpgraded: this.houseUpgraded,
      tractorUnlocked: this.tractorUnlocked,
      tractorCargo: tractor ? [...tractor.cargo] : [],
      tractorCargoMax: this.tractorCargoMax,
      unlockedWeapons: [...this.unlockedWeapons],
      medicineBought: this.medicineBought,
      playerX: Number(this.playerX.toFixed(2)),
      playerZ: Number(this.playerZ.toFixed(2)),
      playerYaw: Number(this.playerYaw.toFixed(2)),
    };
  }

  public emitHud(): void {
    this.hunterRig.setBagVisual(this.bag.length);
    this.callbacks.onHudUpdate(this.getSnapshot());
  }

  private bindEvents(): void {
    window.addEventListener('resize', this.onResize);
    window.addEventListener('keydown', this.onKeyDown);
    window.addEventListener('keyup', this.onKeyUp);
    document.addEventListener('pointerlockchange', this.onPointerLockChange);

    const dom = this.renderer.domElement;
    dom.addEventListener('mousedown', this.onMouseDown);
    window.addEventListener('mouseup', this.onMouseUp);
    window.addEventListener('mousemove', this.onMouseMove);
    dom.addEventListener('wheel', this.onWheel, { passive: false });
    dom.addEventListener('contextmenu', (e) => e.preventDefault());
  }

  private onWheel = (e: WheelEvent): void => {
    if (this.mode !== 'playing' || !this.isAiming()) return;
    e.preventDefault();
    this.cycleScopeZoom(e.deltaY < 0 ? 1 : -1);
  };

  private onResize = (): void => {
    const w = this.container.clientWidth || window.innerWidth;
    const h = Math.max(1, this.container.clientHeight || window.innerHeight);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
  };

  private onPointerLockChange = (): void => {
    this.pointerLocked = document.pointerLockElement === this.renderer.domElement;
    this.emitHud();
  };

  private onMouseDown = (e: MouseEvent): void => {
    if (this.mode !== 'playing') return;
    this.audio.unlock();
    if (e.button === 0) {
      if (!this.pointerLocked && !this.draggingLook) {
        this.renderer.domElement.requestPointerLock?.();
      }
      this.mouseFireDown = true;
      if (!this.activeVehicleId) this.tryShoot();
    } else if (e.button === 2) {
      this.scopeToggled = false;
      this.mouseAimDown = true;
      this.draggingLook = true;
      this.lastDragX = e.clientX;
      this.lastDragY = e.clientY;
    }
  };

  private onMouseUp = (e: MouseEvent): void => {
    if (e.button === 0) this.mouseFireDown = false;
    if (e.button === 2) {
      this.mouseAimDown = false;
      this.draggingLook = false;
    }
  };

  private onMouseMove = (e: MouseEvent): void => {
    if (this.mode !== 'playing') return;
    const zoom = this.scopeZoomLevels[this.scopeZoomIdx] ?? 4.0;
    const scoped = this.scopeBlend > 0.55;
    const sens = scoped ? 0.0024 / zoom : this.isAiming() ? 0.0018 : 0.0028;
    if (this.pointerLocked) {
      this.cameraYaw -= e.movementX * sens;
      this.cameraPitch = THREE.MathUtils.clamp(this.cameraPitch + e.movementY * sens, -0.52, 0.72);
    } else if (this.draggingLook) {
      const dx = e.clientX - this.lastDragX;
      const dy = e.clientY - this.lastDragY;
      this.lastDragX = e.clientX;
      this.lastDragY = e.clientY;
      const dragSens = scoped ? 0.0045 / zoom : 0.005;
      this.cameraYaw -= dx * dragSens;
      this.cameraPitch = THREE.MathUtils.clamp(this.cameraPitch + dy * dragSens * 0.85, -0.52, 0.72);
    }
  };

  private onKeyDown = (e: KeyboardEvent): void => {
    this.audio.unlock();
    this.keys.add(e.code);

    if (this.mode === 'story') {
      if (e.code === 'Space' || e.code === 'KeyE' || e.code === 'Enter') {
        e.preventDefault();
        this.advanceStory();
      } else if (e.code === 'Escape') {
        this.skipStory();
      }
      return;
    }

    if (e.code === 'Escape') {
      if (this.mode === 'shop' || this.mode === 'paused') this.setMode('playing');
      else if (this.mode === 'playing') this.setMode('paused');
      return;
    }

    if (this.mode !== 'playing') return;

    if (e.code === 'Tab') {
      e.preventDefault();
      this.triggerRebirthMemory();
    } else if (e.code === 'KeyF') {
      this.toggleVehicle();
    } else if (e.code === 'KeyE') {
      this.triggerInteract();
    } else if (e.code === 'KeyG') {
      this.commandDog();
    } else if (e.code === 'KeyQ') {
      this.eatSweetPotato();
    } else if (e.code === 'Digit1') {
      this.switchWeapon('single');
    } else if (e.code === 'Digit2') {
      this.switchWeapon('double');
    } else if (e.code === 'Digit3') {
      this.switchWeapon('rifle56');
    } else if (e.code === 'Space') {
      e.preventDefault();
      this.triggerJump();
    } else if (e.code === 'KeyC' || e.code === 'ControlLeft') {
      e.preventDefault();
      this.toggleCrouch();
    } else if (e.code === 'KeyV') {
      e.preventDefault();
      this.toggleScope();
    } else if (e.code === 'KeyM') {
      this.audio.setMuted(!this.audio.isMuted());
    }
  };

  private onKeyUp = (e: KeyboardEvent): void => {
    this.keys.delete(e.code);
  };

  private installPlaytestBridge(): void {
    (globalThis as unknown as { __OHMYGAME_PLAYTEST__?: unknown }).__OHMYGAME_PLAYTEST__ = {
      snapshot: () => this.getSnapshot(),
      reset: () => {
        this.resetStateToFresh();
        this.mode = 'playing';
        this.emitHud();
      },
      setSeed: (seed: number) => {
        this.rngState = seed >>> 0 || 1983;
      },
      step: (ms: number) => {
        const steps = Math.max(1, Math.ceil(ms / 16.67));
        const dt = ms / 1000 / steps;
        for (let i = 0; i < steps; i++) {
          this.stepSimulation(dt);
        }
        this.renderFrame();
      },
    };
  }

  public dispose(): void {
    this.disposed = true;
    cancelAnimationFrame(this.rafId);
    window.removeEventListener('resize', this.onResize);
    window.removeEventListener('keydown', this.onKeyDown);
    window.removeEventListener('keyup', this.onKeyUp);
    document.removeEventListener('pointerlockchange', this.onPointerLockChange);
    window.removeEventListener('mouseup', this.onMouseUp);
    window.removeEventListener('mousemove', this.onMouseMove);
    this.envRenderTarget?.dispose();
    this.renderer.dispose();
  }
}
