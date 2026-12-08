# MEDVERSE database schema

Generated from the SQLAlchemy models (`backend/app/models.py`) by `backend/scripts/gen_docs.py`; do not edit by hand.
Local development and tests bootstrap tables with `Base.metadata.create_all`; production schema is provisioned explicitly with Alembic. SQLite in development, PostgreSQL 17 + pgvector in Docker.
Production deployments must run `alembic upgrade head` before starting the API. For existing unversioned databases, see the backup and baseline-stamp procedure in [`infra/README.md`](../infra/README.md).

**Encryption at rest.** Columns typed `EncryptedText` / `EncryptedJSON` hold Fernet ciphertext (key: `FIELD_ENCRYPTION_KEY`). Uploaded files are encrypted before they reach `STORAGE_DIR`. The audit log never stores message content.

## `audit_log`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | Integer | no | PK |
| `at` | DateTime | no | indexed |
| `actor_user_id` | String(32) | yes | indexed |
| `actor_role` | String(16) | yes |  |
| `action` | String(64) | no | indexed |
| `object_type` | String(32) | yes |  |
| `object_id` | String(32) | yes |  |
| `meta` | JSONText | yes |  |

## `knowledge_sources`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `publisher` | String(64) | no |  |
| `title` | String(255) | no |  |
| `url` | String(512) | no |  |
| `license` | String(255) | no |  |
| `language` | String(8) | no |  |
| `retrieved_on` | String(10) | no |  |
| `content_hash` | String(64) | no |  |
| `version` | Integer | no |  |

## `users`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `email` | String(255) | no | indexed unique |
| `password_hash` | String(255) | no |  |
| `display_name` | EncryptedText | no |  |
| `role` | String(16) | no |  |
| `locale` | String(8) | no |  |
| `region` | String(8) | no |  |
| `low_bandwidth` | Boolean | no |  |
| `reduced_motion` | Boolean | no |  |
| `created_at` | DateTime | no |  |
| `deletion_requested_at` | DateTime | yes |  |
| `disabled` | Boolean | no |  |

## `clinician_verifications`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `clinician_user_id` | String(32) | no | → `users.id` (cascade) indexed unique |
| `status` | String(24) | no |  |
| `requested_at` | DateTime | no |  |
| `reviewer_user_id` | String(32) | yes |  |
| `reviewed_at` | DateTime | yes |  |

## `consents`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `user_id` | String(32) | no | → `users.id` (cascade) indexed |
| `scope` | String(32) | no |  |
| `version` | String(16) | no |  |
| `granted` | Boolean | no |  |
| `created_at` | DateTime | no |  |

## `knowledge_chunks`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `source_id` | String(32) | no | → `knowledge_sources.id` (cascade) indexed |
| `ordinal` | Integer | no |  |
| `text` | Text | no |  |
| `embedding` | JSONText | no |  |
| `embedding_model` | String(64) | no |  |

## `notifications`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `user_id` | String(32) | no | → `users.id` (cascade) indexed |
| `kind` | String(24) | no |  |
| `title` | EncryptedText | no |  |
| `body` | EncryptedText | yes |  |
| `link` | String(255) | yes |  |
| `read_at` | DateTime | yes |  |
| `created_at` | DateTime | no |  |

## `organizations`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `name` | String(160) | no |  |
| `kind` | String(16) | no |  |
| `review_state` | String(24) | no |  |
| `created_by_user_id` | String(32) | no | → `users.id` (cascade) indexed |
| `reviewer_user_id` | String(32) | yes | → `users.id` (set null) |
| `created_at` | DateTime | no |  |
| `updated_at` | DateTime | no |  |
| `reviewed_at` | DateTime | yes |  |

**Checks**

- `ck_organizations_kind`: `kind IN ('clinic', 'pharmacy')`
- `ck_organizations_review_state`: `review_state IN ('pending_review', 'admin_approved', 'admin_rejected', 'needs_information', 'suspended')`

## `profiles`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `owner_user_id` | String(32) | no | → `users.id` (cascade) indexed |
| `display_name` | EncryptedText | no |  |
| `relationship_to_owner` | String(16) | no |  |
| `birth_year` | Integer | yes |  |
| `sex` | String(16) | no |  |
| `allergies` | EncryptedJSON | yes |  |
| `conditions` | EncryptedJSON | yes |  |
| `guardian_attested_at` | DateTime | yes |  |
| `created_at` | DateTime | no |  |

## `care_relationships`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `profile_id` | String(32) | no | → `profiles.id` (cascade) indexed |
| `clinician_user_id` | String(32) | no | → `users.id` (cascade) indexed |
| `scope` | String(32) | no |  |
| `granted_at` | DateTime | no |  |
| `revoked_at` | DateTime | yes |  |

**Checks**

- `ck_care_relationships_scope`: `scope = 'profile_summary'`

## `consultations`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `profile_id` | String(32) | no | → `profiles.id` (cascade) indexed |
| `persona_id` | String(32) | no |  |
| `language` | String(8) | no |  |
| `mode` | String(16) | no |  |
| `status` | String(16) | no |  |
| `triage_level` | String(16) | yes |  |
| `frame` | EncryptedJSON | yes |  |
| `chief_complaint_label` | EncryptedText | yes |  |
| `created_at` | DateTime | no |  |
| `updated_at` | DateTime | no |  |
| `completed_at` | DateTime | yes |  |

## `documents`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `profile_id` | String(32) | no | → `profiles.id` (cascade) indexed |
| `filename` | EncryptedText | no |  |
| `mime` | String(64) | no |  |
| `size` | Integer | no |  |
| `sha256` | String(64) | no |  |
| `storage_key` | String(128) | no |  |
| `status` | String(24) | no |  |
| `doc_type` | String(24) | no |  |
| `page_count` | Integer | yes |  |
| `extracted_text` | EncryptedText | yes |  |
| `collected_on` | String(10) | yes |  |
| `created_at` | DateTime | no |  |

## `journal_entries`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `profile_id` | String(32) | no | → `profiles.id` (cascade) indexed |
| `transcript` | EncryptedText | no |  |
| `mood` | Integer | yes |  |
| `energy` | Integer | yes |  |
| `source` | String(12) | no |  |
| `duration_s` | Float | yes |  |
| `tags` | JSONText | no |  |
| `created_at` | DateTime | no |  |

## `medications`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `profile_id` | String(32) | no | → `profiles.id` (cascade) indexed |
| `name` | EncryptedText | no |  |
| `strength` | EncryptedText | yes |  |
| `instructions` | EncryptedText | yes |  |
| `prescriber` | EncryptedText | yes |  |
| `active` | Boolean | no |  |
| `reminder_times` | JSONText | no |  |
| `started_on` | String(10) | yes |  |
| `stopped_on` | String(10) | yes |  |
| `created_at` | DateTime | no |  |

## `organization_memberships`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `organization_id` | String(32) | no | → `organizations.id` (cascade) indexed |
| `user_id` | String(32) | no | → `users.id` (cascade) indexed |
| `created_at` | DateTime | no |  |

## `timeline_events`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `profile_id` | String(32) | no | → `profiles.id` (cascade) indexed |
| `kind` | String(24) | no |  |
| `title` | EncryptedText | no |  |
| `detail` | EncryptedText | yes |  |
| `ref_type` | String(24) | yes |  |
| `ref_id` | String(32) | yes |  |
| `severity` | Integer | yes |  |
| `occurred_at` | DateTime | no | indexed |

## `lab_results`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `document_id` | String(32) | no | → `documents.id` (cascade) indexed |
| `profile_id` | String(32) | no | → `profiles.id` (cascade) indexed |
| `analyte_code` | String(32) | no | indexed |
| `analyte_label` | String(128) | no |  |
| `value` | Float | no |  |
| `unit` | String(24) | no |  |
| `ref_low` | Float | yes |  |
| `ref_high` | Float | yes |  |
| `flag` | String(12) | no |  |
| `page` | Integer | no |  |
| `line_no` | Integer | no |  |
| `raw_line` | EncryptedText | no |  |
| `collected_on` | String(10) | yes |  |
| `created_at` | DateTime | no |  |

## `medication_logs`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `medication_id` | String(32) | no | → `medications.id` (cascade) indexed |
| `scheduled_for` | String(16) | no |  |
| `status` | String(12) | no |  |
| `created_at` | DateTime | no |  |

## `messages`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `consultation_id` | String(32) | no | → `consultations.id` (cascade) indexed |
| `seq` | Integer | no |  |
| `role` | String(16) | no |  |
| `content` | EncryptedText | no |  |
| `input_mode` | String(16) | no |  |
| `meta` | JSONText | yes |  |
| `created_at` | DateTime | no |  |

## `reports`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `profile_id` | String(32) | no | → `profiles.id` (cascade) indexed |
| `consultation_id` | String(32) | yes | → `consultations.id` (set null) |
| `status` | String(24) | no |  |
| `content` | EncryptedJSON | no |  |
| `integrity_hash` | String(64) | no |  |
| `language` | String(8) | no |  |
| `created_at` | DateTime | no |  |
| `updated_at` | DateTime | no |  |

## `safety_events`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `profile_id` | String(32) | no | → `profiles.id` (cascade) indexed |
| `consultation_id` | String(32) | yes | → `consultations.id` (cascade) |
| `level` | String(16) | no |  |
| `rule_ids` | JSONText | no |  |
| `protocol_version` | String(32) | no |  |
| `source` | String(16) | no |  |
| `acknowledged_at` | DateTime | yes |  |
| `created_at` | DateTime | no |  |

## `secure_conversations`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `relationship_id` | String(32) | no | → `care_relationships.id` (cascade) indexed |
| `profile_id` | String(32) | no | → `profiles.id` (cascade) indexed |
| `patient_user_id` | String(32) | no | → `users.id` (cascade) indexed |
| `clinician_user_id` | String(32) | no | → `users.id` (cascade) indexed |
| `consent_version` | String(32) | no |  |
| `patient_consented_at` | DateTime | no |  |
| `created_at` | DateTime | no |  |
| `updated_at` | DateTime | no |  |

## `appointments`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `profile_id` | String(32) | no | → `profiles.id` (cascade) indexed |
| `title` | EncryptedText | no |  |
| `clinician_name` | EncryptedText | yes |  |
| `location` | EncryptedText | yes |  |
| `starts_at` | DateTime | no |  |
| `notes` | EncryptedText | yes |  |
| `prep_questions` | EncryptedJSON | yes |  |
| `report_id` | String(32) | yes | → `reports.id` (set null) |
| `handoff_clinician_id` | String(32) | yes | → `users.id` |
| `status` | String(16) | no |  |
| `created_at` | DateTime | no |  |

## `report_reviews`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `report_id` | String(32) | no | → `reports.id` (cascade) indexed |
| `reviewer_user_id` | String(32) | no | → `users.id` |
| `decision` | String(24) | no |  |
| `comments` | EncryptedText | yes |  |
| `corrections` | EncryptedJSON | yes |  |
| `created_at` | DateTime | no |  |

## `secure_messages`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `conversation_id` | String(32) | no | → `secure_conversations.id` (cascade) indexed |
| `sender_user_id` | String(32) | no | → `users.id` (cascade) indexed |
| `content` | EncryptedText | no |  |
| `created_at` | DateTime | no |  |
| `read_at` | DateTime | yes |  |

## `share_grants`

| Column | Type | Null | Key / reference |
|---|---|---|---|
| `id` | String(32) | no | PK |
| `report_id` | String(32) | no | → `reports.id` (cascade) indexed |
| `profile_id` | String(32) | no | → `profiles.id` (cascade) |
| `grantee_user_id` | String(32) | no | → `users.id` (cascade) indexed |
| `granted_by_user_id` | String(32) | no | → `users.id` |
| `message` | EncryptedText | yes |  |
| `created_at` | DateTime | no |  |
| `revoked_at` | DateTime | yes |  |
