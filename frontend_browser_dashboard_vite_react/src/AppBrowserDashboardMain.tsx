import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { mensagemErroFetchApi } from "./api_fetch_helper_mensagens_rede_pt_br";
import {
  readVerifyAllProjectsOnDashboardStartup,
  writeVerifyAllProjectsOnDashboardStartup,
} from "./localmanager_dashboard_local_storage_verify_all_projects_on_startup_preference";
import {
  ManifestAppModalAdicionarEditarProjetoBrowser,
  fetchManifestOverviewFromApi,
  type ManifestAppEntry,
} from "./manifest_app_modal_adicionar_editar_projeto_browser";
import { LocalmanagerDashboardModalConfirmacaoAcaoCancelarEscuroBrowser } from "./localmanager_dashboard_modal_confirmacao_acao_cancelar_escuro_browser";

type ProcessState =
  | "stopped"
  | "starting"
  | "running"
  | "stopping"
  | "error";

type HealthState = "unknown" | "online" | "offline" | "checking";
type LocalmanagerShutdownUiState =
  | "idle"
  | "stopping"
  | "offline_pending_recheck";

type AppRow = {
  id: string;
  name: string;
  cwd: string;
  start_command: string;
  check_url: string;
  health_check_url?: string | null;
  code_workspace_relative_path: string;
  cursor_workspace_exists: boolean;
  start_timeout_seconds: number;
  auto_start_on_localmanager_boot: boolean;
  auto_start_order: number;
  process_state: ProcessState;
  health: HealthState;
  pid: number | null;
  check_url_tcp_port?: number | null;
  listeners_on_check_port_pids?: number[];
  process_rss_bytes?: number | null;
  process_cpu_percent?: number | null;
  last_error: string | null;
  last_http_status: number | null;
  last_health_latency_ms: number | null;
  last_health_checked_at_iso: string | null;
  log_tail_lines: string[];
};

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    cache: "no-store",
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `${res.status}`);
  }
  const contentType = res.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    return (await res.json()) as T;
  }
  return (await res.text()) as T;
}

const ID_PAINEL_LOCALMANAGER = "localmanager";

type MessageDto = { ok: boolean; message: string };

async function copyPlainTextToClipboard(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    try {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return ok;
    } catch {
      return false;
    }
  }
}

function healthBadge(health: HealthState): { label: string; cls: string } {
  switch (health) {
    case "online":
      return { label: "Online", cls: "badge badge-ok" };
    case "offline":
      return { label: "Offline", cls: "badge badge-bad" };
    case "checking":
      return { label: "Verificando…", cls: "badge badge-warn" };
    default:
      return { label: "Desconhecido", cls: "badge badge-muted" };
  }
}

/** Ordem estável para ordenação manual da coluna Status HTTP (online primeiro em ordem ascendente). */
function healthSortRank(h: HealthState): number {
  switch (h) {
    case "online":
      return 0;
    case "checking":
      return 1;
    case "offline":
      return 2;
    default:
      return 3;
  }
}

/** Ordem de lifecycle do processo para ordenação manual da coluna Processo. */
function processStateSortRank(p: ProcessState): number {
  switch (p) {
    case "stopped":
      return 0;
    case "starting":
      return 1;
    case "running":
      return 2;
    case "stopping":
      return 3;
    case "error":
      return 4;
    default:
      return 99;
  }
}

/** Compara portas TCP; sem porta fica por último em ascendente. */
function comparePorts(
  a: number | null | undefined,
  b: number | null | undefined,
  asc: boolean,
): number {
  const aNull = a == null;
  const bNull = b == null;
  if (aNull && bNull) return 0;
  if (aNull) return asc ? 1 : -1;
  if (bNull) return asc ? -1 : 1;
  const n = a - b;
  return asc ? n : -n;
}

type TableSortColumn = "nome" | "status_http" | "processo" | "porta";

type TableSortState = {
  column: TableSortColumn | null;
  dir: "asc" | "desc";
};

function ariaSortForColumn(
  active: TableSortColumn | null,
  col: TableSortColumn,
  dir: "asc" | "desc",
): "ascending" | "descending" | undefined {
  return active === col ? (dir === "asc" ? "ascending" : "descending") : undefined;
}

export function App() {
  const [rows, setRows] = useState<AppRow[]>([]);
  /** Overlay: carga inicial (refresh-all) e «Verificar todos». Não usar no polling de 12 s. */
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<Record<string, boolean>>({});
  const [manifestModalOpen, setManifestModalOpen] = useState(false);
  const [manifestModalVariant, setManifestModalVariant] = useState<
    "create" | "edit"
  >("create");
  const [manifestModalEditEntry, setManifestModalEditEntry] =
    useState<ManifestAppEntry | null>(null);
  const [verifyAllOnStartupPref, setVerifyAllOnStartupPref] = useState(
    readVerifyAllProjectsOnDashboardStartup,
  );
  const [cwdCopiedForId, setCwdCopiedForId] = useState<string | null>(null);
  const [copyPathToastMessage, setCopyPathToastMessage] = useState<string | null>(
    null,
  );
  const copyPathToastHideTimerRef = useRef<number | null>(null);
  const [localmanagerShutdownUiState, setLocalmanagerShutdownUiState] =
    useState<LocalmanagerShutdownUiState>("idle");
  const localmanagerStopToOfflineTimerRef = useRef<number | null>(null);
  const localmanagerRecheckOnlineTimerRef = useRef<number | null>(null);
  const [pararTodosConfirmOpen, setPararTodosConfirmOpen] = useState(false);
  const [killPortConfirm, setKillPortConfirm] = useState<{
    appId: string;
    listenerPids: number[];
  } | null>(null);

  const clearLocalmanagerShutdownUiTimers = useCallback(() => {
    if (localmanagerStopToOfflineTimerRef.current != null) {
      window.clearTimeout(localmanagerStopToOfflineTimerRef.current);
      localmanagerStopToOfflineTimerRef.current = null;
    }
    if (localmanagerRecheckOnlineTimerRef.current != null) {
      window.clearTimeout(localmanagerRecheckOnlineTimerRef.current);
      localmanagerRecheckOnlineTimerRef.current = null;
    }
  }, []);

  const startLocalmanagerShutdownUiFlow = useCallback(() => {
    clearLocalmanagerShutdownUiTimers();
    setLocalmanagerShutdownUiState("stopping");
    localmanagerStopToOfflineTimerRef.current = window.setTimeout(() => {
      setLocalmanagerShutdownUiState("offline_pending_recheck");
      localmanagerStopToOfflineTimerRef.current = null;
    }, 1500);
    localmanagerRecheckOnlineTimerRef.current = window.setTimeout(async () => {
      try {
        await fetchJson<{ status: string }>("/api/health");
        setLocalmanagerShutdownUiState("idle");
        setError(null);
      } catch {
        setLocalmanagerShutdownUiState("offline_pending_recheck");
      } finally {
        localmanagerRecheckOnlineTimerRef.current = null;
      }
    }, 10000);
  }, [clearLocalmanagerShutdownUiTimers]);

  const copiarCaminhoPastaParaAreaDeTransferencia = useCallback(
    async (appId: string, cwd: string) => {
      const ok = await copyPlainTextToClipboard(cwd);
      if (!ok) {
        setError("Não foi possível copiar o caminho (permissão do navegador ou clipboard indisponível).");
        return;
      }
      setError(null);
      setCwdCopiedForId(appId);
      window.setTimeout(() => {
        setCwdCopiedForId((cur) => (cur === appId ? null : cur));
      }, 2000);
      setCopyPathToastMessage("Caminho da pasta copiado para a área de transferência.");
      if (copyPathToastHideTimerRef.current != null) {
        window.clearTimeout(copyPathToastHideTimerRef.current);
      }
      copyPathToastHideTimerRef.current = window.setTimeout(() => {
        setCopyPathToastMessage(null);
        copyPathToastHideTimerRef.current = null;
      }, 2600);
    },
    [],
  );

  /** Lista rápida (GET /api/apps), usada no polling — sem overlay para não piscar a UI. */
  const load = useCallback(async () => {
    try {
      const data = await fetchJson<AppRow[]>("/api/apps");
      setRows(data);
    } catch (e) {
      if (localmanagerShutdownUiState !== "idle") {
        return;
      }
      setError(mensagemErroFetchApi(e));
    }
  }, [localmanagerShutdownUiState]);

  /** Ping HTTP em todos os projetos + Localmanager (mesmo fluxo do botão «Verificar todos»). */
  const loadRefreshAllHealth = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchJson<AppRow[]>("/api/apps/refresh-all-health", {
        method: "POST",
      });
      setRows(data);
    } catch (e) {
      setError(mensagemErroFetchApi(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (readVerifyAllProjectsOnDashboardStartup()) {
      void loadRefreshAllHealth();
      return;
    }
    setLoading(true);
    setError(null);
    void (async () => {
      try {
        await load();
      } finally {
        setLoading(false);
      }
    })();
  }, [loadRefreshAllHealth, load]);

  useEffect(() => {
    const id = window.setInterval(() => {
      void load();
    }, 12000);
    return () => window.clearInterval(id);
  }, [load]);

  useEffect(() => {
    return () => {
      if (copyPathToastHideTimerRef.current != null) {
        window.clearTimeout(copyPathToastHideTimerRef.current);
      }
      clearLocalmanagerShutdownUiTimers();
    };
  }, [clearLocalmanagerShutdownUiTimers]);

  const hasRows = useMemo(() => rows.length > 0, [rows]);

  const [tableSort, setTableSort] = useState<TableSortState>({
    column: null,
    dir: "asc",
  });

  const handleTableSortClick = useCallback((col: TableSortColumn) => {
    setTableSort((prev) => {
      if (prev.column !== col) {
        return { column: col, dir: "asc" };
      }
      if (prev.dir === "asc") {
        return { column: col, dir: "desc" };
      }
      return { column: null, dir: "asc" };
    });
  }, []);

  const displayedRows = useMemo(() => {
    const lm = rows.find((r) => r.id === ID_PAINEL_LOCALMANAGER);
    const outros = rows.filter((r) => r.id !== ID_PAINEL_LOCALMANAGER);
    const col = tableSort.column;
    const asc = tableSort.dir === "asc";
    let ordered = outros;
    if (col) {
      ordered = [...outros].sort((a, b) => {
        let cmp = 0;
        if (col === "nome") {
          cmp = a.name.localeCompare(b.name, "pt-BR", { sensitivity: "base" });
        } else if (col === "status_http") {
          cmp = healthSortRank(a.health) - healthSortRank(b.health);
        } else if (col === "processo") {
          cmp =
            processStateSortRank(a.process_state) -
            processStateSortRank(b.process_state);
        } else {
          cmp = comparePorts(a.check_url_tcp_port, b.check_url_tcp_port, asc);
        }
        if (cmp !== 0) {
          return col === "porta" ? cmp : asc ? cmp : -cmp;
        }
        return a.name.localeCompare(b.name, "pt-BR", { sensitivity: "base" });
      });
    }
    return lm ? [lm, ...ordered] : ordered;
  }, [rows, tableSort.column, tableSort.dir]);

  /** Ping (refresh-health): usa o JSON da resposta para atualizar a linha (HTTP + arquivo .code-workspace). */
  const pingRefreshHealthForRow = useCallback(async (appId: string) => {
    const key = `${appId}:/${appId}/refresh-health`;
    setBusy((b) => ({ ...b, [key]: true }));
    setError(null);
    try {
      const row = await fetchJson<AppRow>(
        `/api/apps/${encodeURIComponent(appId)}/refresh-health`,
        { method: "POST" },
      );
      setRows((prev) => prev.map((r) => (r.id === appId ? row : r)));
    } catch (e) {
      setError(mensagemErroFetchApi(e));
    } finally {
      setBusy((b) => {
        const n = { ...b };
        delete n[key];
        return n;
      });
    }
  }, []);

  async function postAction(path: string, appId: string): Promise<void> {
    const key = `${appId}:${path}`;
    setBusy((b) => ({ ...b, [key]: true }));
    setError(null);
    try {
      const data = await fetchJson<MessageDto | unknown>(`/api/apps${path}`, {
        method: "POST",
      });
      if (
        data &&
        typeof data === "object" &&
        "ok" in data &&
        data.ok === false &&
        "message" in data
      ) {
        setError(String((data as MessageDto).message));
      }
      if (appId === ID_PAINEL_LOCALMANAGER && path === `/${appId}/stop`) {
        startLocalmanagerShutdownUiFlow();
        return;
      }
      await load();
    } catch (e) {
      if (appId === ID_PAINEL_LOCALMANAGER && path === `/${appId}/stop`) {
        setLocalmanagerShutdownUiState("idle");
        clearLocalmanagerShutdownUiTimers();
      }
      setError(mensagemErroFetchApi(e));
    } finally {
      setBusy((b) => {
        const n = { ...b };
        delete n[key];
        return n;
      });
    }
  }

  const STOP_ALL_APPS_BUSY_KEY = "__stop_all_managed_apps_then_localmanager__";
  const busyStopAllApps = !!busy[STOP_ALL_APPS_BUSY_KEY];

  const pararTodosProjetosPorUltimoLocalmanager = useCallback(async () => {
    setPararTodosConfirmOpen(false);
    setBusy((b) => ({ ...b, [STOP_ALL_APPS_BUSY_KEY]: true }));
    setError(null);
    try {
      await fetchJson<MessageDto>("/api/apps/stop-all", {
        method: "POST",
      });
      startLocalmanagerShutdownUiFlow();
      try {
        await load();
      } catch {
        /* servidor pode já ter encerrado antes do GET */
      }
    } catch (e) {
      setError(mensagemErroFetchApi(e));
    } finally {
      setBusy((b) => {
        const n = { ...b };
        delete n[STOP_ALL_APPS_BUSY_KEY];
        return n;
      });
    }
  }, [load, startLocalmanagerShutdownUiFlow]);

  const AUTO_START_TOGGLE_BUSY_PREFIX = "__toggle_auto_start__:";
  const AUTO_START_ORDER_BUSY_PREFIX = "__set_auto_start_order__:";

  const atualizarManifestoDeUmProjeto = useCallback(
    async (
      appId: string,
      patch: (
        entry: ManifestAppEntry,
      ) => ManifestAppEntry,
    ): Promise<void> => {
      const overview = await fetchManifestOverviewFromApi();
      const item = overview.apps.find((a) => a.id === appId);
      if (!item) {
        throw new Error(`Não há entrada "${appId}" no manifesto.`);
      }
      const updated = patch(item);
      const res = await fetch(`/api/manifest/items/${encodeURIComponent(appId)}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updated),
      });
      if (!res.ok) {
        throw new Error((await res.text()) || `${res.status}`);
      }
      await load();
    },
    [load],
  );

  const alternarAutoStartNoBoot = useCallback(
    async (appId: string, checked: boolean) => {
      const key = `${AUTO_START_TOGGLE_BUSY_PREFIX}${appId}`;
      setBusy((b) => ({ ...b, [key]: true }));
      setError(null);
      try {
        await atualizarManifestoDeUmProjeto(appId, (entry) => ({
          ...entry,
          auto_start_on_localmanager_boot: checked,
          auto_start_order: entry.auto_start_order ?? 100,
        }));
      } catch (e) {
        setError(mensagemErroFetchApi(e));
      } finally {
        setBusy((b) => {
          const n = { ...b };
          delete n[key];
          return n;
        });
      }
    },
    [atualizarManifestoDeUmProjeto],
  );

  const salvarAutoStartOrderNoBoot = useCallback(
    async (appId: string, orderRaw: number) => {
      const key = `${AUTO_START_ORDER_BUSY_PREFIX}${appId}`;
      setBusy((b) => ({ ...b, [key]: true }));
      setError(null);
      const order = Math.max(1, Math.min(10000, Math.round(orderRaw || 100)));
      try {
        await atualizarManifestoDeUmProjeto(appId, (entry) => ({
          ...entry,
          auto_start_order: order,
        }));
      } catch (e) {
        setError(mensagemErroFetchApi(e));
      } finally {
        setBusy((b) => {
          const n = { ...b };
          delete n[key];
          return n;
        });
      }
    },
    [atualizarManifestoDeUmProjeto],
  );

  async function abrirModalEditarProjeto(appId: string): Promise<void> {
    setError(null);
    try {
      const o = await fetchManifestOverviewFromApi();
      const item = o.apps.find((a) => a.id === appId);
      if (!item) {
        setError(
          `Não há entrada "${appId}" no manifesto. Recarregue ou adicione o projeto.`,
        );
        return;
      }
      setManifestModalEditEntry(item);
      setManifestModalVariant("edit");
      setManifestModalOpen(true);
    } catch (e) {
      setError(mensagemErroFetchApi(e));
    }
  }

  function abrirModalNovoProjeto() {
    setError(null);
    setManifestModalEditEntry(null);
    setManifestModalVariant("create");
    setManifestModalOpen(true);
  }

  function fecharModalProjeto() {
    setManifestModalOpen(false);
    setManifestModalEditEntry(null);
  }

  return (
    <div className="page">
      <header className="header">
        <h1 className="header-title">
          <img
            src="/api/favicon.ico"
            alt=""
            className="header-title-logo"
            aria-hidden
          />
          <span>LocalManager</span>
        </h1>
        <p className="subtitle">
          Inicie apps locais (Python, Next, …) e veja o status via HTTP.
        </p>
        <div className="toolbar toolbar-primary">
          <button
            type="button"
            disabled={loading}
            title="Executa GET de health em todos os apps (e Localmanager)"
            onClick={() => void loadRefreshAllHealth()}
          >
            Verificar todos
          </button>
          <button
            type="button"
            className="btn-danger"
            disabled={loading || busyStopAllApps}
            title="Encerra cada app do manifesto; o painel Localmanager é o último a encerrar (processo deste servidor)"
            onClick={() => setPararTodosConfirmOpen(true)}
          >
            Parar todos
          </button>
          <label
            className="toolbar-pref toolbar-pref-verify-all-on-open"
            title="Guardado no navegador (localStorage). Afeta só o próximo carregamento desta página."
          >
            <input
              type="checkbox"
              checked={verifyAllOnStartupPref}
              onChange={(e) => {
                const v = e.target.checked;
                writeVerifyAllProjectsOnDashboardStartup(v);
                setVerifyAllOnStartupPref(v);
              }}
            />
            <span>Verificar todos ao abrir o painel</span>
          </label>
          <button
            type="button"
            className="btn-add-project"
            disabled={loading}
            onClick={abrirModalNovoProjeto}
          >
            Adicionar projeto
          </button>
        </div>
      </header>

      {error && <div className="alert">{error}</div>}

      {!hasRows && !loading && (
        <div className="empty">
          Nenhum app cadastrado. Use <strong>Adicionar projeto</strong> ou crie{" "}
          <code>local-apps-manifest.yaml</code> manualmente.
        </div>
      )}

      <div className="table-wrap">
        <table className="grid">
          <thead>
            <tr>
              <th
                scope="col"
                className="th-sort-cell"
                aria-sort={ariaSortForColumn(
                  tableSort.column,
                  "nome",
                  tableSort.dir,
                )}
              >
                <button
                  type="button"
                  className="th-sort"
                  title="Ordenar por nome: ascendente → descendente → ordem do manifesto"
                  onClick={() => handleTableSortClick("nome")}
                >
                  Nome
                  <span className="th-sort-mark" aria-hidden>
                    {tableSort.column === "nome"
                      ? tableSort.dir === "asc"
                        ? " ▲"
                        : " ▼"
                      : ""}
                  </span>
                </button>
              </th>
              <th
                scope="col"
                className="th-sort-cell"
                aria-sort={ariaSortForColumn(
                  tableSort.column,
                  "status_http",
                  tableSort.dir,
                )}
              >
                <button
                  type="button"
                  className="th-sort"
                  title="Ordenar por status HTTP: ascendente → descendente → ordem do manifesto"
                  onClick={() => handleTableSortClick("status_http")}
                >
                  Status HTTP
                  <span className="th-sort-mark" aria-hidden>
                    {tableSort.column === "status_http"
                      ? tableSort.dir === "asc"
                        ? " ▲"
                        : " ▼"
                      : ""}
                  </span>
                </button>
              </th>
              <th
                scope="col"
                className="th-sort-cell"
                aria-sort={ariaSortForColumn(
                  tableSort.column,
                  "processo",
                  tableSort.dir,
                )}
              >
                <button
                  type="button"
                  className="th-sort"
                  title="Ordenar por estado do processo: ascendente → descendente → ordem do manifesto"
                  onClick={() => handleTableSortClick("processo")}
                >
                  Processo
                  <span className="th-sort-mark" aria-hidden>
                    {tableSort.column === "processo"
                      ? tableSort.dir === "asc"
                        ? " ▲"
                        : " ▼"
                      : ""}
                  </span>
                </button>
              </th>
              <th scope="col">PID</th>
              <th
                scope="col"
                className="th-sort-cell"
                aria-sort={ariaSortForColumn(
                  tableSort.column,
                  "porta",
                  tableSort.dir,
                )}
              >
                <button
                  type="button"
                  className="th-sort"
                  title="Ordenar por porta TCP: ascendente → descendente → ordem do manifesto"
                  onClick={() => handleTableSortClick("porta")}
                >
                  Porta
                  <span className="th-sort-mark" aria-hidden>
                    {tableSort.column === "porta"
                      ? tableSort.dir === "asc"
                        ? " ▲"
                        : " ▼"
                      : ""}
                  </span>
                </button>
              </th>
              <th scope="col">CPU / RAM</th>
              <th scope="col">Pasta</th>
              <th scope="col">Comando</th>
              <th scope="col">Ações</th>
            </tr>
          </thead>
          <tbody>
            {displayedRows.map((r) => {
              const hb =
                r.id === ID_PAINEL_LOCALMANAGER &&
                localmanagerShutdownUiState === "stopping"
                  ? { label: "Desligando…", cls: "badge badge-warn" }
                  : r.id === ID_PAINEL_LOCALMANAGER &&
                      localmanagerShutdownUiState === "offline_pending_recheck"
                    ? { label: "Offline", cls: "badge badge-bad" }
                    : healthBadge(r.health);
              const bStart = busy[`${r.id}:/${r.id}/start`];
              const bStop = busy[`${r.id}:/${r.id}/stop`];
              const bRef = busy[`${r.id}:/${r.id}/refresh-health`];
              const bKillPort = busy[`${r.id}:/${r.id}/kill-port-listeners`];
              const bOpenWs = busy[`${r.id}:/${r.id}/open-cursor-workspace`];
              const bAutoToggle = busy[`${AUTO_START_TOGGLE_BUSY_PREFIX}${r.id}`];
              const bAutoOrder = busy[`${AUTO_START_ORDER_BUSY_PREFIX}${r.id}`];
              const listenerPids = r.listeners_on_check_port_pids ?? [];
              const showKillPort =
                r.pid == null && listenerPids.length > 0;
              const blockStartBecauseProcessBusy =
                r.process_state === "starting" ||
                r.process_state === "stopping" ||
                (r.process_state === "running" && r.health === "online");
              let startBlockedTitle: string | undefined;
              if (r.id !== ID_PAINEL_LOCALMANAGER && blockStartBecauseProcessBusy) {
                if (r.process_state === "starting") {
                  startBlockedTitle = "Inicialização em andamento — aguarde concluir";
                } else if (r.process_state === "stopping") {
                  startBlockedTitle = "Encerramento em andamento — aguarde concluir";
                } else {
                  startBlockedTitle =
                    "Já está rodando e o health HTTP está online — use Parar se quiser reiniciar";
                }
              }
              return (
                <tr key={r.id}>
                  <td>
                    {r.id === ID_PAINEL_LOCALMANAGER ? (
                      <>
                        <div className="name">{r.name}</div>
                        <div className="id">{r.id}</div>
                      </>
                    ) : (
                      <>
                        <button
                          type="button"
                          className="name name-edit-trigger"
                          title="Editar entrada deste projeto no manifesto"
                          onClick={() => void abrirModalEditarProjeto(r.id)}
                        >
                          {r.name}
                        </button>
                        <div className="id">{r.id}</div>
                        <div className="autostart-inline">
                          <label>
                            <input
                              type="checkbox"
                              checked={!!r.auto_start_on_localmanager_boot}
                              disabled={!!bAutoToggle || !!bAutoOrder}
                              onChange={(e) =>
                                void alternarAutoStartNoBoot(r.id, e.target.checked)
                              }
                            />{" "}
                            Boot
                          </label>
                          <span className="autostart-order-wrap">
                            ordem{" "}
                            <input
                              className="autostart-order-input"
                              type="number"
                              min={1}
                              max={10000}
                              step={1}
                              defaultValue={r.auto_start_order ?? 100}
                              disabled={!!bAutoToggle || !!bAutoOrder}
                              title="Ordem de inicialização automática no boot (menor inicia primeiro)"
                              onBlur={(e) =>
                                void salvarAutoStartOrderNoBoot(
                                  r.id,
                                  Number(e.currentTarget.value),
                                )
                              }
                              onKeyDown={(e) => {
                                if (e.key === "Enter") {
                                  e.preventDefault();
                                  void salvarAutoStartOrderNoBoot(
                                    r.id,
                                    Number((e.target as HTMLInputElement).value),
                                  );
                                }
                              }}
                            />
                          </span>
                        </div>
                      </>
                    )}
                  </td>
                  <td>
                    <span className={hb.cls}>{hb.label}</span>
                    {r.last_health_latency_ms != null && (
                      <div className="meta">
                        {Math.round(r.last_health_latency_ms)} ms
                      </div>
                    )}
                    {r.last_http_status != null && (
                      <div className="meta">HTTP {r.last_http_status}</div>
                    )}
                  </td>
                  <td>{r.process_state}</td>
                  <td className="pid-cell">
                    {r.pid != null ? (
                      <span>{r.pid}</span>
                    ) : (
                      <>
                        <span className="muted">—</span>
                        {listenerPids.length > 0 && (
                          <div className="meta pid-listeners">
                            Porta
                            {r.check_url_tcp_port != null
                              ? ` ${r.check_url_tcp_port}`
                              : ""}
                            : {listenerPids.join(", ")}
                          </div>
                        )}
                      </>
                    )}
                  </td>
                  <td
                    className="mono port-cell"
                    title="Porta TCP inferida da URL principal do manifesto (check_url)"
                  >
                    {r.check_url_tcp_port != null ? (
                      r.check_url_tcp_port
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </td>
                  <td
                    className="resources-cell"
                    title={
                      r.pid != null
                        ? `Processo PID ${r.pid} (amostra via psutil no servidor)`
                        : "Só há métricas quando o Localmanager conhece o PID do processo"
                    }
                  >
                    {r.process_cpu_percent != null ||
                    r.process_rss_bytes != null ? (
                      <>
                        {r.process_cpu_percent != null && (
                          <div className="meta">
                            CPU {r.process_cpu_percent.toFixed(1)}%
                          </div>
                        )}
                        {r.process_rss_bytes != null && (
                          <div className="meta">
                            RAM{" "}
                            {(r.process_rss_bytes / (1024 * 1024)).toFixed(1)}{" "}
                            MB
                          </div>
                        )}
                      </>
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </td>
                  <td className="mono small cwd-cell">
                    <div className="cwd-row">
                      <button
                        type="button"
                        className={`cwd-path${cwdCopiedForId === r.id ? " is-copied" : ""}`}
                        aria-label={`Copiar caminho da pasta: ${r.cwd}`}
                        title={
                          cwdCopiedForId === r.id
                            ? "Copiado"
                            : "Clique para copiar o caminho completo"
                        }
                        onClick={() =>
                          void copiarCaminhoPastaParaAreaDeTransferencia(
                            r.id,
                            r.cwd,
                          )
                        }
                      >
                        {r.cwd}
                      </button>
                      <button
                        type="button"
                        className={`btn-copy-cwd${cwdCopiedForId === r.id ? " is-copied" : ""}`}
                        aria-label="Copiar caminho da pasta do projeto"
                        title={
                          cwdCopiedForId === r.id
                            ? "Copiado para a área de transferência"
                            : "Copiar caminho da pasta"
                        }
                        onClick={() =>
                          void copiarCaminhoPastaParaAreaDeTransferencia(
                            r.id,
                            r.cwd,
                          )
                        }
                      >
                        <svg
                          xmlns="http://www.w3.org/2000/svg"
                          width="14"
                          height="14"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          aria-hidden
                        >
                          <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                          <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                        </svg>
                      </button>
                    </div>
                  </td>
                  <td className="mono small command-cell">{r.start_command}</td>
                  <td className="td-actions">
                    <div className="actions">
                      <button
                        type="button"
                        disabled={
                          !!bStart ||
                          r.id === ID_PAINEL_LOCALMANAGER ||
                          blockStartBecauseProcessBusy
                        }
                        title={
                          r.id === ID_PAINEL_LOCALMANAGER
                            ? "O painel já está em execução"
                            : startBlockedTitle
                        }
                        onClick={() =>
                          void postAction(`/${r.id}/start`, r.id)
                        }
                      >
                        Iniciar
                      </button>
                      <button
                        type="button"
                        disabled={
                          !!bStop || r.health !== "online"
                        }
                        title={
                          r.health !== "online"
                            ? "Disponível apenas quando o status HTTP estiver online"
                            : r.id === ID_PAINEL_LOCALMANAGER
                              ? "Encerra o processo do Localmanager (esta interface)"
                              : undefined
                        }
                        onClick={() => void postAction(`/${r.id}/stop`, r.id)}
                      >
                        Parar
                      </button>
                      <button
                        type="button"
                        disabled={!!bRef}
                        title={
                          r.health_check_url
                            ? `GET health: ${r.health_check_url} — .code-workspace no disco`
                            : `GET health: ${r.check_url} — .code-workspace no disco`
                        }
                        onClick={() => void pingRefreshHealthForRow(r.id)}
                      >
                        Ping
                      </button>
                      {showKillPort && (
                        <button
                          type="button"
                          className="btn-danger"
                          disabled={!!bKillPort}
                          title="Encerra processos em LISTENING na porta do check_url (quando não foi o Localmanager quem subiu)"
                          onClick={() =>
                            setKillPortConfirm({
                              appId: r.id,
                              listenerPids: listenerPids,
                            })
                          }
                        >
                          Encerrar na porta
                        </button>
                      )}
                      <button
                        type="button"
                        className={
                          r.cursor_workspace_exists
                            ? "btn-workspace"
                            : "btn-workspace btn-workspace-missing"
                        }
                        disabled={!r.cursor_workspace_exists || !!bOpenWs}
                        title={
                          r.cursor_workspace_exists
                            ? `Abrir ${r.code_workspace_relative_path} no Cursor (associação do Windows)`
                            : `Arquivo não encontrado: ${r.code_workspace_relative_path} em ${r.cwd}`
                        }
                        onClick={() =>
                          void postAction(
                            `/${r.id}/open-cursor-workspace`,
                            r.id,
                          )
                        }
                      >
                        Cursor
                      </button>
                      <a
                        className={
                          r.health === "online"
                            ? "linkbtn linkbtn-open-url-online"
                            : "linkbtn"
                        }
                        href={r.check_url}
                        target="_blank"
                        rel="noreferrer"
                        title={
                          r.health_check_url
                            ? `Abrir app — ping usa outra URL: ${r.health_check_url}`
                            : undefined
                        }
                      >
                        Abrir URL
                      </a>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {displayedRows.some((r) => r.log_tail_lines?.length) && (
        <section className="logs-section">
          <h2>Últimas linhas de log (stdout/stderr)</h2>
          {displayedRows.map((r) =>
            r.log_tail_lines?.length ? (
              <details key={`log-${r.id}`} className="log-block">
                <summary>
                  {r.name} <span className="muted">({r.id})</span>
                </summary>
                <pre className="log-pre">
                  {r.log_tail_lines.join("\n")}
                </pre>
              </details>
            ) : null,
          )}
        </section>
      )}

      <LocalmanagerDashboardModalConfirmacaoAcaoCancelarEscuroBrowser
        open={pararTodosConfirmOpen}
        title="Parar todos os projetos?"
        confirmLabel="Parar todos"
        confirmDisabled={busyStopAllApps}
        onCancel={() => setPararTodosConfirmOpen(false)}
        onConfirm={() => void pararTodosProjetosPorUltimoLocalmanager()}
      >
        <p>
          Serão encerrados todos os projetos do manifesto, na ordem em que
          estão carregados, e por último este Localmanager.
        </p>
        <p>A interface vai perder a conexão em instantes.</p>
      </LocalmanagerDashboardModalConfirmacaoAcaoCancelarEscuroBrowser>

      <LocalmanagerDashboardModalConfirmacaoAcaoCancelarEscuroBrowser
        open={killPortConfirm != null}
        title="Encerrar processo na porta?"
        confirmLabel="Encerrar na porta"
        confirmDisabled={
          killPortConfirm != null &&
          !!busy[
            `${killPortConfirm.appId}:/${killPortConfirm.appId}/kill-port-listeners`
          ]
        }
        onCancel={() => setKillPortConfirm(null)}
        onConfirm={() => {
          if (!killPortConfirm) return;
          const id = killPortConfirm.appId;
          setKillPortConfirm(null);
          void postAction(`/${id}/kill-port-listeners`, id);
        }}
      >
        <p>
          Encerrar PID(s):{" "}
          <span className="mono">
            {killPortConfirm?.listenerPids.join(", ") ?? ""}
          </span>
          ? O processo em LISTENING na porta do manifesto será encerrado.
        </p>
      </LocalmanagerDashboardModalConfirmacaoAcaoCancelarEscuroBrowser>

      <ManifestAppModalAdicionarEditarProjetoBrowser
        open={manifestModalOpen}
        variant={manifestModalVariant}
        editEntry={manifestModalEditEntry}
        onClose={fecharModalProjeto}
        onSaved={() => void load()}
        setGlobalError={setError}
      />

      {busyStopAllApps && localmanagerShutdownUiState === "idle" && (
        <div
          className="loading-overlay-dashboard-fullscreen"
          role="status"
          aria-live="polite"
          aria-busy="true"
        >
          <div className="loading-spinner-dashboard" aria-hidden />
          <p className="loading-overlay-dashboard-text">
            Parando todos os projetos…
          </p>
        </div>
      )}

      {loading && (
        <div
          className="loading-overlay-dashboard-fullscreen"
          role="status"
          aria-live="polite"
          aria-busy="true"
        >
          <div className="loading-spinner-dashboard" aria-hidden />
          <p className="loading-overlay-dashboard-text">
            Carregando projetos…
          </p>
        </div>
      )}

      {copyPathToastMessage != null && (
        <div
          className="toast-dashboard-copy-path"
          role="status"
          aria-live="polite"
        >
          {copyPathToastMessage}
        </div>
      )}
    </div>
  );
}
