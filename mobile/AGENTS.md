# mobile/ (R-11)

## Purpose
The MFS Next phone app: the same demo as `web/` (R-01 to R-10) as a native Android app (iOS from the same code). It talks only to `assistant` over `contracts/api.md`.

## Stack
TypeScript, React Native, Expo (Expo Router, EAS Build), NativeWind, AsyncStorage, pnpm.

## Structure
- `app/`: Expo Router screens. `_layout.tsx` (stack, safe area, fonts), `index.tsx` (customer picker, design 01), `chat.tsx` (design 02-15, 18-22), `settings.tsx` (design 16, 17).
- `src/components/`: React Native components mirroring `web/src/components/` (`cards/`, `chat/`, `picker/`, `settings/`, `Header.tsx`).
- `src/lib/api/`: `types.ts` and `client.ts`, copied from `web/src/lib/api/`, plus a 60 s timeout and a runtime base URL.
- `src/lib/config.ts`: the only place that reads env (`EXPO_PUBLIC_API_URL`).
- `src/lib/logger.ts`: the only place that logs.
- `src/lib/session.ts`: AsyncStorage: `customer_id` and the server address override. The conversation id is in memory only.
- `src/lib/money.ts`, `format.ts`, `errors.ts`: copied from `web/src/lib/`.
- `app.json`, `eas.json`: app id, cleartext HTTP, EAS `preview` profile (APK).
- Generated, never hand-edited or committed: `android/`, `ios/`, `.expo/`, `expo-env.d.ts`.

## Run (from `mobile/`)
- Start the backend first at the repo root: `docker compose up --build -d` (or `podman compose ...`).
- Install: `pnpm install`
- Run: `pnpm expo start`, then `a` (Android emulator) or scan the QR code with Expo Go.
- Lint: `pnpm lint`
- Types: `pnpm exec tsc --noEmit`
- Health: `pnpm exec expo-doctor`
- Android APK: `pnpm exec eas build -p android --profile preview` (after `eas login`).
- Add a package: `pnpm exec expo install <name>` (keeps versions matched to the Expo SDK). Never use npm or yarn here.

## Config
- `mobile/.env` (gitignored), template `mobile/.env.example`. Emulator: `http://10.0.2.2:8001`. Phone: `http://<host LAN IP>:8001`.

## Conventions
- Copied files start with `// Copied from web/<path>; contracts/api.md is the source of truth.` Change them only to follow the contract; never import from `../web`.
- Only `src/lib/api/client.ts` calls `fetch`. Only `src/lib/session.ts` touches AsyncStorage.
- Errors follow the contract error format and are mapped to text in `src/lib/errors.ts`.
- Never log, store, or show a PIN. The PIN input is masked and sent only to `POST /v1/conversations/{id}/pin`.
- Layout must fit 360 pt wide; no horizontal scrolling.

## Contracts
- `contracts/api.md` (shapes and endpoints), the matching `design/app/` screens, and `web/src/components/` (behaviour to mirror).
- Task specs: `docs/tasks/T-21.md` to `docs/tasks/T-27.md`.
- See `docs/architecture.md` and the root `AGENTS.md` (if present).
