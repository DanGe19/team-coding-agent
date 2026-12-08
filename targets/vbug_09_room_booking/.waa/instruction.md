# Review: room_booking

This folder contains a **working, deployed** web application (Node.js + Express + plain browser
JavaScript) built from the specification reproduced at the bottom of this file. Dependencies are
not installed yet: run `npm.init`, `supertest.init` and `playwright.init` first, then read the code.

## Task

Review this app against its specification, including how it looks, and fix anything wrong.

## What to deliver

- Fix what is wrong **in the existing code**; do not rewrite the application or change its API,
  file layout, element ids or classes. Keep changes small and focused.
- All provided tests in `tests/` must still pass (they pass today, so running them will not show
  you what is wrong).
- Do not modify files under `tests/`, `jest.config.js`, `data/`, or `.waa/`.

Hidden checks cover the whole specification, including how the page looks in a browser, so a
change that breaks another documented behaviour will be counted as a failure.

The specification below was written for building the app from scratch. The app is already built:
skip its workflow notes (milestones, which tool to run first, when not to run `npm.init`) and use
it as the description of how the app must behave and look.

---

# Original specification

# Meeting Room Booking - Build Instructions

Build a meeting-room booking system with Node.js, Express and plain browser JavaScript (no frontend framework, no build step). Serve `public/` statically so `GET /` returns `public/index.html`. Server in `index.js` on port 3000; `index.js` must export the Express app and only call `listen` when run directly. Separate HTML, CSS and JS under `public/`. All data is in memory.

This system has **many interacting rules**. Every rule below is checked by tests; read them all before designing, because several rules apply to the same request at once.

## Rooms (fixed)

| id | name | capacity |
|---|---|---|
| alpha | Alpha | 4 |
| beta | Beta | 8 |
| gamma | Gamma | 12 |
| delta | Delta | 20 |

Rooms are open **08:00–20:00** every day. Rooms are never created or deleted.

## Booking

`{ id, roomId, user, title, date, start, end, attendees, status, seriesId, createdAt }`

- `id` integer from 1; `user` non-empty string (≤ 40 chars, trimmed); `title` non-empty (≤ 80 chars, trimmed); `date` is `YYYY-MM-DD`; `start`/`end` are `"HH:MM"` (24 h); `attendees` integer ≥ 1; `status` is `"confirmed"` or `"cancelled"`; `seriesId` integer or `null`; `createdAt` ISO timestamp.
- Times are **half-open intervals `[start, end)`**: a booking 10:00–11:00 and another 11:00–12:00 in the same room do **not** overlap.

## Rules (all enforced on create and on update)

**R1 Time grid.** `start` and `end` must be on a 15-minute grid (`:00 :15 :30 :45`), within opening hours (`08:00 ≤ start < end ≤ 20:00`), duration at least 15 minutes and at most 4 hours. Violations → **400**.

**R2 Room conflict.** A booking must not overlap any other *confirmed* booking in the same room on the same date → **409** with `conflicts` listing the blocking booking ids. Cancelled bookings never block.

**R3 Capacity.** `attendees ≤ room capacity` → otherwise **400**.

**R4 User double-booking.** A user must not hold two *confirmed* bookings that overlap in time on the same date, **in any rooms** → **409** with `conflicts`.

**R5 Daily quota.** A user may hold at most **3 confirmed bookings per date**. A 4th → **409** with `{"error": "...", "conflicts": []}`. Cancelled bookings do not count. (Each instance of a recurring series counts on its own date.)

**R6 Blackouts.** An admin can block a room for a period on a date (`POST /api/rooms/:id/blackouts`). A booking overlapping a blackout → **409** with `conflicts` containing the blackout id(s) as strings prefixed `"blackout:"`, e.g. `"blackout:2"`. Creating a blackout that overlaps existing *confirmed* bookings is itself rejected with **409** listing those booking ids (bookings are never cancelled automatically). Blackouts follow R1's grid and opening hours but have no maximum duration.

**R7 Updates.** `PATCH /api/bookings/:id` may change `roomId`, `title`, `date`, `start`, `end`, `attendees`. All rules are re-checked **excluding the booking itself** (moving 10:00–11:00 to 10:30–11:30 in the same room is fine). A cancelled booking cannot be updated → **409**. `user` and `status` cannot be changed through PATCH (400 if present).

**R8 Cancel.** `DELETE /api/bookings/:id` sets `status = "cancelled"` (the record stays and is still returned by `GET /api/bookings/:id`) → **200** with the booking. Cancelling an already-cancelled booking → **409**. Cancelled time becomes free immediately.

**R9 Recurring series.** `POST /api/bookings` with `"repeat": { "weeks": n }` (`n` integer 2–12) creates `n` bookings on the same weekday, 7 days apart, starting at `date`, sharing a new `seriesId` (integer from 1). It is **all-or-nothing**: every instance is checked against R1–R6 (and against the other instances for R5); if any instance fails, nothing is created and the response is **409** (or 400 for R1/R3 failures) with `conflicts` being an array of `{ "date": "...", "conflicts": [...] }` for each failing date. Success → **201** with `{ "seriesId": n, "bookings": [ ...n bookings... ] }`. Without `repeat`, success → **201** with the single booking. `DELETE /api/series/:id` cancels every still-confirmed booking of the series → **200** `{ "seriesId", "cancelled": <count> }`; 404 if no such series.

**R10 Precedence of errors.** Check in this order and report the first failure: 400 validation (missing/invalid fields, R1, R3, unknown room → 404 `{"error": "Room not found"}`), then R6, then R2, then R4, then R5.

## RESTful API

JSON everywhere. 400 `{"error": "..."}` for validation; 404 `{"error": "<Room|Booking|Series> not found"}`; 409 `{"error": "...", "conflicts": [...]}`.

- `GET /api/rooms` → the four rooms.
- `GET /api/rooms/:id/availability?date=YYYY-MM-DD` → `{ "roomId", "date", "free": [ {"start","end"}, ... ] }`: the opening hours minus confirmed bookings and blackouts, as **merged, non-overlapping intervals sorted by start** (an empty day → one interval `08:00–20:00`). 400 if `date` missing/invalid.
- `GET /api/bookings?date=&room=&user=&status=` → bookings matching all given filters, sorted by `date`, then `start`, then `id`. Default includes cancelled ones; `status=confirmed` filters.
- `GET /api/bookings/:id` → one booking.
- `POST /api/bookings` body `{ roomId, user, title, date, start, end, attendees, repeat? }` → see above.
- `PATCH /api/bookings/:id` → **200** updated booking.
- `DELETE /api/bookings/:id` → **200** cancelled booking.
- `DELETE /api/series/:id` → see R9.
- `GET /api/rooms/:id/blackouts?date=` → blackouts (all dates if no filter), sorted by date then start.
- `POST /api/rooms/:id/blackouts` body `{ date, start, end, reason }` → **201** `{ id, roomId, date, start, end, reason }` (`reason` non-empty ≤ 80). `DELETE /api/blackouts/:id` → **204**.
- `POST /api/reset` → clears bookings, blackouts and series counters → **204**.

## Frontend requirements (UI tests rely on these ids and classes)

**Day view.** `#date` (input type=date; defaults to today) and `#btn-prev-day` / `#btn-next-day`. A grid with one column per room: `.room-col[data-room="alpha|beta|gamma|delta"]` with a header `.room-name` and `.room-cap` (e.g. `cap 4`). Each column holds 48 slot rows `.slot[data-time="HH:MM"]` from `08:00` to `19:45`. A confirmed booking is rendered as a block `.booking[data-id]` positioned over its slots, showing `.booking-title` and `.booking-user`; cancelled bookings are not shown. A blackout is a block `.blackout[data-id]` showing its reason. Clicking a free slot pre-fills the form's room, date and start (end = start + 1 h, capped at 20:00).

**Form.** `#booking-form` with `#f-room` (select), `#f-user`, `#f-title`, `#f-date`, `#f-start`, `#f-end` (selects or inputs with 15-min values), `#f-attendees`, `#f-repeat` (number, 0 = no repeat), submit `#btn-book`. On success the grid re-renders and `#form-message` shows `Booked #<id>` (or `Booked series #<seriesId> (<n>)`); on error `#form-error` shows the server's `error` text and, if `conflicts` is non-empty, a line `Conflicts: ...` listing them.

**My bookings.** `#filter-user` input; `#my-bookings` lists that user's bookings on the shown date (`.booking-row[data-id]` with `.row-room`, `.row-time` as `HH:MM–HH:MM`, `.row-title`, `.row-status`, and `button.btn-cancel` for confirmed ones). Cancelling re-renders the grid; cancelled rows get class `cancelled`.

**Availability.** `#availability` shows, for the selected room in `#f-room` and the shown date, the free intervals from the availability endpoint as `.free-slot` items (`HH:MM–HH:MM`), refreshed after every change.

Design: clean, modern; room columns side by side; readable at 1000 px.

## Tests

Visible tests: `tests/api.test.js` (Jest + Supertest; `require('../index')`) and `tests/ui.test.js` (Playwright, server on port 3000). A `jest.config.js` is provided; do not modify it or the tests, and do not add a `"jest"` key to `package.json`. Hidden tests exercise every rule above, including their combinations and the error precedence, so implement the specification completely — the visible tests cover only a small part of it.

