# Workflow Engine

A Flask application for defining and running DAG-based workflows against business objects. Users interact with workflow steps through a task queue; the engine auto-advances non-interactive steps.

---

## Core concepts

### Workflow

A named, directed acyclic graph (DAG) made up of **Steps** and **Edges**. Workflows are created in the UI and visualised with dagre.js layout + vis-network rendering.

### Step

A node in the DAG. Each step has:

| Field | Values | Meaning |
|---|---|---|
| `step_type` | `start`, `task`, `decision`, `end` | Role in the graph |
| `impl_type` | `UI`, `REST`, `Merge`, or blank | How the step is executed |
| `entity_type` | `Engagement`, `SleepStudy`, or blank | Business object this step operates on |
| `ui_name` | any UI name string, or blank | Pin a specific UI to this step (overrides step-name lookup) |

### Edge

A directed connection between two steps. Edges carry:

- **Label** — displayed on the DAG
- **Condition** — informational text (not evaluated by the engine)
- **State updates** — a JSON key/value dict applied to the business object when the edge is traversed

---

## Business objects

Two domain models are supported:

| Type | Fields |
|---|---|
| `SleepStudy` | `id`, `state` (JSON) |
| `Engagement` | `id`, `state` (JSON), `note` (text), `reference` (string) |

Objects are created by the engine when a process starts, or independently through the Engagements CRUD UI.

---

## Process engine

### Starting a process

`POST /workflows/<id>/start` creates a new **ProcessInstance** tied to a workflow and a fresh business object of the chosen type. The engine then enters the workflow's `start` step.

### Step execution (`_enter_step`)

When the engine enters a step it decides what to do based on `impl_type`:

- **`UI` step** — creates a pending `Task` so a user can interact. A snapshot of the available UIs is stored on the task at creation time (`tasks.uis` JSON column). Engine stops until the task is completed.
- **Non-UI step (REST, Merge, or blank) with one outgoing edge** — applies the edge's state updates and enters the next step immediately (auto-advance). Recursion is capped at 50 steps to guard against cycles.
- **Non-UI step with multiple outgoing edges** — creates a pending `Task` surfacing the decision to the user.
- **`end` step** — marks the process `completed`.
- **No outgoing edges** — marks the process `completed`.

### State updates

When the engine traverses an edge it merges the edge's `state_updates` dict into the business object's `state` JSON column. This is the only mechanism for the engine to write domain state automatically.

### Process statuses

| Status | Meaning |
|---|---|
| `running` | Active, waiting on a task |
| `completed` | Reached an end step or a step with no outgoing edges |
| `stopped` | A user cancelled a task |

---

## Task lifecycle

```
Workflow starts
      │
      ▼
Task created (pending, unassigned)
      │
      ▼  user visits /tasks
Expired assignments cleared
      │
      ▼  user clicks task row
POST /tasks/<id>/claim
  • assigned_to = current user
  • process_token = signed(task_id, timestamp)   ← itsdangerous
  • ready_at = now + 60 s
      │
      ▼  redirect
GET /tasks/form?process_token=…
  • token decoded & age checked (max 60 s)
  • task form rendered
      │
      ├─ token still valid ──▶  POST /tasks/submit
      │                           • process_token looked up in DB
      │                           • action_name from clicked button
      │                           • "Cancel" → process stopped
      │                           • anything else → task completed,
      │                             engine advances to next step
      │
      └─ token expired ──▶  flash warning, redirect to /tasks
                              (next task list load clears the assignment)
```

### Claim token

The `process_token` is a signed, timestamped value produced by `itsdangerous.URLSafeTimedSerializer`. The timestamp is embedded in the token — no separate expiry column is queried during submission.

`ready_at` is stored separately so the task list can sweep and release expired claims without decoding tokens. On every `/tasks` request the engine resets `assigned_to_id`, `process_token`, and `ready_at` to `NULL` for any pending task whose `ready_at ≤ now`.

### Task visibility

The task list shows only:
- Tasks with no assignee (`assigned_to_id IS NULL`)
- Tasks assigned to the current user

Tasks claimed by another user (within their 60-second window) are hidden.

---

## UI metadata system

Defines which forms and action buttons appear for a given step.

### EngagementService (`app/services/engagement.py`)

Maps step name → list of `UIDefinition` objects. Each `UIDefinition` has a name and a list of `UIAction` objects (name + Bootstrap button style).

```
STEP_UIS = {
    'start': [
        UIDefinition('Add Note',      actions=[Save, Cancel]),
        UIDefinition('Add Reference', actions=[Save, Cancel]),
    ]
}
```

### Entity registry (`app/services/entity_registry.py`)

Central map of entity type → label, fields, and serialised UI metadata. Consumed by:

- The workflow designer (entity browser in the add-step form)
- The engine (`_get_step_uis`) when creating tasks
- The task form renderer (`_resolve_uis`)

### UI resolution

When a task is created the engine calls `_get_step_uis(object_type, step_name, ui_name)`:

- If `step.ui_name` is set → return only that named UI, searched across all step keys
- Otherwise → return all UIs registered under the step name (lowercased)

The result is JSON-serialised into `tasks.uis` at creation time, making each task self-describing regardless of later service changes.

### Form submission

Each button in a UI form carries `name="action_name" value="<UIAction.name>"`. `POST /tasks/submit` reads `action_name` and routes:

- `"Cancel"` → stop process
- anything else → complete task, advance engine

---

## User management

All routes (except `/login`) require an authenticated session.

| Role | Capabilities |
|---|---|
| `user` | View and work tasks, manage engagements |
| `admin` | All of the above + create/edit/delete users |

A default `admin / admin` account is seeded on first run if no users exist.

### User management UI (`/users`, admin only)

- Create users with username, optional email, password, and role
- Edit email, role, active status, and password
- Delete any user except your own account

---

## Routes summary

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Workflow list |
| `POST` | `/workflows` | Create workflow |
| `GET` | `/workflows/<id>` | Workflow detail + DAG |
| `POST` | `/workflows/<id>/steps` | Add step |
| `PATCH` | `/workflows/<id>/steps/<id>` | Edit step |
| `DELETE` | `/workflows/<id>/steps/<id>` | Delete step |
| `POST` | `/workflows/<id>/edges` | Add edge |
| `PATCH` | `/workflows/<id>/edges/<id>` | Edit edge |
| `DELETE` | `/workflows/<id>/edges/<id>` | Delete edge |
| `GET` | `/api/workflows/<id>/graph` | DAG JSON for vis-network |
| `POST` | `/workflows/<id>/start` | Start a process |
| `GET` | `/tasks` | Task list (sweep + filter) |
| `POST` | `/tasks/<id>/claim` | Claim task, get process token |
| `GET` | `/tasks/form` | Task form (validated by process token) |
| `POST` | `/tasks/submit` | Submit task action |
| `GET` | `/engagements` | Engagement list |
| `POST` | `/engagements` | Create engagement |
| `PATCH` | `/engagements/<id>` | Update engagement |
| `DELETE` | `/engagements/<id>` | Delete engagement |
| `GET/POST` | `/login` | Login |
| `POST` | `/logout` | Logout |
| `GET` | `/users` | User list (admin) |
| `POST` | `/users` | Create user (admin) |
| `PATCH` | `/users/<id>` | Update user (admin) |
| `DELETE` | `/users/<id>` | Delete user (admin) |

---

## Data model

```
Workflow ──< Step
         ──< Edge (source_step → target_step)

ProcessInstance >── Workflow
                >── (object_type + object_id → SleepStudy or Engagement)
                ──< Task >── Step
                         >── User (assigned_to)

User
```

### Key columns

**Step**: `name`, `step_type`, `impl_type`, `entity_type`, `ui_name`

**Edge**: `source_step_id`, `target_step_id`, `name`, `condition`, `state_updates` (JSON)

**Task**: `status`, `uis` (JSON snapshot), `assigned_to_id`, `process_token`, `ready_at`

**ProcessInstance**: `status`, `current_step_id`

**User**: `username`, `email`, `password_hash`, `role`, `is_active`
