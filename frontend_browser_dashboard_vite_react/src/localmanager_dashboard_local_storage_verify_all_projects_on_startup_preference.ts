/**
 * Preferência persistente (localStorage): ao abrir o painel, disparar POST
 * /api/apps/refresh-all-health em todos os projetos ou só GET /api/apps (lista leve).
 */

const STORAGE_KEY =
  "localmanager_dashboard_verify_all_projects_http_health_on_startup_v1";

/** Padrão true: mantém o comportamento anterior ao introduzir a preferência. */
export function readVerifyAllProjectsOnDashboardStartup(): boolean {
  if (typeof window === "undefined") {
    return true;
  }
  const raw = window.localStorage.getItem(STORAGE_KEY);
  if (raw === null) {
    return true;
  }
  return raw === "1" || raw === "true";
}

export function writeVerifyAllProjectsOnDashboardStartup(
  enabled: boolean,
): void {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.setItem(STORAGE_KEY, enabled ? "1" : "0");
}
