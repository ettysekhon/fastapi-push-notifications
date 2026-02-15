# FastAPI Push Notifications

Provider-agnostic push notification microservice. Maps user IDs to device tokens and delivers notifications through a pluggable provider interface. Calling backends — or autonomous AI agents — never touch the delivery provider. They POST a notification to this service and it handles resolution, dispatch, and receipt tracking.

Any system that can make an HTTP request with an API key can send notifications: backend services, scheduled jobs, event processors, or AI agents acting on behalf of users. The API is stateless and requires no session context — just a `user_id` or set of tags.

Default provider is Expo Push Service. To swap to APNs/FCM, implement the `DeliveryProvider` interface and change a config value. No caller changes required.

## Features

- **Provider-agnostic delivery** — abstract `DeliveryProvider` interface, Expo as default. Adding FCM or APNs is a single class
- **Tag-based targeting** — arbitrary tags on tokens for flexible recipient filtering
- **Token lifecycle** — register, refresh, unregister with `user_id` + `token` deduplication
- **Receipt polling** — background polling with automatic invalid token cleanup
- **Generic payload** — opaque `type`, `data`, and `deeplink` fields passed through to the app

## Quick Start

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync
cp .env.example .env
make start
```

Or with Docker: `make start-docker`

## Local Dev Flow

Typical cycle: start the server, register a token, send a notification, check it arrived.

```bash
make start
```

**Register a token** (defaults in `Makefile` — override any variable inline):

```bash
make register
```

**Send a notification:**

```bash
make send TITLE="Harsh Braking" BODY="Van 01 — 42 mph on A4"
```

**Send with a deep link:**

```bash
make send-deep TITLE="Event Alert" BODY="Van 01" DEEPLINK="events:evt-abc123"
```

**Broadcast by tag:**

```bash
make send-tags TAGS="org:090f99e5" TITLE="Maintenance" BODY="Tonight 02:00–02:30"
```

**Check what was sent:**

```bash
make list-notifications
```

**Inspect the database directly:**

```bash
make db-tokens              # all registered tokens
make db-notifications       # recent notification logs
make db-receipts            # delivery receipts
make db-sql                 # open SQLite shell for ad-hoc queries
```

**List / update / remove tokens:**

```bash
make list-tokens
make update-tags TOKEN_ID=<id> TAGS="env:production,org:090f99e5,role:cadmin"
make unregister TOKEN_ID=<id>
```

Run `make` with no arguments to see all targets.

## How It Works

### What is an Expo push token?

iOS and Android don't let you push directly to a phone — you go through Apple APNs or Google FCM. Expo abstracts this. When the app calls `getExpoPushTokenAsync()`, Expo:

1. Gets the native APNs/FCM token from the device
2. Maps it to a stable Expo token (e.g. `ExponentPushToken[K-eblmLa9gRHdcVxx0iy4n]`)
3. Returns it to the app

Anyone with that token can send a notification by POSTing to Expo's API. No extra registration. Expo is a stateless relay — it translates the token to native APNs/FCM, forwards the message, and forgets.

The token stays valid while the app is installed and permissions are granted. If the app is uninstalled or permissions revoked, Expo reports `DeviceNotRegistered` in the receipt. This service polls for those and disables invalid tokens automatically.

### The four systems

```text
┌─────────────┐    ┌──────────────┐    ┌──────────────┐    ┌────────────────┐
│   Device    │    │ This Service │    │ Your Backend │    │ Expo Push API  │
│  (mobile)   │    │ (token       │    │ (business    │    │ (delivery      │
│             │    │  registry)   │    │  logic)      │    │  relay)        │
└──────┬──────┘    └──────┬───────┘    └──────┬───────┘    └───────┬────────┘
       │                  │                   │                    │
       │  ── REGISTRATION (on sign-in) ──                         │
       │                  │                   │                    │
       │  1. App gets Expo push token         │                    │
       │──────────────────────────────────────────────────────────▶│
       │◀────── ExponentPushToken[xxx] ───────────────────────────│
       │                  │                   │                    │
       │  2. App registers token with this service                │
       │  POST /push/tokens {token, user_id, platform, tags}      │
       │─────────────────▶│                   │                    │
       │                  │  stores mapping:  │                    │
       │                  │  user → token     │                    │
       │                  │                   │                    │
       │  ── SENDING (when your backend decides) ──               │
       │                  │                   │                    │
       │                  │  3. Backend sends │                    │
       │                  │  POST /notifications/send              │
       │                  │  {recipient_filter, title, body, ...}  │
       │                  │◀──────────────────│                    │
       │                  │                   │                    │
       │                  │  4. Resolves user IDs → tokens         │
       │                  │  and forwards to Expo                  │
       │                  │───────────────────────────────────────▶│
       │                  │                   │                    │
       │◀──────────── push notification via APNs / FCM ───────────│
```

**Device** — On sign-in, gets an Expo token and registers it with this service. On sign-out, unregisters. Talks only to this service and Expo.

**This service** — Owns the user-to-token mapping. Resolves `recipient_filter` to tokens, forwards to the provider, logs results. Polls receipts and disables invalid tokens.

**Your backend** — Knows the domain: processes events, resolves which users to notify based on the organisation/customer hierarchy and user roles, constructs the payload. Calls `POST /notifications/send` with the resolved user IDs. Never touches Expo.

**Expo Push API** — Stateless relay. Accepts token + payload, translates to native APNs/FCM, forwards. Doesn't store devices or track users.

### Sending a notification

Your backend resolves the target user IDs and sends a single request. You just need the `user_id`:

```bash
curl -X POST http://localhost:8001/api/v1/notifications/send \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "event_alert",
    "title": "Harsh Braking Detected",
    "body": "Van 01 — 42 mph on A4 near Hammersmith",
    "data": {
      "event_id": "evt-abc123",
      "device_id": "obj-123",
      "device_name": "Van 01",
      "event_type": "HarshBraking",
      "event_class": "AMBER"
    },
    "deeplink": "events:evt-abc123",
    "presentation": {
      "thread_id": "device-obj-123",
      "priority": "high"
    },
    "recipient_filter": {
      "user_ids": ["0f816b79-b176-12f1-ae09-13e93d54fbdc"]
    }
  }'
```

**Response** (HTTP 201):

```json
{
  "id": "a3c4d5e6-7890-4abc-def1-234567890abc",
  "type": "event_alert",
  "title": "Harsh Braking Detected",
  "body": "Van 01 — 42 mph on A4 near Hammersmith",
  "status": "sent",
  "total_tokens": 1,
  "success_count": 1,
  "failure_count": 0,
  "created_at": "2026-02-08T07:35:40.314907"
}
```

| Field | Meaning |
| --- | --- |
| `id` | Log entry ID — use to query status later |
| `status` | `sent` (all accepted), `partial` (some failed), `failed` (none accepted) |
| `total_tokens` | Tokens the filter resolved to |
| `success_count` / `failure_count` | Accepted vs rejected by the provider |

Retrieve later with `GET /api/v1/notifications/{id}` or list with `GET /api/v1/notifications?limit=50`.

**Under the hood:**

1. Queries `push_tokens` for enabled tokens matching the filter
2. Finds the user's Expo token (e.g. `ExponentPushToken[K-eblmLa9gRHdcVxx0iy4n]`)
3. POSTs token + payload to the delivery provider
4. Provider translates to native APNs/FCM and delivers
5. Logs the result and stores the ticket ID for receipt polling

**Status values:**

- `sent` — provider accepted all tokens (delivery to device is still asynchronous)
- `partial` — some succeeded, some failed. Common cause: expired token on one device
- `failed` — no tokens accepted, or the filter matched nothing

If `total_tokens` is `0`, check the user has a registered, enabled token.

## API Endpoints

All prefixed with `/api/v1`.

### Health

- `GET /api/v1/health`

### Push Tokens

One token per device. Scoped to `user_id` — a user can have multiple devices. Deduplication on `user_id` + `token`: re-registering the same device updates rather than duplicates. Stale tokens cleaned automatically by receipt polling.

- `POST /api/v1/push/tokens` — Register (or update) a token.

```json
{
  "token": "ExponentPushToken[...]",
  "platform": "ios",
  "user_id": "user-123",
  "tags": ["production"]
}
```

- `PATCH /api/v1/push/tokens/{token_id}` — Update tags or enabled status.
- `GET /api/v1/push/tokens?user_id=user-123` — List tokens for a user.
- `DELETE /api/v1/push/tokens/{token_id}` — Delete a token.
- `POST /api/v1/push/tokens/unregister-by-token?user_id=user-123&token=ExponentPushToken[...]` — Unregister on logout.

### Notifications

Describe **who** via `recipient_filter`; the service resolves to tokens and delivers. Each send is logged.

- `POST /api/v1/notifications/send`

```json
{
  "type": "event_alert",
  "title": "Harsh Braking Detected",
  "body": "Van 01 — 42 mph on A4 near Hammersmith",
  "data": {
    "event_id": "evt-abc123",
    "device_id": "obj-123",
    "device_name": "Van 01",
    "event_type": "HarshBraking",
    "event_class": "AMBER"
  },
  "deeplink": "events:evt-abc123",
  "presentation": {
    "thread_id": "device-obj-123",
    "priority": "high"
  },
  "recipient_filter": {
    "user_ids": ["f47ac10b-58cc-4372-a567-0e02b2c3d479"],
    "tags": ["production"]
  }
}
```

#### Payload fields

| Field | Purpose | Used by |
| --- | --- | --- |
| `type` | Notification category (e.g. `event_alert`, `device_offline`, `guard_triggered`). App reads it to decide rendering/handling. | App |
| `title` | Title in the notification shade. | OS |
| `body` | Body text in the notification shade. | OS |
| `data` | Arbitrary JSON passed through. Carry IDs, context, metadata the app needs. | App |
| `deeplink` | Screen to open on tap. Format: `screen:identifier` (e.g. `events:evt-123`, `devices:obj-123`). Passed through untouched. | App |
| `presentation` | Controls display — sound, badge, subtitle, priority, action buttons, rich media, silent delivery. See below. | OS / App |

#### Notification Types

All use the same `POST /notifications/send` endpoint. The `presentation` object controls how the notification appears. Omit it for a basic notification with the default sound.

##### 1. Basic

```text
┌──────────────────────────────────┐
│ 📱 Your App                      │
│──────────────────────────────────│
│ Device Offline                   │
│ Van 01 has gone offline — last   │
│ seen at 14 Baker Street          │
└──────────────────────────────────┘
```

```json
{
  "type": "device_offline",
  "title": "Device Offline",
  "body": "Van 01 has gone offline — last seen at 14 Baker Street",
  "data": {"device_id": "obj-123", "device_name": "Van 01"},
  "recipient_filter": {"user_ids": ["user-123"]}
}
```

---

##### 2. Deep link

```json
{
  "type": "event_alert",
  "title": "Harsh Braking Detected",
  "body": "Van 01 — 42 mph on A4 near Hammersmith",
  "data": {"event_id": "evt-abc123", "device_id": "obj-123"},
  "deeplink": "events:evt-abc123",
  "recipient_filter": {"user_ids": ["user-123"]}
}
```

On tap the app navigates to the event detail. Format is yours — `screen:identifier` works well.

---

##### 3. Custom sound

```text
┌──────────────────────────────────┐
│ 📱 Your App                      │
│──────────────────────────────────│
│ COLLISION DETECTED               │
│ Van 01 — High severity impact    │
│ on M4 Westbound                  │
└──────────────────────────────────┘
        🔊 urgent_alert.wav
```

```json
{
  "type": "event_red_alert",
  "title": "COLLISION DETECTED",
  "body": "Van 01 — High severity impact on M4 Westbound",
  "data": {"event_id": "evt-xyz789", "device_id": "obj-123"},
  "deeplink": "events:evt-xyz789",
  "presentation": {"sound": "urgent_alert.wav"},
  "recipient_filter": {"user_ids": ["user-123"]}
}
```

`"default"` for system sound, filename for custom, `null` for silent. Sound file must be bundled in the app.

---

##### 4. Rich image

```text
┌──────────────────────────────────┐
│ 📱 Your App                      │
│──────────────────────────────────│
│ Event Video Captured             │
│ Van 01 — Harsh Braking           │
│                                  │
│ ┌──────────────────────────────┐ │
│ │    📸 Attached image         │ │
│ └──────────────────────────────┘ │
└──────────────────────────────────┘
```

```json
{
  "type": "media_event",
  "title": "Event Video Captured",
  "body": "Van 01 — Harsh Braking video uploaded",
  "data": {"event_id": "evt-abc123", "image_url": "https://api.example.com/events/evt-abc123/thumbnail.jpg"},
  "deeplink": "events:evt-abc123",
  "presentation": {"mutable_content": true},
  "recipient_filter": {"user_ids": ["user-123"]}
}
```

Requires a Notification Service Extension in the app that reads `image_url` from `data` and attaches it. Without the extension this appears as plain text.

---

##### 5. Action buttons

```text
┌──────────────────────────────────┐
│ 📱 Your App                      │
│──────────────────────────────────│
│ Guard Alert: Van 01              │
│ Vehicle moved outside perimeter  │
│                                  │
│  ┌───────────┐  ┌─────────────┐  │
│  │ View Live │  │   Dismiss   │  │
│  └───────────┘  └─────────────┘  │
└──────────────────────────────────┘
```

```json
{
  "type": "guard_triggered",
  "title": "Guard Alert: Van 01",
  "body": "Vehicle moved outside guard perimeter",
  "data": {"device_id": "obj-123", "event_id": "evt-guard456"},
  "deeplink": "devices:obj-123",
  "presentation": {"category_id": "guard_alert"},
  "recipient_filter": {"user_ids": ["user-123"]}
}
```

App registers categories at startup:

```ts
Notifications.setNotificationCategoryAsync("guard_alert", [
  { identifier: "view_live", buttonTitle: "View Live" },
  { identifier: "dismiss", buttonTitle: "Dismiss", options: { isDestructive: true } },
]);
```

---

##### 6. Silent / data-only

```json
{
  "type": "sync_devices",
  "data": {"resource": "devices", "action": "refresh"},
  "presentation": {"content_available": true, "sound": null},
  "recipient_filter": {"user_ids": ["user-123"]}
}
```

No `title` or `body`. Wakes the app in background. Use cases: cache invalidation, background sync, feature flags.

---

##### 7. Grouped / threaded

```text
┌──────────────────────────────────┐
│ 📱 Your App  ·  3 notifications  │
│──────────────────────────────────│
│ Harsh Braking — A40 near Acton   │
│ Speeding — 52 in a 30 zone       │
│ Device Offline                   │
└──────────────────────────────────┘
```

```json
{
  "type": "event_alert",
  "title": "Speeding",
  "body": "Van 01 — 52 mph in a 30 zone on A40",
  "data": {"event_id": "evt-002", "device_id": "obj-123"},
  "deeplink": "events:evt-002",
  "presentation": {"thread_id": "device-obj-123"},
  "recipient_filter": {"user_ids": ["user-123"]}
}
```

Notifications sharing a `thread_id` collapse into one stack. Convention: `{entity}-{id}`.

---

##### 8. Badge update

```json
{
  "type": "badge_update",
  "data": {},
  "presentation": {"badge": 3, "content_available": true, "sound": null},
  "recipient_filter": {"user_ids": ["user-123"]}
}
```

`badge: 0` to clear. Can combine with any visible notification.

---

##### 9. High-priority with TTL

```json
{
  "type": "guard_triggered",
  "title": "Guard Alert: Van 01",
  "body": "Vehicle moved outside guard perimeter",
  "data": {"device_id": "obj-123", "event_id": "evt-guard456"},
  "deeplink": "devices:obj-123",
  "presentation": {"priority": "high", "ttl": 60, "sound": "urgent_alert.wav"},
  "recipient_filter": {"user_ids": ["user-123"]}
}
```

`priority: "high"` delivers immediately. `ttl: 60` expires after 60 seconds if unreachable.

---

##### 10. Combined rich

Every feature in one payload: image, action buttons, subtitle, custom sound, threading, high priority, TTL.

```json
{
  "type": "event_red_alert",
  "title": "COLLISION DETECTED",
  "body": "Van 01 — High severity impact on M4 Westbound",
  "data": {
    "event_id": "evt-xyz789",
    "device_id": "obj-123",
    "event_class": "RED",
    "image_url": "https://api.example.com/events/evt-xyz789/thumbnail.jpg"
  },
  "deeplink": "events:evt-xyz789",
  "presentation": {
    "subtitle": "RED — Collision",
    "priority": "high",
    "ttl": 120,
    "sound": "urgent_alert.wav",
    "category_id": "event_alert",
    "thread_id": "device-obj-123",
    "mutable_content": true
  },
  "recipient_filter": {"user_ids": ["user-123"]}
}
```

The "kitchen sink" — handy for end-to-end testing. In practice most notifications use 2–3 features.

---

##### 11. Broadcast to tag group

```json
{
  "type": "system_announcement",
  "title": "Scheduled Maintenance",
  "body": "The service will be briefly unavailable tonight 02:00–02:30 GMT.",
  "data": {"announcement_id": "ann-789"},
  "recipient_filter": {"tags": ["production"]}
}
```

No `user_ids` — resolves all enabled tokens tagged `production`. Combine with `user_ids` for narrower targeting.

---

##### Presentation options

| Field | Type | Default | Platform | What it does |
| --- | --- | --- | --- | --- |
| `subtitle` | `string` | — | iOS | Secondary text below the title |
| `sound` | `string` | `"default"` | Both | `"default"`, custom filename, or `null` |
| `badge` | `int` | — | iOS | App icon badge (`0` to clear) |
| `priority` | `string` | `"default"` | Both | `"default"`, `"normal"`, or `"high"` |
| `ttl` | `int` | — | Both | Seconds before message expires |
| `channel_id` | `string` | — | Android | Notification channel (created in app) |
| `category_id` | `string` | — | Both | Maps to action buttons registered in app |
| `thread_id` | `string` | — | Both | Groups notifications into a stack |
| `mutable_content` | `bool` | `false` | iOS | Allows Service Extension to modify before display |
| `content_available` | `bool` | `false` | iOS | Wakes app in background silently |

For curl commands of every pattern, see [NOTIFICATION_MESSAGE_TYPES.md](NOTIFICATION_MESSAGE_TYPES.md).

#### Recipient filter

Two targeting dimensions, combined with AND. Both optional. Empty filter sends to all enabled tokens.

| Dimension | Field | Type | Targets |
| --- | --- | --- | --- |
| **Identity** | `user_ids` | `string[]` | Specific users by ID |
| **Attributes** | `tags` | `string[]` | Groups — role, region, environment. Token must have **all** specified tags (AND logic) |

**Examples:**

- `{"user_ids": ["user-1"]}` — all of user-1's devices
- `{"user_ids": ["user-1", "user-2"]}` — multiple users
- `{"user_ids": ["user-1"], "tags": ["production"]}` — user-1's production devices only
- `{"tags": ["fleet-manager"]}` — all fleet-manager devices
- `{}` — all enabled tokens (use with care)

#### When to use tags

If your backend already knows the exact user IDs, `user_ids` is simpler. Tags are for when you need to target a group by attribute rather than identity.

**Example:** To notify all fleet managers about maintenance — without tags you resolve 5,000 user IDs and pass them as an array. With tags, you tag tokens with `"fleet-manager"` at registration and send with `{"tags": ["fleet-manager"]}`.

**Who sets them:**

- **App** sets `dev` / `production` based on build type — prevents test notifications reaching real users
- **Backend** sets everything else via `PATCH /push/tokens/{token_id}` (role, region, feature flags)

| Tag | Set by | Purpose |
| --- | --- | --- |
| `dev` / `production` | App | Environment isolation |
| `fleet-manager` / `driver` / `admin` | Backend | Role-based targeting |
| `uk` / `us` / `eu` | Backend | Regional targeting |
| `beta` / `v2-dashboard` | Backend | Feature-flag targeting |

- `GET /api/v1/notifications` — List recent logs (`?limit=` and `?offset=`).
- `GET /api/v1/notifications/{id}` — Specific log entry with delivery counts.

## Authentication

All endpoints (except health) require `X-API-Key` header. Server-to-server only — the calling backend provides `user_id` in payloads.

```bash
curl -H "X-API-Key: your-api-key" http://localhost:8001/api/v1/notifications
```

## Project Structure

```text
app/
├── api/routes/          # Endpoints
│   ├── health.py
│   ├── push_register.py
│   ├── push_send.py
│   └── push_unregister.py
├── core/                # Config, database, security
│   ├── config.py
│   ├── database.py
│   └── security.py
├── models/              # SQLModel models
│   ├── notification.py
│   └── push_token.py
├── services/
│   ├── delivery/        # Provider implementations
│   │   ├── base.py      # Abstract interface
│   │   └── expo.py      # Expo Push Service
│   └── notification_service.py
└── main.py
```

## Expo App Integration

Three things needed: environment config, a notifications hook, and a deep-link handler.

### 1. Environment config

```ts
export const PUSH_API = {
  baseURL: process.env.EXPO_PUBLIC_PUSH_API_URL ?? "http://localhost:8001/api/v1",
  apiKey: process.env.EXPO_PUBLIC_PUSH_API_KEY ?? "",
} as const;
```

Enable background notifications in `app.config.js`:

```js
["expo-notifications", { "enableBackgroundRemoteNotifications": true }]
```

### 2. Registration lifecycle

Mount `useNotifications()` at the app root. It should:

- **Sign-in:** request permissions, get Expo token via `getExpoPushTokenAsync`, `POST /push/tokens` with `user_id`, `platform`, `tags`
- **Sign-out:** `POST /push/tokens/unregister-by-token` with `user_id` and `token`

Auth is `X-API-Key` only. `user_id` comes from your session (e.g. the `UserID` from your login endpoint).

### 3. Deep-link handler

```ts
Notifications.addNotificationResponseReceivedListener((response) => {
  const data = response.notification.request.content.data;
  const deeplink = data.deeplink; // e.g. "events:evt-abc123"

  if (deeplink) {
    const [screen, id] = deeplink.split(":");
    // navigate — e.g. router.push(`/(tabs)/${screen}/${id}`)
  }
});
```

The `type` field drives behaviour: different rendering for `event_red_alert` vs `device_offline`, auto-open modals for `event_alert`, background cache invalidation for `sync_devices`.

### 4. Tags

At minimum tag by environment:

```ts
tags: __DEV__ ? ["dev"] : ["production"]
```

Backend sets role/region/feature tags via `PATCH /push/tokens/{token_id}`.

## Database Schema

Three tables, managed by SQLModel + Alembic. Default: SQLite (`push_notifications.db`). Set `DATABASE_URL` for PostgreSQL in production.

### `push_tokens`

One row per device. Core lookup table for resolving recipients.

| Column | Type | Description |
| --- | --- | --- |
| `id` | UUID | Primary key |
| `token` | string | Expo push token. Indexed |
| `platform` | string | `ios`, `android`, `web` |
| `user_id` | string | Owner. Indexed |
| `tags` | JSON | Labels for targeting (e.g. `["production", "driver"]`) |
| `enabled` | bool | `false` when receipt polling finds invalid token |
| `created_at` | datetime | First registered |
| `updated_at` | datetime | Last modified |

### `notification_logs`

Append-only audit log. One row per send.

| Column | Type | Description |
| --- | --- | --- |
| `id` | UUID | Primary key |
| `type` | string | e.g. `event_alert`, `guard_triggered` |
| `title` | string | Notification title |
| `body` | string | Notification body |
| `data` | JSON | Opaque payload |
| `deeplink` | string? | Deep-link string |
| `recipient_filter` | JSON | Filter used |
| `status` | string | `pending` → `sent` / `failed` / `partial` |
| `total_tokens` | int | Tokens resolved |
| `success_count` | int | Accepted by provider |
| `failure_count` | int | Rejected |
| `created_at` | datetime | When sent |

### `receipt_records`

Tracks delivery receipts for background polling.

| Column | Type | Description |
| --- | --- | --- |
| `id` | UUID | Primary key |
| `ticket_id` | string | Expo ticket ID. Indexed |
| `push_token_id` | string | FK to `push_tokens.id`. Indexed |
| `status` | string? | `ok`, `error` |
| `message` | string? | e.g. `DeviceNotRegistered` |
| `checked` | bool | Whether polled |
| `created_at` | datetime | When created |

## Database Migrations

```bash
make migrate                                              # run migrations
uv run alembic revision --autogenerate -m "description"   # new migration
```

## Design Decisions

**API-key-only auth** — Server-to-server use. The calling backend already knows its users, so no JWT needed. Shared API key proves the caller is authorised. `user_id` passed explicitly in payloads.

**Tag filtering in Python** — Tags are stored as JSON. Because JSON querying differs across SQLite and PostgreSQL, filtering happens in Python after the initial query. Database-agnostic at the cost of loading more rows for tag-filtered sends.

## Extending

### Delivery provider interface

All delivery goes through `DeliveryProvider` in `app/services/delivery/base.py`:

- `send_batch(message)` — deliver to a list of tokens
- `check_receipts(ticket_ids)` — poll delivery status

Expo (`expo.py`) is the default. Calling backends are fully decoupled — swapping the provider requires zero changes to any caller.

### Adding a provider (e.g. FCM or APNs)

1. Create `app/services/delivery/fcm.py` implementing `DeliveryProvider`
2. Register in `get_delivery_provider()` in `notification_service.py`
3. Set `DELIVERY_PROVIDER=fcm` in `.env`

The `token` field stores the native FCM/APNs token instead. Everything else — registration, filtering, logging, receipts — stays the same.

### Why not call Expo directly?

You could. But it couples your backend to the provider. If you migrate to APNs/FCM or add a second provider, every service that sends notifications changes.

This service decouples delivery from business logic. One stable API regardless of what's behind it. Provider changes, batching, rate limiting, receipt polling, token cleanup — all handled here.
