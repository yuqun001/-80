import * as THREE from 'three';

function makeCanvasTexture(
  width: number,
  height: number,
  draw: (ctx: CanvasRenderingContext2D, w: number, h: number) => void,
  repeatX = 1,
  repeatY = 1,
  pixelated = true,
): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d')!;
  draw(ctx, width, height);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeatX, repeatY);
  if (pixelated) {
    tex.magFilter = THREE.NearestFilter;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
  }
  tex.needsUpdate = true;
  return tex;
}

function seededNoise(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

export interface RetroTexturePack {
  snowGround: THREE.CanvasTexture;
  dirtRoad: THREE.CanvasTexture;
  frozenIce: THREE.CanvasTexture;
  redBrick: THREE.CanvasTexture;
  adobeWall: THREE.CanvasTexture;
  stoneFoundation: THREE.CanvasTexture;
  woodPlank: THREE.CanvasTexture;
  roofTile: THREE.CanvasTexture;
  thatchRoof: THREE.CanvasTexture;
  windowPane: THREE.CanvasTexture;
  coupletBanner: THREE.CanvasTexture;
  fuCharacter: THREE.CanvasTexture;
  birchBark: THREE.CanvasTexture;
  pineBark: THREE.CanvasTexture;
  tractorMetal: THREE.CanvasTexture;
  boarFur: THREE.CanvasTexture;
  quiltedCoat: THREE.CanvasTexture;
  floralCoat: THREE.CanvasTexture;
  blueWorkCoat: THREE.CanvasTexture;
  ushankaFur: THREE.CanvasTexture;
  faceHunter: THREE.CanvasTexture;
  faceWoman: THREE.CanvasTexture;
  faceClerk: THREE.CanvasTexture;
  faceBully: THREE.CanvasTexture;
  makeSign: (title: string, subtitle?: string, bg?: string) => THREE.CanvasTexture;
}

export interface PbrMaterialPack {
  snowGround: THREE.MeshStandardMaterial;
  snowCap: THREE.MeshStandardMaterial;
  dirtRoad: THREE.MeshStandardMaterial;
  frozenIce: THREE.MeshStandardMaterial;
  redBrick: THREE.MeshStandardMaterial;
  adobeWall: THREE.MeshStandardMaterial;
  stone: THREE.MeshStandardMaterial;
  rock: THREE.MeshStandardMaterial;
  woodPlank: THREE.MeshStandardMaterial;
  darkWood: THREE.MeshStandardMaterial;
  pineBark: THREE.MeshStandardMaterial;
  birchBark: THREE.MeshStandardMaterial;
  roofTile: THREE.MeshStandardMaterial;
  thatchRoof: THREE.MeshStandardMaterial;
  weatheredIron: THREE.MeshStandardMaterial;
  pineNeedles: THREE.MeshStandardMaterial;
  birchCanopy: THREE.MeshStandardMaterial;
}

export function createPbrMaterials(retro: RetroTexturePack): PbrMaterialPack {
  const texLoader = new THREE.TextureLoader();

  const loadTex = (path: string, repX: number, repY: number, isColor: boolean): THREE.Texture => {
    const tex = texLoader.load(path);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(repX, repY);
    tex.anisotropy = 4;
    tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    return tex;
  };

  const makeSet = (
    prefix: string,
    repX: number,
    repY: number,
    opts: {
      color?: THREE.ColorRepresentation;
      roughness?: number;
      metalness?: number;
      normalScale?: number;
      envMapIntensity?: number;
    } = {},
  ): THREE.MeshStandardMaterial => {
    const map = loadTex(`./assets/environment/${prefix}_diffuse.jpg`, repX, repY, true);
    const normalMap = loadTex(`./assets/environment/${prefix}_nor_gl.jpg`, repX, repY, false);
    const roughnessMap = loadTex(`./assets/environment/${prefix}_rough.jpg`, repX, repY, false);
    const ns = opts.normalScale ?? 0.85;
    return new THREE.MeshStandardMaterial({
      map,
      normalMap,
      normalScale: new THREE.Vector2(ns, ns),
      roughnessMap,
      roughness: opts.roughness ?? 0.92,
      metalness: opts.metalness ?? 0.0,
      color: opts.color !== undefined ? new THREE.Color(opts.color) : new THREE.Color('#ffffff'),
      envMapIntensity: opts.envMapIntensity ?? 0.65,
    });
  };

  // Smooth linear filtering for retro procedural maps when used in PBR
  [retro.adobeWall, retro.roofTile, retro.thatchRoof, retro.birchBark, retro.frozenIce].forEach((t) => {
    t.magFilter = THREE.LinearFilter;
    t.minFilter = THREE.LinearMipmapLinearFilter;
    t.anisotropy = 4;
    t.needsUpdate = true;
  });

  const snowGround = makeSet('snow_02', 64, 64, {
    color: '#e8eef3',
    roughness: 0.92,
    normalScale: 0.72,
    envMapIntensity: 0.55,
  });

  const snowCap = makeSet('snow_02', 3, 3, {
    color: '#eef3f8',
    roughness: 0.9,
    normalScale: 0.55,
    envMapIntensity: 0.5,
  });

  const dirtRoad = makeSet('brown_mud_02', 1.2, 16, {
    color: '#b8a997',
    roughness: 0.94,
    normalScale: 0.95,
    envMapIntensity: 0.45,
  });

  const frozenIce = new THREE.MeshStandardMaterial({
    map: retro.frozenIce,
    normalMap: loadTex('./assets/environment/rock_boulder_dry_nor_gl.jpg', 10, 3, false),
    normalScale: new THREE.Vector2(0.18, 0.18),
    color: '#9ec4d8',
    roughness: 0.24,
    metalness: 0.08,
    envMapIntensity: 1.15,
  });

  const redBrick = makeSet('red_brick', 2.4, 1.4, {
    color: '#d8c4b8',
    roughness: 0.92,
    normalScale: 1.05,
    envMapIntensity: 0.45,
  });

  const adobeWall = new THREE.MeshStandardMaterial({
    map: retro.adobeWall,
    normalMap: loadTex('./assets/environment/brown_mud_02_nor_gl.jpg', 2, 2, false),
    normalScale: new THREE.Vector2(0.55, 0.55),
    roughness: 0.95,
    metalness: 0.0,
    color: '#cbb89e',
    envMapIntensity: 0.4,
  });

  const stone = makeSet('rock_boulder_dry', 2.5, 0.8, {
    color: '#9a9e9e',
    roughness: 0.94,
    normalScale: 0.95,
    envMapIntensity: 0.45,
  });

  const rock = makeSet('rock_boulder_dry', 1.4, 1.4, {
    color: '#8f9396',
    roughness: 0.92,
    normalScale: 1.1,
    envMapIntensity: 0.48,
  });

  const woodPlank = makeSet('wood_planks_grey', 2, 2, {
    color: '#a3896e',
    roughness: 0.88,
    normalScale: 0.9,
    envMapIntensity: 0.45,
  });

  const darkWood = makeSet('wood_planks_grey', 1.5, 1.5, {
    color: '#6b5542',
    roughness: 0.9,
    normalScale: 0.85,
    envMapIntensity: 0.4,
  });

  const pineBark = makeSet('bark_brown_02', 1.2, 3.2, {
    color: '#b89f8b',
    roughness: 0.95,
    normalScale: 1.15,
    envMapIntensity: 0.35,
  });

  const birchBark = new THREE.MeshStandardMaterial({
    map: retro.birchBark,
    normalMap: loadTex('./assets/environment/bark_brown_02_nor_gl.jpg', 1, 3, false),
    normalScale: new THREE.Vector2(0.45, 0.45),
    roughness: 0.88,
    metalness: 0.0,
    color: '#e3dfd6',
    envMapIntensity: 0.45,
  });

  const roofTile = new THREE.MeshStandardMaterial({
    map: retro.roofTile,
    normalMap: loadTex('./assets/environment/wood_planks_grey_nor_gl.jpg', 3, 2, false),
    normalScale: new THREE.Vector2(0.42, 0.42),
    roughness: 0.86,
    metalness: 0.05,
    color: '#8d969e',
    envMapIntensity: 0.5,
  });

  const thatchRoof = new THREE.MeshStandardMaterial({
    map: retro.thatchRoof,
    normalMap: loadTex('./assets/environment/bark_brown_02_nor_gl.jpg', 2, 2, false),
    normalScale: new THREE.Vector2(0.55, 0.55),
    roughness: 0.96,
    metalness: 0.0,
    color: '#c7baa3',
    envMapIntensity: 0.4,
  });

  const weatheredIron = new THREE.MeshStandardMaterial({
    normalMap: loadTex('./assets/environment/rock_boulder_dry_nor_gl.jpg', 2, 2, false),
    normalScale: new THREE.Vector2(0.3, 0.3),
    color: '#464b4f',
    roughness: 0.58,
    metalness: 0.72,
    envMapIntensity: 0.9,
  });

  const pineNeedles = new THREE.MeshStandardMaterial({
    normalMap: loadTex('./assets/environment/bark_brown_02_nor_gl.jpg', 2, 2, false),
    normalScale: new THREE.Vector2(0.65, 0.65),
    color: '#283d2e',
    roughness: 0.92,
    metalness: 0.0,
    envMapIntensity: 0.35,
  });

  const birchCanopy = new THREE.MeshStandardMaterial({
    normalMap: loadTex('./assets/environment/snow_02_nor_gl.jpg', 2, 2, false),
    normalScale: new THREE.Vector2(0.5, 0.5),
    color: '#b89f68',
    roughness: 0.9,
    metalness: 0.0,
    envMapIntensity: 0.4,
  });

  return {
    snowGround,
    snowCap,
    dirtRoad,
    frozenIce,
    redBrick,
    adobeWall,
    stone,
    rock,
    woodPlank,
    darkWood,
    pineBark,
    birchBark,
    roofTile,
    thatchRoof,
    weatheredIron,
    pineNeedles,
    birchCanopy,
  };
}

export function createRetroTextures(): RetroTexturePack {
  const snowGround = makeCanvasTexture(
    128,
    128,
    (ctx, w, h) => {
      const rand = seededNoise(1983);
      ctx.fillStyle = '#dde6ee';
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 650; i++) {
        const x = Math.floor(rand() * w);
        const y = Math.floor(rand() * h);
        const sz = 2 + Math.floor(rand() * 6);
        const c = rand();
        ctx.fillStyle = c < 0.45 ? '#f1f6fb' : c < 0.8 ? '#c8d6e4' : '#b7c7d8';
        ctx.fillRect(x, y, sz, Math.max(1, sz - 1));
      }
      ctx.fillStyle = 'rgba(255,255,255,0.32)';
      for (let i = 0; i < 20; i++) {
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 20 + Math.floor(rand() * 26), 2);
      }
    },
    34,
    34,
  );

  const dirtRoad = makeCanvasTexture(
    64,
    64,
    (ctx, w, h) => {
      const rand = seededNoise(1984);
      ctx.fillStyle = '#8b755d';
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = '#d6e0ea';
      ctx.fillRect(0, 0, 10, h);
      ctx.fillRect(w - 10, 0, 10, h);
      ctx.fillStyle = '#604e3d';
      ctx.fillRect(14, 0, 11, h);
      ctx.fillRect(w - 25, 0, 11, h);
      for (let i = 0; i < 240; i++) {
        ctx.fillStyle = rand() > 0.5 ? 'rgba(232,240,248,0.45)' : 'rgba(60,46,34,0.45)';
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 3, 2);
      }
    },
    1,
    18,
  );

  const frozenIce = makeCanvasTexture(
    128,
    128,
    (ctx, w, h) => {
      const rand = seededNoise(1985);
      ctx.fillStyle = '#88b6d1';
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 180; i++) {
        ctx.fillStyle = rand() > 0.5 ? 'rgba(224,244,255,0.38)' : 'rgba(68,114,146,0.34)';
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 8 + rand() * 14, 2);
      }
      ctx.strokeStyle = 'rgba(238,249,255,0.68)';
      ctx.lineWidth = 1.5;
      for (let i = 0; i < 12; i++) {
        ctx.beginPath();
        const x = rand() * w;
        const y = rand() * h;
        ctx.moveTo(x, y);
        ctx.lineTo(x + (rand() - 0.5) * 44, y + (rand() - 0.5) * 44);
        ctx.stroke();
      }
    },
    12,
    3,
  );

  const redBrick = makeCanvasTexture(
    128,
    128,
    (ctx, w, h) => {
      const rand = seededNoise(1986);
      ctx.fillStyle = '#b4aa9a';
      ctx.fillRect(0, 0, w, h);
      const bh = 16;
      const bw = 32;
      for (let row = 0; row < h / bh; row++) {
        const offset = (row % 2) * (bw / 2);
        for (let col = -1; col <= w / bw; col++) {
          const shade = Math.floor(rand() * 28) - 14;
          ctx.fillStyle = `rgb(${164 + shade}, ${68 + Math.floor(shade * 0.45)}, ${48 + Math.floor(shade * 0.35)})`;
          ctx.fillRect(col * bw + offset + 2, row * bh + 2, bw - 3, bh - 3);
          ctx.fillStyle = 'rgba(255,220,190,0.08)';
          ctx.fillRect(col * bw + offset + 2, row * bh + 2, bw - 3, 2);
        }
      }
      const grad = ctx.createLinearGradient(0, h - 22, 0, h);
      grad.addColorStop(0, 'rgba(238,244,250,0)');
      grad.addColorStop(1, 'rgba(238,244,250,0.52)');
      ctx.fillStyle = grad;
      ctx.fillRect(0, h - 22, w, 22);
    },
    2,
    2,
  );

  const adobeWall = makeCanvasTexture(
    128,
    128,
    (ctx, w, h) => {
      const rand = seededNoise(1987);
      ctx.fillStyle = '#aa906d';
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 480; i++) {
        ctx.fillStyle = rand() > 0.5 ? '#947a58' : '#bea47e';
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 6, 3);
      }
      // Subtle plastered patches & straw flecks
      ctx.fillStyle = '#d7c296';
      for (let i = 0; i < 85; i++) {
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 5, 1);
      }
      ctx.strokeStyle = 'rgba(72,54,36,0.35)';
      ctx.lineWidth = 1;
      for (let i = 0; i < 8; i++) {
        ctx.beginPath();
        const cx = rand() * w;
        const cy = rand() * h;
        ctx.moveTo(cx, cy);
        ctx.lineTo(cx + (rand() - 0.5) * 18, cy + 12 + rand() * 14);
        ctx.stroke();
      }
    },
    2,
    2,
  );

  const stoneFoundation = makeCanvasTexture(
    128,
    64,
    (ctx, w, h) => {
      const rand = seededNoise(19871);
      ctx.fillStyle = '#53585e';
      ctx.fillRect(0, 0, w, h);
      for (let row = 0; row < 4; row++) {
        let x = (row % 2) * -10;
        while (x < w) {
          const sw = 18 + Math.floor(rand() * 16);
          const shade = Math.floor(rand() * 28) - 14;
          ctx.fillStyle = `rgb(${112 + shade}, ${116 + shade}, ${120 + shade})`;
          ctx.fillRect(x + 2, row * 16 + 2, sw - 3, 13);
          x += sw;
        }
      }
    },
    3,
    1,
  );

  const woodPlank = makeCanvasTexture(
    64,
    64,
    (ctx, w, h) => {
      const rand = seededNoise(1988);
      ctx.fillStyle = '#6f4e32';
      ctx.fillRect(0, 0, w, h);
      for (let y = 0; y < h; y += 16) {
        const s = Math.floor(rand() * 18) - 9;
        ctx.fillStyle = `rgb(${115 + s}, ${80 + s}, ${52 + Math.floor(s * 0.6)})`;
        ctx.fillRect(0, y + 1, w, 14);
        ctx.fillStyle = '#3b2818';
        ctx.fillRect(0, y, w, 1);
      }
      for (let i = 0; i < 90; i++) {
        ctx.fillStyle = 'rgba(40,25,14,0.28)';
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 12, 1);
      }
    },
    2,
    2,
  );

  const roofTile = makeCanvasTexture(
    128,
    128,
    (ctx, w, h) => {
      const rand = seededNoise(19882);
      ctx.fillStyle = '#3d454e';
      ctx.fillRect(0, 0, w, h);
      for (let y = 0; y < h; y += 14) {
        for (let x = 0; x < w; x += 16) {
          const sh = Math.floor(rand() * 14) - 7;
          ctx.fillStyle = `rgb(${74 + sh}, ${82 + sh}, ${92 + sh})`;
          ctx.fillRect(x + 1, y + 1, 14, 12);
          ctx.fillStyle = '#2c3239';
          ctx.fillRect(x, y + 12, 16, 2);
        }
        // Drifted snow strips nestled on roof tiles
        ctx.fillStyle = 'rgba(235, 243, 250, 0.56)';
        ctx.fillRect(0, y + 1, w, 4);
      }
    },
    3,
    2,
  );

  const thatchRoof = makeCanvasTexture(
    128,
    128,
    (ctx, w, h) => {
      const rand = seededNoise(19883);
      ctx.fillStyle = '#7e6a4a';
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 520; i++) {
        ctx.fillStyle = rand() > 0.4 ? '#695539' : '#9b845d';
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 3, 14);
      }
      // Heavy snow blanket on top half
      const g = ctx.createLinearGradient(0, 0, 0, h);
      g.addColorStop(0, 'rgba(238,244,250,0.88)');
      g.addColorStop(0.55, 'rgba(230,238,246,0.58)');
      g.addColorStop(1, 'rgba(230,238,246,0.12)');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);
    },
    2,
    2,
  );

  const windowPane = makeCanvasTexture(
    128,
    96,
    (ctx, w, h) => {
      // Warm interior tungsten/kerosene glow
      const grad = ctx.createRadialGradient(w * 0.5, h * 0.55, 8, w * 0.5, h * 0.5, w * 0.65);
      grad.addColorStop(0, '#ffe89c');
      grad.addColorStop(0.65, '#f2a944');
      grad.addColorStop(1, '#9e5c1f');
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, w, h);

      // Paper-cut red flower accent in corner (东北窗花)
      ctx.fillStyle = 'rgba(196, 42, 32, 0.72)';
      ctx.beginPath();
      ctx.arc(w * 0.25, h * 0.35, 9, 0, Math.PI * 2);
      ctx.fill();
      ctx.beginPath();
      ctx.arc(w * 0.75, h * 0.35, 9, 0, Math.PI * 2);
      ctx.fill();

      // Frosty corners
      ctx.fillStyle = 'rgba(236, 246, 255, 0.42)';
      ctx.fillRect(0, h - 12, w, 12);

      // Classic wooden window mullions
      ctx.strokeStyle = '#472d1b';
      ctx.lineWidth = 8;
      ctx.strokeRect(4, 4, w - 8, h - 8);
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.moveTo(w / 2, 4);
      ctx.lineTo(w / 2, h - 4);
      ctx.moveTo(4, h * 0.45);
      ctx.lineTo(w - 4, h * 0.45);
      ctx.moveTo(w * 0.25, 4);
      ctx.lineTo(w * 0.25, h - 4);
      ctx.moveTo(w * 0.75, 4);
      ctx.lineTo(w * 0.75, h - 4);
      ctx.stroke();
    },
    1,
    1,
    false,
  );

  const coupletBanner = makeCanvasTexture(
    48,
    192,
    (ctx, w, h) => {
      ctx.fillStyle = '#c9241b';
      ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = '#f2cc68';
      ctx.lineWidth = 3;
      ctx.strokeRect(3, 3, w - 6, h - 6);
      ctx.fillStyle = '#ffe58f';
      ctx.font = 'bold 20px "STKaiti", "KaiTi", serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      const chars = ['勤', '劳', '致', '富', '兴', '家', '业'];
      chars.forEach((ch, i) => {
        ctx.fillText(ch, w / 2, 22 + i * 24);
      });
    },
    1,
    1,
    false,
  );

  const fuCharacter = makeCanvasTexture(
    64,
    64,
    (ctx, w, h) => {
      ctx.clearRect(0, 0, w, h);
      ctx.save();
      ctx.translate(w / 2, h / 2);
      ctx.rotate(Math.PI / 4);
      ctx.fillStyle = '#cc231a';
      ctx.fillRect(-20, -20, 40, 40);
      ctx.strokeStyle = '#f5d273';
      ctx.lineWidth = 2;
      ctx.strokeRect(-18, -18, 36, 36);
      ctx.restore();
      ctx.fillStyle = '#ffe58f';
      ctx.font = 'bold 28px "STKaiti", "KaiTi", serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('福', w / 2, h / 2 + 1);
    },
    1,
    1,
    false,
  );

  const birchBark = makeCanvasTexture(
    64,
    64,
    (ctx, w, h) => {
      const rand = seededNoise(1989);
      ctx.fillStyle = '#e7e2d7';
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 55; i++) {
        ctx.fillStyle = rand() > 0.35 ? '#35312c' : '#857b6d';
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 6 + Math.floor(rand() * 14), 2);
      }
    },
    1,
    3,
  );

  const pineBark = makeCanvasTexture(
    64,
    64,
    (ctx, w, h) => {
      const rand = seededNoise(1990);
      ctx.fillStyle = '#4c3424';
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 120; i++) {
        ctx.fillStyle = rand() > 0.5 ? '#362317' : '#634430';
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 3, 10);
      }
    },
    1,
    3,
  );

  const tractorMetal = makeCanvasTexture(
    64,
    64,
    (ctx, w, h) => {
      const rand = seededNoise(1991);
      ctx.fillStyle = '#4a6036';
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 160; i++) {
        const r = rand();
        ctx.fillStyle = r < 0.65 ? '#3c4f2b' : r < 0.85 ? '#667a48' : '#7a4927';
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 4, 3);
      }
      ctx.fillStyle = '#2a331d';
      for (let x = 6; x < w; x += 14) {
        ctx.fillRect(x, 4, 2, 2);
        ctx.fillRect(x, h - 6, 2, 2);
      }
    },
    1,
    1,
  );

  const boarFur = makeCanvasTexture(
    64,
    64,
    (ctx, w, h) => {
      const rand = seededNoise(1992);
      ctx.fillStyle = '#3d281a';
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 300; i++) {
        const r = rand();
        ctx.fillStyle = r < 0.45 ? '#26180f' : r < 0.8 ? '#573b27' : '#79573b';
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 5, 2);
      }
    },
    2,
    2,
  );

  // ===== Character Fabrics & Faces (PS2 Stylized Crispness) =====
  const quiltedCoat = makeCanvasTexture(
    64,
    64,
    (ctx, w, h) => {
      const rand = seededNoise(1993);
      ctx.fillStyle = '#4c6039';
      ctx.fillRect(0, 0, w, h);
      // Quilted diamond/vertical cotton stitching
      ctx.strokeStyle = '#334225';
      ctx.lineWidth = 2;
      for (let x = 8; x < w; x += 12) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, h);
        ctx.stroke();
      }
      for (let y = 10; y < h; y += 16) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
      }
      // Subtle cloth wear & brass buttons down center placket
      for (let i = 0; i < 90; i++) {
        ctx.fillStyle = rand() > 0.5 ? 'rgba(130,152,102,0.18)' : 'rgba(26,34,18,0.22)';
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 3, 3);
      }
      ctx.fillStyle = '#3b4a2b';
      ctx.fillRect(w / 2 - 3, 0, 6, h);
      ctx.fillStyle = '#d4b35f';
      [12, 26, 40, 54].forEach((by) => ctx.fillRect(w / 2 - 1, by, 3, 3));
    },
    1,
    1,
  );

  const floralCoat = makeCanvasTexture(
    64,
    64,
    (ctx, w, h) => {
      const rand = seededNoise(1994);
      // Iconic 1980s Northeastern red floral cotton jacket (东北大花棉袄)
      ctx.fillStyle = '#a62c2b';
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 24; i++) {
        const fx = rand() * w;
        const fy = rand() * h;
        ctx.fillStyle = '#2d6e43';
        ctx.fillRect(fx - 5, fy - 1, 10, 3);
        ctx.fillStyle = rand() > 0.4 ? '#f2798f' : '#f4d36c';
        ctx.beginPath();
        ctx.arc(fx, fy, 4, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#ffeeb0';
        ctx.fillRect(fx - 1, fy - 1, 2, 2);
      }
      ctx.strokeStyle = 'rgba(70,15,15,0.35)';
      ctx.lineWidth = 1;
      for (let y = 12; y < h; y += 16) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
      }
    },
    1,
    1,
  );

  const blueWorkCoat = makeCanvasTexture(
    64,
    64,
    (ctx, w, h) => {
      ctx.fillStyle = '#2d4a68';
      ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = '#1f354c';
      ctx.lineWidth = 2;
      ctx.strokeRect(8, 12, 16, 14);
      ctx.strokeRect(40, 12, 16, 14);
      ctx.strokeRect(8, 38, 18, 16);
      ctx.strokeRect(38, 38, 18, 16);
      ctx.fillStyle = '#1c2f44';
      ctx.fillRect(w / 2 - 2, 0, 4, h);
      ctx.fillStyle = '#c8cfd6';
      [14, 28, 42, 54].forEach((by) => ctx.fillRect(w / 2 - 1, by, 2, 2));
    },
    1,
    1,
  );

  const ushankaFur = makeCanvasTexture(
    64,
    64,
    (ctx, w, h) => {
      const rand = seededNoise(1995);
      ctx.fillStyle = '#4e3522';
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 320; i++) {
        const r = rand();
        ctx.fillStyle = r < 0.4 ? '#362214' : r < 0.78 ? '#694a31' : '#8b6848';
        ctx.fillRect(Math.floor(rand() * w), Math.floor(rand() * h), 3, 2);
      }
    },
    1,
    1,
  );

  const makeFace = (skin: string, browColor: string, style: 'hunter' | 'woman' | 'clerk' | 'bully'): THREE.CanvasTexture =>
    makeCanvasTexture(
      64,
      64,
      (ctx, w, h) => {
        ctx.fillStyle = skin;
        ctx.fillRect(0, 0, w, h);
        // Subtle shading on sides
        ctx.fillStyle = 'rgba(110, 62, 38, 0.16)';
        ctx.fillRect(0, 0, 8, h);
        ctx.fillRect(w - 8, 0, 8, h);
        // Winter rosy cheeks (东北冻红脸颊)
        ctx.fillStyle = style === 'woman' ? 'rgba(218, 92, 92, 0.34)' : 'rgba(196, 94, 72, 0.25)';
        ctx.fillRect(10, 34, 12, 8);
        ctx.fillRect(42, 34, 12, 8);

        // Eyes
        ctx.fillStyle = '#f8f5ef';
        ctx.fillRect(15, 24, 11, 7);
        ctx.fillRect(38, 24, 11, 7);
        ctx.fillStyle = '#1b1613';
        ctx.fillRect(19, 25, 5, 6);
        ctx.fillRect(40, 25, 5, 6);

        // Eyebrows
        ctx.fillStyle = browColor;
        if (style === 'bully') {
          ctx.beginPath();
          ctx.moveTo(13, 18);
          ctx.lineTo(28, 22);
          ctx.lineTo(28, 25);
          ctx.lineTo(13, 22);
          ctx.fill();
          ctx.beginPath();
          ctx.moveTo(51, 18);
          ctx.lineTo(36, 22);
          ctx.lineTo(36, 25);
          ctx.lineTo(51, 22);
          ctx.fill();
        } else {
          ctx.fillRect(14, 19, 13, style === 'woman' ? 2 : 4);
          ctx.fillRect(37, 19, 13, style === 'woman' ? 2 : 4);
        }

        // Nose bridge shadow
        ctx.fillStyle = 'rgba(118, 72, 46, 0.35)';
        ctx.fillRect(30, 28, 4, 11);

        // Mouth / mustache / stubble
        if (style === 'hunter') {
          ctx.fillStyle = 'rgba(42, 30, 22, 0.26)';
          ctx.fillRect(18, 44, 28, 13);
          ctx.fillStyle = '#40261b';
          ctx.fillRect(23, 45, 18, 3);
          ctx.fillStyle = '#6e3b2c';
          ctx.fillRect(25, 49, 14, 3);
        } else if (style === 'clerk') {
          ctx.fillStyle = '#382a20';
          ctx.fillRect(22, 44, 20, 4);
          ctx.fillStyle = '#754132';
          ctx.fillRect(25, 49, 14, 3);
        } else if (style === 'woman') {
          ctx.fillStyle = '#c44b4b';
          ctx.fillRect(25, 47, 14, 4);
        } else {
          ctx.fillStyle = '#361f18';
          ctx.fillRect(22, 46, 20, 5);
        }
      },
      1,
      1,
    );

  const faceHunter = makeFace('#d9a47c', '#241a14', 'hunter');
  const faceWoman = makeFace('#ecc1a2', '#261c16', 'woman');
  const faceClerk = makeFace('#d6a37d', '#2b231d', 'clerk');
  const faceBully = makeFace('#cc926a', '#1d1510', 'bully');

  const makeSign = (title: string, subtitle = '', bg = '#b52e22'): THREE.CanvasTexture =>
    makeCanvasTexture(
      256,
      96,
      (ctx, w, h) => {
        ctx.fillStyle = bg;
        ctx.fillRect(0, 0, w, h);
        ctx.strokeStyle = '#f2d388';
        ctx.lineWidth = 6;
        ctx.strokeRect(5, 5, w - 10, h - 10);
        // Subtle aged enamel highlights
        ctx.fillStyle = 'rgba(255,255,255,0.08)';
        ctx.fillRect(8, 8, w - 16, 18);
        ctx.fillStyle = '#fff5dc';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.font = 'bold 34px "Microsoft YaHei", sans-serif';
        ctx.fillText(title, w / 2, subtitle ? h * 0.42 : h * 0.52);
        if (subtitle) {
          ctx.font = 'bold 16px "Microsoft YaHei", sans-serif';
          ctx.fillStyle = '#f7d98b';
          ctx.fillText(subtitle, w / 2, h * 0.76);
        }
      },
      1,
      1,
      false,
    );

  return {
    snowGround,
    dirtRoad,
    frozenIce,
    redBrick,
    adobeWall,
    stoneFoundation,
    woodPlank,
    roofTile,
    thatchRoof,
    windowPane,
    coupletBanner,
    fuCharacter,
    birchBark,
    pineBark,
    tractorMetal,
    boarFur,
    quiltedCoat,
    floralCoat,
    blueWorkCoat,
    ushankaFur,
    faceHunter,
    faceWoman,
    faceClerk,
    faceBully,
    makeSign,
  };
}
