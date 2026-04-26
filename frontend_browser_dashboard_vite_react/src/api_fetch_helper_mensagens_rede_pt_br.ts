/**
 * Traduz "Failed to fetch" / erros de rede em orientação prática (backend + proxy Vite).
 */
export function mensagemErroFetchApi(erro: unknown): string {
  const msg = erro instanceof Error ? erro.message : String(erro);
  const nome = erro instanceof Error ? erro.name : "";

  const pareceRede =
    msg === "Failed to fetch" ||
    msg.includes("NetworkError") ||
    (nome === "TypeError" && /failed to fetch|network/i.test(msg));

  if (!pareceRede) {
    return msg;
  }

  const { protocol, hostname, port } = window.location;
  const origem = `${protocol}//${hostname}${port ? `:${port}` : ""}`;

  let extra = "";
  if (port === "5173" || port === "4173") {
    extra =
      " Você está no Vite: o proxy só encaminha /api se o Python estiver rodando em http://127.0.0.1:8787.";
  } else if (!port || port === "8787") {
    extra =
      " Confirme no terminal: python .\\run_localmanager_uvicorn_main_entrypoint.py (porta 8787 livre).";
  }

  return `Sem conexão com a API (${origem}). O painel precisa do servidor Localmanager ativo.${extra}`;
}
