import type { components } from './generated';
import type {
  AcceptInviteRequest,
  AcceptInviteResponse,
  AuthSessionResponse,
  CreateInviteResponse,
  CurrentInviteResponse,
  DeleteAccountRequest,
  DeletePlannedMeetingRequest,
  EndPairRequest,
  EndPairResponse,
  ExportAccount,
  ExportPair,
  ExportPartnerSummary,
  ExportPlannedMeeting,
  ExportReunion,
  HomeOpenSessionSummary,
  HomePairSummary,
  HomePartnerSummary,
  HomeResponse,
  InvitePreviewResponse,
  InviteSummary,
  InviteTokenRequest,
  LoginRequest,
  PlannedMeetingResponse,
  PreviousPairItem,
  PreviousPairsResponse,
  PrivacyExportResponse,
  ProfileResponse,
  PushConfigResponse,
  PushPreferencesRequest,
  PushPreferencesResponse,
  PushStatusResponse,
  PushSubscriptionRequest,
  PushSubscriptionResponse,
  PushUnsubscribeRequest,
  PutPlannedMeetingRequest,
  RegisterRequest,
  ReunionCancelResponse,
  ReunionConfirmRequest,
  ReunionConfirmResponse,
  ReunionItemResponse,
  ReunionListResponse,
  ReunionSessionStartResponse,
  ReunionSessionStatusResponse,
  SendAffectionRequest,
  SendAffectionResponse,
  UpdateProfileRequest,
  UserResponse,
} from './types';

type Schemas = components['schemas'];

type AssertAssignable<Actual, Expected> = [Actual] extends [Expected]
  ? true
  : false;

type AssertExactKeys<A, B> = [Exclude<keyof A, keyof B>] extends [never]
  ? [Exclude<keyof B, keyof A>] extends [never]
    ? true
    : false
  : false;

type CheckRequest<FrontendReq, OpenApiReq> = [
  AssertAssignable<FrontendReq, OpenApiReq>,
  AssertExactKeys<FrontendReq, OpenApiReq>,
];

/* Em respostas FastAPI/Pydantic, campos com default=None são sempre serializados no JSON. */
type DeepRequired<T> = T extends readonly (infer U)[]
  ? DeepRequired<U>[]
  : T extends object
    ? { [K in keyof T]-?: DeepRequired<T[K]> }
    : T;

type CheckResponse<OpenApiRes, FrontendRes> = [
  AssertAssignable<DeepRequired<OpenApiRes>, DeepRequired<FrontendRes>>,
  AssertExactKeys<OpenApiRes, FrontendRes>,
];

type VerifyAll<T extends readonly (readonly [true, true])[]> = T;

type _ContractChecks = VerifyAll<[
  /* Auth */
  CheckRequest<RegisterRequest, Schemas['RegisterRequest']>,
  CheckRequest<LoginRequest, Schemas['LoginRequest']>,
  CheckRequest<UpdateProfileRequest, Schemas['UpdateProfileRequest']>,
  CheckResponse<Schemas['UserResponse'], UserResponse>,
  CheckResponse<Schemas['AuthSessionResponse'], AuthSessionResponse>,
  CheckResponse<Schemas['ProfileResponse'], ProfileResponse>,

  /* Invites & Pairs */
  CheckResponse<Schemas['InviteSummary'], InviteSummary>,
  CheckResponse<Schemas['CreateInviteResponse'], CreateInviteResponse>,
  CheckResponse<Schemas['CurrentInviteResponse'], CurrentInviteResponse>,
  CheckRequest<InviteTokenRequest, Schemas['InviteTokenRequest']>,
  CheckResponse<Schemas['InvitePreviewResponse'], InvitePreviewResponse>,
  CheckRequest<AcceptInviteRequest, Schemas['AcceptInviteRequest']>,
  CheckResponse<Schemas['AcceptInviteResponse'], AcceptInviteResponse>,
  CheckResponse<Schemas['PreviousPairItem'], PreviousPairItem>,
  CheckResponse<Schemas['PreviousPairsResponse'], PreviousPairsResponse>,
  CheckRequest<EndPairRequest, Schemas['EndPairRequest']>,
  CheckResponse<Schemas['EndPairResponse'], EndPairResponse>,

  /* Meetings & Home */
  CheckRequest<PutPlannedMeetingRequest, Schemas['PutPlannedMeetingRequest']>,
  CheckRequest<DeletePlannedMeetingRequest, Schemas['DeletePlannedMeetingRequest']>,
  CheckResponse<Schemas['PlannedMeetingResponse'], PlannedMeetingResponse>,
  CheckResponse<Schemas['HomePairSummary'], HomePairSummary>,
  CheckResponse<Schemas['HomePartnerSummary'], HomePartnerSummary>,
  CheckResponse<Schemas['HomeOpenSessionSummary'], HomeOpenSessionSummary>,
  CheckResponse<Schemas['HomeResponse'], HomeResponse>,

  /* Reunions & History */
  CheckResponse<Schemas['ReunionSessionStartResponse'], ReunionSessionStartResponse>,
  CheckResponse<Schemas['ReunionSessionStatusResponse'], ReunionSessionStatusResponse>,
  CheckRequest<ReunionConfirmRequest, Schemas['ReunionConfirmRequest']>,
  CheckResponse<Schemas['ReunionConfirmResponse'], ReunionConfirmResponse>,
  CheckResponse<Schemas['ReunionCancelResponse'], ReunionCancelResponse>,
  CheckResponse<Schemas['ReunionItemResponse'], ReunionItemResponse>,
  CheckResponse<Schemas['ReunionListResponse'], ReunionListResponse>,

  /* Privacy */
  CheckResponse<Schemas['ExportAccount'], ExportAccount>,
  CheckResponse<Schemas['ExportPartnerSummary'], ExportPartnerSummary>,
  CheckResponse<Schemas['ExportPlannedMeeting'], ExportPlannedMeeting>,
  CheckResponse<Schemas['ExportReunion'], ExportReunion>,
  CheckResponse<Schemas['ExportPair'], ExportPair>,
  CheckResponse<Schemas['PrivacyExportResponse'], PrivacyExportResponse>,
  CheckRequest<DeleteAccountRequest, Schemas['DeleteAccountRequest']>,

  /* Push & Affection */
  CheckResponse<Schemas['PushConfigResponse'], PushConfigResponse>,
  CheckResponse<Schemas['PushStatusResponse'], PushStatusResponse>,
  CheckRequest<PushSubscriptionRequest, Schemas['PushSubscriptionRequest']>,
  CheckResponse<Schemas['PushSubscriptionResponse'], PushSubscriptionResponse>,
  CheckRequest<PushPreferencesRequest, Schemas['PushPreferencesRequest']>,
  CheckResponse<Schemas['PushPreferencesResponse'], PushPreferencesResponse>,
  CheckRequest<PushUnsubscribeRequest, Schemas['PushUnsubscribeRequest']>,
  CheckRequest<SendAffectionRequest, Schemas['SendAffectionRequest']>,
  CheckResponse<Schemas['SendAffectionResponse'], SendAffectionResponse>,
]>;

export type { _ContractChecks };
