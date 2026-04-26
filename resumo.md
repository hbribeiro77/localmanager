# Resumo do Localmanager

## Objetivo

Centralizar em um **painel no browser** o controle de aplicações locais: informar **pasta** (`cwd`), **comando de subida** e **URL de verificação** por serviço, com indicadores de **processo** e **saúde HTTP**.

## Jornada do usuário

1. Copiar `local-apps-manifest.example.yaml` para `local-apps-manifest.yaml` **ou** usar o botão **Adicionar projeto** (modal) para preencher **ID**, **nome**, **pasta (cwd)**, **comando**, **URL de health**, timeout e variáveis opcionais; ou **Editar** numa linha da tabela para o mesmo formulário em modal. A pasta `cwd` **deve existir** no disco.
2. Rodar `npm run build` dentro de `frontend_browser_dashboard_vite_react` (após `npm install` na primeira vez), sempre que mudar o frontend.
3. Ativar o venv, instalar `requirements.txt` e executar `python run_localmanager_uvicorn_main_entrypoint.py`.
4. Abrir `http://127.0.0.1:8787`: gerenciar manifesto na seção de configuração; na tabela usar **Iniciar** / **Parar**, **Ping**, **Editar no manifesto**, **Abrir URL**, **Verificar todos**. Se o app estiver online mas o PID do painel estiver vazio (processo iniciado fora do Localmanager), o painel mostra **PID(s) na porta** inferida da URL e o botão **Encerrar na porta**.
5. Se alterar o YAML manualmente no disco, reinicie o Localmanager ou chame na API `POST /api/apps/reload-manifest` (ex.: pelo Swagger em `/docs`) para recarregar o registro em memória.

## O que não faz (v1)

- Não há autenticação (uso pensado só em `127.0.0.1`).
- Não há descoberta automática de repositórios; tudo parte do manifesto.

## Arquivos principais

- Manifesto: `local-apps-manifest.yaml` (usuário); exemplo em `local-apps-manifest.example.yaml`.
- Servidor: `run_localmanager_uvicorn_main_entrypoint.py`, pacote `backend_package/`.
- UI: `frontend_browser_dashboard_vite_react/` (build em `dist/`).
