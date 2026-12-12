export interface RepositoryFile {
  path: string;
  content: string;
}

export interface RepositoryAnalysisRequest {
  task: string;
  files: RepositoryFile[];
}

export interface SecretFinding {
  path: string;
  line: number;
  rule_id: string;
  description: string;
}

export interface ChangeProposal {
  request_id: string;
  generated_at: string;
  status: "ready_for_review" | "no_change" | "invalid_patch";
  model: string;
  summary: string;
  diff: string;
  files_changed: string[];
  patch_error: string | null;
  test_plan: string[];
  risks: string[];
  limitations: string[];
}

export class ApiError extends Error {
  constructor(message: string, readonly secretFindings: SecretFinding[] = []) {
    super(message);
  }
}

export interface RepositoryAnalysis {
  request_id: string;
  generated_at: string;
  task: string;
  file_count: number;
  languages: Record<string, number>;
  files: { path: string; language: string; characters: number; lines: number }[];
  likely_relevant_files: { path: string; path_token_overlap: number }[];
  project_manifests: string[];
  test_files: string[];
  project_scripts: { path: string; name: string; value: string }[];
  markers: { path: string; line: number; marker: "TODO" | "FIXME" }[];
  markers_truncated: boolean;
  secret_findings: SecretFinding[];
  notes: string[];
  limitations: string[];
}

async function postJson<T>(url: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });

  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => null);
    const detail: unknown =
      typeof payload === "object" && payload !== null && "detail" in payload ? payload.detail : null;
    if (typeof detail === "object" && detail !== null && !Array.isArray(detail) && "message" in detail) {
      const findings = "secret_findings" in detail ? (detail.secret_findings as SecretFinding[]) : [];
      throw new ApiError(String(detail.message), findings);
    }
    const message = Array.isArray(detail)
      ? detail
          .map((item) =>
            typeof item === "object" && item !== null && "msg" in item ? String(item.msg) : "Invalid request."
          )
          .join(" ")
      : typeof detail === "string"
        ? detail
        : `The local API returned HTTP ${response.status}.`;
    throw new ApiError(message);
  }

  return response.json() as Promise<T>;
}

export function analyzeRepository(
  request: RepositoryAnalysisRequest,
  signal?: AbortSignal
): Promise<RepositoryAnalysis> {
  return postJson("/api/v1/repository-analysis", request, signal);
}

export function draftChangeProposal(
  request: RepositoryAnalysisRequest,
  signal?: AbortSignal
): Promise<ChangeProposal> {
  return postJson("/api/v1/change-proposals", request, signal);
}
