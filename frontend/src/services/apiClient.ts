import { env } from "../config/env";

export interface HealthPayload {
  status: "ok";
  app_name: string;
  tagline: string;
  version: string;
  phase: string;
  deployment_mode: "local" | "server";
}

export interface SystemInfoPayload {
  app_name: string;
  version: string;
  environment: string;
  deployment_mode: "local" | "server";
  inference_provider: "ollama" | "llamacpp";
  inference_device: "cpu" | "gpu";
  inference_threads: number;
  inference_context_length: number;
  inference_gpu_layers: number;
  default_model: string;
  server_token_configured: boolean;
  database_ready: boolean;
  python_version: string;
  platform: string;
}

export interface ProjectItem {
  id: string;
  name: string;
  description: string;
  genre: string;
  status: "active" | "archived";
  created_at: string;
  updated_at: string;
}

export interface ProjectCreateInput {
  name: string;
  description: string;
  genre: string;
}

export interface ProjectUpdateInput {
  name?: string;
  description?: string;
  genre?: string;
  status?: "active" | "archived";
}

export type ScriptType = "Script" | "LocalScript" | "ModuleScript" | "Markdown" | "JSON";

export interface ProjectFileItem {
  id: string;
  project_id: string;
  path: string;
  service: string;
  script_type: ScriptType;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectFileUpsertInput {
  path: string;
  service: string;
  script_type: ScriptType;
  content: string;
}

export interface ProjectFileUpdateInput {
  path?: string;
  service?: string;
  script_type?: ScriptType;
  content?: string;
}

export interface ProjectExportOptions {
  include_memories?: boolean;
  include_docs?: boolean;
  save_copy?: boolean;
}

export interface ProjectExportPreviewPayload {
  project_id: string;
  project_name: string;
  archive_name: string;
  file_count: number;
  luau_file_count: number;
  memory_count: number;
  total_content_bytes: number;
  include_memories: boolean;
  include_docs: boolean;
  included_paths: string[];
  naming_notes: string[];
  rojo_project: Record<string, unknown>;
  verification_status: "unverified_in_studio";
  disclaimer: string;
}

export interface ProjectExportZipResult {
  blob: Blob;
  filename: string;
  fileCount: number | null;
}

export type MemoryCategory = "architecture" | "mechanics" | "economy" | "security" | "constraint";

export interface ProjectMemoryItem {
  id: string;
  project_id: string;
  category: MemoryCategory;
  title: string;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectMemoryCreateInput {
  category: MemoryCategory;
  title: string;
  content: string;
}

export interface ProjectMemoryUpdateInput {
  category?: MemoryCategory;
  title?: string;
  content?: string;
}

export type AiMode =
  | "builder"
  | "coder"
  | "debugger"
  | "architect"
  | "planner"
  | "auditor"
  | "optimizer"
  | "chat";

export type MessageRole = "user" | "assistant" | "system";

export interface ConversationItem {
  id: string;
  project_id: string | null;
  mode: AiMode;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface MessageItem {
  id: string;
  conversation_id: string;
  role: MessageRole;
  content: string;
  model_name: string | null;
  created_at: string;
}

export interface ConversationDetailItem extends ConversationItem {
  messages: MessageItem[];
}

export interface ConversationCreateInput {
  project_id?: string | null;
  mode?: AiMode;
  title: string;
}

export interface ConversationUpdateInput {
  title?: string;
  mode?: AiMode;
}

export interface MessageCreateInput {
  role: MessageRole;
  content: string;
  model_name?: string | null;
}

export interface SettingsMapPayload {
  settings: Record<string, string>;
}

export type CompatibilityVerdict = "recommended" | "tight_fit" | "too_large" | "unknown";

export interface DiscoveredGgufModelPayload {
  filename: string;
  relative_path: string;
  directory_label: string;
  size_bytes: number;
  parameter_hint: string | null;
  quantization_hint: string | null;
  modified_at: string | null;
  accessible: boolean;
  error: string | null;
  is_preferred: boolean;
  compatibility: CompatibilityVerdict;
  estimated_ram_gb: number | null;
}

export interface GgufScanPayload {
  configured_directory: string;
  resolved_directory: string | null;
  directory_exists: boolean;
  accessible: boolean;
  error_code: string | null;
  error_message: string | null;
  preferred_model: string | null;
  models: DiscoveredGgufModelPayload[];
  warnings: string[];
}

export interface PreferredGgufPayload {
  preferred_model: string;
  available_in_directory: boolean;
  message: string;
}

export interface OllamaTestPayload {
  base_url: string;
  binary_installed: boolean;
  available: boolean;
  configured_model: string;
  model_available: boolean;
  latency_ms: number | null;
  error_code: string | null;
  error_message: string | null;
  models: ModelInfoPayload[];
  setup_instructions: string[];
}

export interface DetectedHardwarePayload {
  cpu_name: string;
  cpu_architecture: string;
  logical_cores: number | null;
  physical_cores: number | null;
  ram_total_gb: number | null;
  ram_available_gb: number | null;
  gpu_name: string | null;
  gpu_vram_gb: number | null;
  os_name: string;
  detection_notes: string[];
}

export interface CompatibilityEstimateInput {
  model_name: string;
  size_bytes?: number | null;
  parameter_size?: string | null;
  quantization?: string | null;
  context_length?: number;
  override_ram_total_gb?: number | null;
  override_vram_gb?: number | null;
}

export interface CompatibilityEstimatePayload {
  model_name: string;
  verdict: CompatibilityVerdict;
  estimated_ram_gb: number | null;
  weights_ram_gb: number | null;
  kv_cache_gb: number | null;
  overhead_gb: number;
  usable_budget_gb: number | null;
  headroom_gb: number | null;
  parameter_hint: string | null;
  quantization_hint: string | null;
  context_length: number;
  recommended_context_length: number;
  recommended_gpu_layers: number;
  summary: string;
  reasons: string[];
  disclaimer: string;
}

export interface RecommendedModelPayload {
  name: string;
  provider: string;
  parameter_size: string;
  quantization: string;
  approx_size_gb: number;
  min_ram_gb: number;
  recommended_context: number;
  notes: string;
  installed: boolean;
}

export interface ModeModelConfigEntryPayload {
  mode_id: AiMode;
  mode_name: string;
  focus: string;
  override_provider: "ollama" | "llamacpp" | null;
  override_model: string | null;
  effective_provider: "ollama" | "llamacpp";
  effective_model: string;
  is_custom: boolean;
  available: boolean;
  availability_note: string;
  compatibility: CompatibilityVerdict;
  estimated_ram_gb: number | null;
}

export interface ModeModelOverrideInput {
  mode_id: AiMode;
  provider: "ollama" | "llamacpp" | null;
  model: string | null;
}

export interface ModeModelsPayload {
  default_provider: "ollama" | "llamacpp";
  default_model: string;
  modes: ModeModelConfigEntryPayload[];
}

export interface LibraryModelEntryPayload {
  name: string;
  provider: "ollama" | "llamacpp";
  source: "ollama" | "local_gguf";
  size_bytes: number | null;
  parameter_size: string | null;
  quantization: string | null;
  location: string;
  available: boolean;
  is_preferred: boolean;
  compatibility: CompatibilityVerdict;
  estimated_ram_gb: number | null;
}

export interface ModelManagementOverviewPayload {
  hardware: DetectedHardwarePayload;
  recommendations: RecommendedModelPayload[];
  advisor_disclaimer: string;
  ollama: OllamaTestPayload;
  gguf: GgufScanPayload;
  library: LibraryModelEntryPayload[];
  mode_configs: ModeModelsPayload;
  auto_download_enabled: boolean;
  llamacpp_execution_ready: boolean;
}

export type StudioBridgeState = "disabled" | "waiting_for_studio" | "connected" | "disconnected";
export type SyncAction = "create" | "update" | "unchanged" | "conflict" | "studio_only";
export type ConflictResolution = "skip" | "keep_studio" | "overwrite_studio";

export interface StudioSessionInfoPayload {
  client_name: string;
  studio_version: string | null;
  plugin_version: string | null;
  connected_at: string;
  last_heartbeat_at: string;
  selected_project_id: string | null;
}

export interface StudioBridgeStatusPayload {
  state: StudioBridgeState;
  localhost_only: boolean;
  bridge_enabled: boolean;
  token_configured: boolean;
  connected: boolean;
  session: StudioSessionInfoPayload | null;
  studio_runtime_verified: boolean;
  setup_instructions: string[];
  security_notes: string[];
  last_sync: {
    project_id?: string;
    project_name?: string;
    applied_at?: string;
    written_count?: number;
    skipped_count?: number;
    preserved_studio_only_count?: number;
  } | null;
}

export interface StudioEnablePayload {
  state: StudioBridgeState;
  pairing_token: string;
  token_hint: string;
  expires_note: string;
  localhost_url: string;
  setup_instructions: string[];
}

export interface StudioSyncPreviewItemPayload {
  path: string;
  service: string;
  script_type: ScriptType;
  action: SyncAction;
  local_hash: string | null;
  studio_hash: string | null;
  local_bytes: number;
  reason: string;
  requires_resolution: boolean;
}

export interface StudioSyncPreviewPayload {
  project_id: string;
  project_name: string;
  total_local_files: number;
  create_count: number;
  update_count: number;
  unchanged_count: number;
  conflict_count: number;
  studio_only_count: number;
  items: StudioSyncPreviewItemPayload[];
  verification_status: "unverified_in_studio";
  disclaimer: string;
}

export interface StudioSyncApplyInput {
  user_approved: boolean;
  approved_paths: string[];
  conflict_resolutions?: Record<string, ConflictResolution>;
  include_docs?: boolean;
}

export interface StudioSyncApplyPayload {
  project_id: string;
  project_name: string;
  applied_at: string;
  files_to_write: Array<{
    path: string;
    service: string;
    script_type: ScriptType;
    action: "create" | "update" | "overwrite_studio";
    content_hash: string;
    content: string;
  }>;
  skipped_paths: string[];
  preserved_studio_only_paths: string[];
  auto_executed: boolean;
  verification_status: "unverified_in_studio";
  summary: string;
}

export interface LuauValidationIssuePayload {
  severity: "error" | "warning" | "info";
  code: string;
  message: string;
  path: string | null;
  line: number | null;
}

export interface LuauValidationReportPayload {
  project_id: string;
  project_name: string;
  file_count: number;
  luau_file_count: number;
  valid: boolean;
  checks_run: string[];
  error_count: number;
  warning_count: number;
  info_count: number;
  issues: LuauValidationIssuePayload[];
  remotes_found: string[];
  check_kind: "automated_static_check";
  studio_execution_verified: boolean;
  disclaimer: string;
}

export interface ModelInfoPayload {
  name: string;
  provider: string;
  size_bytes: number | null;
  parameter_size: string | null;
  quantization: string | null;
  family: string | null;
  modified_at: string | null;
}

export interface HardwareProfilePayload {
  id: string;
  label: string;
  description: string;
  device: "cpu" | "gpu";
  default_threads: number;
  default_context_length: number;
  max_context_length: number;
  default_max_tokens: number;
  max_output_tokens: number;
  default_gpu_layers: number;
  recommended_model_range: string;
  recommended_examples: string[];
  estimated_ram_budget_gb: number;
  avx2_assumed: boolean;
}

export interface HostMemoryPayload {
  total_gb: number | null;
  available_gb: number | null;
}

export interface InferenceStatusPayload {
  provider: string;
  base_url: string;
  available: boolean;
  configured_model: string;
  model_available: boolean;
  latency_ms: number | null;
  error_code: string | null;
  error_message: string | null;
  hardware_profile: HardwareProfilePayload;
  effective_threads: number;
  effective_context_length: number;
  effective_max_tokens: number;
  effective_gpu_layers: number;
  host_memory: HostMemoryPayload;
  models: ModelInfoPayload[];
  auto_download_enabled: boolean;
  is_foundation_model: boolean;
}

export interface HardwareProfilesPayload {
  active_profile_id: string;
  host_memory: HostMemoryPayload;
  profiles: HardwareProfilePayload[];
}

export interface KnowledgeCitationPayload {
  citation_id: string;
  doc_id: string;
  chunk_id: string;
  title: string;
  domain: string;
  heading: string;
  source_path: string;
  score: number;
}

export interface KnowledgeStatsPayload {
  total_documents: number;
  total_chunks: number;
  domains: string[];
  fts5_ready: boolean;
  last_updated_at: string | null;
}

export interface KnowledgeDocumentSummaryPayload {
  id: string;
  source_path: string;
  title: string;
  domain: string;
  tags: string[];
  summary: string;
  chunk_count: number;
  updated_at: string;
}

export interface KnowledgeChunkPayload {
  id: string;
  chunk_index: number;
  heading: string;
  content: string;
  token_estimate: number;
}

export interface KnowledgeDocumentDetailPayload extends KnowledgeDocumentSummaryPayload {
  chunks: KnowledgeChunkPayload[];
}

export interface KnowledgeSearchHitPayload {
  citation_id: string;
  doc_id: string;
  chunk_id: string;
  title: string;
  domain: string;
  heading: string;
  source_path: string;
  snippet: string;
  content: string;
  score: number;
  matched_terms: string[];
}

export interface KnowledgeSearchPayload {
  query: string;
  fts_query: string;
  domain: string | null;
  latency_ms: number;
  hits: KnowledgeSearchHitPayload[];
}

export interface KnowledgeSearchInput {
  query: string;
  domain?: string | null;
  limit?: number;
}

export interface KnowledgeReindexPayload {
  indexed: number;
  updated: number;
  skipped: number;
  removed: number;
  total_documents: number;
  total_chunks: number;
  duration_ms: number;
}

export interface AiModeSpecPayload {
  id: AiMode;
  name: string;
  focus: string;
  outputs: string;
  default_temperature: number;
  rag_domains: string[];
  preferred_memory_categories: string[];
  output_sections: string[];
  rag_top_k_default: number;
}

export interface AiModesPayload {
  modes: AiModeSpecPayload[];
}

export interface MemoryReferencePayload {
  ref_id: string;
  memory_id: string;
  project_id: string;
  category: string;
  title: string;
  relevance_score: number;
}

export type RagFilterSource = "explicit" | "mode" | "all" | "disabled";

export interface GenerateInput {
  prompt?: string;
  messages?: Array<{ role: "user" | "assistant" | "system"; content: string }>;
  mode: string;
  model?: string;
  project_id?: string | null;
  conversation_id?: string | null;
  temperature?: number;
  max_tokens?: number;
  use_memory?: boolean;
  use_rag?: boolean;
  rag_top_k?: number;
  rag_domain?: string | null;
  rag_domains?: string[];
}

export interface GeneratePayload {
  content: string;
  model: string;
  provider: string;
  mode: string;
  project_id: string | null;
  done_reason: string | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  duration_ms: number | null;
  verified: boolean;
  rag_domains_used: string[];
  rag_filter_source: RagFilterSource;
  citations: KnowledgeCitationPayload[];
  memories_used: MemoryReferencePayload[];
  disclaimer: string;
}

export interface StreamCallbacks {
  onMeta?: (meta: {
    model: string;
    mode: string;
    project_id?: string | null;
    context_length: number;
    max_tokens: number;
    rag_domains_used?: string[];
    rag_filter_source?: RagFilterSource;
    citations?: KnowledgeCitationPayload[];
    memories_used?: MemoryReferencePayload[];
  }) => void;
  onToken: (delta: string) => void;
  onDone?: (meta: { model: string; provider: string; completion_tokens: number | null; done_reason: string | null }) => void;
  onError: (err: { code: string; message: string }) => void;
}

export type GameGenre = "obby" | "simulator" | "tycoon" | "rpg" | "arena" | "survival" | "custom";
export type BuilderFileAction = "planned" | "created" | "updated" | "kept_existing";

export interface GenreTemplatePayload {
  id: GameGenre;
  label: string;
  description: string;
  default_core_loop: string[];
  default_features: string[];
  recommended_players: number;
}

export interface GameBuildInput {
  title: string;
  genre: GameGenre;
  core_concept: string;
  target_players?: number;
  progression_tiers?: number;
  include_datastore?: boolean;
  include_ui?: boolean;
  include_npcs?: boolean;
  monetization_enabled?: boolean;
  features?: string[];
  project_id?: string | null;
  overwrite_existing?: boolean;
  selected_paths?: string[] | null;
  use_ai_enrichment?: boolean;
}

export interface RemoteSpecPayload {
  name: string;
  remote_type: "RemoteEvent" | "RemoteFunction" | "UnreliableRemoteEvent";
  direction: "client_to_server" | "server_to_client" | "bidirectional";
  payload_schema: string;
  validation_rules: string[];
  cooldown_seconds: number;
}

export interface DataStoreFieldPayload {
  name: string;
  luau_type: string;
  default_value: string;
  purpose: string;
}

export interface DataStoreSpecPayload {
  enabled: boolean;
  store_name: string;
  schema_version: number;
  retry_attempts: number;
  autosave_seconds: number;
  save_triggers: string[];
  fields: DataStoreFieldPayload[];
}

export interface GameDesignDocPayload {
  title: string;
  genre: GameGenre;
  core_concept: string;
  target_players: number;
  core_loop: string[];
  mechanics: string[];
  progression: string[];
  economy: string[];
  ui_map: string[];
  multiplayer_notes: string[];
  monetization_notes: string[];
}

export interface GeneratedFilePayload {
  path: string;
  service: string;
  script_type: ScriptType;
  role: string;
  content: string;
  line_count: number;
  depends_on: string[];
  verification_status: "generated_unverified";
  action: BuilderFileAction;
}

export interface DependencyEdgePayload {
  from_path: string;
  to_path: string;
  reason: string;
}

export interface ValidationIssuePayload {
  severity: "error" | "warning";
  code: string;
  message: string;
  path: string | null;
}

export interface ValidationReportPayload {
  valid: boolean;
  checks_run: string[];
  error_count: number;
  warning_count: number;
  issues: ValidationIssuePayload[];
}

export interface AiEnrichmentPayload {
  status: "not_requested" | "applied" | "unavailable";
  provider: string | null;
  model: string | null;
  notes: string | null;
  error_code: string | null;
}

export interface SaveSummaryPayload {
  project_id: string;
  project_name: string;
  project_created: boolean;
  files_created: number;
  files_updated: number;
  files_kept_existing: number;
  memories_created: number;
}

export interface GameBuildBundlePayload {
  title: string;
  genre: GameGenre;
  generation_mode: "deterministic_blueprint" | "deterministic_plus_local_ai";
  verification_status: "generated_unverified";
  disclaimer: string;
  gdd: GameDesignDocPayload;
  folder_tree: string[];
  remotes: RemoteSpecPayload[];
  datastore: DataStoreSpecPayload;
  files: GeneratedFilePayload[];
  dependencies: DependencyEdgePayload[];
  validation: ValidationReportPayload;
  studio_instructions: string[];
  knowledge_citations: KnowledgeCitationPayload[];
  ai_enrichment: AiEnrichmentPayload;
  saved_summary: SaveSummaryPayload | null;
}

export interface ProjectValidationPayload {
  project_id: string;
  project_name: string;
  file_count: number;
  luau_file_count: number;
  verification_status: "unverified_in_studio";
  validation: ValidationReportPayload;
}

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(message: string, status: number, code = "api_error") {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
  }
}

async function requestJson<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`${env.apiBaseUrl}${path}`, {
      ...options,
      headers,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    if (err instanceof TypeError) {
      const origin = typeof window !== "undefined" ? window.location.origin : "browser";
      throw new ApiClientError(
        `Cannot reach IANKHIM ULTRA backend at ${env.apiBaseUrl} (${path}) from ${origin} (${err.message}). ` +
          "Make sure the FastAPI server is running on port 8000 and allows this origin.",
        0,
        "network_error"
      );
    }
    throw err;
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code = `http_${response.status}`;
    try {
      const body = (await response.json()) as { error?: { message?: string; code?: string } };
      if (body.error?.message) message = body.error.message;
      if (body.error?.code) code = body.error.code;
    } catch {
      // Non-JSON error body; keep fallback status message.
    }
    throw new ApiClientError(message, response.status, code);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const apiClient = {
  getHealth: (signal?: AbortSignal) => requestJson<HealthPayload>("/api/v1/health", { signal }),
  getSystemInfo: (signal?: AbortSignal) =>
    requestJson<SystemInfoPayload>("/api/v1/system/info", { signal }),
  listProjects: (signal?: AbortSignal) =>
    requestJson<ProjectItem[]>("/api/v1/projects", { signal }),
  createProject: (payload: ProjectCreateInput) =>
    requestJson<ProjectItem>("/api/v1/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateProject: (projectId: string, payload: ProjectUpdateInput) =>
    requestJson<ProjectItem>(`/api/v1/projects/${projectId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteProject: (projectId: string) =>
    requestJson<void>(`/api/v1/projects/${projectId}`, { method: "DELETE" }),
  listProjectFiles: (projectId: string, signal?: AbortSignal) =>
    requestJson<ProjectFileItem[]>(`/api/v1/projects/${projectId}/files`, { signal }),
  upsertProjectFile: (projectId: string, payload: ProjectFileUpsertInput) =>
    requestJson<ProjectFileItem>(`/api/v1/projects/${projectId}/files`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  updateProjectFile: (
    projectId: string,
    fileId: string,
    payload: ProjectFileUpdateInput
  ) =>
    requestJson<ProjectFileItem>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/files/${encodeURIComponent(fileId)}`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      }
    ),
  deleteProjectFile: (projectId: string, fileId: string) =>
    requestJson<void>(`/api/v1/projects/${projectId}/files/${fileId}`, {
      method: "DELETE",
    }),
  getProjectExportPreview: (
    projectId: string,
    options: Pick<ProjectExportOptions, "include_memories" | "include_docs"> = {},
    signal?: AbortSignal
  ) => {
    const params = new URLSearchParams();
    if (options.include_memories === false) params.set("include_memories", "false");
    if (options.include_docs === false) params.set("include_docs", "false");
    const qs = params.toString();
    return requestJson<ProjectExportPreviewPayload>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/export/preview${qs ? `?${qs}` : ""}`,
      { signal }
    );
  },
  downloadProjectExportZip: async (
    projectId: string,
    options: ProjectExportOptions = {},
    signal?: AbortSignal
  ): Promise<ProjectExportZipResult> => {
    const params = new URLSearchParams();
    if (options.include_memories === false) params.set("include_memories", "false");
    if (options.include_docs === false) params.set("include_docs", "false");
    if (options.save_copy === true) params.set("save_copy", "true");
    const qs = params.toString();
    const response = await fetch(
      `${env.apiBaseUrl}/api/v1/projects/${encodeURIComponent(projectId)}/export${qs ? `?${qs}` : ""}`,
      {
        method: "GET",
        headers: { Accept: "application/zip" },
        signal,
      }
    );
    if (!response.ok) {
      let message = `Export failed (${response.status})`;
      let code = `http_${response.status}`;
      try {
        const body = (await response.json()) as { error?: { message?: string; code?: string } };
        if (body.error?.message) message = body.error.message;
        if (body.error?.code) code = body.error.code;
      } catch {
        // Non-JSON error body.
      }
      throw new ApiClientError(message, response.status, code);
    }

    const headerName = response.headers.get("X-Export-Archive-Name");
    const disposition = response.headers.get("Content-Disposition") ?? "";
    const match = disposition.match(/filename="?([^";]+)"?/i);
    const filename = headerName || match?.[1] || `project-${projectId.slice(0, 8)}.zip`;
    const countHeader = response.headers.get("X-Export-File-Count");
    const fileCount = countHeader !== null ? Number(countHeader) : null;
    const blob = await response.blob();
    return {
      blob,
      filename,
      fileCount: Number.isFinite(fileCount) ? fileCount : null,
    };
  },
  listProjectMemories: (projectId: string, signal?: AbortSignal) =>
    requestJson<ProjectMemoryItem[]>(`/api/v1/projects/${projectId}/memories`, { signal }),
  createProjectMemory: (projectId: string, payload: ProjectMemoryCreateInput) =>
    requestJson<ProjectMemoryItem>(`/api/v1/projects/${projectId}/memories`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateProjectMemory: (
    projectId: string,
    memoryId: string,
    payload: ProjectMemoryUpdateInput
  ) =>
    requestJson<ProjectMemoryItem>(`/api/v1/projects/${projectId}/memories/${memoryId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteProjectMemory: (projectId: string, memoryId: string) =>
    requestJson<void>(`/api/v1/projects/${projectId}/memories/${memoryId}`, {
      method: "DELETE",
    }),
  listConversations: (projectId?: string, signal?: AbortSignal) => {
    const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
    return requestJson<ConversationItem[]>(`/api/v1/conversations${query}`, { signal });
  },
  createConversation: (payload: ConversationCreateInput) =>
    requestJson<ConversationItem>("/api/v1/conversations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getConversation: (conversationId: string, signal?: AbortSignal) =>
    requestJson<ConversationDetailItem>(`/api/v1/conversations/${conversationId}`, { signal }),
  updateConversation: (conversationId: string, payload: ConversationUpdateInput) =>
    requestJson<ConversationItem>(`/api/v1/conversations/${conversationId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteConversation: (conversationId: string) =>
    requestJson<void>(`/api/v1/conversations/${conversationId}`, { method: "DELETE" }),
  addMessage: (conversationId: string, payload: MessageCreateInput) =>
    requestJson<MessageItem>(`/api/v1/conversations/${conversationId}/messages`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getSettings: (signal?: AbortSignal) =>
    requestJson<SettingsMapPayload>("/api/v1/settings", { signal }),
  updateSettings: (settings: Record<string, string>) =>
    requestJson<SettingsMapPayload>("/api/v1/settings", {
      method: "PUT",
      body: JSON.stringify({ settings }),
    }),
  deleteSetting: (key: string) =>
    requestJson<void>(`/api/v1/settings/${encodeURIComponent(key)}`, { method: "DELETE" }),
  getKnowledgeStats: (signal?: AbortSignal) =>
    requestJson<KnowledgeStatsPayload>("/api/v1/knowledge/stats", { signal }),
  listKnowledgeDocuments: (domain?: string, signal?: AbortSignal) => {
    const query = domain ? `?domain=${encodeURIComponent(domain)}` : "";
    return requestJson<KnowledgeDocumentSummaryPayload[]>(`/api/v1/knowledge/documents${query}`, {
      signal,
    });
  },
  getKnowledgeDocument: (docId: string, signal?: AbortSignal) =>
    requestJson<KnowledgeDocumentDetailPayload>(
      `/api/v1/knowledge/documents/${encodeURIComponent(docId)}`,
      { signal }
    ),
  searchKnowledge: (payload: KnowledgeSearchInput, signal?: AbortSignal) =>
    requestJson<KnowledgeSearchPayload>("/api/v1/knowledge/search", {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    }),
  reindexKnowledge: (force = false) =>
    requestJson<KnowledgeReindexPayload>("/api/v1/knowledge/reindex", {
      method: "POST",
      body: JSON.stringify({ force }),
    }),
  getInferenceStatus: (signal?: AbortSignal) =>
    requestJson<InferenceStatusPayload>("/api/v1/inference/status", { signal }),
  getModelManagementOverview: (signal?: AbortSignal) =>
    requestJson<ModelManagementOverviewPayload>("/api/v1/models/overview", { signal }),
  getDetectedHardware: (signal?: AbortSignal) =>
    requestJson<DetectedHardwarePayload>("/api/v1/models/hardware", { signal }),
  scanGgufModels: (directory?: string | null, saveDirectory = false) =>
    requestJson<GgufScanPayload>("/api/v1/models/gguf/scan", {
      method: "POST",
      body: JSON.stringify({ directory: directory ?? null, save_directory: saveDirectory }),
    }),
  setPreferredGgufModel: (filename: string) =>
    requestJson<PreferredGgufPayload>("/api/v1/models/gguf/preferred", {
      method: "PUT",
      body: JSON.stringify({ filename }),
    }),
  testOllamaConnection: (baseUrl?: string | null) =>
    requestJson<OllamaTestPayload>("/api/v1/models/ollama/test", {
      method: "POST",
      body: JSON.stringify({ base_url: baseUrl ?? null }),
    }),
  estimateModelCompatibility: (payload: CompatibilityEstimateInput) =>
    requestJson<CompatibilityEstimatePayload>("/api/v1/models/advisor/estimate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getModeModelConfigs: (signal?: AbortSignal) =>
    requestJson<ModeModelsPayload>("/api/v1/models/modes", { signal }),
  updateModeModelConfigs: (overrides: ModeModelOverrideInput[]) =>
    requestJson<ModeModelsPayload>("/api/v1/models/modes", {
      method: "PUT",
      body: JSON.stringify({ overrides }),
    }),
  resetModeModelConfig: (modeId: AiMode) =>
    requestJson<ModeModelsPayload>(`/api/v1/models/modes/${encodeURIComponent(modeId)}`, {
      method: "DELETE",
    }),
  resetAllModeModelConfigs: () =>
    requestJson<ModeModelsPayload>("/api/v1/models/modes/reset", {
      method: "POST",
    }),
  getStudioStatus: (signal?: AbortSignal) =>
    requestJson<StudioBridgeStatusPayload>("/api/v1/studio/status", { signal }),
  enableStudioBridge: () =>
    requestJson<StudioEnablePayload>("/api/v1/studio/session/enable", {
      method: "POST",
    }),
  disconnectStudioBridge: () =>
    requestJson<StudioBridgeStatusPayload>("/api/v1/studio/session/disconnect", {
      method: "POST",
    }),
  downloadStudioPluginScript: async (): Promise<{ blob: Blob; filename: string }> => {
    let response: Response;
    try {
      response = await fetch(`${env.apiBaseUrl}/api/v1/studio/plugin/script`, {
        method: "GET",
      });
    } catch (err) {
      if (err instanceof TypeError) {
        throw new ApiClientError(
          `Cannot reach IANKHIM ULTRA backend at ${env.apiBaseUrl} (/api/v1/studio/plugin/script) (${err.message}). ` +
            "Make sure the FastAPI server is running on port 8000.",
          0,
          "network_error"
        );
      }
      throw err;
    }
    if (!response.ok) {
      throw new ApiClientError(
        `Failed to download plugin script (${response.status})`,
        response.status,
        `http_${response.status}`
      );
    }
    const blob = await response.blob();
    return { blob, filename: "IANKHIM_ULTRA_StudioBridge.lua" };
  },
  previewStudioSync: (projectId: string, includeDocs = false) =>
    requestJson<StudioSyncPreviewPayload>(
      `/api/v1/studio/projects/${encodeURIComponent(projectId)}/preview`,
      {
        method: "POST",
        body: JSON.stringify({ studio_files: [], include_docs: includeDocs }),
      }
    ),
  applyStudioSync: (projectId: string, payload: StudioSyncApplyInput) =>
    requestJson<StudioSyncApplyPayload>(
      `/api/v1/studio/projects/${encodeURIComponent(projectId)}/apply`,
      {
        method: "POST",
        body: JSON.stringify({
          user_approved: payload.user_approved,
          approved_paths: payload.approved_paths,
          conflict_resolutions: payload.conflict_resolutions ?? {},
          studio_files: [],
          include_docs: payload.include_docs ?? false,
        }),
      }
    ),
  validateProjectLuauForStudio: (projectId: string) =>
    requestJson<LuauValidationReportPayload>(
      `/api/v1/studio/projects/${encodeURIComponent(projectId)}/validate`,
      { method: "POST" }
    ),
  listAiModes: (signal?: AbortSignal) =>
    requestJson<AiModesPayload>("/api/v1/inference/modes", { signal }),
  listBuilderGenres: (signal?: AbortSignal) =>
    requestJson<GenreTemplatePayload[]>("/api/v1/builder/genres", { signal }),
  previewGameBuild: (payload: GameBuildInput, signal?: AbortSignal) =>
    requestJson<GameBuildBundlePayload>("/api/v1/builder/preview", {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    }),
  generateGameBuild: (payload: GameBuildInput, signal?: AbortSignal) =>
    requestJson<GameBuildBundlePayload>("/api/v1/builder/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    }),
  validateProjectWorkspace: (projectId: string, signal?: AbortSignal) =>
    requestJson<ProjectValidationPayload>(
      `/api/v1/builder/projects/${encodeURIComponent(projectId)}/validate`,
      { method: "POST", signal }
    ),
  listHardwareProfiles: (signal?: AbortSignal) =>
    requestJson<HardwareProfilesPayload>("/api/v1/inference/profiles", { signal }),
  generateInference: (payload: GenerateInput, signal?: AbortSignal) =>
    requestJson<GeneratePayload>("/api/v1/inference/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    }),
  streamInference: async (
    payload: GenerateInput,
    callbacks: StreamCallbacks,
    signal?: AbortSignal
  ): Promise<void> => {
    const response = await fetch(`${env.apiBaseUrl}/api/v1/inference/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
      },
      body: JSON.stringify(payload),
      signal,
    });

    if (!response.ok) {
      let message = `Request failed (${response.status})`;
      let code = `http_${response.status}`;
      try {
        const body = (await response.json()) as { error?: { message?: string; code?: string } };
        if (body.error?.message) message = body.error.message;
        if (body.error?.code) code = body.error.code;
      } catch {
        // Non-JSON error response.
      }
      throw new ApiClientError(message, response.status, code);
    }

    if (!response.body) {
      callbacks.onError({
        code: "stream_unavailable",
        message: "Browser did not receive a streaming response body.",
      });
      return;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        const lines = frame.split("\n");
        let eventName = "message";
        const dataLines: string[] = [];
        for (const line of lines) {
          if (line.startsWith("event:")) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            dataLines.push(line.slice(5).trim());
          }
        }
        if (dataLines.length === 0) continue;

        let parsed: Record<string, unknown>;
        try {
          parsed = JSON.parse(dataLines.join("\n")) as Record<string, unknown>;
        } catch {
          callbacks.onError({
            code: "invalid_stream_event",
            message: "Received malformed SSE data from backend.",
          });
          return;
        }

        if (eventName === "meta") {
          const rawCitations = Array.isArray(parsed.citations)
            ? (parsed.citations as KnowledgeCitationPayload[])
            : [];
          const rawMemories = Array.isArray(parsed.memories_used)
            ? (parsed.memories_used as MemoryReferencePayload[])
            : [];
          const rawDomains = Array.isArray(parsed.rag_domains_used)
            ? (parsed.rag_domains_used as string[])
            : [];
          callbacks.onMeta?.({
            model: String(parsed.model ?? ""),
            mode: String(parsed.mode ?? ""),
            project_id: parsed.project_id ? String(parsed.project_id) : null,
            context_length: Number(parsed.context_length ?? 0),
            max_tokens: Number(parsed.max_tokens ?? 0),
            rag_domains_used: rawDomains,
            rag_filter_source: (parsed.rag_filter_source as RagFilterSource) ?? "disabled",
            citations: rawCitations,
            memories_used: rawMemories,
          });
        } else if (eventName === "token") {
          if (typeof parsed.delta === "string" && parsed.delta) {
            callbacks.onToken(parsed.delta);
          }
        } else if (eventName === "done") {
          callbacks.onDone?.({
            model: String(parsed.model ?? ""),
            provider: String(parsed.provider ?? ""),
            completion_tokens:
              typeof parsed.completion_tokens === "number" ? parsed.completion_tokens : null,
            done_reason: parsed.done_reason ? String(parsed.done_reason) : null,
          });
        } else if (eventName === "error") {
          callbacks.onError({
            code: String(parsed.code ?? "inference_error"),
            message: String(parsed.message ?? "Local inference failed."),
          });
          return;
        }
      }
    }
  },
};
