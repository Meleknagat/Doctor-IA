import { MEDVERSE_VISUAL_ASSETS, type WorkspaceScene } from '@/lib/visual-assets';

const SCENE_OVERLAYS: Record<WorkspaceScene, string> = {
  auth: 'linear-gradient(180deg, rgb(7 27 43 / 0.4), rgb(7 27 43 / 0.68))',
  patient: 'linear-gradient(180deg, rgb(246 248 250 / 0.14), rgb(246 248 250 / 0.32))',
  doctor: 'linear-gradient(180deg, rgb(246 248 250 / 0.18), rgb(246 248 250 / 0.4))',
  pharmacy: 'linear-gradient(180deg, rgb(246 248 250 / 0.12), rgb(246 248 250 / 0.34))',
  assistant: 'linear-gradient(135deg, rgb(7 27 43 / 0.36), rgb(7 27 43 / 0.08))',
  admin: 'linear-gradient(180deg, rgb(246 248 250 / 0.22), rgb(246 248 250 / 0.42))',
};

export function WorkspaceBackdrop({
  scene,
  className,
}: {
  scene: WorkspaceScene;
  className?: string;
}) {
  const asset = MEDVERSE_VISUAL_ASSETS[scene];
  const fallbackImage = asset.fallback ? `, url("${asset.fallback}")` : '';
  const layerPosition = asset.fallback ? 'center, center, center' : 'center, center';
  const layerSize = asset.fallback ? 'cover, cover, cover' : 'cover, cover';

  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none absolute inset-0 z-0 bg-no-repeat ${className ?? ''}`}
      style={{
        backgroundImage: `${SCENE_OVERLAYS[scene]}, url("${asset.src}")${fallbackImage}`,
        backgroundPosition: layerPosition,
        backgroundSize: layerSize,
      }}
    />
  );
}
