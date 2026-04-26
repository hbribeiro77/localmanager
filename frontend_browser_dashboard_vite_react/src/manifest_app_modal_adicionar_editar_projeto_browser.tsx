import { useCallback, useEffect, useId, useState } from "react";

import { mensagemErroFetchApi } from "./api_fetch_helper_mensagens_rede_pt_br";

export type ManifestAppEntry = {
  id: string;
  name: string;
  cwd: string;
  start_command: string;
  check_url: string;
  health_check_url?: string | null;
  start_timeout_seconds: number;
  auto_start_on_localmanager_boot?: boolean;
  auto_start_order?: number;
  env: Record<string, string>;
  code_workspace_relative_path?: string | null;
  /** Legado API/YAML — não enviar ao salvar */
  browser_open_url?: string | null;
};

type ManifestOverview = {
  manifest_path: string;
  apps: ManifestAppEntry[];
};

export function parseEnvLines(text: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const line of text.split(/\r?\n/)) {
    const t = line.trim();
    if (!t || t.startsWith("#")) continue;
    const eq = t.indexOf("=");
    if (eq <= 0) continue;
    const k = t.slice(0, eq).trim();
    const v = t.slice(eq + 1).trim();
    if (k) out[k] = v;
  }
  return out;
}

export function formatEnvLines(env: Record<string, string>): string {
  return Object.entries(env)
    .map(([k, v]) => `${k}=${v}`)
    .join("\n");
}

const emptyForm = (): ManifestAppEntry => ({
  id: "",
  name: "",
  cwd: "",
  start_command: "npm run dev",
  check_url: "http://127.0.0.1:3000",
  start_timeout_seconds: 45,
  auto_start_on_localmanager_boot: false,
  auto_start_order: 100,
  env: {},
  code_workspace_relative_path: "",
  health_check_url: "",
});

export async function fetchManifestOverviewFromApi(): Promise<ManifestOverview> {
  const res = await fetch("/api/manifest/overview");
  if (!res.ok) throw new Error(await res.text());
  return (await res.json()) as ManifestOverview;
}

type ModalVariant = "create" | "edit";

export function ManifestAppModalAdicionarEditarProjetoBrowser(props: {
  open: boolean;
  variant: ModalVariant;
  editEntry: ManifestAppEntry | null;
  onClose: () => void;
  onSaved: () => void;
  setGlobalError: (msg: string | null) => void;
}) {
  const {
    open,
    variant,
    editEntry,
    onClose,
    onSaved,
    setGlobalError,
  } = props;
  const titleId = useId();
  const [manifestPath, setManifestPath] = useState("");
  const [form, setForm] = useState<ManifestAppEntry>(emptyForm);
  const [envText, setEnvText] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadOverview = useCallback(async () => {
    const res = await fetch("/api/manifest/overview");
    if (!res.ok) throw new Error(await res.text());
    const data = (await res.json()) as ManifestOverview;
    setManifestPath(data.manifest_path);
    return data;
  }, []);

  useEffect(() => {
    if (!open) return;
    void loadOverview().catch((e: unknown) =>
      setGlobalError(mensagemErroFetchApi(e)),
    );
  }, [open, loadOverview, setGlobalError]);

  useEffect(() => {
    if (!open) return;
    if (variant === "create") {
      setEditingId(null);
      setForm(emptyForm());
      setEnvText("");
      return;
    }
    if (variant === "edit" && editEntry) {
      setEditingId(editEntry.id);
      const legacyOpen = editEntry.browser_open_url?.trim();
      if (legacyOpen) {
        setForm({
          ...editEntry,
          check_url: legacyOpen,
          health_check_url:
            editEntry.health_check_url?.trim() ||
            editEntry.check_url ||
            "",
          env: editEntry.env ?? {},
          code_workspace_relative_path:
            editEntry.code_workspace_relative_path ?? "",
        });
      } else {
        setForm({
          ...editEntry,
          health_check_url: editEntry.health_check_url ?? "",
          env: editEntry.env ?? {},
          code_workspace_relative_path:
            editEntry.code_workspace_relative_path ?? "",
        });
      }
      setEnvText(formatEnvLines(editEntry.env ?? {}));
    }
  }, [open, variant, editEntry]);

  useEffect(() => {
    if (!open) return;
    function onKey(ev: KeyboardEvent) {
      if (ev.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  async function salvar(ev: React.FormEvent) {
    ev.preventDefault();
    setBusy(true);
    setGlobalError(null);
    const env = parseEnvLines(envText);
    const trimmedWs = form.code_workspace_relative_path?.trim() ?? "";
    const trimmedHealth = form.health_check_url?.trim() ?? "";
    const body = {
      id: form.id,
      name: form.name,
      cwd: form.cwd,
      start_command: form.start_command,
      check_url: form.check_url,
      health_check_url: trimmedHealth.length > 0 ? trimmedHealth : null,
      start_timeout_seconds: form.start_timeout_seconds,
      auto_start_on_localmanager_boot: !!form.auto_start_on_localmanager_boot,
      auto_start_order: Number.isFinite(form.auto_start_order)
        ? Math.max(1, Math.min(10000, Number(form.auto_start_order)))
        : 100,
      env,
      code_workspace_relative_path:
        trimmedWs.length > 0 ? trimmedWs : null,
    };
    try {
      const url =
        editingId != null
          ? `/api/manifest/items/${encodeURIComponent(editingId)}`
          : "/api/manifest/items";
      const method = editingId != null ? "PUT" : "POST";
      const res = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw new Error((await res.text()) || `${res.status}`);
      const data = (await res.json()) as ManifestOverview;
      setManifestPath(data.manifest_path);
      onSaved();
      onClose();
    } catch (e) {
      setGlobalError(mensagemErroFetchApi(e));
    } finally {
      setBusy(false);
    }
  }

  async function excluir() {
    if (editingId == null) return;
    if (!window.confirm(`Remover o app "${editingId}" do manifesto?`)) return;
    setBusy(true);
    setGlobalError(null);
    try {
      const res = await fetch(
        `/api/manifest/items/${encodeURIComponent(editingId)}`,
        { method: "DELETE" },
      );
      if (!res.ok) throw new Error((await res.text()) || `${res.status}`);
      const data = (await res.json()) as ManifestOverview;
      setManifestPath(data.manifest_path);
      onSaved();
      onClose();
    } catch (e) {
      setGlobalError(mensagemErroFetchApi(e));
    } finally {
      setBusy(false);
    }
  }

  if (!open) return null;

  const heading =
    variant === "create" ? "Adicionar projeto" : "Editar projeto";

  return (
    <div
      className="modal-overlay"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="modal-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
      >
        <div className="modal-header">
          <h2 id={titleId} className="modal-title">
            {heading}
          </h2>
          <button
            type="button"
            className="modal-close"
            aria-label="Fechar"
            onClick={onClose}
          >
            ×
          </button>
        </div>

        <p className="config-hint modal-hint">
          Gravado em{" "}
          <span className="mono small">{manifestPath || "…"}</span>. A pasta{" "}
          <strong>cwd</strong> precisa existir antes de salvar.
        </p>

        <form
          className="config-form modal-form"
          method="post"
          action="#"
          onSubmit={(e) => void salvar(e)}
        >
          <div className="form-grid">
            <label>
              ID (único)
              <input
                required
                value={form.id}
                disabled={editingId != null}
                onChange={(e) =>
                  setForm((f) => ({ ...f, id: e.target.value }))
                }
                placeholder="ex.: meu_next"
              />
            </label>
            <label>
              Nome
              <input
                required
                value={form.name}
                onChange={(e) =>
                  setForm((f) => ({ ...f, name: e.target.value }))
                }
                placeholder="Nome amigável"
              />
            </label>
            <label className="full">
              Pasta do projeto (cwd)
              <input
                required
                value={form.cwd}
                onChange={(e) =>
                  setForm((f) => ({ ...f, cwd: e.target.value }))
                }
                placeholder="D:\claude\defensoria\meuprojeto"
              />
            </label>
            <label className="full">
              Comando para subir
              <input
                required
                value={form.start_command}
                onChange={(e) =>
                  setForm((f) => ({ ...f, start_command: e.target.value }))
                }
                placeholder="npm run dev"
              />
            </label>
            <label className="full">
              URL principal da aplicação
              <input
                required
                value={form.check_url}
                onChange={(e) =>
                  setForm((f) => ({ ...f, check_url: e.target.value }))
                }
                placeholder="http://127.0.0.1:5000/"
              />
              <span className="field-hint">
                Usada em «Abrir URL», porta para «Encerrar na porta» e como health
                se o campo abaixo estiver vazio.
              </span>
            </label>
            <label className="full">
              URL só para health / Ping (opcional)
              <input
                value={form.health_check_url ?? ""}
                onChange={(e) =>
                  setForm((f) => ({
                    ...f,
                    health_check_url: e.target.value,
                  }))
                }
                placeholder="http://127.0.0.1:5000/static/css/markdown-styles.css"
              />
              <span className="field-hint">
                Se preencher, só estes GETs (Ping, Verificar todos, Iniciar) usam esta
                URL — por exemplo um ficheiro estático leve. Vazio = usa a URL principal.
              </span>
            </label>
            <label className="full">
              Workspace Cursor (opcional, relativo ao cwd)
              <input
                value={form.code_workspace_relative_path ?? ""}
                onChange={(e) =>
                  setForm((f) => ({
                    ...f,
                    code_workspace_relative_path: e.target.value,
                  }))
                }
                placeholder="Ex.: meuprojeto.code-workspace (vazio → ID.code-workspace)"
              />
            </label>
            <label>
              Timeout ao iniciar (s)
              <input
                required
                type="number"
                min={1}
                max={600}
                step={1}
                value={form.start_timeout_seconds}
                onChange={(e) =>
                  setForm((f) => ({
                    ...f,
                    start_timeout_seconds: Number(e.target.value),
                  }))
                }
              />
            </label>
            <label>
              Ordem do auto-start
              <input
                required
                type="number"
                min={1}
                max={10000}
                step={1}
                value={form.auto_start_order ?? 100}
                onChange={(e) =>
                  setForm((f) => ({
                    ...f,
                    auto_start_order: Number(e.target.value),
                  }))
                }
              />
            </label>
            <label className="full">
              <input
                type="checkbox"
                checked={!!form.auto_start_on_localmanager_boot}
                onChange={(e) =>
                  setForm((f) => ({
                    ...f,
                    auto_start_on_localmanager_boot: e.target.checked,
                  }))
                }
              />{" "}
              Inicializar automaticamente quando o Localmanager iniciar
            </label>
            <label className="full">
              Variáveis de ambiente (opcional, uma por linha{" "}
              <code>CHAVE=valor</code>)
              <textarea
                rows={4}
                value={envText}
                onChange={(e) => setEnvText(e.target.value)}
                placeholder="PYTHONUTF8=1"
              />
            </label>
          </div>
          <div className="form-actions modal-form-actions">
            <button type="button" disabled={busy} onClick={onClose}>
              Cancelar
            </button>
            {editingId != null && (
              <button
                type="button"
                className="btn-danger"
                disabled={busy}
                onClick={() => void excluir()}
              >
                Excluir do manifesto
              </button>
            )}
            <button type="submit" disabled={busy} className="btn-primary-submit">
              {editingId != null ? "Salvar alterações" : "Adicionar"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
