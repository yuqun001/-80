import './styles/main.css';
import { GameEngine } from './game/GameEngine';
import { HUDController } from './game/HUDController';

function bootstrap(): void {
  const viewport = document.getElementById('viewport');
  if (!viewport) return;

  try {
    let hud: HUDController | null = null;
    const engine = new GameEngine(viewport, {
      onHudUpdate: (snap) => hud?.update(snap),
      onBanner: (title, sub) => hud?.showBanner(title, sub),
      onSubtitle: (speaker, text, dur) => hud?.showSubtitle(speaker, text, dur),
      onHitMarker: (kill) => hud?.flashHitMarker(kill),
      onWasted: (reason) => hud?.showWasted(reason),
      onVictory: () => {},
    });

    hud = new HUDController(engine);
    const radarCanvas = document.getElementById('radar-canvas') as HTMLCanvasElement | null;
    const radarNorth = document.getElementById('radar-north');
    if (radarCanvas) {
      engine.attachMinimap(radarCanvas, radarNorth);
    }
    engine.emitHud();
  } catch (err) {
    console.error('WebGL bootstrap error:', err);
    viewport.innerHTML = `
      <div style="padding:32px;text-align:center;color:#f4efe6;font-family:sans-serif;">
        <h2>无法初始化 3D WebGL 画面</h2>
        <p style="color:#c2b9a7;">请确认当前浏览器或显卡驱动支持 WebGL 后刷新页面。</p>
      </div>
    `;
  }
}

bootstrap();
