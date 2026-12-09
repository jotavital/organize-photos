# Organizador de Fotos

Aplicativo desktop para Windows desenvolvido em **Python + PySide6 + Fluent Widgets** que lê os metadados originais de fotos e vídeos (`EXIF` e `ffprobe`) e renomeia/organiza sua biblioteca pela data exata de captura (`AAAA-MM-DD HH-MM-SS`).

## Funcionalidades

- **Extração inteligente de data:**
  - **Vídeos** (`.MOV`, `.MP4`, `.M4V`, `.AVI`, `.GIF`, `.MKV`): lê `creation_time` via `ffprobe` convertendo automaticamente de UTC para o fuso horário local.
  - **Fotos** (`.JPG`, `.JPEG`, `.HEIC`, `.PNG`, `.JFIF`, `.DNG`, `.WEBP`): lê metadados `EXIF` (`DateTimeOriginal`, `DateTimeDigitized`, `DateTime`).
  - **Fallback automático:** quando não há metadados, utiliza a data mais antiga registrada pelo sistema.
- **Interface moderna estilo Windows 11 (Fluent Design):**
  - Tema automático (Claro/Escuro seguindo o Windows) com botão para alternar manualmente.
  - Seleção de pasta por clique ou **arrastar e soltar (Drag & Drop)**.
  - Filtros rápidos de extensões agrupados por **Fotos** e **Vídeos**.
- **Controle de subpastas e organização por ano:**
  - Toggle para **incluir ou ignorar subpastas**.
  - Toggle para **criar pastas por ano** (`pasta/2025/`). Quando desativado, cada arquivo é renomeado dentro da própria pasta original.
- **Resumo e Log em tempo real:**
  - Cards com contadores de **Encontrados**, **Organizados**, **Ignorados** e **Erros**.
  - Registro detalhado com filtro por categoria e opção de **exportar `.txt`**.
- **Desfazer (Undo):**
  - Permite reverter a última organização realizada na sessão atual, restaurando nomes/pastas originais e removendo pastas vazias criadas.

## Estrutura do Projeto

```text
organize-photos/
├── .github/workflows/
│   └── build.yml                  # CI/CD: artifact em push e GitHub Release em tags v*
├── assets/
│   └── app_icon.ico               # Ícone do app e da janela
├── build_scripts/
│   └── generate_version_info.py   # Gera metadados de versão para o .exe Windows
├── src/
│   ├── version.py                 # Versão e metadados centralizados
│   ├── core/
│   │   ├── metadata.py            # Leitura de EXIF, ffprobe (UTC -> local) e fallback
│   │   ├── models.py              # Dataclasses de opções, logs, resumo e undo
│   │   ├── organizer.py           # Varredura, renomeação e desfazer
│   │   └── resources.py           # Resolução de recursos (dev e PyInstaller)
│   └── ui/
│       ├── main_window.py         # Janela principal Fluent
│       ├── theme.py               # Tema Claro/Escuro e paleta semântica
│       ├── workers.py             # Workers QThread (varredura, organização e desfazer)
│       └── components/
│           ├── config_panel.py    # Painel esquerdo (pasta, opções, chips de extensão)
│           ├── drop_zone.py       # Área clicável com Drag & Drop
│           └── status_panel.py    # Painel direito (resumo, progresso, log e ações)
├── main.pyw                       # Ponto de entrada da aplicação
├── dev.py                         # Runner de desenvolvimento com hot-reload
├── organize_photos.spec           # Especificação PyInstaller (--onefile)
├── pyproject.toml                 # Dependências e configuração do projeto (uv)
└── .python-version                # Versão do Python gerenciada automaticamente
```

## Executando Localmente (com `uv`)

O projeto usa [**uv**](https://docs.astral.sh/uv/) (similar ao `pnpm`/`bun` no ecossistema web) — ele baixa o Python 3.12 e isola as dependências automaticamente.

```powershell
# Instale o uv uma única vez (caso ainda não tenha)
winget install --id=astral-sh.uv -e

# Execute o aplicativo (baixa Python + dependências automaticamente)
uv run main.pyw
```

Para desenvolvimento com reinício automático ao salvar arquivos:

```powershell
uv run dev.py
```

> **Dica:** Para extrair metadados de vídeos localmente, coloque o `ffprobe.exe` em `bin/ffprobe.exe` ou tenha o FFmpeg disponível no `PATH` do sistema.

## Build Local do Executável (`.exe`)

```powershell
uv run python build_scripts/generate_version_info.py
uv run pyinstaller --noconfirm --clean organize_photos.spec
```

O executável será gerado em `dist/OrganizadorDeFotos.exe`.

## Build e Release Automáticos (GitHub Actions)

- **Push na branch `main`:** compila `OrganizadorDeFotos.exe` e disponibiliza como *Artifact* no GitHub Actions para testes.
- **Push de tag `v*` (ex.: `git tag v5.0.0 && git push origin v5.0.0`):** compila o `.exe` com a versão da tag embutida nos metadados do Windows e publica automaticamente um **GitHub Release** com notas geradas e o executável anexado.

> **Nota sobre o Windows SmartScreen:** Como o executável não possui assinatura digital comercial (*Code Signing*), o Windows pode exibir o aviso *"O Windows protegeu o computador"* na primeira execução após o download. Basta clicar em **Mais informações → Executar mesmo assim** (ou clicar com o botão direito no `.exe` → **Propriedades** → marcar **Desbloquear**).
