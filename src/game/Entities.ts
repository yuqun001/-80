import * as THREE from 'three';
import { AnimalKind, WeaponId } from './types';
import { RetroTexturePack } from './Textures';

export type HunterAnimState =
  | 'idle'
  | 'walk'
  | 'run'
  | 'jump'
  | 'crouchIdle'
  | 'crouchWalk'
  | 'crouchAim'
  | 'aimIdle'
  | 'aimWalk'
  | 'sitDrive';

export interface HunterRig {
  root: THREE.Group;
  body: THREE.Group;
  leftLeg: THREE.Group;
  rightLeg: THREE.Group;
  leftArm: THREE.Group;
  rightArm: THREE.Group;
  gunGroup: THREE.Group;
  muzzlePoint: THREE.Object3D;
  setWeaponVisual: (id: WeaponId) => void;
  setBagVisual: (count: number) => void;
  updateLocomotion?: (dt: number, state: HunterAnimState, moveSpeed: number, cameraPitch: number) => void;
}

export function createHunterMesh(textures: RetroTexturePack): HunterRig {
  const root = new THREE.Group();
  const body = new THREE.Group();
  root.add(body);

  const coatMat = new THREE.MeshLambertMaterial({ map: textures.quiltedCoat });
  const coatPlainMat = new THREE.MeshLambertMaterial({ color: '#455734' });
  const pantsMat = new THREE.MeshLambertMaterial({ color: '#272f38' });
  const gaiterMat = new THREE.MeshLambertMaterial({ color: '#5c5342' });
  const bootMat = new THREE.MeshLambertMaterial({ color: '#261b14' });
  const furMat = new THREE.MeshLambertMaterial({ map: textures.ushankaFur });
  const skinMat = new THREE.MeshLambertMaterial({ color: '#d8a47c' });
  const faceMat = new THREE.MeshLambertMaterial({ map: textures.faceHunter });
  const scarfMat = new THREE.MeshLambertMaterial({ color: '#8f2c24' });
  const beltMat = new THREE.MeshLambertMaterial({ color: '#452814' });
  const brassMat = new THREE.MeshLambertMaterial({ color: '#dfb85c' });
  const satchelMat = new THREE.MeshLambertMaterial({ color: '#8a7351' });
  const gloveMat = new THREE.MeshLambertMaterial({ color: '#382a1e' });

  // Torso: Tapered upper coat + flared winter coat skirt (更有立体身型)
  const chest = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.29, 0.56, 8), coatMat);
  chest.scale.set(1.12, 1, 0.72);
  chest.position.y = 1.28;
  chest.castShadow = true;
  body.add(chest);

  const coatSkirt = new THREE.Mesh(new THREE.CylinderGeometry(0.29, 0.35, 0.32, 8), coatPlainMat);
  coatSkirt.scale.set(1.12, 1, 0.75);
  coatSkirt.position.y = 0.87;
  coatSkirt.castShadow = true;
  body.add(coatSkirt);

  // Broad padded shoulder yoke + fur collar + red wool scarf
  const shoulders = new THREE.Mesh(new THREE.BoxGeometry(0.76, 0.16, 0.36), coatPlainMat);
  shoulders.position.set(0, 1.52, 0);
  shoulders.castShadow = true;
  body.add(shoulders);

  const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.27, 0.12, 8), furMat);
  collar.position.set(0, 1.6, -0.01);
  body.add(collar);

  const scarfWrap = new THREE.Mesh(new THREE.TorusGeometry(0.18, 0.055, 6, 12), scarfMat);
  scarfWrap.rotation.x = Math.PI / 2;
  scarfWrap.position.set(0, 1.64, 0.01);
  body.add(scarfWrap);
  const scarfTail = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.26, 0.04), scarfMat);
  scarfTail.position.set(-0.14, 1.48, 0.23);
  scarfTail.rotation.z = 0.16;
  body.add(scarfTail);

  // Wide leather belt + brass buckle + ammo pouch + cross-body strap
  const belt = new THREE.Mesh(new THREE.CylinderGeometry(0.31, 0.31, 0.1, 8), beltMat);
  belt.scale.set(1.13, 1, 0.77);
  belt.position.y = 1.01;
  body.add(belt);

  const buckle = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.09, 0.05), brassMat);
  buckle.position.set(0, 1.01, 0.24);
  body.add(buckle);

  const pouch = new THREE.Mesh(new THREE.BoxGeometry(0.17, 0.16, 0.13), satchelMat);
  pouch.position.set(0.32, 0.96, 0.14);
  body.add(pouch);

  const strap = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.64, 0.44), beltMat);
  strap.position.set(0, 1.28, 0);
  strap.rotation.z = -0.58;
  body.add(strap);

  // Woven bamboo hunting basket on back (背篓 + 实时显示背负猎物包)
  const basketGroup = new THREE.Group();
  basketGroup.position.set(0, 1.25, -0.34);
  const basketMat = new THREE.MeshLambertMaterial({ map: textures.woodPlank, color: '#cfa974' });
  const basketBody = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.18, 0.52, 8), basketMat);
  basketBody.castShadow = true;
  const basketRim = new THREE.Mesh(new THREE.TorusGeometry(0.24, 0.032, 6, 12), beltMat);
  basketRim.rotation.x = Math.PI / 2;
  basketRim.position.y = 0.26;
  basketGroup.add(basketBody, basketRim);

  const bagLootMeshes: THREE.Mesh[] = [];
  const bagLootColors = ['#d9dee3', '#9d5f2c', '#573620', '#e3b242'];
  for (let i = 0; i < 4; i++) {
    const bundle = new THREE.Mesh(
      new THREE.DodecahedronGeometry(0.13, 0),
      new THREE.MeshLambertMaterial({ color: bagLootColors[i] }),
    );
    bundle.position.set((i % 2 === 0 ? -0.08 : 0.08), 0.28 + Math.floor(i / 2) * 0.14, (i % 2 === 0 ? 0.04 : -0.05));
    bundle.visible = false;
    basketGroup.add(bundle);
    bagLootMeshes.push(bundle);
  }
  body.add(basketGroup);

  // Head with textured face + nose + sculpted dog-fur Ushanka (狗皮雷锋帽 + 红星徽章)
  const headGroup = new THREE.Group();
  headGroup.position.set(0, 1.81, 0.01);
  const headMats = [skinMat, skinMat, furMat, skinMat, faceMat, skinMat];
  const headMesh = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.32, 0.3), headMats);
  headMesh.castShadow = true;
  headGroup.add(headMesh);

  const nose = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.07, 0.06), skinMat);
  nose.position.set(0, -0.01, 0.16);
  headGroup.add(nose);

  const hatCrown = new THREE.Mesh(new THREE.CylinderGeometry(0.21, 0.22, 0.22, 8), furMat);
  hatCrown.position.set(0, 0.16, -0.01);
  hatCrown.castShadow = true;
  headGroup.add(hatCrown);

  const hatFrontFlap = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.18, 0.1), furMat);
  hatFrontFlap.position.set(0, 0.17, 0.17);
  headGroup.add(hatFrontFlap);

  // Iconic vintage brass/red star badge on ushanka front
  const starBadge = new THREE.Mesh(
    new THREE.OctahedronGeometry(0.042, 0),
    new THREE.MeshBasicMaterial({ color: '#d43326' }),
  );
  starBadge.position.set(0, 0.18, 0.23);
  headGroup.add(starBadge);

  [-0.2, 0.2].forEach((ex) => {
    const earFlap = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.28, 0.19), furMat);
    earFlap.position.set(ex, 0.01, -0.01);
    earFlap.rotation.z = ex < 0 ? 0.12 : -0.12;
    headGroup.add(earFlap);
  });
  body.add(headGroup);

  // Articulated Legs (quilted cotton trousers + leg wraps + snow boots)
  const makeLeg = (x: number): THREE.Group => {
    const g = new THREE.Group();
    g.position.set(x, 0.82, 0);
    const thigh = new THREE.Mesh(new THREE.CylinderGeometry(0.125, 0.11, 0.44, 7), pantsMat);
    thigh.position.y = -0.22;
    thigh.castShadow = true;
    const shin = new THREE.Mesh(new THREE.CylinderGeometry(0.105, 0.095, 0.22, 7), gaiterMat);
    shin.position.y = -0.52;
    const bootUpper = new THREE.Mesh(new THREE.BoxGeometry(0.21, 0.2, 0.25), bootMat);
    bootUpper.position.set(0, -0.7, 0.02);
    const bootToe = new THREE.Mesh(new THREE.BoxGeometry(0.21, 0.12, 0.14), bootMat);
    bootToe.position.set(0, -0.74, 0.16);
    bootUpper.castShadow = true;
    g.add(thigh, shin, bootUpper, bootToe);
    body.add(g);
    return g;
  };
  const leftLeg = makeLeg(-0.155);
  const rightLeg = makeLeg(0.155);

  // Articulated Arms (padded sleeves + cuffs + winter mittens/gloves)
  const makeArm = (x: number): THREE.Group => {
    const g = new THREE.Group();
    g.position.set(x, 1.5, 0);
    const shoulderCap = new THREE.Mesh(new THREE.SphereGeometry(0.12, 7, 6), coatPlainMat);
    const sleeve = new THREE.Mesh(new THREE.CylinderGeometry(0.105, 0.09, 0.48, 7), coatMat);
    sleeve.position.y = -0.24;
    sleeve.castShadow = true;
    const cuff = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.08, 7), furMat);
    cuff.position.y = -0.46;
    const hand = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.14, 0.14), gloveMat);
    hand.position.y = -0.55;
    g.add(shoulderCap, sleeve, cuff, hand);
    body.add(g);
    return g;
  };
  const leftArm = makeArm(-0.42);
  const rightArm = makeArm(0.42);

  // Detailed Hunting Shotgun / Type-56 Rifle attached to right arm
  const gunGroup = new THREE.Group();
  gunGroup.position.set(-0.02, -0.47, 0.24);
  rightArm.add(gunGroup);

  const woodMat = new THREE.MeshLambertMaterial({ color: '#6b3b1c' });
  const steelMat = new THREE.MeshLambertMaterial({ color: '#272c32' });
  const stock = new THREE.Mesh(new THREE.BoxGeometry(0.075, 0.14, 0.44), woodMat);
  stock.position.set(0, -0.03, -0.1);
  stock.rotation.x = 0.08;
  const receiver = new THREE.Mesh(new THREE.BoxGeometry(0.085, 0.11, 0.24), steelMat);
  receiver.position.set(0, 0.02, 0.14);
  const forend = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.085, 0.34), woodMat);
  forend.position.set(0, -0.005, 0.38);

  const barrel1 = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.031, 0.88, 7), steelMat);
  barrel1.rotation.x = Math.PI / 2;
  barrel1.position.set(0, 0.04, 0.5);

  const barrel2 = new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.029, 0.88, 7), steelMat);
  barrel2.rotation.x = Math.PI / 2;
  barrel2.position.set(0.056, 0.04, 0.5);
  barrel2.visible = false;

  const frontSight = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.06, 0.03), steelMat);
  frontSight.position.set(0, 0.085, 0.9);

  const mag = new THREE.Mesh(new THREE.BoxGeometry(0.055, 0.2, 0.12), steelMat);
  mag.position.set(0, -0.1, 0.2);
  mag.rotation.x = 0.18;
  mag.visible = false;

  const bayonetLug = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.03, 0.32), brassMat);
  bayonetLug.position.set(0, -0.01, 0.72);
  bayonetLug.visible = false;

  const muzzlePoint = new THREE.Object3D();
  muzzlePoint.position.set(0, 0.04, 0.98);
  gunGroup.add(stock, receiver, forend, barrel1, barrel2, frontSight, mag, bayonetLug, muzzlePoint);

  return {
    root,
    body,
    leftLeg,
    rightLeg,
    leftArm,
    rightArm,
    gunGroup,
    muzzlePoint,
    setWeaponVisual(id: WeaponId) {
      barrel2.visible = id === 'double';
      mag.visible = id === 'rifle56';
      bayonetLug.visible = id === 'rifle56';
      barrel1.scale.set(1, id === 'rifle56' ? 1.18 : 1, 1);
    },
    setBagVisual(count: number) {
      bagLootMeshes.forEach((m, idx) => {
        m.visible = idx < count;
      });
    },
  };
}

export interface DogRig {
  root: THREE.Group;
  legs: THREE.Object3D[];
  tail: THREE.Object3D;
}

export function createDogMesh(): DogRig {
  const root = new THREE.Group();
  const blackFur = new THREE.MeshLambertMaterial({ color: '#1f1c1a' });
  const tanFur = new THREE.MeshLambertMaterial({ color: '#bd8348' });
  const collarMat = new THREE.MeshLambertMaterial({ color: '#c43627' });
  const brassMat = new THREE.MeshBasicMaterial({ color: '#f2c85b' });
  const eyeMat = new THREE.MeshBasicMaterial({ color: '#f5e8cc' });
  const noseMat = new THREE.MeshLambertMaterial({ color: '#111010' });

  // Muscular chest + tapered waist (更有中华猎犬精悍体态)
  const chest = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.42, 0.5), blackFur);
  chest.position.set(0, 0.56, 0.18);
  chest.castShadow = true;
  root.add(chest);

  const belly = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.32, 0.48), blackFur);
  belly.position.set(0, 0.54, -0.22);
  belly.castShadow = true;
  root.add(belly);

  const tanBreast = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.28, 0.22), tanFur);
  tanBreast.position.set(0, 0.47, 0.39);
  root.add(tanBreast);

  // Red leather collar + brass bell
  const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.2, 0.1, 8), collarMat);
  collar.rotation.x = 0.55;
  collar.position.set(0, 0.72, 0.42);
  root.add(collar);
  const bell = new THREE.Mesh(new THREE.SphereGeometry(0.055, 6, 6), brassMat);
  bell.position.set(0, 0.61, 0.51);
  root.add(bell);

  // Sculpted head + snout + black nose + amber/white eyes + alert ears
  const head = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.27, 0.32), blackFur);
  head.position.set(0, 0.84, 0.56);
  head.castShadow = true;
  root.add(head);

  const snout = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.14, 0.24), tanFur);
  snout.position.set(0, 0.77, 0.77);
  root.add(snout);

  const nose = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.06, 0.06), noseMat);
  nose.position.set(0, 0.81, 0.9);
  root.add(nose);

  [-0.085, 0.085].forEach((ex) => {
    const eye = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.04, 0.03), eyeMat);
    eye.position.set(ex, 0.88, 0.72);
    root.add(eye);
    const brow = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.035, 0.04), tanFur);
    brow.position.set(ex, 0.93, 0.71);
    root.add(brow);
    const ear = new THREE.Mesh(new THREE.ConeGeometry(0.065, 0.2, 4), blackFur);
    ear.position.set(ex * 1.15, 1.05, 0.52);
    ear.rotation.z = ex < 0 ? 0.14 : -0.14;
    root.add(ear);
  });

  const legs: THREE.Mesh[] = [];
  const legCoords: Array<[number, number]> = [
    [-0.14, 0.3],
    [0.14, 0.3],
    [-0.13, -0.34],
    [0.13, -0.34],
  ];
  legCoords.forEach(([lx, lz]) => {
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.05, 0.42, 6), tanFur);
    leg.position.set(lx, 0.21, lz);
    leg.castShadow = true;
    root.add(leg);
    legs.push(leg);
  });

  // Curled fluffy tail (大黑蓬松卷尾)
  const tail = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.065, 0.44, 6), blackFur);
  tail.position.set(0, 0.74, -0.54);
  tail.rotation.x = 0.78;
  root.add(tail);

  return { root, legs, tail };
}

export interface VehicleRig {
  root: THREE.Group;
  wheels: THREE.Object3D[];
  exhaustPoint: THREE.Object3D;
  seatPoint: THREE.Object3D;
  headlight?: THREE.SpotLight;
  cargoSlots: THREE.Mesh[];
  updateCargoVisual: (count: number) => void;
}

export function createTractorMesh(textures: RetroTexturePack): VehicleRig {
  const root = new THREE.Group();
  const metalMat = new THREE.MeshLambertMaterial({ map: textures.tractorMetal });
  const rustMat = new THREE.MeshLambertMaterial({ color: '#6b4226' });
  const tireMat = new THREE.MeshLambertMaterial({ color: '#212224' });
  const rimMat = new THREE.MeshLambertMaterial({ color: '#5c6a3f' });
  const woodMat = new THREE.MeshLambertMaterial({ map: textures.woodPlank });
  const lampMat = new THREE.MeshBasicMaterial({ color: '#fff3ba' });

  const engine = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.85, 1.3), metalMat);
  engine.position.set(0, 1.05, 1.35);
  engine.castShadow = true;
  root.add(engine);

  // Red 1980s fuel tank accent on top of tractor hood
  const fuelTank = new THREE.Mesh(
    new THREE.BoxGeometry(0.76, 0.26, 0.62),
    new THREE.MeshLambertMaterial({ color: '#a83326' }),
  );
  fuelTank.position.set(0, 1.56, 1.5);
  fuelTank.castShadow = true;
  root.add(fuelTank);

  const flywheel = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.14, 10), rustMat);
  flywheel.rotation.z = Math.PI / 2;
  flywheel.position.set(0.54, 0.92, 1.25);
  root.add(flywheel);

  const exhaust = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.09, 0.98, 6), rustMat);
  exhaust.position.set(0.28, 1.75, 1.02);
  exhaust.castShadow = true;
  root.add(exhaust);
  const exhaustPoint = new THREE.Object3D();
  exhaustPoint.position.set(0.28, 2.28, 1.02);
  root.add(exhaustPoint);

  const lampHousing = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.18, 8), rustMat);
  lampHousing.rotation.x = Math.PI / 2;
  lampHousing.position.set(0, 1.15, 2.04);
  root.add(lampHousing);
  const lampGlass = new THREE.Mesh(new THREE.CircleGeometry(0.18, 8), lampMat);
  lampGlass.position.set(0, 1.15, 2.14);
  root.add(lampGlass);

  const headlight = new THREE.SpotLight('#ffe4a3', 24, 38, Math.PI / 4.8, 0.45, 1.2);
  headlight.position.set(0, 1.2, 2.1);
  const lightTarget = new THREE.Object3D();
  lightTarget.position.set(0, 0.2, 16);
  root.add(lightTarget);
  headlight.target = lightTarget;
  root.add(headlight);

  const hitch = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.22, 2.2), metalMat);
  hitch.position.set(0, 0.65, 0.25);
  root.add(hitch);

  [-0.36, 0.36].forEach((hx) => {
    const bar = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.08, 1.6), metalMat);
    bar.position.set(hx, 1.38, 0.22);
    bar.rotation.x = -0.35;
    root.add(bar);
  });
  const grip = new THREE.Mesh(new THREE.BoxGeometry(0.84, 0.08, 0.08), tireMat);
  grip.position.set(0, 1.62, -0.48);
  root.add(grip);

  const bedFloor = new THREE.Mesh(new THREE.BoxGeometry(1.72, 0.18, 2.15), woodMat);
  bedFloor.position.set(0, 0.96, -1.25);
  bedFloor.castShadow = true;
  bedFloor.receiveShadow = true;
  root.add(bedFloor);

  const sideL = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.74, 2.15), woodMat);
  sideL.position.set(-0.82, 1.38, -1.25);
  const sideR = sideL.clone();
  sideR.position.x = 0.82;
  const frontWall = new THREE.Mesh(new THREE.BoxGeometry(1.72, 0.74, 0.12), woodMat);
  frontWall.position.set(0, 1.38, -0.22);
  const backWall = new THREE.Mesh(new THREE.BoxGeometry(1.72, 0.56, 0.12), woodMat);
  backWall.position.set(0, 1.28, -2.28);
  root.add(sideL, sideR, frontWall, backWall);

  const seat = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.16, 0.42), woodMat);
  seat.position.set(0, 1.12, -0.45);
  root.add(seat);
  const seatPoint = new THREE.Object3D();
  seatPoint.position.set(0, 1.15, -0.5);
  root.add(seatPoint);

  const wheels: THREE.Object3D[] = [];
  const addWheel = (x: number, y: number, z: number, radius: number, width: number) => {
    const wg = new THREE.Group();
    wg.position.set(x, y, z);
    const tire = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, width, 12), tireMat);
    tire.rotation.z = Math.PI / 2;
    tire.castShadow = true;
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(radius * 0.52, radius * 0.52, width + 0.04, 8), rimMat);
    rim.rotation.z = Math.PI / 2;
    wg.add(tire, rim);
    root.add(wg);
    wheels.push(wg);
  };
  addWheel(-0.74, 0.62, 1.18, 0.62, 0.34);
  addWheel(0.74, 0.62, 1.18, 0.62, 0.34);
  addWheel(-0.84, 0.5, -1.35, 0.5, 0.28);
  addWheel(0.84, 0.5, -1.35, 0.5, 0.28);

  const cargoSlots: THREE.Mesh[] = [];
  const bundleColors = ['#704c2c', '#8a5d36', '#5a3a22', '#9c6e3b', '#664324', '#7d5430', '#4f331d', '#b88635'];
  for (let i = 0; i < 8; i++) {
    const col = i % 2;
    const row = Math.floor(i / 2) % 2;
    const layer = Math.floor(i / 4);
    const bundle = new THREE.Mesh(
      new THREE.BoxGeometry(0.62, 0.34, 0.72),
      new THREE.MeshLambertMaterial({ color: bundleColors[i] }),
    );
    bundle.position.set(col === 0 ? -0.36 : 0.36, 1.24 + layer * 0.34, -0.95 - row * 0.76);
    bundle.castShadow = true;
    bundle.visible = false;
    root.add(bundle);
    cargoSlots.push(bundle);
  }

  return {
    root,
    wheels,
    exhaustPoint,
    seatPoint,
    headlight,
    cargoSlots,
    updateCargoVisual(count: number) {
      cargoSlots.forEach((slot, idx) => {
        slot.visible = idx < count;
      });
    },
  };
}

export function createBicycleMesh(): VehicleRig {
  const root = new THREE.Group();
  const frameMat = new THREE.MeshLambertMaterial({ color: '#1b1d20' });
  const chromeMat = new THREE.MeshLambertMaterial({ color: '#cfd6dc' });
  const tireMat = new THREE.MeshLambertMaterial({ color: '#181818' });
  const leatherMat = new THREE.MeshLambertMaterial({ color: '#5c3419' });

  const wheels: THREE.Object3D[] = [];
  const makeWheel = (z: number) => {
    const wg = new THREE.Group();
    wg.position.set(0, 0.45, z);
    const torus = new THREE.Mesh(new THREE.TorusGeometry(0.42, 0.055, 6, 14), tireMat);
    torus.rotation.y = Math.PI / 2;
    torus.castShadow = true;
    const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.14, 6), chromeMat);
    hub.rotation.z = Math.PI / 2;
    wg.add(torus, hub);
    root.add(wg);
    wheels.push(wg);
  };
  makeWheel(0.75);
  makeWheel(-0.75);

  const topBar = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.06, 1.2), frameMat);
  topBar.position.set(0, 0.96, 0.05);
  const downTube = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.06, 1.15), frameMat);
  downTube.position.set(0, 0.68, 0.15);
  downTube.rotation.x = 0.46;
  const seatPost = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.62, 0.06), frameMat);
  seatPost.position.set(0, 0.78, -0.28);
  const fork = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.78, 0.08), frameMat);
  fork.position.set(0, 0.78, 0.62);
  fork.rotation.x = -0.22;
  const handlebar = new THREE.Mesh(new THREE.BoxGeometry(0.74, 0.06, 0.06), chromeMat);
  handlebar.position.set(0, 1.18, 0.56);
  const saddle = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.1, 0.34), leatherMat);
  saddle.position.set(0, 1.12, -0.3);
  const rack = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.06, 0.62), frameMat);
  rack.position.set(0, 0.92, -0.78);
  root.add(topBar, downTube, seatPost, fork, handlebar, saddle, rack);

  const seatPoint = new THREE.Object3D();
  seatPoint.position.set(0, 1.05, -0.26);
  const exhaustPoint = new THREE.Object3D();
  exhaustPoint.position.set(0, 0.5, -1);
  root.add(seatPoint, exhaustPoint);

  const cargoSlots: THREE.Mesh[] = [];
  for (let i = 0; i < 3; i++) {
    const b = new THREE.Mesh(
      new THREE.BoxGeometry(0.38, 0.24, 0.46),
      new THREE.MeshLambertMaterial({ color: '#865a34' }),
    );
    b.position.set(0, 1.08 + i * 0.22, -0.8);
    b.visible = false;
    root.add(b);
    cargoSlots.push(b);
  }

  return {
    root,
    wheels,
    exhaustPoint,
    seatPoint,
    cargoSlots,
    updateCargoVisual(count: number) {
      cargoSlots.forEach((slot, idx) => {
        slot.visible = idx < count;
      });
    },
  };
}

export interface AnimalRig {
  root: THREE.Group;
  legs: THREE.Object3D[];
  materials: Array<THREE.MeshLambertMaterial | THREE.MeshStandardMaterial>;
}

export function createAnimalMesh(kind: AnimalKind, textures: RetroTexturePack): AnimalRig {
  const root = new THREE.Group();
  const legs: THREE.Mesh[] = [];
  const materials: THREE.MeshLambertMaterial[] = [];

  if (kind === 'boar' || kind === 'boarKing') {
    const scale = kind === 'boarKing' ? 1.55 : 1.05;
    const furMat = new THREE.MeshLambertMaterial({
      map: textures.boarFur,
      color: kind === 'boarKing' ? '#2c1810' : '#ffffff',
    });
    const snoutMat = new THREE.MeshLambertMaterial({ color: '#b57b6c' });
    const tuskMat = new THREE.MeshLambertMaterial({ color: '#f3ebd4' });
    const maneMat = new THREE.MeshLambertMaterial({ color: kind === 'boarKing' ? '#631d14' : '#26170e' });
    materials.push(furMat, snoutMat);

    const torso = new THREE.Mesh(new THREE.BoxGeometry(0.76, 0.68, 1.38), furMat);
    torso.position.y = 0.68;
    torso.castShadow = true;
    root.add(torso);

    const mane = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.22, 1.15), maneMat);
    mane.position.set(0, 1.07, 0.12);
    root.add(mane);

    const head = new THREE.Mesh(new THREE.BoxGeometry(0.52, 0.48, 0.54), furMat);
    head.position.set(0, 0.72, 0.85);
    head.castShadow = true;
    root.add(head);

    const snout = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.17, 0.28, 6), snoutMat);
    snout.rotation.x = Math.PI / 2;
    snout.position.set(0, 0.62, 1.18);
    root.add(snout);

    [-0.18, 0.18].forEach((tx) => {
      const tusk = new THREE.Mesh(new THREE.ConeGeometry(0.055, 0.34, 5), tuskMat);
      tusk.position.set(tx, 0.68, 1.12);
      tusk.rotation.x = -0.35;
      tusk.rotation.z = tx < 0 ? 0.35 : -0.35;
      root.add(tusk);
    });

    [-0.2, 0.2].forEach((ex) => {
      const ear = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.2, 0.08), furMat);
      ear.position.set(ex, 1.02, 0.74);
      root.add(ear);
    });

    const legCoords: Array<[number, number]> = [
      [-0.26, 0.45],
      [0.26, 0.45],
      [-0.26, -0.45],
      [0.26, -0.45],
    ];
    legCoords.forEach(([lx, lz]) => {
      const leg = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.42, 0.18), furMat);
      leg.position.set(lx, 0.21, lz);
      leg.castShadow = true;
      root.add(leg);
      legs.push(leg);
    });

    root.scale.setScalar(scale);
  } else if (kind === 'hare') {
    const bodyMat = new THREE.MeshLambertMaterial({ color: '#e4e8ee' });
    const earMat = new THREE.MeshLambertMaterial({ color: '#c4b8ad' });
    materials.push(bodyMat);

    const torso = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.3, 0.5), bodyMat);
    torso.position.y = 0.26;
    torso.castShadow = true;
    const head = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.22, 0.26), bodyMat);
    head.position.set(0, 0.38, 0.28);
    const tail = new THREE.Mesh(new THREE.SphereGeometry(0.1, 6, 6), bodyMat);
    tail.position.set(0, 0.24, -0.28);
    root.add(torso, head, tail);

    [-0.07, 0.07].forEach((ex) => {
      const ear = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.28, 0.06), earMat);
      ear.position.set(ex, 0.6, 0.24);
      root.add(ear);
    });
  } else {
    const bodyMat = new THREE.MeshLambertMaterial({ color: '#a8642b' });
    const neckMat = new THREE.MeshLambertMaterial({ color: '#21694b' });
    const tailMat = new THREE.MeshLambertMaterial({ color: '#c99342' });
    materials.push(bodyMat, neckMat);

    const torso = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.28, 0.48), bodyMat);
    torso.position.y = 0.34;
    torso.castShadow = true;
    const neck = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.26, 0.18), neckMat);
    neck.position.set(0, 0.54, 0.2);
    const beak = new THREE.Mesh(new THREE.ConeGeometry(0.05, 0.16, 4), tailMat);
    beak.rotation.x = Math.PI / 2;
    beak.position.set(0, 0.56, 0.34);
    const tail = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.08, 0.62), tailMat);
    tail.position.set(0, 0.36, -0.45);
    tail.rotation.x = 0.22;
    root.add(torso, neck, beak, tail);
  }

  return { root, legs, materials };
}

export function createGinsengMesh(): THREE.Group {
  const g = new THREE.Group();
  const stemMat = new THREE.MeshLambertMaterial({ color: '#2d7038' });
  const berryMat = new THREE.MeshBasicMaterial({ color: '#e62e25' });
  const glowMat = new THREE.MeshBasicMaterial({
    color: '#f7ca59',
    transparent: true,
    opacity: 0.48,
    side: THREE.DoubleSide,
  });

  const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.05, 0.55, 5), stemMat);
  stem.position.y = 0.28;
  g.add(stem);

  for (let i = 0; i < 4; i++) {
    const a = (i / 4) * Math.PI * 2;
    const leaf = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.04, 0.12), stemMat);
    leaf.position.set(Math.cos(a) * 0.18, 0.42, Math.sin(a) * 0.18);
    leaf.rotation.y = -a;
    g.add(leaf);
  }

  const berry = new THREE.Mesh(new THREE.SphereGeometry(0.12, 7, 7), berryMat);
  berry.position.y = 0.6;
  g.add(berry);

  const ring = new THREE.Mesh(new THREE.RingGeometry(0.45, 0.65, 16), glowMat);
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.08;
  ring.name = 'ginseng-ring';
  g.add(ring);

  return g;
}

export interface NpcRig {
  root: THREE.Group;
  leftArm: THREE.Group;
  rightArm: THREE.Group;
  materials: Array<THREE.MeshLambertMaterial | THREE.MeshStandardMaterial>;
}

export type NpcRole = 'wife' | 'clerk' | 'elder' | 'dealer' | 'bully' | 'thug';

export function createNpcMesh(textures: RetroTexturePack, role: NpcRole): NpcRig {
  const root = new THREE.Group();
  const isWoman = role === 'wife';
  const isClerk = role === 'clerk';
  const isElder = role === 'elder';
  const isDealer = role === 'dealer';
  const isBully = role === 'bully';
  const hasClub = role === 'bully' || role === 'thug';

  const coatMat = isWoman
    ? new THREE.MeshLambertMaterial({ map: textures.floralCoat })
    : isClerk
      ? new THREE.MeshLambertMaterial({ map: textures.blueWorkCoat })
      : isElder
        ? new THREE.MeshLambertMaterial({ map: textures.quiltedCoat, color: '#9c8b6e' })
        : isDealer
          ? new THREE.MeshLambertMaterial({ color: '#2b2434' })
          : new THREE.MeshLambertMaterial({ color: isBully ? '#3e1e22' : '#3a3834' });

  const pantsMat = new THREE.MeshLambertMaterial({ color: isWoman ? '#2a2634' : '#242930' });
  const bootMat = new THREE.MeshLambertMaterial({ color: '#221811' });
  const skinMat = new THREE.MeshLambertMaterial({ color: isWoman ? '#ecc1a2' : '#d6a27b' });
  const faceTex = isWoman
    ? textures.faceWoman
    : isClerk || isElder
      ? textures.faceClerk
      : textures.faceBully;
  const faceMat = new THREE.MeshLambertMaterial({ map: faceTex });
  const furMat = new THREE.MeshLambertMaterial({ map: textures.ushankaFur });
  const hairMat = new THREE.MeshLambertMaterial({ color: isElder ? '#cfd4d8' : '#1b1715' });
  const scarfMat = new THREE.MeshLambertMaterial({ color: isWoman ? '#f2e8d5' : isDealer ? '#962929' : '#633529' });
  const materials = [coatMat];

  // Realistic 1:7.5 Adult Proportions matching the rebuilt Blender Hunter!
  const torsoTop = isWoman ? 0.21 : 0.26;
  const torsoBot = isWoman ? 0.20 : 0.22;
  const torso = new THREE.Mesh(new THREE.CylinderGeometry(torsoTop, torsoBot, 0.56, 10), coatMat);
  torso.scale.set(1.12, 1, 0.72);
  torso.position.y = 1.24;
  torso.castShadow = true;
  root.add(torso);

  const skirt = new THREE.Mesh(new THREE.CylinderGeometry(torsoBot, torsoBot + 0.06, 0.34, 10), coatMat);
  skirt.scale.set(1.12, 1, 0.76);
  skirt.position.y = 0.84;
  skirt.castShadow = true;
  root.add(skirt);

  // Scarf / fur shawl collar
  if (isWoman || isDealer) {
    const scarf = new THREE.Mesh(new THREE.TorusGeometry(0.145, 0.045, 6, 12), scarfMat);
    scarf.rotation.x = Math.PI / 2;
    scarf.position.y = 1.54;
    root.add(scarf);
  } else if (isBully || isElder) {
    const furCollar = new THREE.Mesh(new THREE.CylinderGeometry(0.19, 0.23, 0.13, 10), furMat);
    furCollar.position.y = 1.54;
    root.add(furCollar);
  }

  // Slender proportional legs & winter boots
  [-0.12, 0.12].forEach((lx) => {
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.088, 0.078, 0.72, 8), pantsMat);
    leg.position.set(lx, 0.48, 0);
    leg.castShadow = true;
    const boot = new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.15, 0.25), bootMat);
    boot.position.set(lx, 0.08, 0.035);
    root.add(leg, boot);
  });

  // Neck + Adult-Scaled Head
  const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.072, 0.11, 8), skinMat);
  neck.position.y = 1.59;
  root.add(neck);

  const headMats = [skinMat, skinMat, hairMat, skinMat, faceMat, hairMat];
  const head = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.25, 0.22), headMats);
  head.position.set(0, 1.75, 0);
  head.castShadow = true;
  root.add(head);

  if (isWoman) {
    const hairTop = new THREE.Mesh(new THREE.BoxGeometry(0.25, 0.10, 0.25), hairMat);
    hairTop.position.set(0, 1.88, -0.01);
    root.add(hairTop);
    [-0.13, 0.13].forEach((bx) => {
      const braid = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.028, 0.40, 6), hairMat);
      braid.position.set(bx, 1.63, -0.05);
      braid.rotation.z = bx < 0 ? 0.12 : -0.12;
      root.add(braid);
    });
  } else if (isClerk || isDealer) {
    const capMat = new THREE.MeshLambertMaterial({ color: isDealer ? '#261f2c' : '#273f59' });
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.145, 0.155, 0.12, 10), capMat);
    cap.position.set(0, 1.91, 0);
    const visor = new THREE.Mesh(new THREE.BoxGeometry(0.20, 0.028, 0.12), capMat);
    visor.position.set(0, 1.86, 0.14);
    root.add(cap, visor);
  } else {
    const hat = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.17, 0.18, 10), furMat);
    hat.position.set(0, 1.92, 0);
    hat.rotation.z = isBully ? 0.12 : 0;
    root.add(hat);
    if (isElder) {
      // White hunter beard for Uncle Zhang!
      const beard = new THREE.Mesh(new THREE.ConeGeometry(0.08, 0.18, 6), hairMat);
      beard.rotation.x = Math.PI;
      beard.position.set(0, 1.60, 0.10);
      root.add(beard);
    }
  }

  // Arms
  const makeNpcArm = (x: number): THREE.Group => {
    const g = new THREE.Group();
    g.position.set(x, 1.46, 0);
    const cap = new THREE.Mesh(new THREE.SphereGeometry(0.088, 8, 6), coatMat);
    const sleeve = new THREE.Mesh(new THREE.CylinderGeometry(0.082, 0.068, 0.48, 8), coatMat);
    sleeve.position.y = -0.24;
    sleeve.castShadow = true;
    const hand = new THREE.Mesh(new THREE.SphereGeometry(0.058, 8, 6), skinMat);
    hand.position.y = -0.52;
    g.add(cap, sleeve, hand);
    root.add(g);
    return g;
  };

  const leftArm = makeNpcArm(isWoman ? -0.27 : -0.32);
  const rightArm = makeNpcArm(isWoman ? 0.27 : 0.32);

  if (hasClub) {
    const club = new THREE.Mesh(
      new THREE.CylinderGeometry(0.036, 0.048, 1.25, 6),
      new THREE.MeshLambertMaterial({ color: '#6b4423' }),
    );
    club.position.set(0, -0.44, 0.38);
    club.rotation.x = Math.PI / 3;
    rightArm.add(club);
  }

  if (isWoman) root.scale.setScalar(0.92);
  else if (isBully) root.scale.set(1.06, 1.04, 1.06);

  return { root, leftArm, rightArm, materials };
}

export function createBeaconMesh(color: number): THREE.Group {
  const g = new THREE.Group();
  const mat = new THREE.MeshBasicMaterial({
    color,
    transparent: true,
    opacity: 0.28,
    side: THREE.DoubleSide,
    depthWrite: false,
  });
  const col = new THREE.Mesh(new THREE.CylinderGeometry(1.05, 1.28, 11, 16, 1, true), mat);
  col.position.y = 5.5;
  const ring = new THREE.Mesh(
    new THREE.RingGeometry(1.18, 1.58, 24),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.78, side: THREE.DoubleSide }),
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.12;
  g.add(col, ring);
  return g;
}
