import type { Locale } from './types';

/** Body regions understood by the interview engine (labels mirror backend app/interview/labels.py). */
export const REGIONS: Record<string, [string, string, string]> = {
  head: ['Head', 'Tête', 'الرأس'], face: ['Face', 'Visage', 'الوجه'], eyes: ['Eyes', 'Yeux', 'العينان'], ears: ['Ears', 'Oreilles', 'الأذنان'],
  throat: ['Throat', 'Gorge', 'الحلق'], neck: ['Neck', 'Cou', 'الرقبة'], shoulders: ['Shoulders', 'Épaules', 'الكتفان'],
  chest: ['Chest', 'Poitrine', 'الصدر'], upper_abdomen: ['Upper abdomen', 'Haut du ventre', 'أعلى البطن'], lower_abdomen: ['Lower abdomen', 'Bas du ventre', 'أسفل البطن'],
  pelvis: ['Pelvis', 'Bassin', 'الحوض'], back: ['Back', 'Dos', 'الظهر'], left_arm: ['Left arm', 'Bras gauche', 'الذراع اليسرى'], right_arm: ['Right arm', 'Bras droit', 'الذراع اليمنى'],
  left_leg: ['Left leg', 'Jambe gauche', 'الساق اليسرى'], right_leg: ['Right leg', 'Jambe droite', 'الساق اليمنى'], skin: ['Skin (widespread)', 'Peau (étendu)', 'الجلد (منتشر)'],
};

export const regionLabel = (code: string, l: Locale) => REGIONS[code]?.[l === 'en' ? 0 : l === 'fr' ? 1 : 2] ?? code;
