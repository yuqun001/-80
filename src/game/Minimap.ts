import { AnimalEntity, BullyEntity, GinsengSpot, MissionInfo, VehicleState } from './types';
import { getRiverCenterZ, LANDMARKS } from './WorldBuilder';

export interface RadarInput {
  playerX: number;
  playerZ: number;
  cameraYaw: number;
  playerYaw: number;
  dogX: number;
  dogZ: number;
  vehicles: VehicleState[];
  animals: AnimalEntity[];
  bullies: BullyEntity[];
  ginsengSpots: GinsengSpot[];
  mission: MissionInfo;
  memoryActive: boolean;
}

export class MinimapRenderer {
  private ctx: CanvasRenderingContext2D;
  private northEl: HTMLElement | null;
  private size: number;

  constructor(canvas: HTMLCanvasElement, northEl: HTMLElement | null) {
    this.ctx = canvas.getContext('2d')!;
    this.northEl = northEl;
    this.size = canvas.width;
  }

  public render(data: RadarInput): void {
    const ctx = this.ctx;
    const s = this.size;
    const cx = s / 2;
    const cy = s / 2;
    const radius = s / 2 - 4;
    const scale = 0.68; // zoomed out cleanly for the expansive 560m × 560m map

    ctx.clearRect(0, 0, s, s);
    ctx.save();
    ctx.beginPath();
    ctx.arc(cx, cy, radius, 0, Math.PI * 2);
    ctx.clip();

    ctx.fillStyle = '#1b2831';
    ctx.fillRect(0, 0, s, s);

    const toRadar = (wx: number, wz: number): [number, number] => {
      const dx = wx - data.playerX;
      const dz = wz - data.playerZ;
      const cos = Math.cos(data.cameraYaw);
      const sin = Math.sin(data.cameraYaw);
      const rx = dx * cos - dz * sin;
      const rz = dx * sin + dz * cos;
      return [cx + rx * scale, cy + rz * scale];
    };

    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(data.cameraYaw);

    // Village settled basin
    ctx.fillStyle = 'rgba(138, 114, 88, 0.34)';
    ctx.fillRect((-92 - data.playerX) * scale, (36 - data.playerZ) * scale, 194 * scale, 126 * scale);

    // Deep northern pine mountains (across river)
    ctx.fillStyle = 'rgba(30, 82, 50, 0.48)';
    ctx.fillRect((-280 - data.playerX) * scale, (-280 - data.playerZ) * scale, 560 * scale, 206 * scale);

    // NW Mountain Birch Hunting Slopes (across river bridge, left side!)
    ctx.fillStyle = 'rgba(165, 146, 84, 0.28)';
    ctx.fillRect((-210 - data.playerX) * scale, (-156 - data.playerZ) * scale, 185 * scale, 84 * scale);

    // Winding Frozen River
    ctx.strokeStyle = '#5394b8';
    ctx.lineWidth = 15 * scale;
    ctx.beginPath();
    for (let x = -280; x <= 280; x += 20) {
      const z = getRiverCenterZ(x);
      const px = (x - data.playerX) * scale;
      const pz = (z - data.playerZ) * scale;
      if (x === -280) ctx.moveTo(px, pz);
      else ctx.lineTo(px, pz);
    }
    ctx.stroke();

    // Forest Narrow-Gauge Railway (dashed iron line at x = 152)
    ctx.strokeStyle = '#b4bcc4';
    ctx.lineWidth = 2.4;
    ctx.setLineDash([4, 3]);
    ctx.beginPath();
    ctx.moveTo((152 - data.playerX) * scale, (-100 - data.playerZ) * scale);
    ctx.lineTo((152 - data.playerX) * scale, (210 - data.playerZ) * scale);
    ctx.stroke();
    ctx.setLineDash([]);

    // Dirt road arteries
    ctx.strokeStyle = '#917758';
    ctx.lineWidth = 5.5 * scale;
    ctx.beginPath();
    ctx.moveTo((-6 - data.playerX) * scale, (152 - data.playerZ) * scale);
    ctx.lineTo((-10 - data.playerX) * scale, (-64 - data.playerZ) * scale);
    ctx.lineTo((-36 - data.playerX) * scale, (-176 - data.playerZ) * scale);
    ctx.moveTo((-76 - data.playerX) * scale, (78 - data.playerZ) * scale);
    ctx.lineTo((130 - data.playerX) * scale, (80 - data.playerZ) * scale);
    ctx.stroke();

    ctx.restore();

    const drawBlip = (
      wx: number,
      wz: number,
      color: string,
      size: number,
      clampEdge = false,
      shape: 'dot' | 'square' | 'diamond' = 'dot',
    ) => {
      let [x, y] = toRadar(wx, wz);
      const dx = x - cx;
      const dy = y - cy;
      const dist = Math.hypot(dx, dy);
      if (dist > radius - 8) {
        if (!clampEdge) return;
        x = cx + (dx / dist) * (radius - 9);
        y = cy + (dy / dist) * (radius - 9);
      }
      ctx.fillStyle = color;
      ctx.strokeStyle = '#101010';
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      if (shape === 'square') {
        ctx.rect(x - size, y - size, size * 2, size * 2);
      } else if (shape === 'diamond') {
        ctx.moveTo(x, y - size - 1);
        ctx.lineTo(x + size + 1, y);
        ctx.lineTo(x, y + size + 1);
        ctx.lineTo(x - size - 1, y);
        ctx.closePath();
      } else {
        ctx.arc(x, y, size, 0, Math.PI * 2);
      }
      ctx.fill();
      ctx.stroke();
    };

    // Vehicles
    data.vehicles.forEach((v) => {
      if (!v.unlocked) return;
      drawBlip(v.x, v.z, v.kind === 'tractor' ? '#79d66b' : '#7ac2f5', 4.0, true, 'square');
    });

    // Wildlife
    data.animals.forEach((a) => {
      if (a.state === 'collected') return;
      if (a.state === 'downed') {
        drawBlip(a.x, a.z, '#ffd86b', 3.4, false, 'diamond');
        return;
      }
      const isBoss = a.kind === 'boarKing';
      const isBoar = a.kind === 'boar';
      drawBlip(a.x, a.z, isBoss ? '#ff3b2f' : isBoar ? '#f08243' : '#dce6ef', isBoss ? 5.5 : 2.9, isBoss);
    });

    // Bullies
    data.bullies.forEach((b) => {
      if (b.state === 'fled') return;
      drawBlip(b.x, b.z, '#e048b5', 3.8, false, 'dot');
    });

    // Ginseng spots
    data.ginsengSpots.forEach((g) => {
      if (g.collected) return;
      const d = Math.hypot(g.x - data.playerX, g.z - data.playerZ);
      if (data.memoryActive || d < 42) {
        drawBlip(g.x, g.z, '#ffe159', 4.8, data.memoryActive, 'diamond');
      }
    });

    // Dog Dahei
    drawBlip(data.dogX, data.dogZ, '#5fd6ff', 3.4, false, 'dot');

    // Major Landmarks: Home, Coop, Old Hunter, Black Market
    drawBlip(LANDMARKS.home.doorX, LANDMARKS.home.doorZ, '#f0be59', 3.8, false, 'square');
    drawBlip(LANDMARKS.coop.doorX, LANDMARKS.coop.doorZ, '#e84a3c', 4.0, true, 'square');
    drawBlip(LANDMARKS.oldHunter.doorX, LANDMARKS.oldHunter.doorZ, '#90d4a4', 3.6, false, 'square');
    drawBlip(LANDMARKS.blackMarket.doorX, LANDMARKS.blackMarket.doorZ, '#c47dff', 4.0, true, 'square');

    // Active Mission Beacon (clamped gold diamond)
    drawBlip(data.mission.beaconX, data.mission.beaconZ, '#ffeb3b', 5.5, true, 'diamond');

    // Player heading arrow
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(data.cameraYaw - data.playerYaw + Math.PI);
    ctx.fillStyle = '#ffffff';
    ctx.strokeStyle = '#111';
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(0, -7);
    ctx.lineTo(5.5, 6);
    ctx.lineTo(0, 3);
    ctx.lineTo(-5.5, 6);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();

    ctx.strokeStyle = 'rgba(255,255,255,0.12)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(cx, cy, radius * 0.5, 0, Math.PI * 2);
    ctx.stroke();

    ctx.restore();

    if (this.northEl) {
      const nAngle = data.cameraYaw;
      const nr = 45;
      const nx = 50 + Math.sin(nAngle) * nr;
      const ny = 50 - Math.cos(nAngle) * nr;
      this.northEl.style.left = `${nx}%`;
      this.northEl.style.top = `${ny}%`;
      this.northEl.style.transform = 'translate(-50%, -50%)';
    }
  }
}
