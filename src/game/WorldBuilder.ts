import * as THREE from 'three';
import { BoxCollider, CircleCollider } from './types';
import { createPbrMaterials, RetroTexturePack } from './Textures';
import { buildInstancedMeshesFromGlb, EnvironmentGlbPack, InstanceTransform } from './ModelLoader';

export const WORLD_HALF = 280; // 560m × 560m expansive Northeastern open world

export const LANDMARKS = {
  home: { x: -34, z: 96, doorX: -25.5, doorZ: 96 },
  coop: { x: 32, z: 92, doorX: 23.5, doorZ: 92 },
  oldHunter: { x: -72, z: 72, doorX: -64, doorZ: 72 },
  blackMarket: { x: 138, z: 78, doorX: 130, doorZ: 78 },
  bullyYard: { x: 76, z: -2 },
  bridge: { x: -10, z: -64 },
  // Mountain Hunting Zones (North of the frozen river, matching mountain-hunting-gpt.png!)
  birchWoods: { x: -74, z: -106 },
  midMountainCabin: { x: 12, z: -116 },
  deepForest: { x: -24, z: -158 },
  watchtower: { x: -46, z: -188 },
  boarKingLair: { x: -34, z: -168 },
  ginsengPrimary: { x: 84, z: -146 },
};

export function getRiverCenterZ(x: number): number {
  return -64 + Math.sin(x * 0.015) * 14;
}

/**
 * Pure ground height without the wooden bridge deck (used for terrain mesh & river bed).
 */
export function getGroundTerrainHeight(x: number, z: number): number {
  // Flat settled village basin & southern cornfields & east railway plain
  if (z > 20 && z < 176 && x > -92 && x < 176) {
    // Subtle drainage ditch right in front of village gate (z ≈ 140)
    if (z > 136 && z < 144 && Math.abs(x + 4) > 5.5) {
      const dt = (z - 140) / 4;
      return -0.55 * (1 - dt * dt);
    }
    return 0;
  }

  // Winding Frozen Songhua Tributary River channel
  const riverZ = getRiverCenterZ(x);
  const riverDist = Math.abs(z - riverZ);
  if (riverDist < 13.5) {
    const t = riverDist / 13.5;
    return -1.05 * (1 - t * t);
  }

  // Gentle western village fringe behind Old Hunter Zhang's cabin
  const westRise = x < -84 ? Math.min(7.5, (-84 - x) * 0.048) : 0;

  // Dramatic Layered Northeast Mountain Hunting Terrain north of the frozen river!
  let mountain = 0;
  if (z < riverZ - 11) {
    const northDepth = (riverZ - 11) - z; // 0 at north riverbank, ~210 at far north edge
    // Progressive foothills -> mid-mountain -> towering alpine ridge
    const baseClimb = Math.min(26.5, northDepth * 0.115 + Math.pow(northDepth / 120, 1.65) * 7.5);
    const ridges =
      Math.sin(x * 0.026 + 0.5) * Math.cos(z * 0.024) * 3.6 +
      Math.sin(x * 0.058 + 1.4) * Math.sin(z * 0.052) * 1.45;
    const smoothIn = Math.min(1, northDepth / 26);
    mountain = baseClimb + ridges * smoothIn;

    // Slight mountain-road valley cut along central switchback ascent so trails drive smoothly
    const trailX = -10 - Math.sin(Math.min(1, northDepth / 140) * Math.PI) * 14 - northDepth * 0.14;
    const dTrail = Math.abs(x - trailX);
    if (dTrail < 14 && northDepth < 145) {
      const tCut = 1 - dTrail / 14;
      mountain -= tCut * tCut * 2.2;
    }

    // Elevated rocky promontory under Black-Wind Watchtower
    const dTower = Math.hypot(x - LANDMARKS.watchtower.x, z - LANDMARKS.watchtower.z);
    if (dTower < 24) {
      const k = 1 - dTower / 24;
      mountain += k * k * 4.2;
    }

    // Sculpted eastern cascade ravine leading up to Ancient Pine / Century Ginseng Valley
    const dGinseng = Math.hypot(x - LANDMARKS.ginsengPrimary.x, z - LANDMARKS.ginsengPrimary.z);
    if (dGinseng < 20) {
      const k = Math.max(0, 1 - dGinseng / 20);
      mountain = mountain * (1 - k * 0.45) + 12.6 * (k * 0.45);
    }
  } else {
    // Gentle outer south/east rolling snow fields beyond village
    const distPlain = Math.max(0, Math.min(1, (Math.hypot(x - 10, z - 85) - 96) / 90));
    const gentleHills = Math.sin(x * 0.022) * Math.cos(z * 0.020) * 2.6;
    mountain = Math.max(0, gentleHills * distPlain);
  }

  // Smoothly flatten Boar King Hollow clearing below the Watchtower for fair combat
  const lairDist = Math.hypot(x - LANDMARKS.boarKingLair.x, z - LANDMARKS.boarKingLair.z);
  const raw = Math.max(-0.25, mountain + westRise);
  if (lairDist < 24) {
    const blend = Math.max(0, (lairDist - 12) / 12);
    const flatH = 11.4;
    return flatH * (1 - blend) + raw * blend;
  }

  // Smoothly flatten Mid-Mountain Hunter Cabin clearing beside the mountain road
  const cabinDist = Math.hypot(x - LANDMARKS.midMountainCabin.x, z - LANDMARKS.midMountainCabin.z);
  if (cabinDist < 14) {
    const blend = Math.max(0, (cabinDist - 7) / 7);
    const flatH = 5.2;
    return flatH * (1 - blend) + raw * blend;
  }

  return raw;
}

/**
 * Walkable / drivable world surface height (includes the cambered wooden river bridge deck!).
 */
export function getTerrainHeight(x: number, z: number): number {
  const bridgeZ = getRiverCenterZ(LANDMARKS.bridge.x);
  const dx = Math.abs(x - LANDMARKS.bridge.x);
  const dz = Math.abs(z - bridgeZ);
  if (dx < 4.35 && dz < 14.3) {
    const t = dz / 14.3;
    const bridgeDeckY = 0.20 + 0.85 * Math.max(0, 1 - t * t);
    const groundY = getGroundTerrainHeight(x, z);
    // Smooth ramp blend at bridge ends
    const endBlend = dz > 11.5 ? 1 - (dz - 11.5) / 2.8 : 1;
    return Math.max(groundY, groundY * (1 - endBlend) + bridgeDeckY * endBlend);
  }
  return getGroundTerrainHeight(x, z);
}

export function getZoneName(x: number, z: number): string {
  if (Math.hypot(x - LANDMARKS.home.x, z - LANDMARKS.home.z) < 18) return '靠山屯 · 陈家院子';
  if (Math.hypot(x - LANDMARKS.coop.x, z - LANDMARKS.coop.z) < 20) return '靠山屯 · 国营供销社';
  if (Math.hypot(x - LANDMARKS.oldHunter.x, z - LANDMARKS.oldHunter.z) < 18) return '屯西 · 老猎户张大爷木屋';
  if (Math.hypot(x - LANDMARKS.blackMarket.x, z - LANDMARKS.blackMarket.z) < 28) return '东郊 · 森林小火车黑市站';
  if (Math.hypot(x - LANDMARKS.bullyYard.x, z - LANDMARKS.bullyYard.z) < 28) return '屯北 · 赵老三大院与伐木场';
  if (Math.hypot(x - LANDMARKS.midMountainCabin.x, z - LANDMARKS.midMountainCabin.z) < 18) return '进山道 · 半山猎人护林木屋';
  if (Math.hypot(x - LANDMARKS.watchtower.x, z - LANDMARKS.watchtower.z) < 34) return '黑风岭 · 护林瞭望塔与猪王巢';
  if (Math.hypot(x - LANDMARKS.ginsengPrimary.x, z - LANDMARKS.ginsengPrimary.z) < 30) return '东山秘坳 · 百年古松老参谷';
  if (Math.hypot(x - LANDMARKS.bridge.x, z - getRiverCenterZ(LANDMARKS.bridge.x)) < 18) return '冰河跨河拱形木桥';
  if (Math.abs(z - getRiverCenterZ(x)) < 14) return '冰封松花支河';
  if (z > 24 && z < 156 && x > -95 && x < 115) return '靠山屯 · 村中大路';
  if (z < -72 && x < -20 && z > -155) return '北山浅坡 · 白桦林猎场';
  if (z < -76) return '深山红松老林 · 猛兽山岭';
  return '林海雪原 · 1983 靠山屯外围';
}

export interface WorldHandles {
  group: THREE.Group;
  circleColliders: CircleCollider[];
  boxColliders: BoxCollider[];
  homeAdobeGroup: THREE.Group;
  homeBrickGroup: THREE.Group;
  brickHouseSlots: Array<{ group: THREE.Group; scale: number }>;
  chimneyPositions: THREE.Vector3[];
  setHouseUpgraded: (upgraded: boolean) => void;
  applyBrickHouseGlb: (template: THREE.Group) => void;
  applyEnvironmentPack: (pack: EnvironmentGlbPack) => void;
}

function seeded(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

interface SlotSwap {
  group: THREE.Group;
  scale?: number;
}

interface HouseStyleOptions {
  x: number;
  z: number;
  w: number;
  h: number;
  d: number;
  wallMat: THREE.Material;
  roofType: 'tile' | 'thatch' | 'coopParapet';
  rotY?: number;
  signText?: string;
  signSub?: string;
  addCollider?: boolean;
  couplets?: boolean;
  lanterns?: boolean;
  cornStrings?: boolean;
  courtyardFence?: boolean;
}

function swapSlotWithGlb(slot: THREE.Group, template: THREE.Group, scale = 1.0): void {
  const lights = slot.children.filter((c) => (c as THREE.Light).isLight);
  slot.clear();
  lights.forEach((l) => slot.add(l));
  const clone = template.clone(true);
  clone.scale.setScalar(scale);
  slot.add(clone);
}

export function buildWorld(textures: RetroTexturePack): WorldHandles {
  const pbr = createPbrMaterials(textures);
  const group = new THREE.Group();
  const circleColliders: CircleCollider[] = [];
  const boxColliders: BoxCollider[] = [];
  const chimneyPositions: THREE.Vector3[] = [];

  // Blender GLB upgrade slots
  const brickHouseSlots: Array<{ group: THREE.Group; scale: number }> = [];
  const adobeSlots: SlotSwap[] = [];
  const coopSlots: SlotSwap[] = [];
  const logCabinSlots: SlotSwap[] = [];
  const zhaoCompoundSlots: SlotSwap[] = [];
  const gantrySlots: SlotSwap[] = [];
  const villageGateSlots: SlotSwap[] = [];
  const forestTrainSlots: SlotSwap[] = [];
  const railwayShedSlots: SlotSwap[] = [];
  const bridgeSlots: SlotSwap[] = [];
  const watchtowerSlots: SlotSwap[] = [];
  const ancientPineSlots: SlotSwap[] = [];

  // Instanced Blender nature transform lists
  const pineTransforms: InstanceTransform[] = [];
  const birchTransforms: InstanceTransform[] = [];
  const cragTransforms: InstanceTransform[] = [];
  const haystackTransforms: InstanceTransform[] = [];

  // 1. Expansive 560m × 560m PBR Snow Terrain Mesh (higher resolution 168×168 for crisp mountain ridges!)
  const terrainGeo = new THREE.PlaneGeometry(WORLD_HALF * 2, WORLD_HALF * 2, 168, 168);
  terrainGeo.rotateX(-Math.PI / 2);
  const pos = terrainGeo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const z = pos.getZ(i);
    pos.setY(i, getGroundTerrainHeight(x, z));
  }
  terrainGeo.computeVertexNormals();
  const terrain = new THREE.Mesh(terrainGeo, pbr.snowGround);
  terrain.receiveShadow = true;
  group.add(terrain);

  // 2. Winding Frozen Songhua Tributary River Ribbon + Eastern Mountain Frozen Cascade Stream
  const riverSegs = 72;
  const riverPositions: number[] = [];
  const riverUvs: number[] = [];
  const riverIndices: number[] = [];
  for (let i = 0; i <= riverSegs; i++) {
    const t = i / riverSegs;
    const x = -WORLD_HALF + t * WORLD_HALF * 2;
    const cz = getRiverCenterZ(x);
    riverPositions.push(x, -0.42, cz - 12.2);
    riverPositions.push(x, -0.42, cz + 12.2);
    riverUvs.push(t * 24, 0);
    riverUvs.push(t * 24, 1);
    if (i < riverSegs) {
      const b = i * 2;
      riverIndices.push(b, b + 1, b + 2, b + 1, b + 3, b + 2);
    }
  }
  const riverGeo = new THREE.BufferGeometry();
  riverGeo.setAttribute('position', new THREE.Float32BufferAttribute(riverPositions, 3));
  riverGeo.setAttribute('uv', new THREE.Float32BufferAttribute(riverUvs, 2));
  riverGeo.setIndex(riverIndices);
  riverGeo.computeVertexNormals();
  const iceMesh = new THREE.Mesh(riverGeo, pbr.frozenIce);
  iceMesh.receiveShadow = true;
  group.add(iceMesh);

  // Southern Village Ditch Frozen Creek (bottom of kaoshan-village-gpt.png!)
  const ditchMesh = new THREE.Mesh(new THREE.PlaneGeometry(210, 5.4), pbr.frozenIce);
  ditchMesh.rotation.x = -Math.PI / 2;
  ditchMesh.position.set(6, -0.18, 140);
  ditchMesh.receiveShadow = true;
  group.add(ditchMesh);

  // Eastern Mountain Frozen Cascade Stream tumbling down from Ancient Pine Ginseng Valley into River!
  const addIceStreamRibbon = (points: Array<[number, number]>, width: number) => {
    const verts: number[] = [];
    const uvs: number[] = [];
    const idx: number[] = [];
    let dAcc = 0;
    for (let i = 0; i < points.length; i++) {
      const [x, z] = points[i];
      if (i > 0) dAcc += Math.hypot(x - points[i - 1][0], z - points[i - 1][1]);
      const prev = points[Math.max(0, i - 1)];
      const next = points[Math.min(points.length - 1, i + 1)];
      let dx = next[0] - prev[0];
      let dz = next[1] - prev[1];
      const len = Math.hypot(dx, dz) || 1;
      dx /= len;
      dz /= len;
      const nx = -dz * (width * 0.5);
      const nz = dx * (width * 0.5);
      const yL = getGroundTerrainHeight(x + nx, z + nz) + 0.14;
      const yR = getGroundTerrainHeight(x - nx, z - nz) + 0.14;
      verts.push(x + nx, yL, z + nz, x - nx, yR, z - nz);
      uvs.push(0, dAcc * 0.16, 1, dAcc * 0.16);
      if (i < points.length - 1) {
        const b = i * 2;
        idx.push(b, b + 1, b + 2, b + 1, b + 3, b + 2);
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
    geo.setIndex(idx);
    geo.computeVertexNormals();
    const m = new THREE.Mesh(geo, pbr.frozenIce);
    m.receiveShadow = true;
    group.add(m);
  };
  addIceStreamRibbon(
    [
      [94, -152],
      [82, -134],
      [74, -118],
      [68, -100],
      [64, -84],
      [60, -68],
    ],
    4.6,
  );

  // 3. Expanded 1983 Snow-Rutted Road Network (Village Gate -> Main Street -> River Bridge -> Mountain Switchbacks!)
  const roadMat = pbr.dirtRoad;
  const addTerrainRoad = (points: Array<[number, number]>, width: number) => {
    // Subdivide road segments so mountain roads hug slopes smoothly
    const dense: Array<[number, number]> = [];
    for (let i = 0; i < points.length - 1; i++) {
      const [x0, z0] = points[i];
      const [x1, z1] = points[i + 1];
      const steps = Math.max(2, Math.ceil(Math.hypot(x1 - x0, z1 - z0) / 8));
      for (let s = 0; s < steps; s++) {
        const f = s / steps;
        dense.push([x0 + (x1 - x0) * f, z0 + (z1 - z0) * f]);
      }
    }
    dense.push(points[points.length - 1]);

    const roadVerts: number[] = [];
    const roadUvs: number[] = [];
    const roadIdx: number[] = [];
    let distAcc = 0;
    for (let i = 0; i < dense.length; i++) {
      const [x, z] = dense[i];
      if (i > 0) distAcc += Math.hypot(x - dense[i - 1][0], z - dense[i - 1][1]);
      const prev = dense[Math.max(0, i - 1)];
      const next = dense[Math.min(dense.length - 1, i + 1)];
      let dx = next[0] - prev[0];
      let dz = next[1] - prev[1];
      const len = Math.hypot(dx, dz) || 1;
      dx /= len;
      dz /= len;
      const nx = -dz * (width / 2);
      const nz = dx * (width / 2);
      const yL = getTerrainHeight(x + nx, z + nz) + 0.08;
      const yR = getTerrainHeight(x - nx, z - nz) + 0.08;
      roadVerts.push(x + nx, yL, z + nz, x - nx, yR, z - nz);
      roadUvs.push(0, distAcc * 0.14, 1, distAcc * 0.14);
      if (i < dense.length - 1) {
        const b = i * 2;
        roadIdx.push(b, b + 1, b + 2, b + 1, b + 3, b + 2);
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(roadVerts, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(roadUvs, 2));
    geo.setIndex(roadIdx);
    geo.computeVertexNormals();
    const mesh = new THREE.Mesh(geo, roadMat);
    mesh.receiveShadow = true;
    group.add(mesh);
  };

  // Main North-South Road: South Cornfields -> Village Gate -> Village Plaza -> Timber Bridge -> Mid-Mountain Cabin -> Watchtower Switchback!
  addTerrainRoad(
    [
      [-4, 178],
      [-4, 134],
      [-4, 94],
      [-6, 52],
      [-8, 12],
      [-10, -28],
      [-10, -50],
    ],
    7.6,
  );
  // Mountain Road North of Timber Bridge (curving right past Mid-Mountain Cabin then snaking up toward Watchtower & Alpine Ridge!)
  addTerrainRoad(
    [
      [-10, -78],
      [-6, -96],
      [2, -114],
      [-8, -134],
      [-24, -156],
      [-34, -172],
      [-18, -198],
      [-42, -222],
      [-12, -244],
    ],
    5.6,
  );
  // West Mountain Birch Hunting Trail branching left immediately across the Timber Bridge!
  addTerrainRoad(
    [
      [-12, -82],
      [-38, -94],
      [-68, -106],
      [-108, -114],
      [-146, -100],
    ],
    4.2,
  );
  // East Mountain Ginseng Valley Trail branching toward Frozen Cascade & Ancient Pine!
  addTerrainRoad(
    [
      [-4, -92],
      [24, -98],
      [56, -112],
      [78, -134],
      [84, -148],
    ],
    4.0,
  );
  // Village East-West Road: Old Hunter Cabin -> Home -> Coop -> Railway Black Market!
  addTerrainRoad(
    [
      [-76, 78],
      [-42, 92],
      [-4, 92],
      [34, 90],
      [82, 86],
      [130, 80],
    ],
    6.4,
  );
  // Village Northeast Road to Zhao Laosan Compound & Logging Yard
  addTerrainRoad(
    [
      [24, 88],
      [48, 42],
      [68, 2],
      [94, -12],
    ],
    5.4,
  );

  // Shared Fallback Architectural Materials
  const plankMat = pbr.woodPlank;
  const stoneMat = pbr.stone;
  const tileRoofMat = pbr.roofTile;
  const thatchRoofMat = pbr.thatchRoof;
  const snowMat = pbr.snowCap;
  const darkWoodMat = pbr.darkWood;
  const winMat = new THREE.MeshStandardMaterial({
    map: textures.windowPane,
    emissive: new THREE.Color('#d48b35'),
    emissiveMap: textures.windowPane,
    emissiveIntensity: 0.55,
    roughness: 0.25,
  });

  // 4. Grand Arched Wooden Timber Bridge over Frozen River at x = -10 (Upgraded with Blender timber_bridge.glb!)
  const bridgeZ = getRiverCenterZ(LANDMARKS.bridge.x);
  const bridgeGroup = new THREE.Group();
  bridgeGroup.position.set(LANDMARKS.bridge.x, 0.0, bridgeZ);
  const fallbackBridgeDeck = new THREE.Mesh(new THREE.BoxGeometry(8.2, 0.42, 27), plankMat);
  fallbackBridgeDeck.position.y = 0.55;
  fallbackBridgeDeck.receiveShadow = true;
  bridgeGroup.add(fallbackBridgeDeck);
  group.add(bridgeGroup);
  bridgeSlots.push({ group: bridgeGroup, scale: 1.0 });

  // Small log footbridge crossing Eastern Cascade Stream (matching mountain-hunting-gpt.png right side!)
  const footBridgeY = getGroundTerrainHeight(66, -108) + 0.35;
  const footBridge = new THREE.Mesh(new THREE.BoxGeometry(6.4, 0.30, 2.2), plankMat);
  footBridge.position.set(66, footBridgeY, -108);
  footBridge.rotation.y = 0.32;
  footBridge.castShadow = true;
  footBridge.receiveShadow = true;
  group.add(footBridge);

  // 5. Village Entry Wooden Arch Gate at Southern Road Entrance (Upgraded with Blender village_gate.glb!)
  const gateGroup = new THREE.Group();
  gateGroup.position.set(-4, 0, 132);
  const fbPostL = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.25, 4.4, 8), darkWoodMat);
  fbPostL.position.set(-4.2, 2.2, 0);
  const fbPostR = fbPostL.clone();
  fbPostR.position.x = 4.2;
  gateGroup.add(fbPostL, fbPostR);
  group.add(gateGroup);
  villageGateSlots.push({ group: gateGroup, scale: 1.0 });
  circleColliders.push({ x: -8.2, z: 132, r: 0.5 });
  circleColliders.push({ x: 0.2, z: 132, r: 0.5 });

  // 6. Forest Narrow-Gauge Railway, Steam Train & Black-Market Freight Depot (东郊林铁小火车与货棚!)
  const railX = 152;
  const railMat = pbr.weatheredIron;
  [-0.75, 0.75].forEach((ox) => {
    const rail = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.14, 320), railMat);
    rail.position.set(railX + ox, 0.14, 60);
    group.add(rail);
  });
  for (let rz = -80; rz <= 200; rz += 2.2) {
    const tie = new THREE.Mesh(new THREE.BoxGeometry(2.3, 0.12, 0.26), darkWoodMat);
    tie.position.set(railX, 0.06, rz);
    group.add(tie);
  }

  // Blender 1983 Steam Locomotive + Timber Flatcar + Boxcar parked on narrow-gauge rails!
  const trainGroup = new THREE.Group();
  trainGroup.position.set(railX, 0.14, 62);
  const fbTrain = new THREE.Mesh(new THREE.BoxGeometry(2.5, 2.8, 18), railMat);
  fbTrain.position.y = 1.6;
  trainGroup.add(fbTrain);
  group.add(trainGroup);
  forestTrainSlots.push({ group: trainGroup, scale: 1.05 });
  boxColliders.push({ minX: railX - 1.8, maxX: railX + 1.8, minZ: 50, maxZ: 74 });
  // Locomotive steam stack smoke!
  chimneyPositions.push(new THREE.Vector3(railX, 4.3, 71.8));

  // Blender Railway Freight Depot Shed beside tracks
  const shedGroup = new THREE.Group();
  shedGroup.position.set(160.5, 0, 78);
  const fbShed = new THREE.Mesh(new THREE.BoxGeometry(6.4, 4.0, 13.5), plankMat);
  fbShed.position.y = 2.0;
  shedGroup.add(fbShed);
  group.add(shedGroup);
  railwayShedSlots.push({ group: shedGroup, scale: 1.0 });
  boxColliders.push({ minX: 157, maxX: 164.5, minZ: 71, maxZ: 85 });

  // Black-Market Timber Platform & Old Liu's Lantern Stall
  const marketPlatform = new THREE.Mesh(new THREE.BoxGeometry(10.5, 0.65, 18), plankMat);
  marketPlatform.position.set(143, 0.32, 78);
  marketPlatform.receiveShadow = true;
  group.add(marketPlatform);

  const marketStall = new THREE.Group();
  marketStall.position.set(LANDMARKS.blackMarket.x, 0.65, LANDMARKS.blackMarket.z);
  const stallRoof = new THREE.Mesh(new THREE.BoxGeometry(5.8, 0.24, 8.2), tileRoofMat);
  stallRoof.position.y = 3.4;
  stallRoof.castShadow = true;
  const stallSnow = new THREE.Mesh(new THREE.BoxGeometry(5.6, 0.16, 8.0), snowMat);
  stallSnow.position.y = 3.58;
  const stallSign = new THREE.Mesh(
    new THREE.BoxGeometry(0.18, 1.2, 4.8),
    new THREE.MeshBasicMaterial({ map: textures.makeSign('林铁货栈 · 老刘收山货', '高价收百年老山参 · 稀有皮毛', '#3b2548') }),
  );
  stallSign.position.set(-2.95, 2.85, 0);
  const stallLight = new THREE.PointLight('#ff9a3c', 22, 22);
  stallLight.position.set(-2.6, 2.6, 0);
  marketStall.add(stallRoof, stallSnow, stallSign, stallLight);
  [-2.6, 2.6].forEach((px) => {
    [-3.6, 3.6].forEach((pz) => {
      const post = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.13, 3.4, 6), darkWoodMat);
      post.position.set(px, 1.7, pz);
      marketStall.add(post);
    });
  });
  group.add(marketStall);
  boxColliders.push({
    minX: LANDMARKS.blackMarket.x - 1.5,
    maxX: LANDMARKS.blackMarket.x + 3.2,
    minZ: LANDMARKS.blackMarket.z - 4,
    maxZ: LANDMARKS.blackMarket.z + 4,
  });

  // Fallback house builder (instant first-frame mesh before Blender GLBs finish streaming)
  const buildFallbackHouse = (opts: HouseStyleOptions): THREE.Group => {
    const { x, z, w, h, d, wallMat, roofType, rotY = 0, addCollider = true, lanterns = false } = opts;
    const house = new THREE.Group();
    const y = getTerrainHeight(x, z);
    house.position.set(x, y, z);
    house.rotation.y = rotY;

    const walls = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), wallMat);
    walls.position.y = h / 2;
    walls.castShadow = true;
    walls.receiveShadow = true;
    const roof = new THREE.Mesh(
      new THREE.BoxGeometry(w + 0.8, 0.6, d + 0.8),
      roofType === 'thatch' ? thatchRoofMat : tileRoofMat,
    );
    roof.position.y = h + 0.3;
    const winL = new THREE.Mesh(new THREE.PlaneGeometry(1.8, 1.2), winMat);
    winL.position.set(-w * 0.28, h * 0.55, d / 2 + 0.05);
    const winR = winL.clone();
    winR.position.x = w * 0.28;
    house.add(walls, roof, winL, winR);

    if (lanterns) {
      const porchLight = new THREE.PointLight('#ffaa4c', 16, 16);
      porchLight.position.set(0, h * 0.72, d / 2 + 1.8);
      house.add(porchLight);
    }

    const worldChimney = new THREE.Vector3(w * 0.2, h + 2.4, -d * 0.15);
    worldChimney.applyAxisAngle(new THREE.Vector3(0, 1, 0), rotY);
    worldChimney.add(new THREE.Vector3(x, y, z));
    chimneyPositions.push(worldChimney);

    if (addCollider) {
      const swapped = Math.abs(Math.sin(rotY)) > 0.5;
      const halfW = (swapped ? d : w) / 2 + 0.65;
      const halfD = (swapped ? w : d) / 2 + 0.65;
      boxColliders.push({ minX: x - halfW, maxX: x + halfW, minZ: z - halfD, maxZ: z + halfD });
    }
    return house;
  };

  // 7. Hero Village & Mountain Buildings (all upgraded with Blender GLBs!)
  // Chen Family Adobe Farmhouse Courtyard (陈家土坯农家大院)
  const homeAdobeGroup = buildFallbackHouse({
    x: LANDMARKS.home.x, z: LANDMARKS.home.z, w: 9.4, h: 3.6, d: 6.4,
    wallMat: pbr.adobeWall, roofType: 'thatch', rotY: Math.PI / 2, addCollider: true, lanterns: true,
  });
  group.add(homeAdobeGroup);
  adobeSlots.push({ group: homeAdobeGroup, scale: 1.0 });

  // Act 6 Upgraded Chen Red-Brick Grand House
  const homeBrickGroup = buildFallbackHouse({
    x: LANDMARKS.home.x, z: LANDMARKS.home.z, w: 11.4, h: 4.4, d: 7.6,
    wallMat: pbr.redBrick, roofType: 'tile', rotY: Math.PI / 2, addCollider: false, lanterns: true,
  });
  homeBrickGroup.visible = false;
  group.add(homeBrickGroup);
  brickHouseSlots.push({ group: homeBrickGroup, scale: 1.0 });

  // Old Hunter Uncle Zhang's Notched-Log Cabin (村西老猎户张大爷木刻楞木屋)
  const hunterCabin = buildFallbackHouse({
    x: LANDMARKS.oldHunter.x, z: LANDMARKS.oldHunter.z, w: 7.4, h: 3.2, d: 5.4,
    wallMat: pbr.woodPlank, roofType: 'thatch', rotY: Math.PI / 2, addCollider: true, lanterns: true,
  });
  group.add(hunterCabin);
  logCabinSlots.push({ group: hunterCabin, scale: 1.05 });

  // Mid-Mountain Hunter's Rest Log Cabin beside the mountain switchback road (from mountain-hunting-gpt.png!)
  const midMtnCabin = buildFallbackHouse({
    x: LANDMARKS.midMountainCabin.x, z: LANDMARKS.midMountainCabin.z, w: 7.4, h: 3.2, d: 5.4,
    wallMat: pbr.woodPlank, roofType: 'thatch', rotY: -Math.PI * 0.65, addCollider: true, lanterns: true,
  });
  group.add(midMtnCabin);
  logCabinSlots.push({ group: midMtnCabin, scale: 1.0 });

  // State Supply & Marketing Cooperative (靠山屯国营供销社 — crisp 3D '供 销 社' signboard!)
  const coopHouse = buildFallbackHouse({
    x: LANDMARKS.coop.x, z: LANDMARKS.coop.z, w: 12.2, h: 4.7, d: 7.6,
    wallMat: pbr.redBrick, roofType: 'coopParapet', rotY: -Math.PI / 2, addCollider: true, lanterns: true,
  });
  group.add(coopHouse);
  coopSlots.push({ group: coopHouse, scale: 1.0 });

  // Village PA Loudspeaker Pole beside Coop
  const paPole = new THREE.Group();
  paPole.position.set(22, 0, 82);
  const paShaft = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.18, 9.2, 8), darkWoodMat);
  paShaft.position.y = 4.6;
  paShaft.castShadow = true;
  paPole.add(paShaft);
  const hornMat = new THREE.MeshStandardMaterial({ color: '#b8c0c7', roughness: 0.48, metalness: 0.55 });
  [-0.35, 0.35].forEach((dir) => {
    const horn = new THREE.Mesh(new THREE.ConeGeometry(0.45, 0.85, 10, 1, true), hornMat);
    horn.position.set(dir * 1.1, 8.4, 0);
    horn.rotation.z = dir < 0 ? Math.PI / 2.2 : -Math.PI / 2.2;
    paPole.add(horn);
  });
  group.add(paPole);
  circleColliders.push({ x: 22, z: 82, r: 0.45 });

  // Zhao Laosan's Walled Red-Brick Compound & Logging Yard Gantry Cranes (屯北赵老三红砖大院与伐木场!)
  const zhaoGroup = new THREE.Group();
  zhaoGroup.position.set(LANDMARKS.bullyYard.x + 14, getTerrainHeight(LANDMARKS.bullyYard.x + 14, LANDMARKS.bullyYard.z - 14), LANDMARKS.bullyYard.z - 14);
  zhaoGroup.rotation.y = -Math.PI * 0.15;
  const fbZhao = new THREE.Mesh(new THREE.BoxGeometry(12.6, 4.2, 6.8), pbr.redBrick);
  fbZhao.position.set(0, 2.1, -4.2);
  zhaoGroup.add(fbZhao);
  group.add(zhaoGroup);
  zhaoCompoundSlots.push({ group: zhaoGroup, scale: 1.0 });
  chimneyPositions.push(new THREE.Vector3(LANDMARKS.bullyYard.x + 12, 7.2, LANDMARKS.bullyYard.z - 18));
  boxColliders.push({ minX: LANDMARKS.bullyYard.x + 5, maxX: LANDMARKS.bullyYard.x + 23, minZ: LANDMARKS.bullyYard.z - 22, maxZ: LANDMARKS.bullyYard.z - 13 });

  // Logging Yard A-Frame Timber Gantry Cranes & Giant Pine Log Stacks!
  [
    { x: 108, z: 8, rotY: 0.25 },
    { x: 56, z: -16, rotY: -0.35 },
  ].forEach(({ x, z, rotY }) => {
    const gSlot = new THREE.Group();
    gSlot.position.set(x, getTerrainHeight(x, z), z);
    gSlot.rotation.y = rotY;
    const fbLog = new THREE.Mesh(new THREE.BoxGeometry(6.8, 2.0, 2.8), pbr.pineBark);
    fbLog.position.set(0, 1.0, 4.8);
    gSlot.add(fbLog);
    group.add(gSlot);
    gantrySlots.push({ group: gSlot, scale: 1.0 });
    boxColliders.push({ minX: x - 3.6, maxX: x + 3.6, minZ: z + 2.8, maxZ: z + 6.4 });
  });

  // Neighboring Kaoshan Village Houses flanking the main road (mixing Blender brick_house + adobe_courtyard + log_cabin!)
  const villageHouses: Array<[number, number, number, 'brick' | 'adobe' | 'cabin']> = [
    [-34, 62, Math.PI / 2, 'brick'],
    [-38, 28, Math.PI / 2, 'adobe'],
    [-42, -6, Math.PI / 2, 'brick'],
    [-64, 114, Math.PI / 2, 'adobe'],
    [-42, 126, 0, 'brick'],
    [32, 58, -Math.PI / 2, 'adobe'],
    [34, 24, -Math.PI / 2, 'brick'],
    [66, 62, -Math.PI / 2, 'brick'],
    [72, 116, Math.PI, 'adobe'],
    [104, 62, -Math.PI / 2, 'brick'],
    [22, 124, Math.PI, 'brick'],
    [-76, 36, Math.PI / 2, 'cabin'],
  ];
  villageHouses.forEach(([hx, hz, rot, kind]) => {
    const hMesh = buildFallbackHouse({
      x: hx,
      z: hz,
      w: kind === 'cabin' ? 7.4 : 9.4,
      h: kind === 'brick' ? 4.0 : 3.6,
      d: kind === 'cabin' ? 5.4 : 6.6,
      wallMat: kind === 'brick' ? pbr.redBrick : kind === 'adobe' ? pbr.adobeWall : pbr.woodPlank,
      roofType: kind === 'brick' ? 'tile' : 'thatch',
      rotY: rot,
      addCollider: true,
    });
    group.add(hMesh);
    if (kind === 'brick') {
      brickHouseSlots.push({ group: hMesh, scale: 0.88 });
    } else if (kind === 'adobe') {
      adobeSlots.push({ group: hMesh, scale: 0.84 });
    } else {
      logCabinSlots.push({ group: hMesh, scale: 0.96 });
    }
  });

  // 8. Black-Wind Ridge Forestry Watchtower perched atop rocky snow crag (Upgraded with Blender watchtower.glb!)
  const wtX = LANDMARKS.watchtower.x;
  const wtZ = LANDMARKS.watchtower.z;
  const wtY = getGroundTerrainHeight(wtX, wtZ) - 0.5;
  const watchtower = new THREE.Group();
  watchtower.position.set(wtX, wtY, wtZ);
  watchtower.rotation.y = 0.25;
  const fbTower = new THREE.Mesh(new THREE.BoxGeometry(4.2, 12.5, 4.2), plankMat);
  fbTower.position.y = 6.25;
  const wtBeaconLight = new THREE.PointLight('#ff9842', 28, 32);
  wtBeaconLight.position.set(0, 13.6, 0);
  watchtower.add(fbTower, wtBeaconLight);
  group.add(watchtower);
  watchtowerSlots.push({ group: watchtower, scale: 1.08 });
  boxColliders.push({ minX: wtX - 4.6, maxX: wtX + 4.6, minZ: wtZ - 4.6, maxZ: wtZ + 4.6 });

  // 9. Iconic Ancient Gnarled Century Pine crowning Eastern Ginseng Valley (from mountain-hunting-gpt.png!)
  const apX = LANDMARKS.ginsengPrimary.x + 6;
  const apZ = LANDMARKS.ginsengPrimary.z - 6;
  const apY = getGroundTerrainHeight(apX, apZ) - 0.4;
  const ancientPineGroup = new THREE.Group();
  ancientPineGroup.position.set(apX, apY, apZ);
  ancientPineGroup.rotation.y = -0.4;
  const fbApTrunk = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 1.0, 12, 8), pbr.pineBark);
  fbApTrunk.position.y = 6;
  const apLight = new THREE.PointLight('#ffd86b', 14, 24);
  apLight.position.set(0, 5.5, 2.5);
  ancientPineGroup.add(fbApTrunk, apLight);
  group.add(ancientPineGroup);
  ancientPineSlots.push({ group: ancientPineGroup, scale: 1.25 });
  circleColliders.push({ x: apX, z: apZ, r: 3.4 });

  // 10. Village Square Propaganda Signboard & Warm Snow-Night Campfires
  const signpost = new THREE.Group();
  signpost.position.set(8, 0, 68);
  const sp1 = new THREE.Mesh(new THREE.BoxGeometry(0.24, 4.0, 0.24), plankMat);
  sp1.position.set(-2.0, 2.0, 0);
  const sp2 = sp1.clone();
  sp2.position.x = 2.0;
  const spBoard = new THREE.Mesh(
    new THREE.BoxGeometry(4.8, 1.65, 0.16),
    new THREE.MeshBasicMaterial({ map: textures.makeSign('护林除害 勤劳致富', '北过木桥：白桦猎场与黑风深山 · 东：林铁黑市', '#b2291d') }),
  );
  spBoard.position.set(0, 3.1, 0);
  signpost.add(sp1, sp2, spBoard);
  group.add(signpost);
  circleColliders.push({ x: 8, z: 68, r: 1.6 });

  const buildFirePit = (fx: number, fz: number) => {
    const fy = getTerrainHeight(fx, fz);
    const pit = new THREE.Group();
    pit.position.set(fx, fy, fz);
    const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 1.15, 0.35, 8), stoneMat);
    ring.position.y = 0.18;
    const flame = new THREE.Mesh(new THREE.ConeGeometry(0.48, 1.08, 6), new THREE.MeshBasicMaterial({ color: '#ff8a2b' }));
    flame.position.y = 0.72;
    const core = new THREE.Mesh(new THREE.ConeGeometry(0.24, 0.65, 6), new THREE.MeshBasicMaterial({ color: '#ffe169' }));
    core.position.y = 0.56;
    const light = new THREE.PointLight('#ff9a3c', 20, 18);
    light.position.y = 1.5;
    pit.add(ring, flame, core, light);
    group.add(pit);
  };
  buildFirePit(-21, 100);
  buildFirePit(21, 88);
  buildFirePit(-60, 74);
  buildFirePit(132, 84);
  buildFirePit(LANDMARKS.midMountainCabin.x - 4, LANDMARKS.midMountainCabin.z + 5);

  // 11. Utility Poles with Sagging Power Lines along Village Road to River Bridge
  const poleMat = pbr.darkWood;
  const wireMat = new THREE.LineBasicMaterial({ color: '#2b2a29' });
  const polePoints: Array<[number, number]> = [
    [-11, 140], [-11, 114], [-11, 86], [-12, 54], [-13, 20], [-14, -14], [-15, -44],
  ];
  polePoints.forEach(([px, pz], idx) => {
    const py = getTerrainHeight(px, pz);
    const pole = new THREE.Group();
    pole.position.set(px, py, pz);
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.19, 7.8, 8), poleMat);
    shaft.position.y = 3.9;
    shaft.castShadow = true;
    const cross = new THREE.Mesh(new THREE.BoxGeometry(1.9, 0.14, 0.14), poleMat);
    cross.position.y = 7.2;
    pole.add(shaft, cross);
    group.add(pole);
    circleColliders.push({ x: px, z: pz, r: 0.35 });

    if (idx > 0) {
      const [ppx, ppz] = polePoints[idx - 1];
      const ppy = getTerrainHeight(ppx, ppz);
      [-0.75, 0.75].forEach((ox) => {
        const curve = new THREE.QuadraticBezierCurve3(
          new THREE.Vector3(ppx + ox, ppy + 7.2, ppz),
          new THREE.Vector3((ppx + px) / 2 + ox, (ppy + py) / 2 + 6.2, (ppz + pz) / 2),
          new THREE.Vector3(px + ox, py + 7.2, pz),
        );
        group.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(curve.getPoints(8)), wireMat));
      });
    }
  });

  // 12. Corn-Stalk Haystacks in Southern Fields & Village Yards (from kaoshan-village-gpt.png!)
  const haystackCoords: Array<[number, number, number]> = [
    [-58, 162, 1.05], [-34, 174, 0.95], [24, 166, 1.10], [58, 158, 1.0],
    [82, 178, 0.92], [-78, 152, 1.02], [-50, 96, 0.85], [46, 98, 0.88],
    [48, 52, 0.82], [-54, 48, 0.86], [12, 156, 0.98], [-18, 160, 0.94],
  ];
  haystackCoords.forEach(([hx, hz, s], i) => {
    haystackTransforms.push({
      x: hx,
      y: getGroundTerrainHeight(hx, hz) - 0.05,
      z: hz,
      rotY: i * 1.15,
      scaleX: s,
      scaleY: s,
      scaleZ: s,
    });
    circleColliders.push({ x: hx, z: hz, r: 1.35 * s });
  });

  // 13. Expansive Mountain & Fringe Taiga Forest (Blender Instanced Pines, Birches & Granite Crags!)
  const rand = seeded(198311);
  const fallbackForestGroup = new THREE.Group();
  group.add(fallbackForestGroup);

  const isClearArea = (x: number, z: number): boolean => {
    // Village core & yards
    if (z > 14 && z < 185 && x > -84 && x < 168) return true;
    // Main north-south village road to bridge
    if (Math.abs(x + 8) < 11 && z > -76 && z < 180) return true;
    // Railway track corridor
    if (Math.abs(x - railX) < 15 && z > -86 && z < 210) return true;
    // Winding frozen river channel
    if (Math.abs(z - getRiverCenterZ(x)) < 15.5) return true;
    // Mountain hunting trails & key landmarks
    if (Math.hypot(x - LANDMARKS.bullyYard.x, z - LANDMARKS.bullyYard.z) < 30) return true;
    if (Math.hypot(x - LANDMARKS.midMountainCabin.x, z - LANDMARKS.midMountainCabin.z) < 14) return true;
    if (Math.hypot(x - LANDMARKS.boarKingLair.x, z - LANDMARKS.boarKingLair.z) < 18) return true;
    if (Math.hypot(x - LANDMARKS.watchtower.x, z - LANDMARKS.watchtower.z) < 14) return true;
    if (Math.hypot(x - LANDMARKS.ginsengPrimary.x, z - LANDMARKS.ginsengPrimary.z) < 14) return true;
    if (Math.hypot(x - apX, z - apZ) < 11) return true;
    // Keep central mountain road passable
    if (z < -76 && z > -205) {
      const roadApproxX = -10 - (z + 76) * -0.18;
      if (Math.abs(x - roadApproxX) < 6.5) return true;
    }
    return false;
  };

  // Place tall White Birch grove right along West Village Slope & NW Shallow Mountain Birch Hunting Hills!
  for (let i = 0; i < 620; i++) {
    const tx = (rand() * 2 - 1) * (WORLD_HALF - 14);
    const tz = (rand() * 2 - 1) * (WORLD_HALF - 14);
    if (isClearArea(tx, tz)) continue;

    const ty = getGroundTerrainHeight(tx, tz);
    // Match both GPT paintings: Birches dominate the West village border & NW shallow mountain foothills;
    // Dense snow-laden Red Pines dominate the deep north mountains & east cliffs!
    const inBirchHuntingZone = tz < -68 && tz > -158 && tx < -16;
    const inWestVillageBorder = tx < -80 && tz > -68 && tz < 145;
    const isBirch = (inBirchHuntingZone && rand() > 0.22) || (inWestVillageBorder && rand() > 0.28);
    const scale = 0.82 + rand() * 0.68;
    const rotY = rand() * Math.PI * 2;

    if (isBirch) {
      birchTransforms.push({ x: tx, y: ty - 0.12, z: tz, rotY, scaleX: scale, scaleY: scale * (0.95 + rand() * 0.22), scaleZ: scale });
    } else {
      pineTransforms.push({ x: tx, y: ty - 0.15, z: tz, rotY, scaleX: scale, scaleY: scale * (0.95 + rand() * 0.28), scaleZ: scale });
    }
    circleColliders.push({ x: tx, z: tz, r: 0.56 * scale });

    // Light placeholder mesh until Blender instanced forest loads
    const ph = new THREE.Mesh(
      new THREE.ConeGeometry(isBirch ? 1.4 : 2.1, isBirch ? 7.5 : 9.0, 6),
      isBirch ? pbr.birchCanopy : pbr.pineNeedles,
    );
    ph.position.set(tx, ty + (isBirch ? 3.8 : 4.5), tz);
    ph.scale.setScalar(scale * 0.8);
    fallbackForestGroup.add(ph);
  }

  // Granite Snow Crags along riverbanks, eastern waterfall & mountain slopes
  for (let i = 0; i < 95; i++) {
    const rx = (rand() * 2 - 1) * (WORLD_HALF - 18);
    const rz = (rand() * 2 - 1) * (WORLD_HALF - 18);
    if (isClearArea(rx, rz)) continue;
    const ry = getGroundTerrainHeight(rx, rz);
    const s = 0.72 + rand() * 0.95;
    cragTransforms.push({ x: rx, y: ry - 0.18, z: rz, rotY: rand() * Math.PI * 2, scaleX: s * 1.1, scaleY: s * 0.9, scaleZ: s });
    circleColliders.push({ x: rx, z: rz, r: 1.55 * s });
  }
  // Extra dramatic boulders lining the Eastern Frozen Cascade Stream & Riverbanks
  const riverBankRocks: Array<[number, number, number]> = [
    [-26, -54, 1.1], [14, -52, 1.0], [34, -68, 1.2], [-42, -78, 1.15],
    [56, -86, 1.25], [76, -102, 1.3], [60, -116, 1.2], [86, -126, 1.35],
    [-24, -182, 1.4], [-62, -176, 1.5], [102, -158, 1.45],
  ];
  riverBankRocks.forEach(([rx, rz, s], idx) => {
    cragTransforms.push({ x: rx, y: getGroundTerrainHeight(rx, rz) - 0.25, z: rz, rotY: idx * 0.9, scaleX: s, scaleY: s, scaleZ: s });
    circleColliders.push({ x: rx, z: rz, r: 1.7 * s });
  });

  // 14. Distant Great Khingan Snow-Capped Mountain Ring (Replaced cleanly by Blender mountain_backdrop.glb!)
  const distantMountainsGroup = new THREE.Group();
  const ridgeMat = new THREE.MeshStandardMaterial({ color: '#8f9ba6', roughness: 0.96, metalness: 0.0 });
  for (let i = 0; i < 24; i++) {
    const ang = (i / 24) * Math.PI * 2;
    const dist = WORLD_HALF + 52;
    const peak = new THREE.Mesh(new THREE.ConeGeometry(54, 65, 6), ridgeMat);
    peak.position.set(Math.cos(ang) * dist, 16, Math.sin(ang) * dist);
    distantMountainsGroup.add(peak);
  }
  group.add(distantMountainsGroup);

  return {
    group,
    circleColliders,
    boxColliders,
    homeAdobeGroup,
    homeBrickGroup,
    brickHouseSlots,
    chimneyPositions,
    setHouseUpgraded(upgraded: boolean) {
      homeAdobeGroup.visible = !upgraded;
      homeBrickGroup.visible = upgraded;
    },
    applyBrickHouseGlb(template: THREE.Group) {
      brickHouseSlots.forEach(({ group: slot, scale }) => {
        swapSlotWithGlb(slot, template, scale);
      });
    },
    applyEnvironmentPack(pack: EnvironmentGlbPack) {
      if (pack.brickHouse) {
        brickHouseSlots.forEach(({ group: slot, scale }) => swapSlotWithGlb(slot, pack.brickHouse!, scale));
      }
      if (pack.adobeCourtyard) {
        adobeSlots.forEach(({ group: slot, scale = 1 }) => swapSlotWithGlb(slot, pack.adobeCourtyard!, scale));
      }
      if (pack.coopStore) {
        coopSlots.forEach(({ group: slot, scale = 1 }) => swapSlotWithGlb(slot, pack.coopStore!, scale));
      }
      if (pack.logCabin) {
        logCabinSlots.forEach(({ group: slot, scale = 1 }) => swapSlotWithGlb(slot, pack.logCabin!, scale));
      }
      if (pack.zhaoCompound) {
        zhaoCompoundSlots.forEach(({ group: slot, scale = 1 }) => swapSlotWithGlb(slot, pack.zhaoCompound!, scale));
      }
      if (pack.loggingGantry) {
        gantrySlots.forEach(({ group: slot, scale = 1 }) => swapSlotWithGlb(slot, pack.loggingGantry!, scale));
      }
      if (pack.villageGate) {
        villageGateSlots.forEach(({ group: slot, scale = 1 }) => swapSlotWithGlb(slot, pack.villageGate!, scale));
      }
      if (pack.forestTrain) {
        forestTrainSlots.forEach(({ group: slot, scale = 1 }) => swapSlotWithGlb(slot, pack.forestTrain!, scale));
      }
      if (pack.railwayShed) {
        railwayShedSlots.forEach(({ group: slot, scale = 1 }) => swapSlotWithGlb(slot, pack.railwayShed!, scale));
      }
      if (pack.timberBridge) {
        bridgeSlots.forEach(({ group: slot, scale = 1 }) => swapSlotWithGlb(slot, pack.timberBridge!, scale));
      }
      if (pack.watchtower) {
        watchtowerSlots.forEach(({ group: slot, scale = 1 }) => swapSlotWithGlb(slot, pack.watchtower!, scale));
      }
      if (pack.ancientPine) {
        ancientPineSlots.forEach(({ group: slot, scale = 1 }) => swapSlotWithGlb(slot, pack.ancientPine!, scale));
      }

      // Replace crude cone backdrop with Blender-sculpted alpine mountain range!
      if (pack.mountainBackdrop) {
        distantMountainsGroup.clear();
        const mtn = pack.mountainBackdrop.clone(true);
        mtn.traverse((o) => {
          if ((o as THREE.Mesh).isMesh) {
            o.castShadow = false;
            o.receiveShadow = false;
          }
        });
        distantMountainsGroup.add(mtn);
      }

      // Swap placeholder trees/rocks for GPU-instanced Blender pines, birches, granite crags & haystacks!
      const instancedNature = new THREE.Group();
      let swappedNature = false;
      if (pack.pineTree) {
        buildInstancedMeshesFromGlb(pack.pineTree, pineTransforms, true, true).forEach((m) => instancedNature.add(m));
        swappedNature = true;
      }
      if (pack.birchTree) {
        buildInstancedMeshesFromGlb(pack.birchTree, birchTransforms, true, true).forEach((m) => instancedNature.add(m));
        swappedNature = true;
      }
      if (pack.mountainCrag) {
        buildInstancedMeshesFromGlb(pack.mountainCrag, cragTransforms, true, true).forEach((m) => instancedNature.add(m));
        swappedNature = true;
      }
      if (pack.haystack) {
        buildInstancedMeshesFromGlb(pack.haystack, haystackTransforms, true, true).forEach((m) => instancedNature.add(m));
        swappedNature = true;
      }
      if (swappedNature) {
        fallbackForestGroup.clear();
        fallbackForestGroup.add(instancedNature);
      }
    },
  };
}
