# Notification Message Types

Curl commands for every notification pattern this service supports. Examples use fleet/device tracking but the patterns apply to any domain.

## Setup

```bash
export API_URL="http://localhost:8001/api/v1"
export API_KEY="your-api-key"
export USER_ID="0e706a68-a065-11f0-9dd8-02f82d43eacb"
```

---

## 1. Basic notification

Title, body, default sound. No `presentation` needed.

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "device_offline",
    "title": "Device Offline",
    "body": "Van 01 has gone offline — last seen at 14 Baker Street",
    "data": {
      "device_id": "obj-123",
      "device_name": "Van 01"
    },
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

Standard push with title and body. Default system sound.

---

## 2. With deep link

Adds `deeplink` so the app knows which screen to open on tap. This service passes the value through untouched — the format is yours.

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "event_alert",
    "title": "Harsh Braking Detected",
    "body": "Van 01 — 42 mph on A4 near Hammersmith",
    "data": {
      "event_id": "evt-abc123",
      "device_id": "obj-123",
      "device_name": "Van 01",
      "event_type": "HarshBraking"
    },
    "deeplink": "events:evt-abc123",
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

On tap the app navigates to the event detail for `evt-abc123`. Convention: `screen:identifier` (e.g. `events:evt-123`, `devices:obj-123`, `settings`).

---

## 3. With subtitle (iOS)

Secondary line between title and body. Android ignores it.

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "trip_completed",
    "title": "Trip Completed",
    "body": "Baker Street to 10 Downing Street (12.4 mi, 34 min)",
    "data": {
      "device_id": "obj-123",
      "device_name": "Van 01",
      "trip_id": "trip-a1b2c3d4"
    },
    "deeplink": "device-trips:obj-123",
    "presentation": {
      "subtitle": "Van 01 · 12.4 mi"
    },
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

```text
Trip Completed
Van 01 · 12.4 mi              ← subtitle
Baker Street to 10 Downing...
```

Handy for adding context (device name, severity) without cluttering the body.

---

## 4. Custom sound

Plays a bundled sound file instead of the default tone. Set to `"default"` for the system sound, a filename for custom, or `null` for silent.

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "event_red_alert",
    "title": "COLLISION DETECTED",
    "body": "Van 01 — High severity impact on M4 Westbound",
    "data": {
      "event_id": "evt-xyz789",
      "device_id": "obj-123",
      "event_class": "RED"
    },
    "deeplink": "events:evt-xyz789",
    "presentation": {
      "sound": "urgent_alert.wav"
    },
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

The sound file must be bundled in the app's assets. If it doesn't exist the system default plays.

---

## 5. Rich notification (image)

Image thumbnail on expand (long-press). Requires `mutable_content: true` and a Notification Service Extension in the app.

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "media_event",
    "title": "Event Video Captured",
    "body": "Van 01 — Harsh Braking video uploaded",
    "data": {
      "device_id": "obj-123",
      "device_name": "Van 01",
      "event_id": "evt-abc123",
      "image_url": "https://api.example.com/events/evt-abc123/thumbnail.jpg"
    },
    "deeplink": "events:evt-abc123",
    "presentation": {
      "mutable_content": true
    },
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

- `mutable_content: true` routes the notification through the Notification Service Extension before display
- The extension reads `image_url` from `data`, downloads it, and attaches it

Without the extension this appears as a plain text notification.

---

## 6. Action buttons

Buttons on expand (long-press iOS, swipe Android). Server sends a `category_id`; the app defines which buttons appear.

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "guard_triggered",
    "title": "Guard Alert: Van 01",
    "body": "Vehicle moved outside guard perimeter",
    "data": {
      "device_id": "obj-123",
      "device_name": "Van 01",
      "event_id": "evt-guard456"
    },
    "deeplink": "devices:obj-123",
    "presentation": {
      "category_id": "guard_alert",
      "priority": "high",
      "sound": "urgent_alert.wav"
    },
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

### App-side setup (required)

Without this the notification appears without buttons:

```ts
import * as Notifications from "expo-notifications";

Notifications.setNotificationCategoryAsync("guard_alert", [
  { identifier: "view_live", buttonTitle: "View Live" },
  { identifier: "dismiss", buttonTitle: "Dismiss", options: { isDestructive: true } },
]);

Notifications.setNotificationCategoryAsync("event_alert", [
  { identifier: "view_event", buttonTitle: "View Event" },
  { identifier: "view_map", buttonTitle: "View on Map" },
]);
```

Handle taps:

```ts
Notifications.addNotificationResponseReceivedListener((response) => {
  const actionId = response.actionIdentifier;
  const data = response.notification.request.content.data;

  if (actionId === "view_live") {
    // Navigate to live video for data.device_id
  } else if (actionId === "view_event") {
    // Navigate to event detail for data.event_id
  } else if (actionId === "view_map") {
    // Navigate to device on map for data.device_id
  }
});
```

| Responsibility | Who | Example |
| --- | --- | --- |
| Which category | Server (`category_id`) | `"guard_alert"` |
| Which buttons | App (`setNotificationCategoryAsync`) | "View Live", "Dismiss" |
| What happens on tap | App (response listener) | Navigate, call API, etc. |

---

## 7. Silent / data-only

Wakes the app in background without showing anything. No `title` or `body`.

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "sync_devices",
    "data": {"resource": "devices", "action": "refresh"},
    "presentation": {
      "content_available": true,
      "sound": null
    },
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

Use cases: cache invalidation, background data sync, feature flag updates.

---

## 8. Grouped / threaded

Notifications sharing a `thread_id` collapse into one stack. Send these in sequence to see the effect.

**Message 1:**

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "event_alert",
    "title": "Harsh Braking",
    "body": "Van 01 — 38 mph on A40 near Acton",
    "data": {"event_id": "evt-001", "device_id": "obj-123"},
    "deeplink": "events:evt-001",
    "presentation": {"thread_id": "device-obj-123"},
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

**Message 2:**

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "event_alert",
    "title": "Speeding",
    "body": "Van 01 — 52 mph in a 30 zone on A40",
    "data": {"event_id": "evt-002", "device_id": "obj-123"},
    "deeplink": "events:evt-002",
    "presentation": {"thread_id": "device-obj-123"},
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

**Message 3:**

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "device_offline",
    "title": "Device Offline",
    "body": "Van 01 has gone offline",
    "data": {"device_id": "obj-123", "device_name": "Van 01"},
    "deeplink": "devices:obj-123",
    "presentation": {"thread_id": "device-obj-123"},
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

iOS groups all three because they share `thread_id`. Convention: `{entity}-{id}` (e.g. `device-obj-123`, `order-456`). See [Threading Strategy](#threading-strategy) below.

---

## 9. Badge update

Set or clear the app icon badge. Sent silently.

**Set to 3:**

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "badge_update",
    "data": {},
    "presentation": {
      "badge": 3,
      "content_available": true,
      "sound": null
    },
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

**Clear:**

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "badge_clear",
    "data": {},
    "presentation": {
      "badge": 0,
      "content_available": true,
      "sound": null
    },
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

Can be combined with any visible notification.

---

## 10. High-priority with TTL

Bypasses battery optimisation for immediate delivery. `ttl` sets how long the message lives if the device is unreachable — after that the provider discards it.

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "guard_triggered",
    "title": "Guard Alert: Van 01",
    "body": "Vehicle moved outside guard perimeter",
    "data": {
      "device_id": "obj-123",
      "device_name": "Van 01",
      "event_id": "evt-guard456"
    },
    "deeplink": "devices:obj-123",
    "presentation": {
      "priority": "high",
      "ttl": 60,
      "sound": "urgent_alert.wav"
    },
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

`priority: "high"` delivers immediately even on Android Doze. `ttl: 60` expires the message after 60 seconds — useful when a stale alert is worse than none.

---

## 11. Combined rich notification

Every presentation feature in one payload: image, action buttons, subtitle, custom sound, threading, high priority, TTL.

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "event_red_alert",
    "title": "COLLISION DETECTED",
    "body": "Van 01 — High severity impact on M4 Westbound",
    "data": {
      "event_id": "evt-xyz789",
      "device_id": "obj-123",
      "device_name": "Van 01",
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
    "recipient_filter": {"user_ids": ["'"$USER_ID"'"]}
  }' | python3 -m json.tool
```

The "kitchen sink" — handy for verifying all features end-to-end. In practice most notifications use 2–3 of these.

---

## 12. Broadcast to tag group

Send to everyone matching a tag without specifying user IDs.

### All production users

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "system_announcement",
    "title": "Scheduled Maintenance",
    "body": "The service will be briefly unavailable tonight 02:00–02:30 GMT.",
    "data": {
      "announcement_id": "ann-789"
    },
    "recipient_filter": {"tags": ["production"]}
  }' | python3 -m json.tool
```

Every enabled token tagged `production` receives it.

### Narrowed — tag + user IDs

Both filters are AND-ed. Useful for testing a broadcast on your own device first.

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "system_announcement",
    "title": "Firmware Update Available",
    "body": "New firmware is ready for your devices. Update from Settings.",
    "data": {
      "announcement_id": "ann-102"
    },
    "recipient_filter": {
      "user_ids": ["'"$USER_ID"'"],
      "tags": ["production"]
    }
  }' | python3 -m json.tool
```

Tags avoid your backend resolving thousands of user IDs on every broadcast.

---

## Threading Strategy

The key question: does the user care about the **entity** or the **event type**?

### Group by entity

Users think in terms of entities — a device, an order, a conversation. Group by entity so all activity for it collapses into one stack.

**Convention:** `{entity}-{id}` — e.g. `device-obj-123`, `order-456`, `ticket-789`.

| Notification | Thread ID | Why |
| --- | --- | --- |
| Device online/offline | `device-{id}` | Online/offline pairs collapse together |
| Safety events | `device-{id}` | Driving events for the same vehicle |
| Guard alerts | `device-{id}` | Security alerts alongside device status |
| Media / trips / geofences | `device-{id}` | All relate to one device |

A user managing 20 devices sees at most 20 groups. Expanding a group shows the timeline for that device.

### Standalone — no thread

| Notification | Why |
| --- | --- |
| System announcements | Each is distinct |
| Account security | Should stand out individually |
| Silent / data-only | Invisible |

### Why not group by event type?

Grouping by type (e.g. `thread_id: "events"`) loses entity context ("3 driving events" tells you nothing), hides urgency (a collision buried alongside a minor speeding alert for a different vehicle), and doesn't match the app's entity-centric navigation.

```text
┌─────────────────────────────────────────┐
│ Your App                                │
│                                         │
│ ▼ Van 01 (3)                            │
│   Device Online — back online, Baker St │
│   Harsh Braking — 42 mph, A4           │
│   Device Offline — last at Baker St     │
│                                         │
│ ▼ Van 07 (2)                            │
│   Trip Completed — 12.4 mi              │
│   Device Offline                        │
│                                         │
│ Scheduled Maintenance            (solo) │
│ Service unavailable 02:00–02:30 GMT     │
└─────────────────────────────────────────┘
```

Each group is a timeline for that entity.

---

## Tag Strategy — Mapping to Organisation Hierarchy

This service doesn't know about your org/customer hierarchy — it just stores tags on tokens. Your backend sets those tags so that at send-time you can target by hierarchy level without resolving user IDs.

### Tag convention

Use prefixes so tags are self-describing and don't collide:

| Tag pattern | Example | Set by | Purpose |
| --- | --- | --- | --- |
| `org:{orgId}` | `org:090f99e5-...` | Backend | All users under this organisation |
| `customer:{customerId}` | `customer:abc123-...` | Backend | All users under this customer |
| `role:{role}` | `role:cadmin` | Backend | All users with this role |
| `region:{code}` | `region:uk` | Backend | Regional targeting |
| `env:{env}` | `env:production` | App | Environment isolation |

### Who sets what

The **app** sets `env:production` or `env:dev` at registration — it knows its own build type.

Your **backend** enriches the token after login via `PATCH /push/tokens/{token_id}`, because the backend knows the user's org, customer, and role:

```bash
curl -s -X PATCH "$API_URL/push/tokens/TOKEN_ID_HERE" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "tags": ["env:production", "org:090f99e5", "customer:abc123", "role:cadmin"]
  }' | python3 -m json.tool
```

### Broadcast examples

**All users in an organisation:**

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "system_announcement",
    "title": "Scheduled Maintenance",
    "body": "Platform maintenance tonight 02:00–02:30 GMT.",
    "recipient_filter": {"tags": ["org:090f99e5"]}
  }' | python3 -m json.tool
```

**All users under a specific customer:**

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "firmware_update",
    "title": "Firmware Update Available",
    "body": "New firmware ready for your devices.",
    "recipient_filter": {"tags": ["customer:abc123"]}
  }' | python3 -m json.tool
```

**All customer admins across the platform:**

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "system_announcement",
    "title": "New Reports Feature",
    "body": "Trip history reports are now available.",
    "recipient_filter": {"tags": ["role:cadmin"]}
  }' | python3 -m json.tool
```

**Customer admins in a specific org (narrowed):**

```bash
curl -s -X POST "$API_URL/notifications/send" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "type": "system_announcement",
    "title": "Org-Level Policy Change",
    "body": "New speed threshold policy applies from Monday.",
    "recipient_filter": {"tags": ["org:090f99e5", "role:cadmin"]}
  }' | python3 -m json.tool
```

### Hierarchy mapping

| Target | `recipient_filter` |
| --- | --- |
| Everyone in org | `{"tags": ["org:090f99e5"]}` |
| Everyone under a customer | `{"tags": ["customer:abc123"]}` |
| All admins in org | `{"tags": ["org:090f99e5", "role:cadmin"]}` |
| All drivers under a customer | `{"tags": ["customer:abc123", "role:driver"]}` |
| One specific user | `{"user_ids": ["47af4559-..."]}` |
| One user, production only | `{"user_ids": ["47af4559-..."], "tags": ["env:production"]}` |
| All production users | `{"tags": ["env:production"]}` |

> **Note:** When multiple tags are provided, the service matches tokens that have **all** of them (AND logic). To send the same notification to two unrelated groups, send two requests.

### Onboarding a user — what tags to set and when

Tags are set in two stages: the **app** sets what it knows at registration time, and your **backend** enriches with hierarchy context after login.

#### Step 1: App registers the push token

The mobile app calls `POST /push/register` after the user grants notification permissions. At this point the app knows its environment but nothing about the org hierarchy:

```bash
curl -s -X POST "$API_URL/push/register" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "token": "ExponentPushToken[xxxx]",
    "platform": "ios",
    "user_id": "47af4559-...",
    "tags": ["env:production"]
  }' | python3 -m json.tool
```

At this stage the token only has `env:production`. It can receive notifications targeted by `user_ids`, but not by org/customer/role tags.

#### Step 2: Backend enriches tags after login

Your backend calls `GetUsers` (or equivalent) to resolve the user's full profile — org, customer, role. It then patches the token with the complete tag set:

```bash
curl -s -X PATCH "$API_URL/push/tokens/TOKEN_ID_HERE" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "tags": [
      "env:production",
      "org:090f99e5",
      "customer:abc123",
      "role:cadmin"
    ]
  }' | python3 -m json.tool
```

Now the token is fully tagged and reachable by any combination of org, customer, role, or environment.

#### Which tags to set per role

| Role | Tags to set | Example |
| --- | --- | --- |
| `XADMIN` | `env`, `org` (home org), `role:xadmin` | `["env:production", "org:090f99e5", "role:xadmin"]` |
| `OADMIN` | `env`, `org`, `role:oadmin` | `["env:production", "org:090f99e5", "role:oadmin"]` |
| `RESELLER` | `env`, `org`, `customer` (reseller), `role:reseller` | `["env:production", "org:090f99e5", "customer:res-001", "role:reseller"]` |
| `CADMIN` | `env`, `org`, `customer`, `role:cadmin` | `["env:production", "org:090f99e5", "customer:abc123", "role:cadmin"]` |
| `COPER` | `env`, `org`, `customer`, `role:coper` | `["env:production", "org:090f99e5", "customer:abc123", "role:coper"]` |
| `DRIVER` | `env`, `org`, `customer`, `role:driver` | `["env:production", "org:090f99e5", "customer:abc123", "role:driver"]` |
| `INTEGRATOR` | `env`, `org`, `role:integrator` | `["env:production", "org:090f99e5", "role:integrator"]` |

#### When to update tags

| Event | Action |
| --- | --- |
| **First login** | Register token (app), then enrich tags (backend) |
| **Role change** | Backend patches token with updated `role:` tag |
| **Customer switch** (admin navigating hierarchy) | Backend patches token with new `customer:` tag if you want notifications to follow the selected customer |
| **User moves to different org** | Backend patches token — replace `org:` and `customer:` tags |
| **App reinstall / new device** | New token registered, old one expires naturally via receipt polling. Backend enriches the new token on next login |

#### Sequence

```text
┌──────────┐     ┌──────────────┐     ┌──────────────────┐
│  Mobile   │     │  Your        │     │  Push Notification│
│  App      │     │  Backend     │     │  Service          │
└────┬─────┘     └──────┬───────┘     └────────┬──────────┘
     │                   │                      │
     │ 1. User grants    │                      │
     │    permissions     │                      │
     │                   │                      │
     │ 2. POST /push/register ────────────────► │
     │    {token, user_id, tags: [env:prod]}    │
     │                   │                      │
     │ 3. Login ────────►│                      │
     │    ◄── {UserID,   │                      │
     │     Role, Org...} │                      │
     │                   │                      │
     │                   │ 4. PATCH /push/tokens │
     │                   │    {tags: [env:prod,  │
     │                   │     org:x, customer:y,│
     │                   │     role:cadmin]} ───►│
     │                   │                      │
     │                   │    Token fully tagged │
     │                   │    ◄── 200 OK ────── │
     │                   │                      │
     │                   │ 5. POST /notifications│
     │                   │    /send {tags:       │
     │                   │    [org:x,            │
     │                   │     role:cadmin]} ───►│
     │                   │                      │
     │ ◄── push notification ◄──── Expo ◄────── │
     │                   │                      │
```

---

## Quick Reference

| # | Pattern | Key `presentation` fields | Example `type` |
| --- | --- | --- | --- |
| 1 | Basic | (none) | `device_offline` |
| 2 | Deep link | — | `event_alert` |
| 3 | Subtitle | `subtitle` | `trip_completed` |
| 4 | Custom sound | `sound` | `event_red_alert` |
| 5 | Rich image | `mutable_content` | `media_event` |
| 6 | Action buttons | `category_id` | `guard_triggered` |
| 7 | Silent | `content_available`, `sound: null` | `sync_devices` |
| 8 | Grouped | `thread_id` | `event_alert` |
| 9 | Badge | `badge` | `badge_update` |
| 10 | High-priority + TTL | `priority`, `ttl` | `guard_triggered` |
| 11 | Combined rich | all of the above | `event_red_alert` |
| 12 | Broadcast | — (`recipient_filter.tags`) | `system_announcement` |

## Presentation Options

| Field | Type | Default | Platform | What it does |
| --- | --- | --- | --- | --- |
| `subtitle` | `string` | — | iOS | Secondary text below the title |
| `sound` | `string` | `"default"` | Both | `"default"`, custom filename, or `null` |
| `badge` | `int` | — | iOS | App icon badge (`0` to clear) |
| `priority` | `string` | `"default"` | Both | `"default"`, `"normal"`, or `"high"` |
| `ttl` | `int` | — | Both | Seconds before the message expires |
| `channel_id` | `string` | — | Android | Notification channel (created in app) |
| `category_id` | `string` | — | Both | Maps to action buttons registered in app |
| `thread_id` | `string` | — | Both | Groups notifications into a stack |
| `mutable_content` | `bool` | `false` | iOS | Allows Service Extension to modify before display |
| `content_available` | `bool` | `false` | iOS | Wakes app in background silently |

## Deep Link Routing

Format is up to you. A `screen:identifier` convention works well:

| Pattern | Screen | Notes |
| --- | --- | --- |
| `events:{eventId}` | Event detail | Opens specific event |
| `devices:{deviceId}` | Device overview | Map + info |
| `device-trips:{deviceId}` | Trips tab | Latest trip selected |
| `device-media:{deviceId}` | Media tab | Latest at top |
| `settings` | Settings | Account info |
| (none) | Last active | App opens as-is |

## Checking Results

```bash
# Recent notifications
curl -s "$API_URL/notifications?limit=10" \
  -H "X-API-Key: $API_KEY" | python3 -m json.tool

# Specific notification by ID
curl -s "$API_URL/notifications/NOTIFICATION_ID_HERE" \
  -H "X-API-Key: $API_KEY" | python3 -m json.tool
```
