# Pubblicare una nuova versione

Ogni versione pubblicata su GitHub diventa una *Release* con gli installer per Windows, Debian/Ubuntu
e macOS. I programmi già installati la trovano da soli all'avvio (aggiornamento automatico).

## Procedura

1. Durante lo sviluppo scrivere le modifiche nella sezione `## [Unreleased]` di
   [CHANGELOG.md](CHANGELOG.md) (sottosezioni *Added*, *Changed*, *Fixed*). Questo testo diventa
   la descrizione della release e compare nella finestra di aggiornamento del programma.
2. Fare il commit di tutto e portarsi sul branch da pubblicare (di norma `main`).
3. Scegliere il numero di versione (`MAJOR.MINOR.PATCH`):
   - PATCH (1.0.0 → 1.0.1): solo correzioni di bug
   - MINOR (1.0.0 → 1.1.0): nuove funzioni
   - MAJOR (1.0.0 → 2.0.0): cambiamenti incompatibili (formato dei file, ...)
4. Eseguire

   ```
   python scripts/release.py 1.1.0 --push
   ```

   Lo script aggiorna `version.py` e `CHANGELOG.md`, fa il commit "Release v1.1.0", crea il tag
   `v1.1.0` e fa il push di branch e tag sul remote `fork` (github.com/mattiamerlo-bot/DLS_GUI;
   per un altro remote: variabile d'ambiente `DLS_GUI_REMOTE`). Senza `--push` crea solo commit e tag
   in locale.
5. Il push del tag avvia il workflow **Release** (scheda *Actions* su GitHub, ~15 minuti), che
   - compila il programma su Windows, Ubuntu 22.04, macOS Apple Silicon e macOS Intel
   - crea `DLS_GUI-windows-x64-setup.exe`, `DLS_GUI-windows-x64-portable.zip`,
     `DLS_GUI-linux-amd64.deb`, `DLS_GUI-linux-x86_64-portable.tar.gz`,
     `DLS_GUI-macos-arm64.dmg`, `DLS_GUI-macos-x86_64.dmg`
   - pubblica la release "DLS GUI 1.1.0" con la sezione del CHANGELOG, la tabella dei download e
     l'elenco automatico delle pull request.

Se il workflow fallisce, correggere, cancellare il tag (`git tag -d v1.1.0` e
`git push fork :refs/tags/v1.1.0`) e ripetere dal punto 4 senza cambiare versione.

## Build di prova senza pubblicare

Scheda *Actions* → *Release* → *Run workflow*: compila tutti gli installer e li allega all'esecuzione
come *artifacts*, senza creare una release.

## Come funziona l'aggiornamento automatico

- `version.py` contiene la versione del programma e il repository GitHub.
- All'avvio `updater.py` legge in background `https://api.github.com/repos/mattiamerlo-bot/DLS_GUI/releases/latest`.
  Se la versione è più recente propone l'aggiornamento (si può saltare una versione o disattivare
  il controllo dal menu *Help*; impostazioni in `%APPDATA%\DLS_GUI\settings.json`,
  `~/.config/DLS_GUI/settings.json` o `~/Library/Application Support/DLS_GUI/settings.json`).
- Windows: scarica il setup e lo esegue in modalità silenziosa (`/SILENT /RELAUNCH=1`): il setup
  aspetta che il programma si chiuda, sostituisce i file e lo riapre. L'installazione è per utente,
  quindi non servono diritti di amministratore.
- Debian/Ubuntu: scarica il .deb e lo installa con `pkexec apt-get install` (chiede la password),
  poi riavvia il programma.
- macOS: scarica il .dmg e lo apre; l'utente trascina l'app in *Applicazioni*.
- Se il programma è avviato dai sorgenti Python (`python DLS_GUI.py`) apre solo la pagina della release.

I nomi dei file degli installer **non vanno cambiati**: l'updater li cerca per nome, e i link
`.../releases/latest/download/<nome>` del README puntano sempre all'ultima versione.
Non cambiare nemmeno l'`AppId` in `packaging/windows/DLS_GUI.iss`.

## Note

- Gli installer non sono firmati: Windows SmartScreen e macOS Gatekeeper mostrano un avviso
  al primo avvio (vedi README). Per eliminarlo servono un certificato di firma del codice (Windows)
  e un account Apple Developer (macOS), da aggiungere poi al workflow.
- Le release vanno pubblicate su `mattiamerlo-bot/DLS_GUI`, il repository indicato in `version.py`.
