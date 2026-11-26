# S-B: Flagsmith OSS API contract for the "customer flag desk"

Scope: self-hosted, open-source Flagsmith in Docker (Postgres, no DynamoDB/Edge). Date of study: 2026-11-26. Latest release seen: v2.295.2.

## Evidence legend
- **SRC** = read in Flagsmith/flagsmith `main` source (GitHub). Paths are relative to the repo root, e.g. `api/environments/urls.py`.
- **SPEC** = only in https://api.flagsmith.com/api/v1/swagger.yaml (downloaded and parsed). Issue #7679 says the spec can differ from live responses. Every SPEC-only claim is marked.
- **DOCS** = docs.flagsmith.com / `docs/` in repo.
- **CLI** = Flagsmith/flagsmith-cli source (Go). It is a working reference client for the core-identity path.
- **LIVE?** = could not be settled from source; see TEST ON DAY ONE.

I did not run Flagsmith. Nothing below is observed from a live instance.

---

## 1. Identities on OSS: core vs Edge

- **Core identities (Postgres) are the only identity store on OSS.** Edge identities need DynamoDB.
  - `Project.enable_dynamo_db` defaults to `False`. It is set to `True` only if `settings.EDGE_ENABLED` is set (`api/projects/models.py` L55-58, L157-160, SRC).
  - The SDK identity code only forwards to Edge when `settings.EDGE_API_URL and project.enable_dynamo_db` (`api/environments/identities/views.py`, SRC). `EDGE_API_URL` defaults to `None` (`api/app/settings/common.py` L1182, SRC).
  - The `/edge-identities/...` routes exist in `api/environments/urls.py` (SRC). Treat them as unusable on OSS and do not call them.
  - The CLI branches on `project.use_edge_identities` and uses the core endpoints otherwise (`internal/cmd/flag_identity.go`, CLI). The desk should do the same and can assert `false` at startup.
- **How a core identity gets created (three ways, all SRC):**
  1. **Lazily on first SDK evaluation.** `GET /api/v1/identities/?identifier=X` calls `Identity.objects.get_or_create_for_sdk` unless `transient=true` (`api/environments/identities/views.py`, `SDKIdentities.get`).
  2. **Explicit admin POST.** `POST /api/v1/environments/{env_api_key}/identities/` with body `{"identifier": "..."}`. Response is `{id, identifier, environment}`. Duplicates return 400 "Identity with identifier '...' already exists in this environment" (`api/environments/identities/serializers.py`).
  3. **As a side effect of writing a trait.** `POST /api/v1/traits/` and `PUT /api/v1/traits/bulk/` use `Identity.objects.get_or_create(identifier=..., environment=...)` (`api/environments/sdk/serializers.py`, `SDKCreateUpdateTraitSerializer._get_identity`).
- **List and search (admin API).** `GET /api/v1/environments/{env_api_key}/identities/`.
  - Pagination: `page`, `page_size`. The default page size is 10 (`PAGE_SIZE` in `api/app/settings/common.py`).
  - **`q` param (SRC only; the spec omits it).** Plain `q=acm` is an `identifier__icontains` fuzzy match. A quoted `q="acme-user-1"` is an `identifier__exact` match. The queryset is ordered by `created_date`.
  - Response: `{count, next, previous, results:[{id, identifier, environment}]}`. The paginated shape comes from `CustomPagination`; field names are LIVE? to confirm.
  - The CLI resolves identifier to pk with this exact-match query (`IdentityByIdentifier` in `internal/api/client.go`, CLI).
- **There is no "search identities by trait" endpoint.** `q` only matches `identifier`. Traits are listed per identity (`.../identities/{pk}/traits/`). Mapping "customer to identities" therefore needs either an identifier naming convention (e.g. `acme:user-42`, matched with `q=acme:`), the desk's own registry, or a segment.

## 2. Per-identity overrides on OSS

All paths are under `/api/v1/environments/{env_api_key}/identities/{identity_pk}/featurestates/`. They are registered in `api/environments/urls.py` as `IdentityFeatureStateViewSet` (SRC). `identity_pk` is the integer pk from section 1, not the identifier.

| Op | Path | Notes (all SRC unless stated) |
|---|---|---|
| Create override | `POST .../featurestates/` | Body: `feature` (int feature id, **required**), `enabled` (bool), `feature_state_value` (scalar). Response 201: `FeatureStateSerializerBasic` (`id`, `uuid`, `enabled`, `feature`, `environment`, `identity`, `feature_segment`, `feature_state_value`, `multivariate_feature_state_values`, `version`, `live_from`, `created_at`, `updated_at`, ...). |
| Read one / list | `GET .../featurestates/` and `GET .../featurestates/{id}/` | List is filtered to this identity (`get_queryset`). **`?feature=<feature_id>`** narrows to one feature. The CLI uses it to find an existing override (`IdentityOverride`, CLI). `?feature_name=` also exists. |
| Update | `PUT` or `PATCH .../featurestates/{id}/` | `update()` always treats the request as partial. Body `{enabled, feature_state_value}`. The CLI does PUT with exactly those two fields. |
| Delete | `DELETE .../featurestates/{id}/` | Uses `destroy`, which calls `require_direct_state_write_for_state` first. Returns 204. |
| All resolved flags | `GET .../featurestates/all/` | See below. |
| Clone | `POST .../featurestates/clone-from-given-identity/` | Body `{source_identity_id}`. Replaces the target's overrides with the source's. Returns the `all` shape. Useful for "restore" only if a snapshot identity exists. |

**`feature_state_value` types.** The write path takes a native JSON scalar (string, int or bool) and infers the type: `update_feature_state_value` calls `feature_state.generate_feature_state_value_data(value)` (`api/features/views.py`, SRC). The CLI sends native types for this reason (`nativeScalar`, CLI). On read it is the same scalar, or `null`. **Float values: LIVE?**

**Response of `.../all/`** is a bare JSON array (not paginated) of `IdentityAllFeatureStatesSerializer` (`api/environments/identities/serializers.py`, SRC). One element per feature:
- `feature: {id, name, type}`
- `enabled`
- `feature_state_value`
- `overridden_by`: `null`, `"SEGMENT"` or `"IDENTITY"`
- `segment: {id, name}` or `null`
- `multivariate_feature_state_values: [...]`

It is computed with `get_identity_feature_states(identity)`, the same evaluator the SDK uses, using the identity's **stored** traits. It cannot take ad-hoc traits.

**Identity must exist first.** The nested route needs `identity_pk`, and `FeatureStateSerializerBasic.validate` rejects an unknown `identifier` with "Invalid identifier". So you cannot create an override for an identity that has never evaluated, **but you can create the identity yourself and then the override**, before the SDK ever sees the user:
1. `POST .../identities/` `{"identifier": "..."}`.
2. `POST .../identities/{pk}/featurestates/`.

The CLI does exactly this for core (`CreateIdentity`, then `SetIdentityOverride`). A later SDK `get_or_create_for_sdk` finds the existing row, so the override applies from the first evaluation. This is the same logic as the flow above. A fixture test confirms an override on an existing identity is served (`api/tests/unit/features/test_unit_features_views.py` L1028-1060, SRC).

**Alternative one-call-less form.** `POST /api/v1/features/featurestates/` (`SimpleFeatureStateViewSet`) with `{feature, environment, identity, enabled, feature_state_value}`. The spec lists it; the filters are `environment`, `feature`, `feature_segment`. The nested route above is simpler and is what the CLI uses.

**Versioning does not block identity overrides.** `require_direct_state_write(environment, is_identity_override=True)` returns without raising even when `use_v2_feature_versioning` is true (`api/features/versioning/...`, SRC). Segment and environment-default writes do raise for v2 environments (error `DirectFeatureStateWriteNotAllowedError`). `Environment.use_v2_feature_versioning` defaults to `False` (`api/environments/models.py` L154), and the new-environment default comes from an OpenFeature flag that is off in OSS offline mode.

**No built-in scheduling for identity overrides.** `live_from` exists on feature states but is driven by change requests, which identity overrides bypass (earlier note, `research/01-...md` L170). The desk's scheduler must do the create at T0 and the delete at expiry itself.

## 3. Traits on OSS

**Server-side write (SDK API, needs an environment key; a server key is safest):**
- `POST /api/v1/traits/` with body `{"identity": {"identifier": "u1"}, "trait_key": "company", "trait_value": "acme"}`. It does `update_or_create` and creates the identity if missing. Returns **200**, not 201 (`SDKTraits.create`, SRC).
- `PUT /api/v1/traits/bulk/` takes a **list** of the same objects. A `trait_value` of `null` **deletes** that trait. Response 200 with the serialized list (`SDKTraits.bulk_create`, SRC). Failures return 400 `{"detail": "Invalid request data"}`.
- `POST /api/v1/traits/increment-value/` is not needed.
- A **client** key can set traits only if `Environment.allow_client_traits` is true (default **true**). A server key always can (`trait_persistence_allowed`, `api/environments/models.py` L490-494, SRC).
- `POST /api/v1/identities/` with `traits: [{trait_key, trait_value}]` also persists traits unless `transient: true`.

**Admin API (needs an `Api-Key` or a user Token):**
- `GET /api/v1/environments/{env}/identities/{pk}/traits/` lists the identity's traits.
- `POST` creates a trait (fields `trait_key`, `trait_value`).
- `PUT/PATCH/DELETE .../traits/{id}/` update or remove one.
- `DELETE ...?deleteAllMatchingTraits=true` removes that key for **every identity in the environment** (`TraitViewSet.destroy`, SRC). Dangerous; never use it.
- Required permissions: `VIEW_IDENTITIES` and `MANAGE_IDENTITIES`.

Trait values are typed (string, int, float, bool) from the JSON type (`TraitValueField`). Send `"acme"` as a string.

## 4. Segments and segment vs identity override

**Create a segment (admin API).** `POST /api/v1/projects/{project_pk}/segments/`.
- Body: `{"name": "customer:acme", "rules": [{"type": "ALL", "rules": [{"type": "ANY", "conditions": [{"operator": "EQUAL", "property": "company", "value": "acme"}]}], "conditions": []}]}`.
- `name` and `rules` are required. Rule `type` is one of ALL/ANY/NONE; condition `operator` is one of EQUAL, NOT_EQUAL, IN, CONTAINS, REGEX and so on (SPEC enums, `SegmentRuleTypeEnum` / `ConditionOperatorEnum`).
- Nesting: the segment-level rule is `ALL`, and conditions sit in a nested `ANY`/`ALL` rule. A test fixture shows the shape with `type: ALL` plus conditions (`api/tests/unit/segments/test_unit_segments_views.py` L125-160, SRC). Whether conditions directly under the top-level rule are accepted: LIVE?
- The CLI covers this: `flagsmith segment create <name> --rules @rule.json` (CLI README).

**Segment override.**
- `POST /api/v1/environments/{env_api_key}/features/{feature_pk}/create-segment-override/` (SRC `create_segment_override`).
- Body: `{enabled, feature_state_value, feature_segment: {segment: <segment_id>, priority?}}`. Returns 201.
- It errors "The flag is already overridden for this segment." on duplicates, and **fails for v2-versioning environments**.
- It refuses system segments and enforces a per-environment segment-override limit.
- Remove it with `DELETE /api/v1/features/feature-segments/{id}/` (earlier note `research/01-...md` L128, MCP tool `delete_feature_segment`; LIVE? for the exact path).

**Segment members: not available on OSS.** `GET /api/v1/projects/{project_pk}/segments/{id}/members/?environment=<id>&limit&cursor&q` exists (SRC, `api/segments/views.py` L206-243), but it raises **404** unless `is_membership_enabled(org)` is true. That reads the OpenFeature flag `segment_membership_inspection`, default `False` (`api/segment_membership/services.py` L32-38). OSS evaluates this flag from an offline file (`FLAGSMITH_ON_FLAGSMITH_SERVER_OFFLINE_MODE` defaults `True`, `api/app/settings/common.py` L1325). That file, `api/integrations/flagsmith/data/environment.json`, has `segment_membership_inspection: false` (read directly). So **members is a 404 on a default OSS install**. It could be switched on only by pointing `FLAGSMITH_ON_FLAGSMITH_SERVER_KEY` at a Flagsmith environment that enables the flag. Do not rely on it.
- `membership_counts` on the segment object is also tied to this feature (`enqueue_membership_refresh`, SRC). Expect empty.

**Which to use for a multi-user customer: segment override (recommended), with an identity-override fallback.** Reasoning (precedence is SRC: identity > segment > environment default, `api/features/models.py` L571-586):
- One segment override covers every current and **future** user whose traits match `company=acme`. The desk does one write at start and one delete at expiry. Restoring "the prior state" is just the override disappearing.
- Identity overrides mean N writes and N deletes, plus the desk must pre-create each identity. Users who first appear after the override starts are missed.
- Costs of the segment route: (a) the segment only matches users whose `company` trait is known at evaluation time, either persisted via the traits endpoints or sent by the SDK; (b) members cannot be listed on OSS, so "who does this hit" has to be shown by sampling identities with `.../featurestates/all/`; (c) an **existing identity override beats the segment**, so the verify step must detect `overridden_by == "IDENTITY"` and report that those users are shadowed; (d) segment override create fails on v2-versioned environments; (e) segment overrides are subject to change-request governance if enabled on the environment.
- Use identity overrides when the customer is one or a few named users, when the SDK integration never sends the trait, or when you need an override that outranks existing segment overrides.

## 5. Evaluation (verification)

Auth for these is an **environment key**, sent as header `X-Environment-Key: <key>` (`SDK_ENVIRONMENT_KEY_HEADER`; `api/core/constants.py`, SRC).

- **Persisted identify:** `GET /api/v1/identities/?identifier=X`. Query params: `identifier` (required) and `transient` (bool). It **creates the identity** if absent unless `transient=true`. The `feature=<name>` param returns a single flag object, or 404 `{"detail": "Given feature not found"}`.
  - GET responses are cached for `GET_IDENTITIES_ENDPOINT_CACHE_SECONDS`, default **0** (off), so no stale results by default (`api/app/settings/common.py` L737).
- **What-if with traits, no persistence (recommended for verification):** `POST /api/v1/identities/` with body `{"identifier": "u1", "transient": true, "traits": [{"trait_key": "company", "trait_value": "acme"}]}`. With `transient: true` the request traits are overlaid on the stored ones and **nothing is persisted**, and no identity is created (`IdentifyWithTraitsSerializer.save`, `get_identified_transient_identity_and_traits`, SRC). The CLI's `evaluate --identity --trait` uses this unless `--persist` (`internal/cmd/evaluate.go`, CLI).
  - The response is `{identifier, traits: [...], flags: [...]}`.
  - Each flag object is: `feature: {id, name, type}`, `enabled`, `feature_state_value`, plus `id`, `environment`, `identity`, `feature_segment`, `reason`, `variant` (multivariate only), `metadata` (only when non-empty) (`SDKIdentityFeatureStateSerializer`, `api/features/serializers.py`, SRC).
- **Evaluation reasons are in the response on OSS main.** `reason` is a plain string field of `FeatureStateSerializerFull` (SRC). Observed values in tests: `"STATIC"` (no override on a new identity), `"DEFAULT"`, `"TARGETING_MATCH; segment=<segment name>"`, **`"TARGETING_MATCH; segment=identity_overrides"`** for an identity override, and `"...; SPLIT; weight=N"` for multivariate. These are in `test_unit_features_views.py` L1050-1053 and `test_unit_evaluation_results.py` (SRC). The version cutoff (v2.294+) comes from your brief and I did not verify it against release notes. The code is on main at v2.295.x.
  - `id`, `environment`, `identity`, `feature_segment` and `reason` are blanked to `null` when `Environment.hide_sensitive_data` is true (default **false**; `HideSensitiveFieldsSerializerMixin`, SRC). Check this per environment.
  - So the desk can verify with **reason** `"TARGETING_MATCH; segment=identity_overrides"` (identity override applied) or `"TARGETING_MATCH; segment=customer:acme"` (segment override applied). That is stronger than comparing values.
- **`/api/v1/flags/`** (no identity) returns environment-level flags with the same shape (`SDKFeatureStates`, SRC). Useful for the "default" side of a before/after comparison.
- **Environment document:** `GET /api/v1/environment-document/`. It requires a **server-side key (`ser.` prefix)**; client keys are rejected (`SDKEnvironmentAPIView.get_authenticators`, `required_key_prefix="ser."`, SRC). The response includes identity overrides when `Environment.use_identity_overrides_in_local_eval` is true (default true), so it can serve as a one-call dump of every override (document format `V1EnvironmentDocumentResponse`, SPEC). The CLI wraps it as `flagsmith environment document`.
- **Local base URL.** The base is `http://localhost:8000/api/v1/`. The CLI's `evaluate --js` writes `API` as `<sdkURL>/api/v1/` (CLI), and the docs tell SDKs to point at `http://localhost:8000/api/v1/` (DOCS `docs/docs/deployment-self-hosting/hosting-guides/docker.md`).

## 6. Reading current state for the preview (fewest calls)

Per flag per identity, the minimum is **3 calls** with admin auth, **2** if the identity pk is cached:
1. `GET /api/v1/environments/{env}/identities/?q="<identifier>"&page_size=1`, to get `identity_pk`. Skip it if you stored the pk when you created the identity.
2. `GET /api/v1/environments/{env}/identities/{pk}/featurestates/?feature=<feature_id>`. This answers "does an identity override exist for X" and returns its `id`, `enabled` and `feature_state_value`. An empty `results` means none. Snapshot this response as the "prior state" before writing.
3. `GET /api/v1/environments/{env}/featurestates/?feature=<feature_id>`. This is the environment default: the viewset filters to `feature_segment=None` and `identity=None` unless `anyIdentity` is set (`EnvironmentFeatureStateViewSet.get_queryset`, SRC). `?feature_name=` also works.

Alternative for the effective value (what the user would get): `GET .../identities/{pk}/featurestates/all/` returns every feature with `overridden_by` and `segment`, in one call for all flags. Use `.../all/` for "preview what the customer sees now" and calls 2-3 for "what will change".

For multi-user preview, call 3 once, then loop identities. There is no bulk "identity overrides for feature X" endpoint on core. `GET /api/v1/features/featurestates/?environment=<id>&feature=<id>` lists every feature state for that feature including identity rows (`filterset_fields` in `SimpleFeatureStateViewSet`, SRC); the response includes an identity reference. Paging and exact fields: LIVE?

## 7. Auth on OSS

Headers and DRF classes (`api/app/settings/common.py` L366-372, SRC): JWT cookie, **`Authorization: Token <key>`** (user token), **`Authorization: Api-Key <master key>`** (`MasterAPIKeyAuthentication`, using `rest_framework_api_key` `KeyParser`, default keyword `Api-Key`), OAuth2 bearer, trust-relationship token.

| Endpoint family | Credential |
|---|---|
| Admin API: `/projects/`, `/environments/`, identities, identity featurestates, `/features/...`, `/segments/`, `/audit/` | `Authorization: Api-Key <master key>` or `Authorization: Token <user token>` |
| SDK API: `/identities/`, `/flags/`, `/traits/`, `/traits/bulk/` | `X-Environment-Key: <env client key or server key>` |
| `/environment-document/` | Server key (`ser.`) only |
| Create a master API key | **User `Token` only.** `MasterAPIKeyViewSet` strips both `MasterAPIKeyAuthentication` and trust-relationship auth ("Machine credentials must not be able to manage machine credentials"), so an `Api-Key` cannot mint another (`api/api_keys/views.py`, SRC) |

- The master key's environment-level permissions are admin if `is_admin` is true. `is_admin: false` is rejected unless RBAC is installed (`api/api_keys/serializers.py`, SRC). On OSS leave `is_admin` at its default of `true`.
- **Server key for an environment:** `POST /api/v1/environments/{env_api_key}/api-keys/` with `{"name": "desk"}` returns the key once (`EnvironmentAPIKeyViewSet`, needs environment admin; SRC). The **client key** is the environment's own `api_key` string (returned by `GET /api/v1/environments/`).
- **Fresh instance, fully scripted bootstrap (the design should rely on this chain):**
  1. Sign up: `POST /api/v1/auth/users/` (djoser, `email`, `first_name`, `last_name`, `password`, `re_password`). Exact required fields and whether it returns a `key`: LIVE?
  2. Log in: `POST /api/v1/auth/login/` `{"email","password"}` returns `{"key": "<token>"}` (SPEC; `custom_auth/urls.py` route SRC).
  3. Create an organisation, project and environment via the admin API using `Authorization: Token <key>`.
  4. `POST /api/v1/organisations/{org_id}/master-api-keys/` `{"name": "desk"}`. The response includes the plaintext `key` **once** (only the hash is stored; `MasterAPIKeySerializer`, SRC).
  - This avoids the UI for the API key, but not for the first user unless step 1 works headless. **The dashboard's "Get Started" screen is documented as the first-user path** (DOCS `initial-setup.md`).
  - Signup is open by default (`PREVENT_SIGNUP` commented out in compose; `ALLOW_REGISTRATION_WITHOUT_INVITE` defaults allow it).
- **CLI-based first user does not give you a password.** `flagsmith createsuperuser` and `bootstrap` (`ALLOW_ADMIN_INITIATION_VIA_CLI=true`, plus `ADMIN_EMAIL`, `ORGANISATION_NAME`, `PROJECT_NAME`) create the user with `password=None` and **print a password-reset URL** (`api/users/services.py`, `createinitialadminuser.py`, SRC; DOCS `initial-setup.md`). `bootstrap` runs automatically only with `migrate-and-serve`; the compose file uses separate `migrate-db` and `flagsmith` containers, so you would run `flagsmith bootstrap` yourself. A password could then be set via `POST /api/v1/auth/users/reset_password_confirm/` (SPEC route), using the uid/token in that URL. Fallback if headless signup fails: use the dashboard once.

## 8. Local run facts

- **Compose file:** `docker-compose.yml` in the repo root (SRC). Raw: https://raw.githubusercontent.com/Flagsmith/flagsmith/main/docker-compose.yml. A `docker-compose.pgpool.yml` also exists.
- **Services:**
  - `postgres` (`postgres:15.5-alpine`, volume `pgdata`).
  - `migrate-db` (`docker.flagsmith.com/flagsmith/flagsmith:latest`, `command: migrate`).
  - `flagsmith` (same image, `command: serve`, **port 8000**, serves the dashboard and API).
  - `flagsmith-task-processor` (same image, `command: run-task-processor`, host port **8001**).
- **Env vars in the shared block:**
  - `DATABASE_URL=postgresql://postgres:password@postgres:5432/flagsmith`
  - `USE_POSTGRES_FOR_ANALYTICS='true'`
  - `ENVIRONMENT=production`
  - `DJANGO_ALLOWED_HOSTS='*'`
  - `FLAGSMITH_DOMAIN=localhost:8000`
  - `DJANGO_SECRET_KEY=secret`
  - `WAREHOUSE_CREDENTIALS_SECRET=secret`
  - `TASK_RUN_METHOD=TASK_PROCESSOR`
  - `PROMETHEUS_ENABLED='true'`
  - **`EXPERIMENTATION_ENABLED: 'true'`**
  - Commented options: `PREVENT_SIGNUP`, `ALLOW_REGISTRATION_WITHOUT_INVITE`, SMTP.
- **Task processor matters:** webhooks, audit-triggered integrations and some analytics go through the task queue. Keep `flagsmith-task-processor` running or FLAG_UPDATED webhooks will not fire (`call_environment_webhooks.delay` in `api/features/tasks.py`, SRC).
- **Image size:** Docker Hub lists `flagsmith/flagsmith:latest` at about **117 MB compressed** (amd64 117 MB, arm64 116 MB), and `postgres:15.5-alpine` at about 95 MB compressed (Docker Hub API, queried now; the docs do not state a size). The three Flagsmith services share one image, so the pull is about 0.2 GB compressed; allow roughly 0.5-0.8 GB uncompressed on disk. Well inside the 5 GB budget. Multi-arch (amd64, arm64, arm/v7) per DOCS `docker.md`, so Apple Silicon runs natively.
- **First user:** see section 7.

## 9. Audit and webhooks on OSS (what is true today on main)

- **Core identity-override changes DO produce audit-log rows.** `FeatureState.get_create_log_message` returns `get_identity_override_created_audit_message`, `get_update_log_message` returns `IDENTITY_FEATURE_STATE_UPDATED_MESSAGE % (feature, identifier)`, and `get_delete_log_message` returns `IDENTITY_FEATURE_STATE_DELETED_MESSAGE` (`api/features/models.py` L1010-1065, SRC).
  - **Gotcha:** an override **created** with `enabled` equal to the environment default (a remote-config-style override) writes **no** feature-state audit row from that hook (L1010-1020). A value change may still log through `FeatureStateValue`.
  - Audit list endpoints: `GET /api/v1/audit/`, `/organisations/{pk}/audit/`, `/projects/{pk}/audit/`. Params (SPEC): `environments`, `search`, `is_organisation_level`, `is_system_event`, `organisation`, `project`, `page`, `page_size`. There is no `related_object_type` filter, so use `search=<identifier>`. Row fields: `id`, `created_date`, `log`, `author`, `environment`, `related_object_id`, `related_object_type`. The detail view adds `change_type` and `change_details`.
- **FLAG_UPDATED webhook does fire for core identity overrides.** The chain is: AuditLog `post_save` for `RelatedObjectType.FEATURE_STATE` -> `send_feature_flag_went_live_signal` -> `trigger_feature_state_change_webhooks` -> `call_environment_webhooks` and `call_organisation_webhooks` with `FLAG_UPDATED` (`api/audit/signals/__init__.py` L214-278, `api/features/tasks.py` L23-60, SRC). It skips versioned environments (they use a separate versioning task) and skips scheduled states. The payload includes `new_state`, `previous_state`, `changed_by`, `timestamp`, and `identity_id`/`identity_identifier` on the state. `FLAG_DELETED` is separately fired from the delete path; whether the identity-override delete path fires it: LIVE?
  - `changed_by` is the user email, or the **master API key name** (`history_instance.master_api_key.name`). Name the desk's key clearly so audit rows and webhooks attribute changes to it.
  - There is also an `AUDIT_LOG_CREATED` organisation webhook for every audit row (`call_webhooks`, SRC).
- **PRs #9001 and #8196 (both OPEN, not merged) concern Edge/DynamoDB identity overrides only.**
  - #9001 fixes `change_type: "UNKNOWN"` and empty `change_details` for audit rows of type `EDGE_IDENTITY`, which have no django-simple-history record. It adds a nullable `change_data` field.
  - #8196 stops `EDGE_IDENTITY` audit events being dropped before Slack, Datadog, New Relic, Dynatrace and Grafana. Its description says the filter only allowed `FEATURE`, `FEATURE_STATE`, `SEGMENT` and `EF_VERSION`.
  - Core identity overrides are `FEATURE_STATE` rows, so they already pass that filter. **Neither PR blocks the desk on OSS.** Neither is on main.

## 10. The CLI (Flagsmith/flagsmith-cli, Go, v2.x)

All from README.md and `internal/` in the repo. Reference tag seen: v2.0.0.

- **Local instance: yes.** `--api-url` or env `FLAGSMITH_API_URL`. Static credentials: `FLAGSMITH_API_KEY` (Admin API) and `FLAGSMITH_ENVIRONMENT_KEY` (SDK). For a self-hosted host they take a mangled suffix (`-` doubled, `.` and `:` written as `_`), so `http://localhost:8000` would read `FLAGSMITH_API_KEY_localhost_8000` (host and port in the README's rule; exact scheme handling: LIVE?). `flagsmith login` is browser OAuth and **does not work in containers or headless**; use the env keys.
- **Writes require Flagsmith 2.263.0 or newer** (README); fine for v2.295.
- **Covered operations:**
  - `flagsmith flag get <feature> --identifier <id>` reads an identity override.
  - `flagsmith flag update <feature> --identifier <id> [--enable|--disable] [--value V --type T]` creates or updates an identity override. **It creates the identity if missing** (core path), and inherits the environment default for whichever half you did not set.
  - `flagsmith flag enable|disable <feature> --identifier <id>` is shorthand.
  - `flagsmith flag delete <feature> --identifier <id>` deletes the identity override. It errors if the identity or the override is not found.
  - `flagsmith evaluate [feature] --identity <id> --trait key=value ...` runs the what-if. Without `--persist` it does not persist.
  - `flagsmith segment create <name> --rules @rule.json`, `segment get|list|update|delete`.
  - `flagsmith flag update <feature> --segment <segment_id>` is the segment-override equivalent.
  - `flagsmith environment key create <env>` makes a server key, and `environment document` dumps the environment document.
  - `flagsmith api <path>` is a curl-like escape hatch (`--sdk` for the SDK API, `-F`/`-f` for fields).
  - `--json` and `--jq` give machine-readable output.
- **Not covered:** identity listing or search, traits (set or read), audit log, creating master API keys. Use `flagsmith api` or direct HTTP for these.
- **Recommendation:** call the REST API directly from Python rather than shelling out. The CLI's core-path logic (`internal/cmd/flag_identity.go`, `internal/api/client.go`) is the verified recipe to copy. The confirmation prompt (`confirmed(...)`) would need a non-interactive flag.

---

# (a) API contract

Auth shorthand: **ADM** = `Authorization: Api-Key <master key>` (or `Token <user token>`). **ENV** = `X-Environment-Key: <client or server key>`. **SRV** = server key only. Base URL: `http://localhost:8000`.

| # | Purpose | Method + path | Auth | Key request fields | Key response fields | Status |
|---|---|---|---|---|---|---|
| 1 | Sign up first user | `POST /api/v1/auth/users/` | none | `email`, `first_name`, `last_name`, `password`, `re_password` | user object | SPEC route; fields LIVE? |
| 2 | Log in, get user token | `POST /api/v1/auth/login/` | none | `email`, `password` | `key` (token) | SPEC; route SRC |
| 3 | Mint master API key | `POST /api/v1/organisations/{org}/master-api-keys/` | **user Token only** | `name`, `expiry_date?`, `is_admin` (leave `true`) | `key` (shown once), `prefix`, `id` | SRC (`api/api_keys/`) |
| 4 | Mint server key | `POST /api/v1/environments/{env_key}/api-keys/` | ADM (env admin) | `name` | `key` | SRC (`api/environments/views.py`) |
| 5 | Find identity pk (exact) | `GET /api/v1/environments/{env}/identities/?q="<identifier>"&page_size=1` | ADM | `q` (quoted = exact), `page`, `page_size` | `results[].id`, `.identifier` | SRC (`q` not in SPEC) |
| 6 | Search customer's identities by naming convention | same, `q=acme:` | ADM | `q` fuzzy | as above | SRC |
| 7 | Create identity | `POST /api/v1/environments/{env}/identities/` | ADM | `identifier` | `id`, `identifier`, `environment`; 400 if exists | SRC |
| 8 | Set trait (single, creates identity) | `POST /api/v1/traits/` | ENV (server) | `identity.identifier`, `trait_key`, `trait_value` | echo, HTTP 200 | SRC |
| 9 | Set or delete traits (bulk) | `PUT /api/v1/traits/bulk/` | ENV (server) | list of the above; `trait_value: null` deletes | echo, 200 | SRC |
| 10 | List identity's traits | `GET /api/v1/environments/{env}/identities/{pk}/traits/` | ADM | none | `trait_key`, `trait_value`, `id` | SRC |
| 11 | Create segment (trait rule) | `POST /api/v1/projects/{proj}/segments/` | ADM | `name`, `rules[{type:ALL, rules:[{type:ANY, conditions:[{operator:EQUAL, property:company, value:acme}]}]}]` | `id`, `rules`, `uuid` | SRC (shape from test) + SPEC enums |
| 12 | Create segment override | `POST /api/v1/environments/{env}/features/{feature_id}/create-segment-override/` | ADM | `enabled`, `feature_state_value`, `feature_segment{segment, priority?}` | `id`, `feature_segment.id`, `enabled` | SRC; non-v2 envs only |
| 13 | Delete segment override | `DELETE /api/v1/features/feature-segments/{id}/` | ADM | none | 204 | docs/earlier note only; path LIVE? |
| 14 | Create identity override | `POST /api/v1/environments/{env}/identities/{pk}/featurestates/` | ADM | `feature`, `enabled`, `feature_state_value` | `id` (feature-state id), `enabled`, `feature_state_value`, `identity` | SRC + CLI |
| 15 | Read identity override for one feature | `GET .../identities/{pk}/featurestates/?feature={feature_id}` | ADM | `feature` | `results[]`: `id`, `enabled`, `feature_state_value`, `identity{id,identifier}` | SRC + CLI |
| 16 | Update identity override | `PUT .../identities/{pk}/featurestates/{id}/` | ADM | `enabled`, `feature_state_value` | updated state | SRC + CLI |
| 17 | Delete identity override (expiry) | `DELETE .../identities/{pk}/featurestates/{id}/` | ADM | none | 204 | SRC + CLI |
| 18 | Environment default for a feature | `GET /api/v1/environments/{env}/featurestates/?feature={feature_id}` | ADM | `feature` or `feature_name` | `results[0].enabled`, `.feature_state_value`, `.id` | SRC |
| 19 | All resolved flags for identity (stored traits) | `GET .../identities/{pk}/featurestates/all/` | ADM | none | array: `feature{id,name,type}`, `enabled`, `feature_state_value`, `overridden_by`, `segment` | SRC |
| 20 | Verify as a user, with traits, no persistence | `POST /api/v1/identities/` | ENV | `identifier`, `transient: true`, `traits[{trait_key, trait_value}]` | `flags[]`: `feature.name`, `enabled`, `feature_state_value`, **`reason`**, `feature_segment`, `identity`; `traits[]` | SRC + CLI |
| 21 | Verify persisted (creates identity) | `GET /api/v1/identities/?identifier=X[&transient=true][&feature=name]` | ENV | `identifier`, `transient`, `feature` | same shape (single object if `feature` given) | SRC |
| 22 | Environment default flags (no identity) | `GET /api/v1/flags/` | ENV | none | flags with `reason` | SRC |
| 23 | Environment document (all overrides) | `GET /api/v1/environment-document/` | **SRV** | none | environment doc incl. identity overrides if `use_identity_overrides_in_local_eval` | SRC (view); SPEC (body) |
| 24 | Audit rows for the desk's changes | `GET /api/v1/projects/{proj}/audit/?search={identifier}&environments={env_id}` | ADM | `search`, `environments`, `page` | `results[].log`, `.created_date`, `.author`, `.related_object_type` | SPEC (params); SRC (message text) |
| 25 | Segment members (NOT usable) | `GET /api/v1/projects/{proj}/segments/{id}/members/?environment={env_id}` | ADM | `environment` (required), `limit`, `cursor`, `q` | 404 on default OSS | SRC (404 gate) |
| 26 | Webhook registration for FLAG_UPDATED | `POST /api/v1/environments/{env}/webhooks/` | ADM | `url`, `enabled`, `secret` | `id` | route SRC (`api/environments/urls.py`); body fields LIVE? |

# (b) TEST ON DAY ONE

1. **Headless first-user bootstrap.** Does `POST /api/v1/auth/users/` work against a brand-new instance with the "Welcome to Flagsmith" screen? What fields are required, and does it return a token? If not, the dashboard has to be used once. Then confirm `/auth/login/` returns `key` and that a master API key can create everything else with `Api-Key`.
2. **Master key scope.** With `Authorization: Api-Key <key>`, confirm every row 5-24 works (pagination wrapper, identity pk resolution, permissions on identity featurestates).
3. **Identity-first flow.** Create identity then override, then `GET /api/v1/identities/?identifier=` from the SDK side. Confirm `reason == "TARGETING_MATCH; segment=identity_overrides"` and that `id`/`identity`/`reason` are not nulled (`hide_sensitive_data` is false).
4. **`feature_state_value` typing:** string, int, bool, and **float**; how a remote-config (non-boolean) feature round-trips; whether an override created with `enabled` equal to the default and no value is stored and audited.
5. **Segment on trait:** the exact nested rule JSON accepted (top-level `ALL` with direct `conditions` vs nested rule). Whether `company=acme` matches with a persisted trait (server `PUT /traits/bulk/`) and with a transient request trait. Whether `reason` names the segment.
6. **Precedence in practice:** identity override shadows a segment override. Make sure the preview detects it via `overridden_by`.
7. **`GET /featurestates/?feature=` on the environment** returns exactly one default row and no identity or segment rows. Response shape of `GET /api/v1/features/featurestates/?environment=&feature=`.
8. **Segment members:** confirm 404 on the default compose. Confirm `membership_counts` is empty.
9. **Delete path:** is FLAG_DELETED fired on identity-override delete? Does the audit row appear, and with what `log` text? Test with an environment-level webhook receiver (the task processor must be up).
10. **Audit `search` param** actually matches identifier text in `log`. Confirm that deleting an override created at the default value leaves no orphan.
11. **Webhook body:** `POST .../webhooks/` required fields and the HMAC secret header name.
12. **CLI base URL env var:** `FLAGSMITH_API_URL=http://localhost:8000` plus the mangled `FLAGSMITH_API_KEY_*` name; test `flag update --identifier` end to end if you want a CLI fallback.
13. **Spec-vs-live drift (#7679):** record the live JSON for rows 14, 15, 19, 20 and generate the Pydantic models from these, not from the spec.
14. **Rate and perf:** `.../all/` latency on a project with many features (it evaluates every feature).
15. **Delete segment override path** (row 13) and the 409/400 error when `use_v2_feature_versioning` is true.

# (c) Design implications

1. **Segment override for multi-user customers; identity override only for named users.** The desk maps a customer to a segment `customer:<name>` with rule `company EQUAL <name>`. One create at start, one delete at expiry, and future users are covered. Keep an identity-mode fallback for "these three emails".
2. **Segment mode needs a trait-hygiene step.** Because members cannot be listed on OSS, the desk must make traits true. Either (i) the app already sends `company` in its SDK identify call, or (ii) the desk persists `company=<name>` with `PUT /traits/bulk/` for a known identifier list (this creates the identities too). The preview then shows a sample, not a full member list, and must say so.
3. **Identity override is the only thing that restores exact "prior state" on delete, so snapshot first.** Before writing, GET row 15. If an override already exists, the desk should record `{id, enabled, value}` and restore it with PUT at expiry instead of deleting. A segment override only needs a delete, but first check row 19/20 for any `overridden_by == "IDENTITY"` users who will not be affected.
4. **Scheduling is the desk's job.** Identity overrides cannot use `live_from`. Persist the schedule (customer, feature, T0, T1, snapshot) in the desk's own store. Make "remove at expiry" idempotent (404 on delete means already gone) and add a startup reconciler.
5. **Verification via `reason`.** Use `POST /api/v1/identities/` with `transient: true` and the customer's traits. Assert on `enabled`, `feature_state_value` and `reason` (`identity_overrides` vs `segment=<name>`). It needs only an environment key and creates no identities, so verification itself has no side effects.
6. **Credentials.** The desk holds one `Api-Key` master key for admin calls and one server key for SDK-side calls. It needs no client key. Master key creation requires a one-time user Token, so a `make bootstrap` script should do signup, login, create org/project/env, mint both keys, then discard the token.
7. **Stay off Edge.** Assert `enable_dynamo_db == false` / no `use_edge_identities` at startup and refuse to run otherwise. PRs #9001/#8196 only matter for Edge.
8. **Use v1 environments** (leave `use_v2_feature_versioning` false). Segment-override creation fails on v2 environments. Identity overrides still work there.
9. **Audit and webhooks are free for the identity path** on core, so the desk can show "who/when" from `GET /audit/?search=`, and a FLAG_UPDATED receiver can confirm the change landed. Keep the task processor container running.
10. **Do not generate the client from the OpenAPI spec.** Use hand-written Pydantic models validated against live responses (see TEST 13). The spec omits `q` on identities, and `FeatureStateSerializerBasic` differs in shape between list and create.
