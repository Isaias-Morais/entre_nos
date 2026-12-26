export const ERROR_CODES = [
  'UNAUTHENTICATED',
  'CSRF_INVALID',
  'FORBIDDEN',
  'NOT_FOUND',
  'VALIDATION_ERROR',
  'RATE_LIMITED',
  'IDEMPOTENCY_CONFLICT',
  'INVALID_CREDENTIALS',
  'REGISTRATION_FAILED',
  'INVITE_INVALID_OR_EXPIRED',
  'SELF_INVITE_NOT_ALLOWED',
  'ALREADY_PAIRED',
  'PAIR_NOT_ACTIVE',
  'MEETING_VERSION_CONFLICT',
  'SESSION_ALREADY_OPEN',
  'SESSION_NOT_OPEN',
  'SESSION_EXPIRED',
  'SESSION_LOCKED_MAX_ATTEMPTS',
  'SELF_CONFIRM_NOT_ALLOWED',
  'INVALID_EVIDENCE',
  'REAUTHENTICATION_FAILED',
  'SERVER_BUSY',
  'INTERNAL_ERROR',
] as const;

export type ErrorCode = (typeof ERROR_CODES)[number];

export interface ApiErrorPayload {
  code: ErrorCode | string;
  message: string;
  request_id: string;
  details?: unknown;
}

export interface ApiErrorEnvelope {
  error: ApiErrorPayload;
}

/* ---------------- Auth ---------------- */

export interface RegisterRequest {
  email: string;
  password: string;
  display_name: string;
  timezone_iana?: string | null;
  accept_terms: boolean;
  accept_privacy: boolean;
  privacy_policy_version: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface UpdateProfileRequest {
  display_name?: string;
  timezone_iana?: string | null;
}

export interface UserResponse {
  id: string;
  email: string;
  display_name: string;
  timezone_iana: string | null;
  privacy_policy_version: string;
  terms_accepted_at_utc: string;
  privacy_accepted_at_utc: string;
  created_at_utc: string;
}

export interface AuthSessionResponse {
  user: UserResponse;
  csrf_token: string;
  server_now_utc: string;
}

export interface ProfileResponse {
  user: UserResponse;
  server_now_utc: string;
}

/* ---------------- Invites & Pairs ---------------- */

export interface InviteSummary {
  invite_id: string;
  status: string;
  created_at_utc: string;
  expires_at_utc: string;
}

export interface CreateInviteResponse {
  invite_id: string;
  invite_url: string | null;
  expires_at_utc: string;
  server_now_utc: string;
  token_already_issued: boolean;
}

export interface CurrentInviteResponse {
  invite: InviteSummary | null;
  server_now_utc: string;
}

export interface InviteTokenRequest {
  token: string;
}

export interface InvitePreviewResponse {
  inviter_display_name: string;
  expires_at_utc: string;
  shares: string[];
  server_now_utc: string;
}

export interface AcceptInviteRequest {
  token: string;
  consent_accepted: boolean;
}

export interface AcceptInviteResponse {
  pair_id: string;
  status: string;
  partner_display_name: string;
  created_at_utc: string;
  server_now_utc: string;
}

export interface PreviousPairItem {
  pair_id: string;
  status: string;
  partner_display_name: string;
  is_partner_anonymized: boolean;
  created_at_utc: string;
  ended_at_utc: string | null;
  last_reunion_at_utc: string | null;
}

export interface PreviousPairsResponse {
  items: PreviousPairItem[];
  page: number;
  limit: number;
  total: number;
  server_now_utc: string;
}

export interface EndPairRequest {
  confirm: boolean;
}

export interface EndPairResponse {
  pair_id: string;
  status: string;
  ended_at_utc: string;
  server_now_utc: string;
}

/* ---------------- Meetings & Home ---------------- */

export interface PutPlannedMeetingRequest {
  scheduled_for_local: string;
  timezone_iana: string;
  version: number;
}

export interface DeletePlannedMeetingRequest {
  version: number;
}

export interface PlannedMeetingResponse {
  pair_id: string;
  scheduled_for_utc: string | null;
  timezone_iana: string | null;
  version: number;
  updated_by_self: boolean | null;
  updated_by_label: string | null;
  updated_at_utc: string;
  server_now_utc: string;
}

export interface HomePairSummary {
  id: string;
  status: string;
  created_at_utc: string;
  ended_at_utc: string | null;
}

export interface HomePartnerSummary {
  display_name: string;
  timezone_iana: string | null;
  is_anonymized: boolean;
}

export type ReunionRole = 'initiator' | 'responder';

export interface HomeOpenSessionSummary {
  id: string;
  role: ReunionRole;
  status: string;
  expires_at_utc: string;
  attempts_remaining: number;
}

export interface HomeResponse {
  server_now_utc: string;
  state: 'unpaired' | 'active';
  pair: HomePairSummary | null;
  partner: HomePartnerSummary | null;
  planned_meeting: PlannedMeetingResponse | null;
  last_reunion_at_utc: string | null;
  days_since_last: number | null;
  reunion_today: boolean;
  is_meeting_overdue: boolean;
  open_reunion_session: HomeOpenSessionSummary | null;
}

/* ---------------- Reunions & History ---------------- */

export type ReunionOriginType = 'PLANNED' | 'SURPRISE';
export type ReunionEvidenceType = 'qr_token' | 'short_code';

export interface ReunionSessionStartResponse {
  session_id: string;
  pair_id: string;
  status: string;
  role: ReunionRole;
  expires_at_utc: string;
  qr_payload: string | null;
  qr_visual_expires_at_utc: string | null;
  short_code: string | null;
  attempts_remaining: number;
  server_now_utc: string;
  already_open: boolean;
}

export interface ReunionSessionStatusResponse {
  session_id: string;
  pair_id: string;
  status: string;
  close_reason: string | null;
  role: ReunionRole;
  expires_at_utc: string;
  closed_at_utc: string | null;
  qr_payload: string | null;
  qr_visual_expires_at_utc: string | null;
  attempts_remaining: number;
  server_now_utc: string;
}

export interface ReunionConfirmRequest {
  evidence_type: ReunionEvidenceType;
  payload: string;
}

export interface ReunionConfirmResponse {
  session_id: string;
  status: string;
  reunion_id: string;
  confirmed_at_utc: string;
  origin_type: ReunionOriginType;
  next_meeting_cleared: boolean;
  preserved_next_meeting_at_utc: string | null;
  server_now_utc: string;
}

export interface ReunionCancelResponse {
  session_id: string;
  status: string;
  close_reason: string | null;
  closed_at_utc: string | null;
  server_now_utc: string;
}

export interface ReunionItemResponse {
  reunion_id: string;
  confirmed_at_utc: string;
  origin_type: ReunionOriginType;
  planned_for_snapshot_utc: string | null;
  planned_tz_snapshot: string | null;
}

export interface ReunionListResponse {
  pair_id: string;
  items: ReunionItemResponse[];
  page: number;
  limit: number;
  total: number;
  has_more: boolean;
  server_now_utc: string;
}

/* ---------------- Privacy ---------------- */

export interface ExportAccount {
  email: string;
  display_name: string;
  timezone_iana: string | null;
  created_at_utc: string;
  terms_accepted_at_utc: string;
  privacy_accepted_at_utc: string;
  privacy_policy_version: string;
}

export interface ExportPartnerSummary {
  display_name: string;
  is_anonymized: boolean;
  timezone_iana: string | null;
}

export interface ExportPlannedMeeting {
  scheduled_for_utc: string | null;
  timezone_iana: string | null;
  version: number;
  updated_at_utc: string;
}

export interface ExportReunion {
  reunion_id: string;
  confirmed_at_utc: string;
  origin_type: ReunionOriginType;
  planned_for_snapshot_utc: string | null;
  planned_tz_snapshot: string | null;
}

export interface ExportPair {
  pair_id: string;
  status: string;
  created_at_utc: string;
  ended_at_utc: string | null;
  partner_summary: ExportPartnerSummary;
  planned_meeting: ExportPlannedMeeting | null;
  reunions: ExportReunion[];
}

export interface PrivacyExportResponse {
  exported_at_utc: string;
  format_version: string;
  account: ExportAccount;
  pairs: ExportPair[];
}

export interface DeleteAccountRequest {
  current_password: string;
  confirm_irreversible: true;
}

/* ---------------- Push & Affection ---------------- */

export interface PushConfigResponse {
  enabled: boolean;
  vapid_public_key: string | null;
}

export interface PushStatusResponse {
  enabled: boolean;
  current_user_devices: number;
  partner_has_push: boolean;
  discreet_mode: boolean;
}

export interface PushSubscriptionRequest {
  endpoint: string;
  p256dh: string;
  auth: string;
  discreet_mode: boolean;
}

export interface PushSubscriptionResponse {
  registered: boolean;
  discreet_mode: boolean;
  device_count: number;
  server_now_utc: string;
}

export interface PushPreferencesRequest {
  discreet_mode: boolean;
}

export interface PushPreferencesResponse {
  discreet_mode: boolean;
  device_count: number;
  server_now_utc: string;
}

export interface PushUnsubscribeRequest {
  endpoint?: string | null;
}

export interface SendAffectionRequest {
  message: string;
}

export interface SendAffectionResponse {
  sent: boolean;
  partner_has_push: boolean;
  delivered_devices: number;
  stale_removed: number;
  server_now_utc: string;
}
