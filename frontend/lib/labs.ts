import type { Locale } from './types';

/** Localised analyte names, keyed by the backend's lab code. English comes from the API. */
const L: Record<string, [fr: string, ar: string]> = {
  HGB: ['Hémoglobine', 'الهيموغلوبين'], WBC: ['Globules blancs', 'الكريات البيضاء'], PLT: ['Plaquettes', 'الصفائح الدموية'],
  RBC: ['Globules rouges', 'الكريات الحمراء'], GLU: ['Glycémie à jeun', 'السكر في الدم (صائم)'], HBA1C: ['HbA1c', 'الهيموغلوبين السكري HbA1c'],
  CREAT: ['Créatinine', 'الكرياتينين'], UREA: ['Urée', 'اليوريا'], CHOL: ['Cholestérol total', 'الكوليسترول الكلي'],
  HDL: ['Cholestérol HDL', 'كوليسترول HDL'], LDL: ['Cholestérol LDL', 'كوليسترول LDL'], TG: ['Triglycérides', 'الدهون الثلاثية'],
  TSH: ['TSH', 'TSH'], ALT: ['ALAT (SGPT)', 'ALT (SGPT)'], AST: ['ASAT (SGOT)', 'AST (SGOT)'], CRP: ['Protéine C réactive', 'البروتين المتفاعل C'],
  NA: ['Sodium', 'الصوديوم'], K: ['Potassium', 'البوتاسيوم'], FERR: ['Ferritine', 'الفيريتين'], VITD: ['Vitamine D (25-OH)', 'فيتامين د (25-OH)'],
};

export function labLabel(code: string, fallback: string, locale: Locale) {
  if (locale === 'en') return fallback;
  const row = L[code];
  return row ? row[locale === 'fr' ? 0 : 1] : fallback;
}
