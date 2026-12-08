import * as THREE from 'three';
import { BoxCollider, InteriorId } from './types';
import { createPbrMaterials, RetroTexturePack } from './Textures';

export interface InteriorSpot {
  id: string;
  x: number;
  z: number;
  radius: number;
}

export interface InteriorRoomDef {
  id: InteriorId;
  title: string;
  group: THREE.Group;
  origin: THREE.Vector3; // World origin of this interior room pocket
  halfW: number;
  halfD: number;
  spawnX: number; // Relative to origin
  spawnZ: number;
  spawnYaw: number;
  doorX: number; // Relative to origin
  doorZ: number;
  colliders: BoxCollider[]; // Relative to origin
  spots: Record<string, InteriorSpot>;
  // Dynamic visual handles
  homeGunOnRack?: THREE.Group;
  xiaohuaFeverCloth?: THREE.Mesh;
  xiaohuaGroup?: THREE.Group;
  homeWallMeshes?: THREE.Mesh[];
  npcAnchor?: THREE.Vector3; // World pos for indoor NPC placement
  npcYaw?: number;
}

export interface InteriorPack {
  root: THREE.Group;
  rooms: Record<InteriorId, InteriorRoomDef>;
  setActive: (id: InteriorId | null) => void;
  setHomeGunTaken: (taken: boolean) => void;
  setXiaohuaCured: (cured: boolean) => void;
  setHomeUpgraded: (upgraded: boolean) => void;
}

/**
 * Builds 4 walkable, atmospheric 1983 Northeastern China 3D interior rooms
 * cleanly isolated below the outdoor world (y = -60) with warm kerosene/stove lighting.
 */
export function buildInteriors(textures: RetroTexturePack): InteriorPack {
  const pbr = createPbrMaterials(textures);
  const root = new THREE.Group();
  root.visible = false;

  const warmWallAdobe = new THREE.MeshStandardMaterial({ color: '#c4ab87', roughness: 0.92 });
  const warmWallWhite = new THREE.MeshStandardMaterial({ color: '#e6dfd1', roughness: 0.86 });
  const brickWainscot = pbr.redBrick;
  const floorWood = pbr.woodPlank;
  const darkWood = pbr.darkWood;
  const stoneMat = pbr.stone;
  const ironMat = pbr.weatheredIron;
  const quiltMat = new THREE.MeshStandardMaterial({ color: '#c23a32', roughness: 0.88 });
  const quiltTrimMat = new THREE.MeshStandardMaterial({ color: '#e8b55d', roughness: 0.85 });
  const skinMat = new THREE.MeshStandardMaterial({ color: '#e3b38d', roughness: 0.65 });
  const hairMat = new THREE.MeshStandardMaterial({ color: '#1b1817', roughness: 0.8 });
  const emberMat = new THREE.MeshBasicMaterial({ color: '#ff7a24' });
  const flameCoreMat = new THREE.MeshBasicMaterial({ color: '#ffe066' });
  const frostWindowMat = new THREE.MeshStandardMaterial({
    color: '#9fb8cc',
    emissive: new THREE.Color('#6b8da8'),
    emissiveIntensity: 0.45,
    roughness: 0.35,
  });
  const glassMat = new THREE.MeshStandardMaterial({
    color: '#cfe2eb',
    transparent: true,
    opacity: 0.38,
    roughness: 0.12,
    metalness: 0.1,
  });
  const brassMat = new THREE.MeshStandardMaterial({ color: '#d4a64a', roughness: 0.35, metalness: 0.8 });
  const clothBlueMat = new THREE.MeshStandardMaterial({ color: '#39526c', roughness: 0.86 });
  const clothGreenMat = new THREE.MeshStandardMaterial({ color: '#455b3c', roughness: 0.86 });
  const whiteClothMat = new THREE.MeshStandardMaterial({ color: '#e8eef2', roughness: 0.78 });

  const buildRoomShell = (
    g: THREE.Group,
    w: number,
    h: number,
    d: number,
    wallMat: THREE.Material,
    floorMat: THREE.Material,
    ceilMat: THREE.Material,
  ): THREE.Mesh[] => {
    const walls: THREE.Mesh[] = [];
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(w, d), floorMat);
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    g.add(floor);

    const ceil = new THREE.Mesh(new THREE.PlaneGeometry(w, d), ceilMat);
    ceil.rotation.x = Math.PI / 2;
    ceil.position.y = h;
    g.add(ceil);

    // Timber ceiling rafters
    for (let rz = -d * 0.36; rz <= d * 0.36; rz += d * 0.24) {
      const beam = new THREE.Mesh(new THREE.BoxGeometry(w - 0.1, 0.18, 0.22), darkWood);
      beam.position.set(0, h - 0.09, rz);
      g.add(beam);
    }

    const addWall = (px: number, py: number, pz: number, bw: number, bh: number, bd: number) => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(bw, bh, bd), wallMat);
      m.position.set(px, py, pz);
      m.receiveShadow = true;
      g.add(m);
      walls.push(m);
    };
    addWall(0, h / 2, -d / 2, w + 0.3, h, 0.24); // North
    addWall(0, h / 2, d / 2, w + 0.3, h, 0.24);  // South (door wall)
    addWall(-w / 2, h / 2, 0, 0.24, h, d + 0.3); // West
    addWall(w / 2, h / 2, 0, 0.24, h, d + 0.3);  // East

    // Exit wooden door centered on south wall (+d/2)
    const doorFrame = new THREE.Mesh(new THREE.BoxGeometry(1.55, 2.32, 0.18), darkWood);
    doorFrame.position.set(0, 1.16, d / 2 - 0.10);
    const doorLeaf = new THREE.Mesh(new THREE.BoxGeometry(1.28, 2.18, 0.10), floorWood);
    doorLeaf.position.set(0, 1.09, d / 2 - 0.15);
    const doorHandle = new THREE.Mesh(new THREE.SphereGeometry(0.06, 8, 8), brassMat);
    doorHandle.position.set(0.45, 1.05, d / 2 - 0.22);
    const matRug = new THREE.Mesh(
      new THREE.BoxGeometry(1.6, 0.04, 0.85),
      new THREE.MeshStandardMaterial({ color: '#7a5234', roughness: 0.95 }),
    );
    matRug.position.set(0, 0.02, d / 2 - 0.72);
    // Warm threshold ring so player immediately recognizes exit door
    const exitGlow = new THREE.Mesh(
      new THREE.RingGeometry(0.52, 0.68, 24),
      new THREE.MeshBasicMaterial({ color: '#f6d265', side: THREE.DoubleSide, transparent: true, opacity: 0.65 }),
    );
    exitGlow.rotation.x = -Math.PI / 2;
    exitGlow.position.set(0, 0.05, d / 2 - 0.82);
    g.add(doorFrame, doorLeaf, doorHandle, matRug, exitGlow);

    // Frosted winter windows on south wall flanking door
    [-w * 0.30, w * 0.30].forEach((wx) => {
      const wf = new THREE.Mesh(new THREE.BoxGeometry(1.65, 1.25, 0.14), darkWood);
      wf.position.set(wx, 1.72, d / 2 - 0.12);
      const wp = new THREE.Mesh(new THREE.PlaneGeometry(1.45, 1.05), frostWindowMat);
      wp.rotation.y = Math.PI;
      wp.position.set(wx, 1.72, d / 2 - 0.20);
      g.add(wf, wp);
    });

    return walls;
  };

  // =========================================================================
  // 1. CHEN FAMILY HOME INTERIOR (陈家屋里：东北大土炕 + 小花 + 土灶 + 枪架)
  // =========================================================================
  const homeOrigin = new THREE.Vector3(0, -60, 0);
  const homeGroup = new THREE.Group();
  homeGroup.position.copy(homeOrigin);
  const homeW = 8.6;
  const homeH = 3.2;
  const homeD = 6.8;
  const homeWalls = buildRoomShell(homeGroup, homeW, homeH, homeD, warmWallAdobe, stoneMat, darkWood);

  // Warm kerosene + stove lighting
  const homeAmbient = new THREE.HemisphereLight('#ffdcb0', '#4d3a2c', 0.95);
  const homeLamp = new THREE.PointLight('#ffaa4c', 18, 13);
  homeLamp.position.set(0.2, 2.3, -0.8);
  const homeStoveLight = new THREE.PointLight('#ff6b26', 10, 7);
  homeStoveLight.position.set(-3.1, 0.95, -0.4);
  homeGroup.add(homeAmbient, homeLamp, homeStoveLight);

  // Traditional Northeastern Heated Brick Kang (北墙大土炕)
  const kangBase = new THREE.Mesh(new THREE.BoxGeometry(5.2, 0.68, 2.15), brickWainscot);
  kangBase.position.set(0.7, 0.34, -2.25);
  const kangMat = new THREE.Mesh(
    new THREE.BoxGeometry(5.1, 0.06, 2.08),
    new THREE.MeshStandardMaterial({ color: '#c8a76a', roughness: 0.90 }),
  );
  kangMat.position.set(0.7, 0.71, -2.25);
  // Folded red floral quilt stack at east end of kang
  const foldedQuilt = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.56, 0.78), quiltMat);
  foldedQuilt.position.set(2.65, 1.02, -2.75);
  const foldedTrim = new THREE.Mesh(new THREE.BoxGeometry(0.98, 0.14, 0.80), quiltTrimMat);
  foldedTrim.position.set(2.65, 1.02, -2.75);
  homeGroup.add(kangBase, kangMat, foldedQuilt, foldedTrim);

  // Daughter Xiaohua resting under floral quilt on the warm kang!
  const xiaohuaGroup = new THREE.Group();
  xiaohuaGroup.position.set(0.9, 0.75, -2.35);
  const childQuilt = new THREE.Mesh(new THREE.BoxGeometry(1.18, 0.28, 0.78), quiltMat);
  childQuilt.position.set(0.15, 0.14, 0);
  const pillow = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.16, 0.48), quiltTrimMat);
  pillow.position.set(-0.55, 0.08, 0);
  const childHead = new THREE.Mesh(new THREE.SphereGeometry(0.16, 12, 12), skinMat);
  childHead.position.set(-0.52, 0.24, 0);
  const childHair = new THREE.Mesh(new THREE.SphereGeometry(0.165, 10, 10), hairMat);
  childHair.position.set(-0.56, 0.26, -0.02);
  // White damp towel on forehead (visible while Xiaohua has a fever!)
  const feverCloth = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.04, 0.18), whiteClothMat);
  feverCloth.position.set(-0.46, 0.38, 0.03);
  xiaohuaGroup.add(childQuilt, pillow, childHead, childHair, feverCloth);
  homeGroup.add(xiaohuaGroup);

  // Low Kang Table + Glowing Kerosene Lamp
  const kangTable = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.34, 0.65), darkWood);
  kangTable.position.set(-0.75, 0.91, -1.95);
  const lampBase = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.11, 0.16, 10), brassMat);
  lampBase.position.set(-0.75, 1.16, -1.95);
  const lampGlass = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.07, 0.22, 10), glassMat);
  lampGlass.position.set(-0.75, 1.35, -1.95);
  const lampFlame = new THREE.Mesh(new THREE.ConeGeometry(0.03, 0.10, 6), flameCoreMat);
  lampFlame.position.set(-0.75, 1.32, -1.95);
  homeGroup.add(kangTable, lampBase, lampGlass, lampFlame);

  // Brick Cooking Stove + Big Cast-Iron Pot + Glowing Hearth (西墙土灶台大铁锅)
  const stoveBody = new THREE.Mesh(new THREE.BoxGeometry(1.55, 0.88, 2.35), brickWainscot);
  stoveBody.position.set(-3.4, 0.44, -0.45);
  const ironPot = new THREE.Mesh(new THREE.CylinderGeometry(0.56, 0.42, 0.22, 14), ironMat);
  ironPot.position.set(-3.35, 0.92, -0.55);
  const potLid = new THREE.Mesh(new THREE.CylinderGeometry(0.54, 0.56, 0.06, 14), floorWood);
  potLid.position.set(-3.35, 1.05, -0.55);
  const hearthGlow = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.30, 0.42), emberMat);
  hearthGlow.position.set(-2.60, 0.30, -0.55);
  const waterVat = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.34, 0.92, 12), stoneMat);
  waterVat.position.set(-3.55, 0.46, 1.45);
  homeGroup.add(stoveBody, ironPot, potLid, hearthGlow, waterVat);

  // Wall Calendar "1983" & Vintage Red Poster on North Wall
  const calSign = new THREE.Mesh(
    new THREE.BoxGeometry(1.35, 0.95, 0.05),
    new THREE.MeshBasicMaterial({ map: textures.makeSign('1983 癸亥年', '腊月 · 勤劳致富', '#a8261e') }),
  );
  calSign.position.set(0.6, 2.15, -3.26);
  homeGroup.add(calSign);

  // East Wall Wooden Gun Rack holding Dashan's Heirloom Single-Barrel Shotgun!
  const rackBoard = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.82, 1.65), darkWood);
  rackBoard.position.set(4.12, 1.45, -0.15);
  const ammoBox = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.28, 0.52), clothGreenMat);
  ammoBox.position.set(3.85, 0.14, -0.15);
  const rackStand = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.72, 1.55), floorWood);
  rackStand.position.set(3.85, 0.36, -0.15);
  const homeGunOnRack = new THREE.Group();
  homeGunOnRack.position.set(4.02, 1.48, -0.15);
  const rStock = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.14, 0.52), darkWood);
  rStock.position.set(0, -0.02, 0.42);
  const rBarrel = new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.028, 0.95, 8), ironMat);
  rBarrel.rotation.x = Math.PI / 2;
  rBarrel.position.set(0, 0.03, -0.22);
  const rHighlight = new THREE.Mesh(
    new THREE.RingGeometry(0.28, 0.38, 18),
    new THREE.MeshBasicMaterial({ color: '#ffd954', side: THREE.DoubleSide, transparent: true, opacity: 0.7 }),
  );
  rHighlight.rotation.y = Math.PI / 2;
  rHighlight.position.set(-0.08, 0, 0);
  homeGunOnRack.add(rStock, rBarrel, rHighlight);
  homeGroup.add(rackBoard, rackStand, ammoBox, homeGunOnRack);

  root.add(homeGroup);

  const homeRoom: InteriorRoomDef = {
    id: 'home',
    title: '室内 · 陈家土坯房（炕头）',
    group: homeGroup,
    origin: homeOrigin,
    halfW: homeW / 2 - 0.65,
    halfD: homeD / 2 - 0.65,
    spawnX: 0,
    spawnZ: 2.1,
    spawnYaw: Math.PI,
    doorX: 0,
    doorZ: 2.6,
    colliders: [
      { minX: -2.0, maxX: 3.5, minZ: -3.4, maxZ: -1.1 }, // Kang bed
      { minX: -4.3, maxX: -2.4, minZ: -1.8, maxZ: 2.0 }, // Stove & water vat
      { minX: 3.4, maxX: 4.3, minZ: -1.0, maxZ: 0.7 },   // Gun rack cabinet
    ],
    spots: {
      wife: { id: 'wife', x: -0.9, z: -0.5, radius: 2.2 },
      gunRack: { id: 'gunRack', x: 3.2, z: -0.15, radius: 2.1 },
      stove: { id: 'stove', x: -2.1, z: -0.45, radius: 2.0 },
    },
    homeGunOnRack,
    xiaohuaFeverCloth: feverCloth,
    xiaohuaGroup,
    homeWallMeshes: homeWalls,
    npcAnchor: new THREE.Vector3(homeOrigin.x - 1.35, homeOrigin.y, homeOrigin.z - 0.75),
    npcYaw: 0.55,
  };

  // =========================================================================
  // 2. STATE SUPPLY & MARKETING COOP INTERIOR (靠山屯国营供销社室内)
  // =========================================================================
  const coopOrigin = new THREE.Vector3(40, -60, 0);
  const coopGroup = new THREE.Group();
  coopGroup.position.copy(coopOrigin);
  const coopW = 10.4;
  const coopH = 3.6;
  const coopD = 7.6;
  buildRoomShell(coopGroup, coopW, coopH, coopD, warmWallWhite, stoneMat, darkWood);

  const coopAmbient = new THREE.HemisphereLight('#fff2dd', '#544a42', 1.05);
  const coopLampL = new THREE.PointLight('#ffdf9e', 20, 15);
  coopLampL.position.set(-2.4, 3.1, 0);
  const coopLampR = new THREE.PointLight('#ffdf9e', 20, 15);
  coopLampR.position.set(2.4, 3.1, 0);
  coopGroup.add(coopAmbient, coopLampL, coopLampR);

  // Red 1983 Slogan Banner on Back Wall
  const coopBanner = new THREE.Mesh(
    new THREE.BoxGeometry(6.8, 0.95, 0.08),
    new THREE.MeshBasicMaterial({ map: textures.makeSign('发展经济 保障供给', '靠山屯国营供销社 · 为人民服务', '#b8241c') }),
  );
  coopBanner.position.set(0, 2.85, -3.66);
  coopGroup.add(coopBanner);

  // Long 1983 Wooden & Glass Shop Counter
  const counterBase = new THREE.Mesh(new THREE.BoxGeometry(7.6, 0.85, 0.92), floorWood);
  counterBase.position.set(0, 0.425, -1.05);
  const counterGlass = new THREE.Mesh(new THREE.BoxGeometry(7.5, 0.34, 0.88), glassMat);
  counterGlass.position.set(0, 1.02, -1.05);
  const counterTop = new THREE.Mesh(new THREE.BoxGeometry(7.7, 0.06, 0.96), darkWood);
  counterTop.position.set(0, 1.21, -1.05);
  // Brass scale & medicine boxes on counter
  const scalePlate = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.26, 0.14, 12), brassMat);
  scalePlate.position.set(-1.8, 1.31, -1.0);
  const medBox = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.22, 0.30), whiteClothMat);
  medBox.position.set(1.3, 1.35, -1.0);
  const medCross = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.04, 0.06), quiltMat);
  medCross.position.set(1.3, 1.47, -1.0);
  coopGroup.add(counterBase, counterGlass, counterTop, scalePlate, medBox, medCross);

  // Tall Stocked Goods Shelves behind counter
  const shelfFrame = new THREE.Mesh(new THREE.BoxGeometry(8.2, 2.35, 0.52), darkWood);
  shelfFrame.position.set(0, 1.18, -3.42);
  coopGroup.add(shelfFrame);
  const goodsMats = [quiltMat, clothBlueMat, clothGreenMat, quiltTrimMat, whiteClothMat];
  for (let row = 0; row < 3; row++) {
    for (let col = 0; col < 10; col++) {
      const gx = -3.4 + col * 0.76;
      const gy = 0.55 + row * 0.68;
      const item = new THREE.Mesh(
        new THREE.BoxGeometry(0.42, 0.34, 0.28),
        goodsMats[(row * 7 + col) % goodsMats.length],
      );
      item.position.set(gx, gy, -3.22);
      coopGroup.add(item);
    }
  }

  // Potbelly Coal Stove warming the store on the west side
  const coalStove = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.42, 1.08, 12), ironMat);
  coalStove.position.set(-4.1, 0.54, 1.1);
  const stovePipe = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 2.5, 8), ironMat);
  stovePipe.position.set(-4.1, 2.3, 1.1);
  const coalGlow = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.16, 0.12), emberMat);
  coalGlow.position.set(-3.72, 0.48, 1.1);
  coopGroup.add(coalStove, stovePipe, coalGlow);

  root.add(coopGroup);

  const coopRoom: InteriorRoomDef = {
    id: 'coop',
    title: '室内 · 靠山屯国营供销社',
    group: coopGroup,
    origin: coopOrigin,
    halfW: coopW / 2 - 0.65,
    halfD: coopD / 2 - 0.65,
    spawnX: 0,
    spawnZ: 2.5,
    spawnYaw: Math.PI,
    doorX: 0,
    doorZ: 3.0,
    colliders: [
      { minX: -4.1, maxX: 4.1, minZ: -3.7, maxZ: -0.45 }, // Counter + behind counter area
      { minX: -4.8, maxX: -3.4, minZ: 0.4, maxZ: 1.8 },   // Coal stove
    ],
    spots: {
      counter: { id: 'counter', x: 0, z: 0.15, radius: 2.8 },
    },
    npcAnchor: new THREE.Vector3(coopOrigin.x, coopOrigin.y, coopOrigin.z - 2.05),
    npcYaw: 0,
  };

  // =========================================================================
  // 3. OLD HUNTER UNCLE ZHANG'S LOG CABIN INTERIOR (老猎户张大爷木屋室内)
  // =========================================================================
  const elderOrigin = new THREE.Vector3(80, -60, 0);
  const elderGroup = new THREE.Group();
  elderGroup.position.copy(elderOrigin);
  const elderW = 7.6;
  const elderH = 3.1;
  const elderD = 6.4;
  buildRoomShell(elderGroup, elderW, elderH, elderD, pbr.pineBark, floorWood, darkWood);

  const elderAmb = new THREE.HemisphereLight('#ffcf96', '#3d2a1c', 0.9);
  const elderFireLight = new THREE.PointLight('#ff8232', 20, 12);
  elderFireLight.position.set(-2.4, 1.35, -2.0);
  elderGroup.add(elderAmb, elderFireLight);

  // Stone Fireplace on NW corner
  const hearth = new THREE.Mesh(new THREE.BoxGeometry(1.75, 2.9, 1.25), stoneMat);
  hearth.position.set(-2.75, 1.45, -2.45);
  const fireLog = new THREE.Mesh(new THREE.ConeGeometry(0.32, 0.62, 7), emberMat);
  fireLog.position.set(-2.75, 0.42, -1.85);
  const fireTip = new THREE.Mesh(new THREE.ConeGeometry(0.16, 0.42, 6), flameCoreMat);
  fireTip.position.set(-2.75, 0.36, -1.83);
  elderGroup.add(hearth, fireLog, fireTip);

  // Wooden Hunter's Table with Tea Kettle & Ammo Tin
  const tableTop = new THREE.Mesh(new THREE.BoxGeometry(1.65, 0.10, 1.05), floorWood);
  tableTop.position.set(0.5, 0.82, -0.7);
  const tableLeg = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.78, 0.72), darkWood);
  tableLeg.position.set(0.5, 0.39, -0.7);
  const kettle = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.18, 0.24, 10), ironMat);
  kettle.position.set(0.25, 0.99, -0.75);
  const elderAmmo = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.20, 0.24), clothGreenMat);
  elderAmmo.position.set(0.85, 0.97, -0.62);
  elderGroup.add(tableTop, tableLeg, kettle, elderAmmo);

  // Hunting Map & Mounted Trophy Sign on North Wall
  const hunterMap = new THREE.Mesh(
    new THREE.BoxGeometry(2.1, 1.25, 0.06),
    new THREE.MeshBasicMaterial({ map: textures.makeSign('北山老林猎图', '西：白桦猎场 · 东：古松老参谷 · 北：黑风岭', '#3b2e1e') }),
  );
  hunterMap.position.set(0.8, 1.88, -3.06);
  // Wooden bunk on east wall
  const bunk = new THREE.Mesh(new THREE.BoxGeometry(1.15, 0.62, 2.2), darkWood);
  bunk.position.set(3.05, 0.31, -1.65);
  const bunkBlanket = new THREE.Mesh(new THREE.BoxGeometry(1.08, 0.18, 2.05), clothBlueMat);
  bunkBlanket.position.set(3.05, 0.70, -1.65);
  elderGroup.add(hunterMap, bunk, bunkBlanket);

  root.add(elderGroup);

  const elderRoom: InteriorRoomDef = {
    id: 'oldHunter',
    title: '室内 · 老猎户张大爷木屋',
    group: elderGroup,
    origin: elderOrigin,
    halfW: elderW / 2 - 0.65,
    halfD: elderD / 2 - 0.65,
    spawnX: 0,
    spawnZ: 2.0,
    spawnYaw: Math.PI,
    doorX: 0,
    doorZ: 2.45,
    colliders: [
      { minX: -3.7, maxX: -1.7, minZ: -3.2, maxZ: -1.5 }, // Fireplace
      { minX: -0.45, maxX: 1.45, minZ: -1.35, maxZ: -0.05 }, // Table
      { minX: 2.35, maxX: 3.75, minZ: -2.85, maxZ: -0.45 }, // Bunk
    ],
    spots: {
      elder: { id: 'elder', x: 0.45, z: 0.35, radius: 2.3 },
      fire: { id: 'fire', x: -2.0, z: -1.1, radius: 2.0 },
    },
    npcAnchor: new THREE.Vector3(elderOrigin.x + 0.55, elderOrigin.y, elderOrigin.z - 1.65),
    npcYaw: 0,
  };

  // =========================================================================
  // 4. MID-MOUNTAIN FORESTRY REST CABIN INTERIOR (半山护林歇脚木屋室内)
  // =========================================================================
  const midOrigin = new THREE.Vector3(120, -60, 0);
  const midGroup = new THREE.Group();
  midGroup.position.copy(midOrigin);
  const midW = 6.8;
  const midH = 3.0;
  const midD = 5.8;
  buildRoomShell(midGroup, midW, midH, midD, pbr.pineBark, floorWood, darkWood);

  const midAmb = new THREE.HemisphereLight('#ffcf96', '#382a20', 0.88);
  const midFireLight = new THREE.PointLight('#ff8430', 18, 11);
  midFireLight.position.set(-1.9, 1.3, -1.5);
  midGroup.add(midAmb, midFireLight);

  const midStove = new THREE.Mesh(new THREE.BoxGeometry(1.1, 1.05, 1.1), brickWainscot);
  midStove.position.set(-2.35, 0.525, -1.85);
  const midPipe = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 1.95, 8), ironMat);
  midPipe.position.set(-2.35, 2.0, -1.85);
  const midEmber = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.24, 0.32), emberMat);
  midEmber.position.set(-1.76, 0.42, -1.85);
  const midMap = new THREE.Mesh(
    new THREE.BoxGeometry(2.2, 1.25, 0.06),
    new THREE.MeshBasicMaterial({ map: textures.makeSign('护林巡山图 · 1983', '东行见古松采参 · 北上瞭望塔除猪王', '#2c4230') }),
  );
  midMap.position.set(0.6, 1.8, -2.76);
  const supplyCrate = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.68, 0.72), floorWood);
  supplyCrate.position.set(2.35, 0.34, -1.75);
  const midBunk = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.58, 2.1), darkWood);
  midBunk.position.set(2.4, 0.29, 0.45);
  midGroup.add(midStove, midPipe, midEmber, midMap, supplyCrate, midBunk);

  root.add(midGroup);

  const midRoom: InteriorRoomDef = {
    id: 'midMountainCabin',
    title: '室内 · 半山护林歇脚木屋',
    group: midGroup,
    origin: midOrigin,
    halfW: midW / 2 - 0.62,
    halfD: midD / 2 - 0.62,
    spawnX: 0,
    spawnZ: 1.75,
    spawnYaw: Math.PI,
    doorX: 0,
    doorZ: 2.15,
    colliders: [
      { minX: -3.0, maxX: -1.6, minZ: -2.5, maxZ: -1.1 }, // Stove
      { minX: 1.75, maxX: 3.1, minZ: -2.25, maxZ: 1.65 }, // Crate + bunk
    ],
    spots: {
      stove: { id: 'stove', x: -1.35, z: -1.25, radius: 2.1 },
      crate: { id: 'crate', x: 1.45, z: -1.55, radius: 2.1 },
      map: { id: 'map', x: 0.5, z: -1.85, radius: 2.2 },
    },
  };

  const rooms: Record<InteriorId, InteriorRoomDef> = {
    home: homeRoom,
    coop: coopRoom,
    oldHunter: elderRoom,
    midMountainCabin: midRoom,
  };

  return {
    root,
    rooms,
    setActive(id: InteriorId | null) {
      root.visible = id !== null;
      (Object.keys(rooms) as InteriorId[]).forEach((k) => {
        rooms[k].group.visible = k === id;
      });
    },
    setHomeGunTaken(taken: boolean) {
      if (homeRoom.homeGunOnRack) {
        homeRoom.homeGunOnRack.visible = !taken;
      }
    },
    setXiaohuaCured(cured: boolean) {
      if (homeRoom.xiaohuaFeverCloth) {
        homeRoom.xiaohuaFeverCloth.visible = !cured;
      }
      if (homeRoom.xiaohuaGroup) {
        // After recovering, Xiaohua sits up slightly happier on the warm kang
        homeRoom.xiaohuaGroup.position.y = cured ? 0.84 : 0.75;
      }
    },
    setHomeUpgraded(upgraded: boolean) {
      homeRoom.title = upgraded ? '室内 · 陈家红砖大瓦房' : '室内 · 陈家土坯房（炕头）';
      const targetMat = upgraded ? warmWallWhite : warmWallAdobe;
      homeRoom.homeWallMeshes?.forEach((m) => {
        m.material = targetMat;
      });
    },
  };
}
