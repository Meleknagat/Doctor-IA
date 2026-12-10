# MEDVERSE 2027 — UI audit and implementation status

Audit date: 2026-12-10

## Repository and application structure

- Frontend: Next.js 16 App Router, React 19, TypeScript, Tailwind CSS 4.
- Existing UI dependencies: Lucide, Motion, Three.js / React Three Fiber, Zustand. No shadcn/ui dependency is present; shared controls are in `frontend/components/ui/index.tsx`.
- Styling is centralized in `frontend/app/globals.css`, with reusable tokens and shared controls, plus route-specific Tailwind classes.
- Backend communication uses the existing API client and typed UI state. Authentication, role-based navigation and API authorization remain in place.
- The interface supports French, English and Arabic. Arabic uses right-to-left layout support.
- Existing visual assets include the licensed Rocketbox 3D avatars and the body-map GLB. There were no role-specific background assets before this update.

## Route inventory

| Route | Audience | Existing workflow and audit notes |
|---|---|---|
| `/` | Public | MEDVERSE landing page, Nour 3D avatar, speech preview, sign-in/register entry and emergency link. Existing 3D scene is the primary visual. |
| `/auth` | Public | Sign-in and patient/clinician/pharmacy registration. API-backed; no password-reset or email-verification page was found in the route inventory. |
| `/onboarding` | New account | Three-step consent and privacy onboarding. Optional voice, browser speech recognition and sharing consents default off. |
| `/dashboard` | Patient | Appointments, consultations, GastroAI entry, body map, medication and prescription state, recent activity, labs and observations. |
| `/gastroai` | Patient | Ollama-backed free chat, conversation history, optional health context, clinician summary sharing and guided-report entry. |
| `/consultation` | Patient | Persona-based consultation, adaptive questions, safety handling and report workflow. |
| `/symptom-checker` | Patient | Structured symptom intake using the existing safety/assessment workflow. |
| `/body-map` | Patient | Body-region selection linked to consultation. |
| `/health-insights` | Patient | Health observations and educational content. |
| `/health-timeline` | Patient | Patient timeline with event creation. |
| `/medical-documents` | Patient | Medical document upload, list and detail views. |
| `/reports` | Patient | Report list/detail, PDF download and sharing controls. |
| `/medications` | Patient | Medication list and related management actions. |
| `/appointments` | Patient | Appointment list, creation and history. |
| `/care-team` | Patient / approved clinician | Patient-clinician relationships and requests; API role checks remain authoritative. |
| `/messages` | Patient / clinician | Secure messaging workflow. |
| `/doctor-portal` | Clinician | Verification state, authorized patients, report queue, review tools, appointment handoffs, summaries and prescribing. |
| `/clinical-review` | Approved clinician | Shared report review and clinician decision workflow. |
| `/pharmacy-portal` | Pharmacy | Organization selection, prescription handling, inventory, stock thresholds and movement history. |
| `/admin` | Admin | User, clinician and organization review; audit, safety-rule and knowledge views. |
| `/organizations` | Patient / clinician / pharmacy / admin | Organization request and review-message flows. |
| `/settings` | Signed-in users | Account, privacy and preference settings. |
| `/emergency` | Public / signed-in | Emergency information and regional contact guidance. |

Protected clinician, pharmacy and admin screens were audited from their route implementations; the browser session used for this audit was a patient session, so those role views were not independently rendered with role-specific credentials.

## Baseline design findings

- A useful design foundation already existed: color tokens, shared form controls, cards, buttons, loading/error/empty states, responsive navigation and reduced-motion handling.
- The primary visual gap was repetition: most workspaces relied on the same pale gradient and white-card composition, with no distinct visual scene for each role.
- The public authentication page used a plain dark panel and did not expose a password-visibility control. Native form validation was disabled.
- Some missing workflows must not be simulated: no password-reset or email-verification page/API flow was confirmed during this audit.
- Dense medical data remains on readable solid surfaces; decorative artwork belongs behind page sections, not behind tables or clinical details.

## Implemented in this update

- Refined the central palette around deep navy, ocean, cyan, mint and cloud-white tokens; Newsreader is used for editorial display type and Instrument Sans for interface text.
- Added a centralized asset manifest at `frontend/lib/visual-assets.ts`. It now selects the supplied visual assets from the `pic4_files` archive, with original vector scenes retained as graceful CSS background fallbacks.
- Applied role-specific scenes to the patient dashboard, clinician portal, pharmacy portal and admin workspace, with role-aware ambient backgrounds on the other protected routes. Emergency information remains on its existing high-contrast surface. GastroAI now has a distinct dark assistant hero.
- Redesigned the authentication hero with a responsive supplied image (split-screen on desktop, compact image header on mobile) and added a localized, accessible show/hide password control. Browser-native required/email validation is enabled.
- Added a reusable illustrated empty-state pattern with purpose-specific iconography, then applied it to appointments, reports, labs, documents, prescriptions, patients, messages, inventory, notifications, organizations and search results.
- Existing routes, API calls, role checks and data workflows were retained.

### Asset inventory

| Source in `pic4_files` | Delivered asset | Format, dimensions, delivery size | Intended use |
|---|---|---|---|
| First saved JPEG (1147 × 860, 70,431 B) | `auth-glass.webp` | WebP, 1147 × 860, 44,566 B | Login/registration hero |
| `KWxz...` JPEG (1376 × 860, 66,591 B) | `patient-ribbons.webp` | WebP, 1376 × 860, 37,642 B | Patient workspace |
| `gp2...` JPEG (1541 × 860, 141,426 B) | `doctor-heart.webp` | WebP, 1541 × 860, 116,014 B | Clinician workspace |
| `EFu...` JPEG (1024 × 1024, 67,101 B) | `pharmacy-cells.webp` | WebP, 1024 × 1024, 44,234 B | Pharmacy workspace |
| `7f7...` JPEG (640 × 512, 27,719 B) | `assistant-hologram.webp` | WebP, 640 × 512, 19,004 B | GastroAI hero |

The five delivered backgrounds total 261,460 bytes, down from 373,268 source bytes (about 30% smaller). WebP files were made from the supplied JPEGs with EXIF orientation applied and metadata omitted. The original source files are preserved. Admin continues to use the 1.4 KB hand-authored SVG. The other original SVG scenes remain as fallbacks. No third-party image service or new image-processing dependency was used.

The `MN` PNGs bundled with both saved pages are duplicate profile placeholders and are not used as backgrounds.

## MCP and visual-tool discovery

- The active host is VS Code. No workspace `.vscode/mcp.json` or existing Figma/design MCP configuration was found; `.claude` contains only `launch.json`. The standard VS Code user MCP configuration path checked was absent.
- Tool discovery exposed Foundry, Pylance, Azure and GitKraken MCP routes, but not Figma, shadcn/ui, Magic UI, 21st.dev or Playwright MCP servers. Those unrelated routes were not started, and no credentials or user MCP settings were changed.
- No image-generation tool was available in the active tool catalog. The user-supplied visuals in `pic4_files` were used instead.
- Integrated browser page reading and screenshots were available and used to inspect `/gastroai` and `/auth`. They are browser-validation tools, not evidence that a Playwright MCP server is connected.

## Remaining work and limitations

- The route inventory is complete and shared role-aware scenes now cover protected routes, but this update does not claim a bespoke component-by-component redesign of every route.
- Capture and review role-authenticated screenshots for all clinician and admin routes, plus tablet/mobile variants and browser network/console checks.
- Add dedicated illustrated empty states to remaining route-specific empty states where useful; do not add fake workflows or demo data to real API flows.
- If AI-generated photography or 3D artwork is required, provide an approved image-generation tool/service and any needed authorization. Then generate source assets, inspect them, optimize responsive variants and record measured file sizes.
- Add password reset or email verification only after the backend/API workflow is confirmed.
