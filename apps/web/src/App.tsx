import { useState, type ChangeEvent, type FormEvent } from "react";
import {
  analyzeRepository,
  type RepositoryAnalysis,
  type RepositoryFile,
} from "./api";

const MAX_FILES = 200;
const MAX_FILE_BYTES = 256_000;
const MAX_TOTAL_BYTES = 4_800_000;
const GENERATED_DIRECTORY_NAMES = new Set([
  ".git",
  ".next",
  ".pytest_cache",
  ".venv",
  "__pycache__",
  "build",
  "coverage",
  "dist",
  "node_modules",
  "target",
  "venv",
]);

function relativePath(file: File): string {
  return file.webkitRelativePath || file.name;
}

function isSensitivePath(path: string): boolean {
  const filename = path.split("/").at(-1)?.toLowerCase() ?? "";
  return (
    filename === ".env" ||
    (filename.startsWith(".env.") && filename !== ".env.example") ||
    ["id_rsa", "id_ed25519"].includes(filename) ||
    [".key", ".pem", ".p12", ".pfx"].some((suffix) => filename.endsWith(suffix))
  );
}

function isGeneratedPath(path: string): boolean {
  return path
    .split("/")
    .slice(0, -1)
    .some((segment) => GENERATED_DIRECTORY_NAMES.has(segment.toLowerCase()));
}

export default function App() {
  const [task, setTask] = useState("");
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [selectionNotice, setSelectionNotice] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<RepositoryAnalysis | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleFileSelection = (event: ChangeEvent<HTMLInputElement>) => {
    const suppliedFiles = Array.from(event.currentTarget.files ?? []);
    event.currentTarget.value = "";
    setAnalysis(null);
    setError(null);
    setSelectionNotice(null);

    const secretFiles = suppliedFiles.filter((file) => isSensitivePath(relativePath(file)));
    const secretFileSet = new Set(secretFiles);
    const generatedFiles = suppliedFiles.filter(
      (file) =>
        !secretFileSet.has(file) &&
        isGeneratedPath(relativePath(file))
    );
    const excludedFiles = new Set([...secretFiles, ...generatedFiles]);
    const files = suppliedFiles.filter((file) => !excludedFiles.has(file));

    const exclusions: string[] = [];
    if (generatedFiles.length > 0) {
      exclusions.push(`${generatedFiles.length} file${generatedFiles.length === 1 ? "" : "s"} from generated or dependency folders`);
    }
    if (secretFiles.length > 0) {
      exclusions.push(`${secretFiles.length} secret-like file${secretFiles.length === 1 ? "" : "s"}`);
    }
    if (exclusions.length > 0) {
      setSelectionNotice(`Excluded ${exclusions.join(" and ")}; those files were not read or uploaded.`);
    }

    if (files.length > MAX_FILES) {
      setSelectedFiles([]);
      setError(`Select no more than ${MAX_FILES} files.`);
      return;
    }

    const oversizedFile = files.find((file) => file.size > MAX_FILE_BYTES);
    if (oversizedFile) {
      setSelectedFiles([]);
      setError(`${relativePath(oversizedFile)} exceeds the 256 KB per-file limit.`);
      return;
    }

    const totalBytes = files.reduce((total, file) => total + file.size, 0);
    if (totalBytes > MAX_TOTAL_BYTES) {
      setSelectedFiles([]);
      setError("Selected files exceed the 4.8 MB total upload limit.");
      return;
    }

    if (files.length === 0) {
      setSelectedFiles([]);
      setError("No analyzable files remained after excluding generated and secret-like files.");
      return;
    }

    setSelectedFiles(files);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setAnalysis(null);

    if (task.trim().length < 8) {
      setError("Describe the task in at least 8 characters.");
      return;
    }
    if (selectedFiles.length === 0) {
      setError("Choose a repository folder or select text files to analyze.");
      return;
    }

    setLoading(true);
    try {
      const files: RepositoryFile[] = await Promise.all(
        selectedFiles.map(async (file) => ({
          path: relativePath(file),
          content: await file.text(),
        }))
      );
      const result = await analyzeRepository({ task: task.trim(), files });
      setAnalysis(result);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "The local analysis request failed."
      );
    } finally {
      setLoading(false);
    }
  };

  const clearSelection = () => {
    setSelectedFiles([]);
    setSelectionNotice(null);
    setAnalysis(null);
    setError(null);
  };

  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Forge home">FORGE</a>
        <span className="mode-label">LOCAL · READ ONLY</span>
      </header>

      <section className="hero">
        <p className="eyebrow">Repository-scoped engineering assistant</p>
        <h1>Understand the code before changing it.</h1>
        <p className="hero-copy">
          Get a local inventory of selected repository files, project scripts,
          test-file names, and TODO/FIXME markers. Forge does not run commands,
          edit files, generate patches, or send code to a model.
        </p>
      </section>

      <form className="panel intake" onSubmit={handleSubmit}>
        <div className="section-heading">
          <div>
            <p className="eyebrow">01 / Scope</p>
            <h2>Describe the task</h2>
          </div>
          <span className="quiet-label">Nothing is saved</span>
        </div>
        <label className="field-label" htmlFor="task">Task or investigation goal</label>
        <textarea
          id="task"
          value={task}
          onChange={(event) => setTask(event.target.value)}
          maxLength={2_000}
          rows={3}
          placeholder="Example: Find the authentication-related files and identify how tests are organized."
          disabled={loading}
        />
        <div className="section-heading files-heading">
          <div>
            <p className="eyebrow">02 / Local input</p>
            <h2>Select repository files</h2>
          </div>
          <span className="quiet-label">Up to 200 files · 4.8 MB total</span>
        </div>
        <div className="upload-options">
          <input
            id="repository-folder"
            type="file"
            multiple
            webkitdirectory=""
            onChange={handleFileSelection}
            disabled={loading}
            className="visually-hidden"
          />
          <label className="upload-box" htmlFor="repository-folder">
            <span className="upload-title">Choose a repository folder</span>
            <span className="upload-help">Folder selection preserves relative file paths.</span>
          </label>
          <input
            id="repository-files"
            type="file"
            multiple
            onChange={handleFileSelection}
            disabled={loading}
            className="visually-hidden"
          />
          <label className="upload-box" htmlFor="repository-files">
            <span className="upload-title">Or select individual files</span>
            <span className="upload-help">
              File selection keeps filenames only. Secret filenames are blocked.
            </span>
          </label>
        </div>

        {selectionNotice && <p className="notice" role="status">{selectionNotice}</p>}
        {selectedFiles.length > 0 && (
          <div className="selection-row" aria-live="polite">
            <span>{selectedFiles.length} file{selectedFiles.length === 1 ? "" : "s"} selected</span>
            <button type="button" className="text-button" onClick={clearSelection} disabled={loading}>
              Clear selection
            </button>
          </div>
        )}

        {error && <p className="error-message" role="alert">{error}</p>}

        <div className="form-footer">
          <p>Text only · no execution · no repository writes · no external services</p>
          <button type="submit" className="primary-button" disabled={loading}>
            {loading ? "Analyzing locally…" : "Analyze selected files"}
          </button>
        </div>
      </form>

      {analysis && <AnalysisResults analysis={analysis} />}
    </main>
  );
}

function AnalysisResults({ analysis }: { analysis: RepositoryAnalysis }) {
  const languageSummary = Object.entries(analysis.languages)
    .map(([language, count]) => `${language} ${count}`)
    .join(" · ");

  return (
    <section className="results" aria-labelledby="results-title">
      <div className="section-heading">
        <div>
          <p className="eyebrow">03 / Snapshot</p>
          <h2 id="results-title">Repository overview</h2>
        </div>
        <span className="quiet-label">Generated {new Date(analysis.generated_at).toLocaleString()}</span>
      </div>

      <div className="stat-grid">
        <Stat label="Files" value={String(analysis.file_count)} />
        <Stat label="Languages" value={String(Object.keys(analysis.languages).length)} />
        <Stat label="Tests found" value={String(analysis.test_files.length)} />
        <Stat label="Markers" value={String(analysis.markers.length)} />
      </div>

      <div className="results-grid">
        <section className="panel result-panel">
          <h3>File inventory</h3>
          <p className="result-subtitle">{languageSummary || "No language extensions detected"}</p>
          <ul className="file-list">
            {analysis.files.map((file) => (
              <li key={file.path}>
                <span className="file-path">{file.path}</span>
                <span className="file-meta">{file.language} · {file.lines} lines</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="panel result-panel">
          <h3>Task-path overlap</h3>
          <p className="result-subtitle">Filename tokens only; not semantic relevance.</p>
          {analysis.likely_relevant_files.length > 0 ? (
            <ul className="compact-list">
              {analysis.likely_relevant_files.map((file) => (
                <li key={file.path}>
                  <span>{file.path}</span>
                  <strong>{file.path_token_overlap}</strong>
                </li>
              ))}
            </ul>
          ) : (
            <p className="empty-note">No path tokens matched the task description.</p>
          )}
          <h3 className="subheading">Project manifests</h3>
          {analysis.project_manifests.length > 0 ? (
            <ul className="compact-list">
              {analysis.project_manifests.map((path) => <li key={path}>{path}</li>)}
            </ul>
          ) : (
            <p className="empty-note">No recognized manifests were selected.</p>
          )}
        </section>
      </div>

      <div className="results-grid">
        <section className="panel result-panel">
          <h3>Test files found</h3>
          {analysis.test_files.length > 0 ? (
            <ul className="compact-list">
              {analysis.test_files.map((path) => <li key={path}>{path}</li>)}
            </ul>
          ) : (
            <p className="empty-note">No common test-file naming patterns were found.</p>
          )}
        </section>

        <section className="panel result-panel">
          <h3>Project scripts · not executed</h3>
          {analysis.project_scripts.length > 0 ? (
            <ul className="script-list">
              {analysis.project_scripts.map((script) => (
                <li key={`${script.path}:${script.name}`}>
                  <code>{script.path} · {script.name}</code>
                  <span>{script.value}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="empty-note">No project scripts were detected in selected manifests.</p>
          )}
        </section>
      </div>

      <section className="panel result-panel">
        <h3>TODO / FIXME markers</h3>
        {analysis.markers.length > 0 ? (
          <ul className="compact-list">
            {analysis.markers.map((marker, index) => (
              <li key={`${marker.path}:${marker.line}:${index}`}>
                <span>{marker.path}:{marker.line}</span>
                <strong>{marker.marker}</strong>
              </li>
            ))}
          </ul>
        ) : (
          <p className="empty-note">No TODO or FIXME markers were found.</p>
        )}
        {analysis.markers_truncated && (
          <p className="quiet-label">Marker output capped at 100 entries.</p>
        )}
        {analysis.notes.map((note) => <p key={note} className="notice">{note}</p>)}
      </section>

      <section className="limitations" aria-label="Analysis limitations">
        <p className="eyebrow">Read-only boundary</p>
        <ul>
          {analysis.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}
        </ul>
      </section>
      <p className="request-id">Request {analysis.request_id}</p>
    </section>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="panel stat">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}
