# MEDVERSE design system

The look should be a calm, editorial clinic rather than a "health-tech dashboard": deep navy ink, warm bone paper and one clay accent.
There are no purple gradients, no cartoon doctors and no emoji icons. Tokens live in `frontend/app/globals.css` (Tailwind v4 `@theme`); components live in `frontend/components/ui/index.tsx`.

## Colour

| Role | Tokens | Use |
|---|---|---|
| Ink (navy) | `ink-950 #06101a` … `ink-100 #e4e9ef` | Text (`ink-900`), dark surfaces, primary buttons |
| Bone (paper) | `bone-50 #fcfaf6`, `bone-100 #f6f1e8`, `bone-200`, `bone-300` | Page and card backgrounds |
| Sand / umber | `sand-400/500`, `umber-600/800` | Quiet secondary detail |
| Clay (accent) | `clay-300 … clay-700`, main `clay-500 #c46a3d` | One accent per view: eyebrows, the main call to action, links |
| Triage | `routine #4f7a5f`, `soon #9a6b12`, `urgent #b4501f`, `emergency #b3261e`, each with a `-bg` tint | Reserved for triage and safety; never decorative |

Triage colours always come with a text label (`TriageBadge`), so meaning never depends on colour alone. Emergency red is used only for safety: the takeover, emergency links and destructive confirmations.

## Type

- **Display:** Newsreader (serif), for page titles, card titles and the takeover headline.
- **Text:** Instrument Sans, with IBM Plex Sans Arabic as the Arabic fallback in the same stack.
- **Arabic:** IBM Plex Sans Arabic first when `lang="ar"`.
- **Mono:** IBM Plex Mono, for times, hashes, protocol versions and lab source lines (`.tabular` for numbers).
- `.eyebrow`: small uppercase mono label above titles.

All fonts are self-hosted through `next/font` (SIL OFL); no request goes to Google at runtime.

## Shape, depth, motion

- Radii are `xl 14px` and `2xl 20px`; pills are used for buttons and badges. Hairline borders use `ink-900` at about 8%.
- Two shadows: `shadow-soft` for cards and `shadow-lift` for overlays.
- Motion: `animate-rise` on entering content and `animate-breathe` on presence indicators. Camera moves in the 3D clinic use an ease-in-out cubic dolly lasting 3.2 s.
- **Reduced motion:** the user setting adds `html.reduce-motion`, which removes CSS animation. The 3D scene cuts straight to the consultation room instead of the camera dolly. The avatar's subtle idle motion (breathing, blinks) is kept, because it signals that the assistant is present.
- **Grain:** `.grain` adds a subtle paper texture to dark hero surfaces.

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

- **App shell:** a 260 px sidebar on desktop and a drawer on mobile (`role="dialog"`, closes on Escape). A thin "synthetic data" banner is always on top.
- **RTL:** Arabic sets `dir="rtl"`. Layout uses logical properties (`ms-`, `pe-`, `start-`, `text-start`), so it mirrors without separate styles. Directional icons flip with `rtl:rotate-180`.
- **User text:** user-entered and assistant text uses `dir="auto"`, so mixed French/Arabic messages render correctly.

## 3D and avatar

- The clinic is procedural geometry in the same palette: navy feature wall, bone plaster, oak and clay upholstery. Warm key light and a cool fill come from an `Environment` of lightformers (no external HDRI).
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
