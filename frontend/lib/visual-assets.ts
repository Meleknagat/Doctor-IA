export const MEDVERSE_VISUAL_ASSETS = {
  auth: {
    src: '/medverse/backgrounds/auth-glass.webp',
    fallback: '/medverse/backgrounds/auth-editorial.svg',
    format: 'webp',
    width: 1147,
    height: 860,
    intent: 'Authentication: translucent blue glass artwork from pic4',
  },
  patient: {
    src: '/medverse/backgrounds/patient-ribbons.webp',
    fallback: '/medverse/backgrounds/patient-editorial.svg',
    format: 'webp',
    width: 1376,
    height: 860,
    intent: 'Patient workspace: light blue flowing glass from pic4',
  },
  doctor: {
    src: '/medverse/backgrounds/doctor-heart.webp',
    fallback: '/medverse/backgrounds/doctor-workspace.svg',
    format: 'webp',
    width: 1541,
    height: 860,
    intent: 'Clinician workspace: digital heart artwork from pic4',
  },
  pharmacy: {
    src: '/medverse/backgrounds/pharmacy-cells.webp',
    fallback: '/medverse/backgrounds/pharmacy-workspace.svg',
    format: 'webp',
    width: 1024,
    height: 1024,
    intent: 'Pharmacy workspace: microscopic cell artwork from pic4',
  },
  assistant: {
    src: '/medverse/backgrounds/assistant-hologram.webp',
    fallback: '/medverse/backgrounds/assistant-hologram.svg',
    format: 'webp',
    width: 640,
    height: 512,
    intent: 'AI assistant: blue glass loop artwork from pic4',
  },
  admin: {
    src: '/medverse/backgrounds/admin-console.svg',
    fallback: null,
    format: 'svg',
    width: 1600,
    height: 900,
    intent: 'Administration: subtle operational data motif',
  },
} as const;

export type WorkspaceScene = keyof typeof MEDVERSE_VISUAL_ASSETS;
