export interface RepositoryFile {
  path: string;
  content: string;
}

export interface RepositoryAnalysisRequest {
  task: string;
  files: RepositoryFile[];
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
  notes: string[];
  limitations: string[];
}

export async function analyzeRepository(
  request: RepositoryAnalysisRequest,
  signal?: AbortSignal
): Promise<RepositoryAnalysis> {
  const response = await fetch("/api/v1/repository-analysis", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal,
  });

  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    let detail: unknown = null;
    if (typeof body === "object" && body !== null && "detail" in body) {
      detail = body.detail;
    }
    const message = Array.isArray(detail)
      ? detail
          .map((item) =>
            typeof item === "object" && item !== null && "msg" in item
              ? String(item.msg)
              : "Invalid request."
          )
          .join(" ")
      : typeof detail === "string"
        ? detail
        : `The local API returned HTTP ${response.status}.`;
    throw new Error(message);
  }

  return response.json();
}
