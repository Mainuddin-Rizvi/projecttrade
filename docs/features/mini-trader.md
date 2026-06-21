# Feature: Mini-Trader

A floating command + live-trade overlay available on **every** screen (rendered in the
app shell). In-app implementation of the legacy floating window.

## Behaviour

- **Floating & draggable**: grab the icon/header to move it; the position is saved to
  `localStorage` and clamped inside the viewport.
- **Three states**, cycled by tapping the icon/⤢ or the global **Shift + Z** hotkey:
  1. Minimized airplane icon
  2. Compact command view (input + last result)
  3. Full view (command + recent history + quick-action buttons)
- **Command input**: Enter parses & logs the command (through the same parser as the
  Telegram bridge — paper-safe). **↑ / ↓** step through recent command history.
- **Quick actions** (full view):
  - **CSL** → sends “Shift SL at cost”
  - **BFP** → sends “Book Profit 50%”
  - **EA** → Exit all (quick exit)

## Endpoints used

- `POST /api/telegram/test-command` — parse & log a command
- `POST /api/telegram/quick-exit` — record an exit-all (paper)

## Constraint

A browser tab cannot be a true always-on-top OS overlay across other applications
(e.g. floating over a separate broker chart window). This panel covers the in-dashboard
use case fully; a real cross-window overlay with a system-wide Shift+Z hotkey is a
documented optional follow-up via a **Tauri/Electron** desktop shell (see
[../migration-notes.md](../migration-notes.md)).

## Code

- Component: [`frontend/src/components/MiniTrader.tsx`](../../frontend/src/components/MiniTrader.tsx) (mounted in `app/AppShell.tsx`)
- Info page: [`frontend/src/features/minitrader/MiniTraderPage.tsx`](../../frontend/src/features/minitrader/MiniTraderPage.tsx)
