# S-D: Promotion write/read contract on local OSS Flagsmith

Written 2026-11-26 from Flagsmith `main` source (fetched with `gh api repos/Flagsmith/flagsmith/contents/...`) plus the swagger spec in the scratchpad (`swagger.yaml`, 31,013 lines, fetched from api.flagsmith.com; it mirrors main, so it is not a SaaS-only surface). Reuses S-B (auth, identities, transient-identity verification) and ideas/2 (the `__future__` endpoint findings). It does not repeat them.

Labels: **SRC** = read in main source this session. **SPEC** = read in the swagger file. **NOTE** = carried from S-B or ideas/2 and not re-read. **LIVE?** = only a running instance settles it.

All paths below are under `api/` in the repo (so `features/future/views.py` means `api/features/future/views.py`).

---

## 0. Headline findings (what changes the design)

1. **One `__future__` request is atomic per flag.** `update_flag` wraps the environment default, every segment override and every variant weight in a single `transaction.atomic()` (`features/future/services.py`, SRC). On a v2 environment the same transaction creates a draft version and publishes it. So "default first or overrides first" is only a question for the classic fallback. With `__future__`, the only multi-call gap is between flags.
2. **PATCH merges segment overrides by `segment.id`; it does not replace the list.** Overrides you do not name are untouched. **PUT replaces**: any non-system override not named is deleted (SRC, section 1.2).
3. **Variant ids are per feature, shared by every environment.** Only the weights are per environment (and per segment override). So weights copy across environments of one project by plain id (SRC, section 6).
4. **PATCH has a trap.** Creating an override via PATCH without an explicit `priority` starts the default from 0 and ignores existing priorities, so it can hit `DuplicatePriorityError` (400, whole request rolled back). Always send explicit priorities (SRC, section 1.2).
5. **Same-project environments share segments**, so "create missing segments by name" is only needed for cross-project promotion. Same-project promotion maps segment ids 1:1.
6. **There is no ETag, If-Match or version counter** on any of these endpoints (`gh search code 'If-Match'` returned nothing; the only `ETag` hit is a migration filename). Optimistic locking has to be our own read-compare-write (section 4).
7. **Correction to ideas/2:** a v2-versioned environment can be switched back. `POST /api/v1/environments/{api_key}/disable-v2-versioning/` exists (202, async) (`environments/views.py` L299-L318, SRC). ideas/2 said it cannot be switched off.

---

## 1. The `__future__` endpoint, exactly (Q1)

Routes (`api/urls/future.py`, SRC; also SPEC lines 14 and 115). Mounted at `/api/__future__/`.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/__future__/environments/{environment_key}/features/{feature_id}/` | read |
| PATCH | same | merge write |
| PUT | same | replace write |
| DELETE | `/api/__future__/environments/{environment_key}/features/{feature_id}/segment-overrides/{segment_id}/` | removes one override, returns the flag |

`environment_key` is the environment's **client-side `api_key`** (`get_environment` does `Environment.objects.get(api_key=...)`, `environments/services.py`, SRC), not its numeric id. `feature_id` is the integer feature id. Auth: `IsAuthenticated` plus per-environment permissions (`features/future/permissions.py`, SRC). Spec security is `tokenAuth` or `Master API Key` (SPEC L31-L33). The module docstring says "Experimental ... subject to change" (SRC).

### 1.1 Serializer fields

Read from `features/future/serializers.py`, `types.py`, `mappers.py` (SRC).

**GET response (and every write's response)**

```json
{
  "environment_default": {
    "enabled": true,
    "value": {"type": "string", "value": "abc"},
    "variants": [{"id": 12, "weight": 30.0}]
  },
  "segment_overrides": [
    {"segment": {"id": 7}, "priority": 0, "enabled": true,
     "value": {"type": "string", "value": "x"}, "variants": []}
  ]
}
```

- `value` is `null` when the flag has no value. `type` is one of `FeatureValueType` (`string`, `integer`, `boolean` per the ideas/2 spec read). Booleans come back as the strings `"true"` / `"false"`; everything is a string in `value` (`map_flag_value`).
- `variants` is empty for non-multivariate flags and is sorted by variant id.
- `segment_overrides` is sorted by `(priority, segment id)`.
- **No `updated_at`, no version, no override row id** in the response. Identity overrides are not included ("Identity overrides are unsupported", `_get_feature_states`).
- It reads the live state via `get_environment_flags_list`, which handles v1 and v2. A scheduled future-dated state is not shown.

**PATCH/PUT request body** (all keys optional; `UpdateFlagSerializer`)

| Field | Type | Rules |
|---|---|---|
| `environment_default.enabled` | bool | optional |
| `environment_default.value` | `{type, value}` or `null` | `null` clears the value. `value` is validated with `FeatureStateValue().set_value(value, type)`. `value` string may be blank. |
| `environment_default.variants` | `[{id:int, weight:float 0-100}]` | see `check_variants` below |
| `segment_overrides[]` | list | `segment.id` must be a live segment of the feature's project ("Segment not found." 400). Duplicate ids in one request: 400 "Duplicate segment: N." |
| `segment_overrides[].priority` | int >= 0 | optional |
| `segment_overrides[].enabled/value/variants` | as above | optional |

`check_variants` (SRC): the feature must be MULTIVARIATE ("Feature is not multivariate."); no duplicate ids; every id must be one of the feature's options ("Variant not found: N."); **every option must be present** ("Must include all feature's variants."); the total weight must be <= 100.

On **PUT**, `EnvironmentDefaultSerializer.validate` additionally rejects an MV feature with `environment_default` but no `variants`.

### 1.2 PATCH vs PUT semantics (from `update_flag`, `_write_*` in `services.py`, SRC)

An empty body writes nothing and returns the current flag (`writes_nothing`).

| Part | PATCH (`replace=False`) | PUT (`replace=True`) |
|---|---|---|
| `environment_default` absent | untouched | untouched (PUT only resets what is **inside a part you send**) |
| `environment_default` present | `enabled` only if given; `value` only if the key is present; `variants` only if given (and then the full set) | `enabled` defaults to **False** if omitted; `value` is **cleared** if omitted; MV requires `variants` |
| `segment_overrides` absent | untouched | untouched |
| `segment_overrides: [...]` | **merge by segment id**: named existing overrides are updated in place (only the given fields); named missing ones are created; unnamed overrides are left alone | **replace**: named ones are written with omitted fields reset to the environment default's enabled/value/variants; **unnamed non-system overrides are deleted** |
| `segment_overrides: []` | no-op | **deletes all non-system overrides** |
| New override with fields omitted (both verbs) | created with `enabled` = default's enabled; omitted value and variants are copied from the environment default (because `replace or created`) | same |
| `priority` omitted on create | `default_priorities` counts up from 0 and **skips only priorities held by kept overrides, which is none in PATCH** (`held_priorities` is empty unless `replace`). Existing override at priority 0 means a duplicate priority, then `_check_priorities` raises `DuplicatePriorityError` (400), whole transaction rolled back | same code, but unnamed overrides are deleted first, so it normally works |
| `priority` on an existing override | written as given; a clash raises 400 `Duplicate priority: N.`; there is no shifting of other overrides (unlike the classic API) | same |

Order inside the transaction: environment default is written first, then segment overrides (so PUT's "copy from environment default" sees the **new** default). System segments (identity-override carriers) are protected: `overwrite_system_segment_overrides=False` is hard-coded in the view, so those overrides are neither changed nor deleted by PUT.

Consequences for promotion:
- To **mirror A to B exactly** (including removing B-only overrides): `PUT` with the full object read from A. The diff must show the deletions, because PUT deletes silently.
- To apply **selected parts only**: `PATCH`, naming every field and an explicit `priority` for each override.
- Idempotence: a PATCH or PUT with explicit values converges to the same state if repeated. On a v2 environment each repeat still publishes a new version, so compare first and skip no-ops.

### 1.3 v1 (non-versioned) vs v2 environment

`_create_draft_version` returns `None` when `use_v2_feature_versioning` is false, and the writes go straight onto the live `FeatureState` rows. When it is true, the code creates an `EnvironmentFeatureVersion` draft, writes into the draft's cloned states, then `version.publish(published_by=..., published_by_api_key=...)` in the same transaction (SRC). **The endpoint works on both**, so the "TEST ON DAY ONE 2" item in ideas/2 is answered by source; still run it once (section C).

### 1.4 Change-requests refusal

`_check_change_requests_disabled` (`features/future/views.py`, SRC): if `environment.is_workflow_enabled` (that is, `minimum_change_request_approvals is not None`, `environments/models.py` L244), PATCH, PUT and DELETE raise `ChangeRequestsEnabledError`: **HTTP 409**, `default_code="change_requests_enabled"`, `detail` "Cannot make this change where change requests are enabled." (`core/exceptions.py` L18, SRC). The condition is the environment field, not a plan check. It is evaluated after permission checks and before body validation. GET is never refused. Pre-flight: read `minimum_change_request_approvals` from the environment object and refuse to plan a write when it is not null.

### 1.5 Other error shapes (SRC)

- Unknown environment key: `EnvironmentNotFoundError` (404). A caller with no read or write permission also gets this, by design.
- Caller lacks `UPDATE_FEATURE_STATE` or `MANAGE_SEGMENT_OVERRIDES` for a property they sent: 403.
- DELETE of a non-existent override: 404 "Segment override not found."
- Segment override limit (`exceeds_segment_override_limit`) only applies when `is_edge_enabled()`; it is off for plain Docker OSS (SRC `feature_segments/limits.py`).

---

## 2. Segment overrides, the classic way (Q2, fallback)

All SRC unless marked.

| Purpose | Call | Details |
|---|---|---|
| Create override row | `POST /api/v1/features/feature-segments/` | body `{feature, segment, environment}`; `priority` is **read-only** on create (`FeatureSegmentCreateSerializer`). v1 env: 400 "The flag is already overridden for this segment." if one exists. System segments refused. Not idempotent. |
| Set the override's state | `POST /api/v1/features/featurestates/` with `{feature, environment, feature_segment: <fs id>, enabled, feature_state_value:{...}, multivariate_feature_state_values:[{multivariate_feature_option, percentage_allocation}]}`; then `PUT /api/v1/features/featurestates/{id}/` | `WritableNestedFeatureStateSerializer`. On a **v2 environment** direct writes raise `DirectFeatureStateWriteNotAllowedError` (`require_direct_state_write`, `features/versioning/versioning_service.py`) unless the row belongs to an unpublished draft version. Status code of that error not read. |
| Order overrides | `POST /api/v1/features/feature-segments/update-priorities/` body `[{id, priority}]` | duplicates in the list: 400. All ids must be one feature and one environment. Needs `MANAGE_SEGMENT_OVERRIDES`. |
| List overrides | `GET /api/v1/features/feature-segments/?environment=<id>&feature=<id>` | returns `id, segment, priority, segment_name, is_feature_specific, is_system_segment`. On v2 it filters to the current live version. |
| Delete override (undo) | `DELETE /api/v1/features/feature-segments/{id}/` | `perform_destroy` calls `delete_segment_override` for live overrides, so it is atomic and publishes a version on v2. I did not see the change-request check in this path (the check lives in the `__future__` view only); treat as **LIVE?**. |
| Older nested route | `POST /api/v1/environments/{key}/features/{feature_pk}/create-segment-override/` | **NOTE only**, from ideas/2; not re-read. |

Fallback is roughly 3 calls per override against 1 call per flag, and it is not atomic. Use only if `__future__` fails day-one tests.

---

## 3. Segments, mapping by name (Q3)

- **Project-scoped, shared by all environments of the project.** `Segment.project` FK; `SegmentViewSet` is nested under `projects/{project_pk}`; override rows (`FeatureSegment`) hold `segment` + `environment` (SRC `segments/views.py`, `features/models.py`). The `__future__` serializer checks the segment belongs to the feature's project (`Segment.live_objects.filter(id=..., project_id=feature.project_id)`).
- **List:** `GET /api/v1/projects/{project_pk}/segments/` (SPEC L17919). Query params (`SegmentListQuerySerializer`): `q` (name icontains), `identity`, `include_feature_specific` (**default true**). Excludes system segments and non-canonical versions (`Segment.live_objects`, `is_system_segment=False`). Paginated (`CustomPagination`). Rows carry `id, uuid, name, description, project, feature, version_of, rules, has_overrides, managed_by, cohort, updated_at`.
- **Feature-specific segments:** a `Segment.feature` FK, not a separate endpoint. Listed in the same call by default; pass `include_feature_specific=false` to hide them. Classic override creation validates that a feature-specific segment is only used for its own feature (`FeatureSegmentCreateSerializer`). The row's `feature` field (or `is_feature_specific` on feature-segment rows) is the flag.
- **Create:** `POST /api/v1/projects/{project_pk}/segments/`. `SegmentSerializer` fields: `name`, `description`, `rules` (**required, non-empty**), `feature` (optional), `metadata`. Rule shape (`segments/serializers.py`, depth cap `SEGMENT_RULES_MAX_DEPTH = 2`):

```json
{"name": "beta-testers", "description": "",
 "rules": [{"type": "ALL", "conditions": [],
            "rules": [{"type": "ANY",
                       "conditions": [{"operator": "EQUAL", "property": "plan", "value": "pro"}]}]}]}
```

  - `type`: `ALL` | `ANY` | `NONE`. `operator` (SPEC L20000-L20034): `EQUAL, GREATER_THAN, LESS_THAN, CONTAINS, GREATER_THAN_INCLUSIVE, LESS_THAN_INCLUSIVE, NOT_CONTAINS, NOT_EQUAL, REGEX, PERCENTAGE_SPLIT, MODULO, IS_SET, IS_NOT_SET, IN`. `value` is coerced to a string (`ConditionSerializer.to_internal_value`).
  - Copy rules from A's segment read (`rules` as returned by list/retrieve), stripping `id` fields on rules and conditions before POST.
- **Name uniqueness:** I did not find a uniqueness constraint on `Segment.name` in the model or serializer. **LIVE?** Always look up by name (`q=`) before creating and treat the first exact match as the target; never blind-create.
- **Updates to existing segments are blocked** (409 `ChangeRequestsEnabledError`) when the *project* has change requests on (`segments/views.py` L255-L270). Create is not.
- **Cross-project promotion** needs this name mapping plus a variant mapping (section 6); same-project promotion needs neither. The comparison-across-projects feature is open upstream (#3751 per ideas/2).

---

## 4. Reading a whole environment for the diff (Q4)

| Option | Calls | What it gives | What it lacks |
|---|---|---|---|
| **Environment document** `GET /api/v1/environments/{api_key}/document/` (SPEC L2007, `environments/views.py` L291, SRC) | 1 per environment | auth: tokenAuth or Master API Key (admin route, **not** the `ser.` SDK-key route from S-B). `feature_states[]` (env defaults) each with `feature{id,name,type}`, `enabled`, `feature_state_value` (untyped int, bool or string), `featurestate_uuid`, `multivariate_feature_state_values[{id, percentage_allocation, multivariate_feature_option{...}}]`; `project.segments[]` each with `id, name, rules, feature_states[]` (the segment overrides, with `feature_segment.priority`); `identity_overrides[]` | **no `updated_at`**; value types are lost; identity overrides inflate the payload; may be cached (`CACHE_ENVIRONMENT_DOCUMENT_SECONDS` / persistent mode, default value not read) |
| Features list `GET /api/v1/projects/{id}/features/?environment={env_id}&page_size=...` (SRC `features/views.py` L174) | 1 (or a few pages) per environment | `id, name, type, tags (ids), is_archived, multivariate_options[], environment_feature_state{id, feature_state_value, environment, identity, feature_segment, enabled}`, `num_segment_overrides`, `last_modified_in_current_environment` (**v2 only**) | no variant weights, no override contents, no `updated_at` |
| Per-flag `GET /api/__future__/.../features/{id}/` | 1 per flag | the exact write shape (typed values, weights, overrides) | no timestamp; N calls |
| Env defaults `GET /api/v1/environments/{key}/featurestates/?feature=<id>` | 1 per flag | `FeatureStateSerializerBasic` = all model fields except `mv_hashing_salt`, so it **does include `updated_at`, `version`, `live_from`, `multivariate_feature_state_values`** (SRC `features/serializers.py` L674-L687) | defaults only (filters `feature_segment=None, identity=None`) |
| Override rows `GET /api/v1/features/featurestates/?environment=<id>&feature=<id>` (filterset env, feature, feature_segment) | 1 per flag | same serializer family with `updated_at`, includes identity rows | on v2 I did not verify it is limited to the live version (**LIVE?**) |

**Fewest calls for the whole diff:** 2 document calls (A and B) + 1 features list (names, tags, types, MV options, ids) + 1 tags list + 1 segments list, about 5 calls total, independent of flag count. Then one `__future__` GET per flag that the plan will write (for the exact snapshot and typed values).

**Drift and locking.** There is no ETag or If-Match (searched). What exists:
- `updated_at` on feature states via the per-flag routes in the table (not in the document or the features list).
- v2 only: `last_modified_in_current_environment` on the features list, and version `uuid` / `live_from` from the versions list.
- Audit log rows (`GET /api/v1/audit/?environments=<id>`; S-B section 9 covers visibility).
- Our own check: store the `__future__` GET body at plan time; **immediately before each write, re-GET and deep-compare**; if different, abort that flag and ask. This leaves a window of milliseconds (no server-side lock), which is acceptable for a hackathon and must be stated.

---

## 5. Tags (Q5)

- **Filter:** features list params `tags=<comma-separated tag ids>` and `tag_strategy=INTERSECTION|UNION` (default `INTERSECTION`) (`FeatureQuerySerializer`, SRC). Tags are **ids, not labels**, so resolve labels first.
- **Read a flag's tags:** `tags` on each feature in the list is an array of tag ids. Resolve with `GET /api/v1/projects/{project_pk}/tags/` (SPEC L18255); `Tag` fields: `id, label, color, description, project, is_system_tag, is_permanent, type` where `type` is `NONE|STALE|GITHUB|UNHEALTHY|GITLAB` (`projects/tags/models.py`, SRC).
- **"permanent" tag:** `is_permanent` means "excluded from stale-flag logic" (its help text), **not** "do not promote" and not "kill switch". There is **no** built-in kill-switch or do-not-promote tag. Use our own labels (for example `do-not-promote`, `kill-switch`) created through `POST /api/v1/projects/{project_pk}/tags/` (path SPEC; body not read), and treat `is_permanent` only as a weak hint.

---

## 6. Multivariate (Q6)

Models (`features/multivariate/models.py`, SRC):
- `MultivariateFeatureOption`: `feature` FK (related name `multivariate_options`), `key`, the **value** (string, int or bool), `default_percentage_allocation`; `unique_together = (feature, key)`. **Project-level, one set per feature.** Its `id` is what `variants[].id` means.
- `MultivariateFeatureStateValue`: `feature_state` FK, `multivariate_feature_option` FK, `percentage_allocation`; `unique_together = (feature_state, multivariate_feature_option)`. **One per feature state**, i.e. per environment default and per segment override.

Answer: **variant ids are per feature (shared across environments); weights are per feature state (environment-local, and separate for each override).** Within one project, copy `variants` from A's `__future__` GET to B unchanged. The option values cannot differ between environments, so only weights can be drifted or promoted.

- Read: `variants` in `__future__` GET, or `multivariate_feature_state_values` in the document or in `FeatureStateSerializerBasic` rows.
- Write: `variants` on `environment_default` and on each `segment_overrides[]` entry. **Always send the complete list** (every option exactly once, sum <= 100); a partial list is a 400.
- If the total is under 100, the remainder serves the state's own `value` (control). Promote `value` with the weights.
- A new option added to the feature after our read creates state values in every environment (the option's create hook), so our write would 400 with "Must include all feature's variants." Re-read and re-diff.
- Cross-project: map options by `key` or value, never by id. Not needed for the hackathon's same-project scope.

---

## 7. Versioning v2 interplay (Q7)

SRC: `features/future/services.py`, `features/versioning/models.py`, `versioning/tasks.py`, `versioning/views.py`.

- A `__future__` write on a v2 environment **publishes a new `EnvironmentFeatureVersion`** for that feature in that environment, with `published_by` = the user or `published_by_api_key` = the master key, `live_from` = now. One PATCH = one version of that one feature (not one per environment).
- **Version history as our snapshot: partly yes.** `GET /api/v1/environments/{environment_pk}/features/{feature_pk}/versions/` lists versions (`uuid`, `is_live`, `live_from`, `published_by`, ...; SPEC L8064), and `.../versions/{uuid}/featurestates/` returns each version's states (SPEC L8144). Whether `environment_pk` takes the numeric id or the api key I did not read (**LIVE?**). Constraints: (a) no "revert to version" action was found in the routes I read, so an undo still means writing the old content back through `__future__` PUT, which creates a *new* version rather than un-publishing; (b) list visibility can be limited by `feature_history_visibility_days` from subscription metadata (`_apply_visibility_limits`), which is a hosted-plan concept and probably unlimited on OSS (**LIVE?**); (c) it only exists for v2 environments. So keep our own JSON snapshot for both v1 and v2 and treat versions as a secondary audit trail.
- **Classic writes are refused on v2 environments** (`require_direct_state_write`), so the classic fallback can only target v2 through the draft-version API (`POST .../versions/` with `feature_states_to_update`, `feature_states_to_create`, `segment_ids_to_delete_overrides`, `publish_immediately`; NOTE from ideas/2).
- Change-request gate also appears in the versions API: `POST .../versions/` with `publish_immediately` and `.../publish/` raise 409 when `is_workflow_enabled`.
- Enabling v2 is asynchronous (`enable-v2-versioning` returns 202), and `disable-v2-versioning` exists (section 0, item 7). Do not toggle it in a live demo.

---

## 8. Verify step (Q8)

The S-B trick carries over unchanged: `POST /api/v1/identities/` with `X-Environment-Key: <B client key>` and `{"identifier": "<random>", "transient": true, "traits": [{"trait_key": ..., "trait_value": ...}]}` persists nothing (S-B section 5, SRC).

- **Works for segment-override-only changes.** The overrides live in the environment's evaluation data and are matched on the traits you send. No identity override is involved if the identifier is fresh and random. Flag object fields: `enabled`, `feature_state_value`, `reason`, `variant` (MV only).
- **`reason` for a segment match:** `"TARGETING_MATCH; segment=<segment name>"` (S-B cites `test_unit_features_views.py` L1050-L1053, SRC); MV adds `"...; SPLIT; weight=N"`. Default: `"DEFAULT"` / `"STATIC"`. `reason`, `id`, `environment`, `identity`, `feature_segment` are `null` when `Environment.hide_sensitive_data` is true (default false; check per environment).
- **Segment conditions must be satisfiable from traits.** Build the trait set from the segment's rules (EQUAL, IN, CONTAINS are easy). `PERCENTAGE_SPLIT` and `MODULO` segments depend on an identifier hash, so verify those through the structural check instead.
- **Recommended two-layer verify:** (1) **structural, exact:** re-GET `__future__` for B and deep-equal against the intended object (normalize float weights and override ordering); (2) **behavioural, sampled:** one transient evaluation for the default (`/api/v1/flags/` with the environment key) and one per changed override, asserting `enabled`, value and `reason`.
- **Priority:** if a test identity matches several segments, the lowest priority number wins. Pick traits that match only the segment under test, or assert on the expected winner.
- Caching: `GET_IDENTITIES_ENDPOINT_CACHE_SECONDS` default 0 (S-B). Check `CACHE_FLAGS_SECONDS` and the environment-document cache settings on the Docker instance, otherwise a stale read looks like a failed write (**LIVE?**).

---

## 9. Failure and atomicity (Q9)

**Granularity of atomicity (SRC):**
- `__future__` PATCH/PUT: one DB transaction per flag. Default, overrides and weights apply together or not at all (validation errors, `DuplicatePriorityError` and `ValidationError` raised inside the `atomic()` block roll everything back). Side effects (webhooks, audit tasks) are post-commit.
- `__future__` DELETE of an override: atomic.
- Across flags and across segment creation: no transaction.

**Safest order:**
1. Create any missing segments first (cross-project only). They are inert until referenced, and the creation is the one non-idempotent call, so look up by name first.
2. One `__future__` request **per flag**, carrying default and overrides together. This removes the "default first or overrides first" hazard entirely.
3. Across flags: ordered lowest-risk first (non-kill-switch, non-flag-enabling changes), **halt on the first failure**, journal each success to disk before starting the next.
4. If the classic fallback is used (not atomic): write **overrides first, default last**. Overrides only affect their segment, while the default affects everyone, so the default is the commit point. Set the override's `enabled` and value before flipping the default.

**Idempotence and retry:**

| Call | Retry-safe? |
|---|---|
| GET anything | yes |
| `__future__` PATCH/PUT with explicit values and explicit priorities | yes (converges), but a v2 environment publishes a duplicate version; re-GET and skip if already equal |
| `__future__` DELETE override | second call 404; treat 404 as success |
| `POST segments/` | no; look up by name first |
| classic `POST feature-segments/` | no (400 duplicate on v1) |
| `update-priorities` | yes |

After a timeout or 5xx on a write: do not blind-retry. Re-GET B's flag; if equal to intended, mark done; if equal to snapshot, retry; otherwise stop and show the diff.

---

## 10. Audit and webhooks (Q10)

Base chain from S-B section 9 (SRC): an `AuditLog` row of `RelatedObjectType.FEATURE_STATE` triggers `send_feature_flag_went_live_signal` then `trigger_feature_state_change_webhooks` then `FLAG_UPDATED`, for non-versioned, non-scheduled states. Applied to these writes:

| Write | Audit row on OSS | FLAG_UPDATED |
|---|---|---|
| `__future__` write to a **v1** environment, env default `enabled` change | yes: `FeatureState.save(update_fields=["enabled"])` is a tracked-history model; log messages in `features/models.py` L1010-L1065 | yes, via the chain above |
| value change (default or override) | yes: `FeatureStateValue.get_update_log_message` (`features/models.py` ~L1201); related type `FEATURE_STATE` | yes |
| variant weight change | `MultivariateFeatureStateValue.get_update_log_message` exists; type `FEATURE_STATE` | expected yes (**LIVE?**) |
| override **created** | audit row comes from the `FeatureState` create message (`get_segment_override_created_audit_message`). **Suppressed when `enabled` equals the environment default's** (L1010-L1020); only a later value change would log | conditional |
| override **deleted** | `FeatureSegment.get_delete_log_message` (L455, `SEGMENT_FEATURE_STATE_DELETED_MESSAGE`); `FeatureSegment.related_object_type = FEATURE` (L255), not `FEATURE_STATE`, so by the S-B chain it logs but may **not** fire `FLAG_UPDATED` (**LIVE?**) |
| any write to a **v2** environment | the state and segment rows deliberately skip audit (`get_skip_create_audit_log` returns true when `environment_feature_version_id is not None`, L450 and L996); instead the version publish is audited (`ENVIRONMENT_FEATURE_VERSION_PUBLISHED_MESSAGE`) and `trigger_update_version_webhooks` sends **one `FLAG_UPDATED` per changed feature state plus a `NEW_VERSION_PUBLISHED`** (`versioning/tasks.py` L150-L257) |

Attribution: `AuthorData.from_request` carries the user or master API key name into `changed_by` / `published_by_api_key`. Name the key clearly (S-B).

---

# (a) Promotion API contract

Auth column: `T` = `Authorization: Token <token>` or `Api-Key <master key>` (S-B section 7), `E` = `X-Environment-Key` header. Base URL `http://localhost:8000`.

| # | Purpose | Method and path | Auth | Key fields | Status |
|---|---|---|---|---|---|
| 1 | Resolve environments (ids, keys, versioning, CR flag) | `GET /api/v1/environments/?project={id}` (or `GET /api/v1/projects/{id}/environments/`) | T | `id, name, api_key, use_v2_feature_versioning, minimum_change_request_approvals` | NOTE (ideas/2); fields confirmed in model (`environments/models.py` L115, L154, SRC) |
| 2 | Full env snapshot for diff | `GET /api/v1/environments/{api_key}/document/` | T | `feature_states[]`, `project.segments[].feature_states[]`, `feature_segment.priority`, MV values with option ids | SRC + SPEC L2007 |
| 3 | Flag list, tags, MV options, types | `GET /api/v1/projects/{id}/features/?environment={env_id}&page_size=N&tags=1,2&tag_strategy=UNION&is_archived=false` | T | `id,name,type,tags[],multivariate_options[],environment_feature_state,num_segment_overrides` | SRC |
| 4 | Tag labels | `GET /api/v1/projects/{id}/tags/` | T | `id,label,is_permanent,type,is_system_tag` | SRC (model) + SPEC L18255 |
| 5 | Segment list | `GET /api/v1/projects/{id}/segments/?q=&include_feature_specific=` | T | `id,name,rules,feature,version_of` | SRC |
| 6 | Create segment (cross-project only) | `POST /api/v1/projects/{id}/segments/` | T | `name, description, rules[{type,rules[{type,conditions[{operator,property,value}]}],conditions}]` | SRC; name uniqueness LIVE? |
| 7 | Read one flag's full state (snapshot, exact diff, verify) | `GET /api/__future__/environments/{env_api_key}/features/{feature_id}/` | T | `environment_default{enabled,value{type,value},variants[{id,weight}]}`, `segment_overrides[{segment{id},priority,enabled,value,variants}]` | SRC + SPEC |
| 8 | Write selected parts (merge) | `PATCH` same path | T | same body shape, all keys optional; send explicit `priority`; MV needs full `variants` | SRC |
| 9 | Write exact mirror / undo (replace) | `PUT` same path | T | omitted fields reset; unnamed non-system overrides deleted | SRC |
| 10 | Remove one override | `DELETE /api/__future__/environments/{key}/features/{id}/segment-overrides/{segment_id}/` | T | returns flag; 404 if absent | SRC |
| 11 | Per-flag timestamp for drift warnings | `GET /api/v1/environments/{key}/featurestates/?feature={id}` | T | `updated_at, version, live_from, multivariate_feature_state_values` | SRC (serializer fields); route LIVE? |
| 12 | v2 history (secondary audit) | `GET /api/v1/environments/{pk}/features/{feature_pk}/versions/` and `.../{uuid}/featurestates/` | T | `uuid,is_live,live_from,published_by` | SPEC L8064/L8144; pk type LIVE? |
| 13 | Verify behaviour (transient) | `POST /api/v1/identities/` | E (client key of B) | `{identifier, transient:true, traits[]}` returns `flags[].{enabled,feature_state_value,reason,variant}` | SRC (S-B) |
| 14 | Verify default | `GET /api/v1/flags/` | E | env-level flags | SRC (S-B) |
| 15 | Classic: create override | `POST /api/v1/features/feature-segments/` | T | `{feature,segment,environment}` | SRC |
| 16 | Classic: set override state | `POST/PUT /api/v1/features/featurestates/` | T | `feature_segment, enabled, feature_state_value, multivariate_feature_state_values` | SRC; refused on v2 |
| 17 | Classic: reorder | `POST /api/v1/features/feature-segments/update-priorities/` | T | `[{id,priority}]` | SRC |
| 18 | Classic: delete override | `DELETE /api/v1/features/feature-segments/{id}/` | T | | SRC |
| 19 | Audit read | `GET /api/v1/audit/?environments={id}&search=` | T | `log, created_date, author, related_object_type` | NOTE (S-B); visibility LIVE? |

---

# (b) Write order and undo recipe

**Apply (per approved plan)**

0. **Preflight**, per target environment B: `GET` environment (call 1). Abort planning if `minimum_change_request_approvals` is not null (the `__future__` write would 409). Note `use_v2_feature_versioning`. Confirm A and B are in the same project (else enable cross-project mapping by name and variant key).
1. **Read** (about 5 calls): documents for A and B (2), features list for ids, types, tags, MV options (3), tags (4), segments (5). Compute the diff, flag do-not-promote tags, show the plan including every **deletion** that a PUT would perform. Human approves per flag and per part.
2. **Snapshot B**, per flag in the plan: `GET __future__` for B (call 7). Write `{env_key, feature_id, body, fetched_at}` to a journal file *before any write*.
3. **Segments** (cross-project only): for each missing name, `GET segments/?q=name`; if no exact match, `POST` it (call 6) and record the new id in the journal.
4. **Per flag, one request**, lowest risk first, halt on first error:
   - build the body from A (`GET __future__` on A at plan time), segment ids mapped (identity mapping in one project), `priority` explicit on every override, `variants` complete for MV;
   - **re-GET B**; if it differs from the snapshot, stop that flag and re-diff (our optimistic lock);
   - mirror intent: `PUT`; selective intent: `PATCH` with only the approved parts;
   - on 409 `change_requests_enabled`: stop, report. On 400: report the message verbatim (priority, variant, segment not found), the transaction is already rolled back for that flag.
   - append `{feature_id, applied_at, body_written}` to the journal.
5. **Verify**, per flag: `GET __future__` for B, deep-equal against the intended state; then transient evaluation (call 13) for the default and each changed override, asserting `enabled`, value and `reason`.
6. Report result and journal path.

**Undo (reverse journal order)**

1. For each journaled flag: `GET __future__` for B. If it differs from `body_written` (someone changed it after our write), show the three-way diff (snapshot, ours, current) and require confirmation.
2. `PUT __future__` with the **snapshot body**. Because PUT replaces, it restores the default (enabled, value, weights), re-creates overrides that were deleted, removes overrides we added, and restores priorities. System-segment overrides are preserved by design.
3. Verify with the same structural plus behavioural check, comparing to the snapshot.
4. Segments we created (journal): delete only if nothing references them (`DELETE /api/v1/projects/{id}/segments/{id}/`; blocked or 409 where the project has change requests; body and exact failure not read). Otherwise leave them and say so.
5. On a v2 environment undo adds a **new** version (history shows apply, then restore); it does not remove versions.
6. Undo is itself retry-safe: re-run steps 1-3 and skip flags already equal to the snapshot.

---

# (c) TEST ON DAY ONE

Only a live instance settles these. Each is one or two curl calls on the Docker stack; run them against a throwaway project before writing agent code.

1. `__future__` GET, PATCH and PUT with a **master API key** and with a user token on a fresh Docker instance (auth, 200 shape vs section 1.1).
2. **PATCH creating an override with no `priority`** while another override sits at priority 0: confirm the 400 `Duplicate priority` and rollback.
3. **PATCH merge**: two existing overrides, PATCH one; confirm the other is untouched. **PUT with `segment_overrides` omitted** leaves them; **PUT `[]`** deletes them.
4. Same calls on a **v1 and a v2** environment; check a version appears in the versions list, and whether `environment_pk` takes the id or the key.
5. **409 on change requests:** can `minimum_change_request_approvals` even be set on OSS (via `PUT /environments/{key}/`)? If so, confirm the 409 body on PATCH, PUT and DELETE.
6. **Value round trip:** string, integer, boolean, JSON-as-string, empty string, and `null` through GET then PUT; check the document's untyped `feature_state_value` against the typed `__future__` value (we need `type` to write).
7. **MV:** partial `variants` (expect 400), weights summing to under 100, float weights, an option added mid-run.
8. **Document completeness:** does `project.segments` include segments with no override in this environment, and only overrides of this environment? How big is `identity_overrides`? Which cache setting is active (`CACHE_ENVIRONMENT_DOCUMENT_SECONDS`)? Is the document stale immediately after a write?
9. **Per-flag timestamp routes:** do `GET /environments/{key}/featurestates/?feature=` and `GET /features/featurestates/?environment=&feature=` return `updated_at`, and do they return only live rows on v2?
10. **Verification reasons:** observe the exact `reason` for a segment match, for an MV split, and for a `PERCENTAGE_SPLIT` segment; confirm `hide_sensitive_data` is false locally.
11. **Audit and webhooks** (register a local webhook receiver): for an override create (enabled equals default, and not), an override delete, a weight change, and the same on a v2 environment; record which produce audit rows and which fire `FLAG_UPDATED`. Check `GET /api/v1/audit/` is readable on OSS.
12. **Segments:** create two segments with the same name (is it allowed?), nested ALL/ANY shape accepted as in section 3, feature-specific segment listing with and without `include_feature_specific=false`.
13. **Classic `DELETE feature-segments/{id}/`** on an environment with change requests enabled (does the delete bypass the 409?).
14. **Scheduled states:** a flag with a future-dated state: does `__future__` GET hide it and does a PUT clobber it?
15. **Race:** two concurrent PATCHes on one flag; confirm there is no server-side lock (expected) and see which wins.
16. **Task runner:** whether Docker runs webhooks and audit tasks synchronously or through the task processor (delay before `FLAG_UPDATED` arrives), so the verify step does not race it.

---

# (d) Risks

1. **Experimental API.** `__future__` is declared unstable ("breaking changes may occur without prior notice"), and issue #7679 (ideas/2) says the schema does not always match live responses. Pin the source commit you read against and have the classic fallback sketched (sections 2, 7).
2. **PUT deletes silently.** A mirror write removes B-only overrides. Show these in the plan; never default to PUT without an explicit approval line for deletions. `segment_overrides: []` on PUT wipes all non-system overrides.
3. **PUT resets omitted fields.** `enabled` becomes false and `value` is cleared if absent from `environment_default`. Always send all three fields on PUT.
4. **PATCH priority collisions** (section 1.2) and no priority shifting; a stale priority map from A can collide with B-only overrides. Resolve by PUT, or read B first and assign free priorities.
5. **MV id mapping.** Same project: ids are shared, safe. Cross-project: ids differ per project; map by option `key`/value, and refuse if the option sets differ. A new option between read and write causes a 400 on the full-list rule.
6. **Segment name mapping.** No uniqueness constraint seen; duplicates by name make "by name" ambiguous. Match on exact name plus a rules deep-equal; if the same name has different rules, flag instead of reusing. Feature-specific segments (non-null `feature`) must not be reused across features.
7. **Versioned environment surprises.** Each write publishes a version (noise on repeats, so skip no-ops); classic writes are refused; audit rows are replaced by version rows; webhooks come from the version task; undo cannot remove versions; history visibility may be limited by subscription metadata (hosted only, probably).
8. **Change requests.** Any environment with `minimum_change_request_approvals` set returns 409; also project-level segment edits are refused when the project has change requests. We cannot raise a change request on OSS.
9. **No optimistic locking.** Our read-compare-write has a small TOCTOU window; document it. `updated_at` is absent from the document and the features list.
10. **Not atomic across flags.** A mid-run failure leaves some flags promoted. The journal plus halt-on-error plus idempotent undo is the mitigation; show partial status clearly.
11. **Identity overrides and scheduled states are invisible** to `__future__`; the diff must say "identity overrides not compared".
12. **Verification limits.** Percentage-split and modulo segments cannot be reliably targeted with synthetic traits; cache settings can make a correct write look wrong.
13. **System segments.** Overrides of system segments are neither changed nor deleted by the API; our snapshot/undo will not capture them, which is acceptable but should be stated.
14. **Document is heavy and may be cached.** Identity overrides inflate it; a stale document gives a wrong diff (mitigated by re-GET `__future__` before every write).
