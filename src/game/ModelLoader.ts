import * as THREE from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { AnimalKind, WeaponId } from './types';
import { AnimalRig, DogRig, HunterAnimState, HunterRig, NpcRig, NpcRole, VehicleRig } from './Entities';

const loader = new GLTFLoader();
const templateCache = new Map<string, Promise<THREE.Group | null>>();
const HUNTER_GLB_URL = './assets/models/hunter.glb?v=gta6';
const ENV_VERSION = 'map2';

export interface EnvironmentGlbPack {
  brickHouse: THREE.Group | null;
  adobeCourtyard: THREE.Group | null;
  coopStore: THREE.Group | null;
  logCabin: THREE.Group | null;
  zhaoCompound: THREE.Group | null;
  loggingGantry: THREE.Group | null;
  villageGate: THREE.Group | null;
  forestTrain: THREE.Group | null;
  railwayShed: THREE.Group | null;
  haystack: THREE.Group | null;
  timberBridge: THREE.Group | null;
  watchtower: THREE.Group | null;
  ancientPine: THREE.Group | null;
  pineTree: THREE.Group | null;
  birchTree: THREE.Group | null;
  mountainCrag: THREE.Group | null;
  mountainBackdrop: THREE.Group | null;
}

export interface InstanceTransform {
  x: number;
  y: number;
  z: number;
  rotY: number;
  scaleX: number;
  scaleY: number;
  scaleZ: number;
}

function preparePbrScene(root: THREE.Object3D): void {
  root.traverse((obj) => {
    if ((obj as THREE.Mesh).isMesh) {
      const mesh = obj as THREE.Mesh;
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      if ((mesh as THREE.SkinnedMesh).isSkinnedMesh) {
        mesh.frustumCulled = false;
      }
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      mats.forEach((m) => {
        if ((m as THREE.MeshStandardMaterial).isMeshStandardMaterial) {
          const std = m as THREE.MeshStandardMaterial;
          std.envMapIntensity = 0.85;
          if (std.map) std.map.anisotropy = 4;
          if (std.normalMap) std.normalMap.anisotropy = 4;
          if (std.roughnessMap) std.roughnessMap.anisotropy = 4;
        }
      });
    }
  });
}

function loadRawGltf(url: string): Promise<GLTF | null> {
  return new Promise<GLTF | null>((resolve) => {
    loader.load(
      url,
      (gltf) => {
        preparePbrScene(gltf.scene);
        resolve(gltf);
      },
      undefined,
      (err) => {
        console.warn(`[ModelLoader] Failed to load ${url}, keeping fallback:`, err);
        resolve(null);
      },
    );
  });
}

function loadGlbTemplate(url: string): Promise<THREE.Group | null> {
  const cached = templateCache.get(url);
  if (cached) return cached;

  const p = loadRawGltf(url).then((gltf) => (gltf ? gltf.scene : null));
  templateCache.set(url, p);
  return p;
}

/**
 * Upgrade HunterRig in-place with GTA-proportioned skinned & rigged Blender hunter.glb
 * Drives 6 baked skeletal animations via THREE.AnimationMixer with smooth cross-fades.
 */
export async function upgradeHunterWithGlb(rig: HunterRig, currentWeapon: WeaponId, bagCount: number): Promise<boolean> {
  // Load fresh GLTF instance (never plain-clone a SkinnedMesh) + cache-busting query!
  const gltf = await loadRawGltf(HUNTER_GLB_URL);
  if (!gltf) return false;
  const glb = gltf.scene;

  const gunGroup = glb.getObjectByName('GunGroup') as THREE.Group | undefined;
  const muzzlePoint = glb.getObjectByName('MuzzlePoint') as THREE.Object3D | undefined;
  const barrelSecond = glb.getObjectByName('Barrel_Second') as THREE.Object3D | undefined;
  const barrelMain = glb.getObjectByName('Barrel_Main') as THREE.Object3D | undefined;
  const gunMag56 = glb.getObjectByName('Gun_Mag56') as THREE.Object3D | undefined;
  const basket = glb.getObjectByName('Basket') as THREE.Object3D | undefined;

  // Support both new skinned Armature GLB (with animations) and legacy 4-pivot GLB gracefully
  const hasSkeletalAnims = gltf.animations && gltf.animations.length > 0;
  const legL = glb.getObjectByName('Leg_L') as THREE.Group | undefined;
  const legR = glb.getObjectByName('Leg_R') as THREE.Group | undefined;
  const armL = glb.getObjectByName('Arm_L') as THREE.Group | undefined;
  const armR = glb.getObjectByName('Arm_R') as THREE.Group | undefined;

  if (!gunGroup || !muzzlePoint) return false;
  if (!hasSkeletalAnims && (!legL || !legR || !armL || !armR)) return false;

  const bagLootMeshes: THREE.Mesh[] = [];
  if (basket) {
    const colors = ['#d8dde2', '#8f552b', '#4d311f', '#caa03c'];
    for (let i = 0; i < 4; i++) {
      const bundle = new THREE.Mesh(
        new THREE.DodecahedronGeometry(0.105, 1),
        new THREE.MeshStandardMaterial({ color: colors[i], roughness: 0.88, metalness: 0.02 }),
      );
      bundle.position.set(i % 2 === 0 ? -0.06 : 0.06, 0.22 + Math.floor(i / 2) * 0.11, i % 2 === 0 ? 0.03 : -0.04);
      bundle.castShadow = true;
      bundle.visible = i < bagCount;
      basket.add(bundle);
      bagLootMeshes.push(bundle);
    }
  }

  rig.root.remove(rig.body);
  const newBody = new THREE.Group();
  newBody.add(glb);
  rig.root.add(newBody);

  rig.body = newBody;
  if (legL) rig.leftLeg = legL;
  if (legR) rig.rightLeg = legR;
  if (armL) rig.leftArm = armL;
  if (armR) rig.rightArm = armR;
  rig.gunGroup = gunGroup;
  rig.muzzlePoint = muzzlePoint;

  if (hasSkeletalAnims) {
    const mixer = new THREE.AnimationMixer(glb);
    const clipMap: Partial<Record<HunterAnimState, THREE.AnimationAction>> = {};
    const nameLookup: Record<string, HunterAnimState> = {
      idle: 'idle',
      walk: 'walk',
      run: 'run',
      jump: 'jump',
      crouchidle: 'crouchIdle',
      crouchwalk: 'crouchWalk',
      crouchaim: 'crouchAim',
      aimidle: 'aimIdle',
      aimwalk: 'aimWalk',
      sitdrive: 'sitDrive',
    };

    for (const clip of gltf.animations) {
      const cleanName = clip.name.replace(/\.\d+$/, '').toLowerCase();
      const stateKey = nameLookup[cleanName];
      if (stateKey && !clipMap[stateKey]) {
        const action = mixer.clipAction(clip);
        if (stateKey === 'jump') {
          action.setLoop(THREE.LoopOnce, 1);
          action.clampWhenFinished = true;
        } else {
          action.setLoop(THREE.LoopRepeat, Infinity);
        }
        clipMap[stateKey] = action;
      }
    }

    const spineBone = glb.getObjectByName('Spine1') ?? glb.getObjectByName('Chest');
    let activeState: HunterAnimState = 'idle';
    let activeAction = clipMap.idle ?? Object.values(clipMap)[0];
    if (activeAction) {
      activeAction.reset().play();
      mixer.update(0.001);
    }

    rig.updateLocomotion = (dt: number, state: HunterAnimState, moveSpeed: number, cameraPitch: number) => {
      const nextAction = clipMap[state] ?? clipMap.idle;
      if (nextAction && nextAction !== activeAction) {
        const fade =
          state === 'jump'
            ? 0.08
            : state === 'aimIdle' || state === 'aimWalk' || state === 'crouchAim'
              ? 0.13
              : state === 'run'
                ? 0.15
                : 0.18;
        nextAction.reset();
        nextAction.setEffectiveWeight(1);
        nextAction.play();
        if (activeAction) {
          activeAction.crossFadeTo(nextAction, fade, false);
        }
        activeAction = nextAction;
        activeState = state;
      }

      if (activeAction) {
        if (activeState === 'walk') {
          activeAction.timeScale = THREE.MathUtils.clamp(moveSpeed / 3.8, 0.75, 1.85);
        } else if (activeState === 'run') {
          activeAction.timeScale = THREE.MathUtils.clamp(moveSpeed / 7.2, 0.95, 1.65);
        } else if (activeState === 'crouchWalk') {
          activeAction.timeScale = THREE.MathUtils.clamp(moveSpeed / 2.6, 0.70, 1.45);
        } else if (activeState === 'aimWalk') {
          activeAction.timeScale = THREE.MathUtils.clamp(moveSpeed / 3.4, 0.65, 1.35);
        } else if (activeState === 'jump') {
          activeAction.timeScale = 1.25;
        } else {
          activeAction.timeScale = 1.0;
        }
      }

      mixer.update(dt);

      // Add subtle live upper-torso vertical pitch while aiming up/down hills!
      if (spineBone && (state === 'aimIdle' || state === 'aimWalk' || state === 'crouchAim')) {
        spineBone.rotation.x += THREE.MathUtils.clamp(cameraPitch * 0.42, -0.35, 0.35);
      }
    };
  }

  rig.setWeaponVisual = (id: WeaponId) => {
    if (barrelSecond) barrelSecond.visible = id === 'double';
    if (gunMag56) gunMag56.visible = id === 'rifle56';
    if (barrelMain) barrelMain.scale.set(1, 1, id === 'rifle56' ? 1.15 : 1);
  };
  rig.setBagVisual = (count: number) => {
    bagLootMeshes.forEach((m, idx) => {
      m.visible = idx < count;
    });
  };
  rig.setWeaponVisual(currentWeapon);
  rig.setBagVisual(bagCount);
  return true;
}

/**
 * Upgrade any NPC (wife, clerk, elder, dealer, bully, thug) with its dedicated rebuilt PBR Blender GLB
 */
export async function upgradeNpcWithGlb(rig: NpcRig, role: NpcRole): Promise<boolean> {
  const tpl = await loadGlbTemplate(`./assets/models/npc_${role}.glb`);
  if (!tpl) return false;
  const glb = tpl.clone(true);

  const clonedMats: THREE.MeshStandardMaterial[] = [];
  glb.traverse((obj) => {
    if ((obj as THREE.Mesh).isMesh) {
      const mesh = obj as THREE.Mesh;
      if (Array.isArray(mesh.material)) {
        mesh.material = mesh.material.map((m) => {
          const c = m.clone() as THREE.MeshStandardMaterial;
          clonedMats.push(c);
          return c;
        });
      } else if (mesh.material) {
        const c = mesh.material.clone() as THREE.MeshStandardMaterial;
        mesh.material = c;
        clonedMats.push(c);
      }
    }
  });

  const armL = glb.getObjectByName('Arm_L') as THREE.Group | undefined;
  const armR = glb.getObjectByName('Arm_R') as THREE.Group | undefined;

  rig.root.clear();
  rig.root.scale.setScalar(1);
  rig.root.add(glb);

  if (armL) rig.leftArm = armL;
  if (armR) rig.rightArm = armR;
  if (clonedMats.length > 0) rig.materials = clonedMats;
  return true;
}

/**
 * Upgrade Tractor VehicleRig in-place with rebuilt PBR Blender tractor.glb
 */
export async function upgradeTractorWithGlb(rig: VehicleRig, cargoCount: number): Promise<boolean> {
  const tpl = await loadGlbTemplate('./assets/models/tractor.glb');
  if (!tpl) return false;
  const glb = tpl.clone(true);

  const keepObjects = new Set<THREE.Object3D>([
    rig.exhaustPoint,
    rig.seatPoint,
    ...rig.cargoSlots,
  ]);
  if (rig.headlight) {
    keepObjects.add(rig.headlight);
    if (rig.headlight.target) keepObjects.add(rig.headlight.target);
  }

  rig.root.children.filter((c) => !keepObjects.has(c)).forEach((c) => rig.root.remove(c));
  rig.root.add(glb);

  rig.exhaustPoint.position.set(0.28, 2.24, 1.04);
  rig.seatPoint.position.set(0, 1.12, -0.44);

  const blenderWheels: THREE.Object3D[] = [];
  for (const name of ['Wheel_FL', 'Wheel_FR', 'Wheel_RL', 'Wheel_RR']) {
    const w = glb.getObjectByName(name);
    if (w) blenderWheels.push(w);
  }
  if (blenderWheels.length > 0) rig.wheels = blenderWheels;
  rig.updateCargoVisual(cargoCount);
  return true;
}

/**
 * Upgrade 28-inch Bicycle VehicleRig in-place with rebuilt PBR Blender bicycle.glb
 */
export async function upgradeBicycleWithGlb(rig: VehicleRig, cargoCount: number): Promise<boolean> {
  const tpl = await loadGlbTemplate('./assets/models/bicycle.glb');
  if (!tpl) return false;
  const glb = tpl.clone(true);

  const keepObjects = new Set<THREE.Object3D>([
    rig.exhaustPoint,
    rig.seatPoint,
    ...rig.cargoSlots,
  ]);

  rig.root.children.filter((c) => !keepObjects.has(c)).forEach((c) => rig.root.remove(c));
  rig.root.add(glb);

  rig.seatPoint.position.set(0, 1.08, -0.36);
  rig.cargoSlots.forEach((slot, i) => {
    slot.position.set(0, 0.96 + i * 0.22, -0.66);
  });

  const blenderWheels: THREE.Object3D[] = [];
  for (const name of ['Wheel_F', 'Wheel_R']) {
    const w = glb.getObjectByName(name);
    if (w) blenderWheels.push(w);
  }
  if (blenderWheels.length > 0) rig.wheels = blenderWheels;
  rig.updateCargoVisual(cargoCount);
  return true;
}

/**
 * Upgrade Loyal Dog "Dahei" Rig with rebuilt PBR Blender dog.glb
 */
export async function upgradeDogWithGlb(rig: DogRig): Promise<boolean> {
  const tpl = await loadGlbTemplate('./assets/models/dog.glb');
  if (!tpl) return false;
  const glb = tpl.clone(true);
  glb.scale.setScalar(1.04);

  rig.root.clear();
  rig.root.add(glb);

  const legs: THREE.Object3D[] = [];
  for (const name of ['Leg_FL', 'Leg_FR', 'Leg_RL', 'Leg_RR']) {
    const l = glb.getObjectByName(name);
    if (l) legs.push(l);
  }
  if (legs.length > 0) rig.legs = legs;

  const tail = glb.getObjectByName('Tail');
  if (tail) rig.tail = tail;
  return true;
}

/**
 * Upgrade Wildlife AnimalRig in-place with sculpted PBR Blender animal GLBs (boar / hare / pheasant)
 */
export async function upgradeAnimalWithGlb(rig: AnimalRig, kind: AnimalKind): Promise<boolean> {
  const url =
    kind === 'boar' || kind === 'boarKing'
      ? './assets/models/boar.glb'
      : kind === 'hare'
        ? './assets/models/hare.glb'
        : './assets/models/pheasant.glb';

  const tpl = await loadGlbTemplate(url);
  if (!tpl) return false;

  const glb = tpl.clone(true);
  const mats: THREE.MeshStandardMaterial[] = [];

  const cloneAndTint = (mat: THREE.Material): THREE.MeshStandardMaterial => {
    const cloned = mat.clone() as THREE.MeshStandardMaterial;
    if (kind === 'boarKing' && cloned.name.includes('Boar_Hide')) {
      cloned.color.set('#281816');
    }
    if (kind === 'boarKing' && cloned.name.includes('Boar_Eye')) {
      cloned.emissive.set('#e82818');
      cloned.emissiveIntensity = 1.8;
    }
    mats.push(cloned);
    return cloned;
  };

  glb.traverse((obj) => {
    if ((obj as THREE.Mesh).isMesh) {
      const mesh = obj as THREE.Mesh;
      if (Array.isArray(mesh.material)) {
        mesh.material = mesh.material.map((m) => cloneAndTint(m));
      } else if (mesh.material) {
        mesh.material = cloneAndTint(mesh.material);
      }
    }
  });

  rig.root.clear();
  rig.root.scale.setScalar(1);
  if (kind === 'boarKing') {
    glb.scale.setScalar(1.48);
  } else if (kind === 'boar') {
    glb.scale.setScalar(1.04);
  } else if (kind === 'hare') {
    glb.scale.setScalar(1.12);
  } else {
    glb.scale.setScalar(1.12);
  }
  rig.root.add(glb);

  const legs: THREE.Object3D[] = [];
  for (const name of ['Leg_FL', 'Leg_FR', 'Leg_RL', 'Leg_RR']) {
    const l = glb.getObjectByName(name);
    if (l) legs.push(l);
  }
  rig.legs = legs;
  rig.materials = mats;
  return true;
}

export async function loadBrickHouseGlb(): Promise<THREE.Group | null> {
  return loadGlbTemplate('./assets/models/brick_house.glb');
}

export async function loadEnvironmentGlbPack(): Promise<EnvironmentGlbPack> {
  const env = (file: string) => loadGlbTemplate(`./assets/models/env/${file}?v=${ENV_VERSION}`);
  const [
    brickHouse,
    adobeCourtyard,
    coopStore,
    logCabin,
    zhaoCompound,
    loggingGantry,
    villageGate,
    forestTrain,
    railwayShed,
    haystack,
    timberBridge,
    watchtower,
    ancientPine,
    pineTree,
    birchTree,
    mountainCrag,
    mountainBackdrop,
  ] = await Promise.all([
    loadBrickHouseGlb(),
    env('adobe_courtyard.glb'),
    env('coop_store.glb'),
    env('log_cabin.glb'),
    env('zhao_compound.glb'),
    env('logging_gantry.glb'),
    env('village_gate.glb'),
    env('forest_train.glb'),
    env('railway_shed.glb'),
    env('haystack.glb'),
    env('timber_bridge.glb'),
    env('watchtower.glb'),
    env('ancient_pine.glb'),
    env('pine_tree.glb'),
    env('birch_tree.glb'),
    env('mountain_crag.glb'),
    env('mountain_backdrop.glb'),
  ]);

  return {
    brickHouse,
    adobeCourtyard,
    coopStore,
    logCabin,
    zhaoCompound,
    loggingGantry,
    villageGate,
    forestTrain,
    railwayShed,
    haystack,
    timberBridge,
    watchtower,
    ancientPine,
    pineTree,
    birchTree,
    mountainCrag,
    mountainBackdrop,
  };
}

/**
 * Flatten a Blender GLB template into per-material merged BufferGeometries and build
 * GPU-instanced InstancedMeshes for hundreds of trees/rocks/haystacks in just a few draw calls!
 */
export function buildInstancedMeshesFromGlb(
  template: THREE.Group,
  transforms: InstanceTransform[],
  castShadow = true,
  receiveShadow = true,
): THREE.InstancedMesh[] {
  if (transforms.length === 0) return [];
  template.updateMatrixWorld(true);

  const byMaterial = new Map<THREE.Material, THREE.BufferGeometry[]>();
  template.traverse((obj) => {
    if (!(obj as THREE.Mesh).isMesh) return;
    const mesh = obj as THREE.Mesh;
    const mat = Array.isArray(mesh.material) ? mesh.material[0] : mesh.material;
    if (!mat || !mesh.geometry) return;
    let geo = mesh.geometry.clone();
    geo.applyMatrix4(mesh.matrixWorld);
    if (geo.index) {
      geo = geo.toNonIndexed();
    }
    if (!geo.attributes.normal) {
      geo.computeVertexNormals();
    }
    // Keep only position, normal, uv so mergeGeometries never rejects mismatched optional attributes
    for (const key of Object.keys(geo.attributes)) {
      if (key !== 'position' && key !== 'normal' && key !== 'uv') {
        geo.deleteAttribute(key);
      }
    }
    if (!geo.attributes.uv) {
      const count = geo.attributes.position.count;
      geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(count * 2), 2));
    }
    const bucket = byMaterial.get(mat) ?? [];
    bucket.push(geo);
    byMaterial.set(mat, bucket);
  });

  const dummy = new THREE.Object3D();
  const result: THREE.InstancedMesh[] = [];
  for (const [mat, geos] of byMaterial.entries()) {
    const merged = mergeGeometries(geos, false);
    geos.forEach((g) => g.dispose());
    if (!merged) continue;
    const inst = new THREE.InstancedMesh(merged, mat, transforms.length);
    inst.castShadow = castShadow;
    inst.receiveShadow = receiveShadow;
    for (let i = 0; i < transforms.length; i++) {
      const t = transforms[i];
      dummy.position.set(t.x, t.y, t.z);
      dummy.rotation.set(0, t.rotY, 0);
      dummy.scale.set(t.scaleX, t.scaleY, t.scaleZ);
      dummy.updateMatrix();
      inst.setMatrixAt(i, dummy.matrix);
    }
    inst.instanceMatrix.needsUpdate = true;
    result.push(inst);
  }
  return result;
}
