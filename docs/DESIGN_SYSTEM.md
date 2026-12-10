# MEDVERSE design system

The interface uses bright, calm clinical surfaces with deep navy text and a premium blue/cyan accent. Patient, clinician, pharmacy and admin workspaces share a token system, but keep distinct workflows and information hierarchy.
Keep clinical triage colors reserved for their meanings; do not make the entire product dark. Tokens live in `frontend/app/globals.css` (Tailwind v4 `@theme`); components live in `frontend/components/ui/index.tsx`.

## Colour

| Role | Tokens | Use |
|---|---|---|
| Ink (navy) | `ink-950 #06111f` … `ink-100 #e8f0f6` | High-contrast text and selected dark surfaces |
| Bone (paper) | `bone-50 #f5f9fc`, `bone-100 #eaf2f8`, `bone-200 #dce8f1`, `bone-300 #c8d8e5` | Bright page and card backgrounds |
| Brand blue | `brand-50 #eff8ff` … `brand-900 #10365f` | Primary actions, selected navigation and role accents |
| Cyan | `cyan-100 #e4fbff`, `cyan-200 #bff1fc`, `cyan-500 #00aeca`, `cyan-600 #08718d` | Supporting highlights, focus and informational emphasis |
| Legacy clay utilities | `clay-300 … clay-700` | Existing components map these class names to the blue/cyan range; avoid reintroducing a brown accent |
| Triage | `routine #166534`, `soon #854d0e`, `urgent #9a3412`, `emergency #b91c1c`, each with a `-bg` tint | Reserved for safety meaning; never decorative |

Triage colours always come with a text label (`TriageBadge`), so meaning never depends on colour alone. Keep emergency red distinct from brand colors. Key blue/cyan text accents and muted body text were contrast-checked against the light surfaces; the full route-by-route contrast audit remains outstanding.

## Type

- **Display and text:** Instrument Sans, with IBM Plex Sans Arabic as the Arabic fallback in the same stack.
- **Arabic:** IBM Plex Sans Arabic first when `lang="ar"`.
- **Mono:** IBM Plex Mono, for times, hashes, protocol versions and lab source lines (`.tabular` for numbers).
- `.eyebrow`: small uppercase mono label above titles.

All fonts are self-hosted through `next/font` (SIL OFL); no request goes to Google at runtime.

## Shape, depth, motion

- Radii are `xl 18px` and `2xl 24px`; pills are used for buttons and badges. Hairline borders use a restrained navy-blue tint.
- Two shadows: `shadow-soft` for cards and `shadow-lift` for overlays.
- Motion: `animate-rise` on entering content and `animate-breathe` on presence indicators. Camera moves in the 3D clinic use an ease-in-out cubic dolly lasting 3.2 s.
- **Reduced motion:** the user setting adds `html.reduce-motion`, which removes CSS animation. The 3D scene cuts straight to the consultation room instead of the camera dolly. The avatar's subtle idle motion (breathing, blinks) is kept, because it signals that the assistant is present.
- **Grain:** `.grain` adds a subtle texture to selected dark informational surfaces.

## Components (`components/ui`)

- **Buttons and actions:**
  - `Button` with variants primary, clay, secondary, ghost, danger and light, plus a `loading` state.
  - `ConfirmButton`: an in-app confirmation for destructive actions, used instead of `window.confirm`.
- **Layout and surfaces:** `Card` / `CardHeader`, `PageHeader` (eyebrow, title, lead, actions), `Stat`, `Tabs` (`role="tablist"`).
- **Labels:**
  - `TriageBadge`.
  - `ProvenanceTag`: reported / inferred / unknown, shown on every clinical fact.
  - `Badge`.
- **Form controls:** `Field` (label and hint linked to the control by id), `Input`, `Textarea`, `Select`, `Checkbox` (visually custom over a real checkbox), `Toggle` (`role="switch"`).
- **Feedback:** `Spinner`, `Empty`, `ErrorBox` (maps API error codes to readable text), `Modal` (native `<dialog>`).
- **Safety:** `SafetyTakeover`, a full-screen red dialog. It cannot be dismissed with Escape and needs explicit acknowledgement.

## Layout and language

- **App shell:** a 272 px sidebar on desktop and a 280 px drawer on mobile (`role="dialog"`, closes on Escape). A thin "synthetic data" banner is always on top.
- **RTL:** Arabic sets `dir="rtl"`. Layout uses logical properties (`ms-`, `pe-`, `start-`, `text-start`), so it mirrors without separate styles. Directional icons flip with `rtl:rotate-180`.
- **User text:** user-entered and assistant text uses `dir="auto"`, so mixed French/Arabic messages render correctly.

## 3D and avatar

- The clinic is procedural geometry with bright plaster, navy-blue feature surfaces and cyan lighting (no external HDRI). The anatomy viewer uses a light blue canvas and light accessible controls; its 2D body map remains available as a fallback.
- Quality tiers:
  - **high:** environment lighting and contact shadows.
  - **low:** no shadows or environment lighting, no antialiasing, DPR 1.
  - **off:** the 2D `VoicePresence` canvas, driven by the same avatar state machine.
- The tier is chosen automatically from WebGL support, `saveData`, device memory, CPU cores and mobile, and can be overridden in Settings or on the consultation stage.
- The state pill (IDLE, LISTENING, PROCESSING, SPEAKING, INTERRUPTED, ERROR) and captions are always visible on the stage, so the avatar's state never depends on sound alone.

## Accessibility rules the e2e suite enforces

- Every visible button, link and input has an accessible name.
- The 2D body map is operable with the keyboard (Enter and Space toggle a region, with `aria-pressed`).
- Modals use the native `<dialog>` (focus is contained). The mobile drawer is a labelled `role="dialog"` that focuses its close button and closes on Escape.
- No route scrolls horizontally on a 412 px phone viewport.
