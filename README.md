# Localmanager

Painel web local para **subir** projetos de desenvolvimento (Python, Next.js, …), **parar** processos no Windows e **verificar online** via HTTP (`check_url`).

## Requisitos

- Windows (desenvolvido com `taskkill` e `tasklist`)
- Python 3.11+ (recomendado)
- Node.js 20+ (só para build do frontend)

## Configuração

1. Crie um ambiente virtual e instale dependências (na raiz do projeto):

```powershell
cd D:\claude\defensoria\localmanager
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Copie o manifesto de exemplo e edite caminhos e comandos **reais** do seu PC:

```powershell
Copy-Item .\local-apps-manifest.example.yaml .\local-apps-manifest.yaml
```

3. Gere o build da interface (uma vez ou após mudar o React):

```powershell
cd .\frontend_browser_dashboard_vite_react
npm install
npm run build
cd ..
```

## Executar

Na raiz, com o venv ativo:

```powershell
python .\run_localmanager_uvicorn_main_entrypoint.py
```

Abra no navegador: `http://127.0.0.1:8787`

### Variáveis de ambiente (opcional)

| Variável | Significado | Padrão |
|----------|-------------|--------|
| `LOCALMANAGER_HOST` | Host do servidor | `127.0.0.1` |
| `LOCALMANAGER_PORT` | Porta do painel | `8787` |
| `LOCALMANAGER_MANIFEST_PATH` | Caminho do YAML | `local-apps-manifest.yaml` (relativo ao diretório atual) |

### Desenvolvimento do frontend (hot reload)

Em dois terminais:

1. Backend: `python .\run_localmanager_uvicorn_main_entrypoint.py`
2. Frontend: `cd frontend_browser_dashboard_vite_react; npm run dev` (o Vite faz proxy de `/api` para `8787`)

Use `http://127.0.0.1:5173` durante o desenvolvimento.

## API útil

- `GET /api/manifest/overview` — caminho do arquivo e entradas do manifesto (como no disco)
- `POST /api/manifest/items` — corpo JSON = uma entrada (`ManagedAppManifestEntry`); acrescenta ao YAML
- `PUT /api/manifest/items/{id}` — atualiza entrada (campo `id` do JSON deve coincidir com a URL)
- `DELETE /api/manifest/items/{id}` — remove entrada (se houver processo rodando, tenta parar antes)
- `GET /api/apps` — lista apps e estado; quando o PID gerenciado está vazio, inclui **`listeners_on_check_port_pids`** (Windows: `netstat`, processos em LISTENING na porta inferida de `check_url`)
- `POST /api/apps/{id}/kill-port-listeners` — encerra esses PIDs com `taskkill /T` (só permitido se o app **não** foi iniciado pelo Localmanager; caso contrário use **Parar**)
- `POST /api/apps/{id}/start` — inicia e espera health dentro de `start_timeout_seconds`
- `POST /api/apps/{id}/stop` — encerra árvore de processos (`taskkill /T`)
- `POST /api/apps/{id}/refresh-health` — um GET HTTP em `check_url`
- `POST /api/apps/refresh-all-health` — ping em todos
- `POST /api/apps/reload-manifest` — recarrega o YAML do disco

Documentação interativa: `http://127.0.0.1:8787/docs`

## Testes

```powershell
python -m pytest tests -q
```

## Problemas comuns

- **`{"detail":"Method Not Allowed"}` ao salvar projeto:** quase sempre o servidor Python **ainda é uma versão antiga** (antes das rotas `/api/manifest/...`) ou **não foi reiniciado** depois do `git pull`/atualização. O `POST` acaba caindo no servidor de arquivos estáticos, que só aceita `GET` → **405**. Pare o `uvicorn` (**Ctrl+C**) e suba de novo: `python .\run_localmanager_uvicorn_main_entrypoint.py`. Confira se rodou `npm run build` no frontend após mudanças na UI.

- **`Failed to fetch` na faixa vermelha:** o navegador **não alcançou** `http://127.0.0.1:8787` (servidor parado, porta ocupada por outro processo ou firewall). Suba o backend antes do painel. Se usar **`npm run dev`** (porta 5173), o Vite só repassa `/api` se o Python estiver ouvindo na **8787**. Abrir só o `dist` pelo Python (`http://127.0.0.1:8787`) dispensa o Vite.

- **Python com `venv` (Windows):** no manifesto, prefira o interpretador do ambiente virtual, senão o `python` global pode não ter as dependências e o processo morre na hora. Exemplo de **Comando para subir** (com `cwd` na raiz do projeto): `venv\Scripts\python.exe app.py`

- **Flask / login / token:** o ping HTTP do Localmanager não envia cookies de sessão. Apps que respondem **401/403** sem sessão ainda são considerados **online** (porta ativa). Se quiser testar uma rota pública, use no manifesto uma URL que retorne 200 sem auth (ex.: página de token), por exemplo `http://127.0.0.1:5000/token` para o statusreportv2.
