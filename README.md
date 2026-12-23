# DNS Manager

## Italiano

Applicazione Python con interfaccia grafica per gestire i server DNS di sistema su Windows, Linux e macOS.
Permette di applicare DNS predefiniti da una lista configurabile, inserirne di manuali e ripristinare i valori automatici.

### Descrizione

L'applicazione utilizza una GUI realizzata con Tkinter per consentire all'utente di:
- Selezionare un server DNS da una lista personalizzabile e applicarlo al sistema con un click.
- Visualizzare i DNS attualmente attivi direttamente nell'interfaccia, con aggiornamento in tempo reale.
- Inserire manualmente indirizzi DNS primari e secondari, con suggerimenti rapidi cliccabili.
- Aggiungere, modificare o rimuovere voci dalla lista DNS tramite un'interfaccia dedicata, le modifiche vengono salvate automaticamente nel `config.json`.
- Ripristinare i DNS automatici (DHCP) con un singolo pulsante.
- Cambiare l'aspetto dell'app tra tre temi (Chiaro, Scuro, Viola) con effetto immediato.

Il modulo `dns/backend.py` gestisce tutta la logica di sistema (lettura e scrittura DNS) in modo separato dalla UI, con supporto nativo per `netsh` (Windows), NetworkManager / systemd-resolved / `/etc/resolv.conf` (Linux) e `networksetup` (macOS).

### Funzionalità principali

- Applicazione DNS con un click dalla lista configurabile
- Visualizzazione dei DNS attivi in tempo reale
- Modifica manuale con validazione degli indirizzi IP
- Gestione completa della lista (aggiunta, modifica, rimozione, ripristino predefiniti)
- Salvataggio automatico su `config.json`
- Ripristino DNS automatici (DHCP)
- Tre temi grafici selezionabili a runtime (Chiaro / Scuro / Viola)
- Rilevamento corretto di Windows 11 tramite build number
- Nessuna dipendenza esterna, solo librerie standard Python

### Struttura del progetto

```
dns_manager/
├── main.py               # punto di ingresso
├── themes.py             # palette colori dei 3 temi
├── pyproject.toml        # metadati e tool config
├── main.spec             # build dell'eseguibile Windows (PyInstaller)
├── assets/
│   ├── icon.ico          # icona dell'eseguibile e della finestra (Windows)
│   └── icon.png          # icona della finestra (Linux / macOS)
├── config/
│   └── manager.py        # lettura/scrittura config.json
├── dns/
│   ├── backend.py        # logica di sistema (lettura e applicazione DNS)
│   └── win_adapters.py   # lettura schede di rete Windows (API native)
└── ui/
    ├── app.py             # finestra principale e routing
    ├── sidebar.py         # componente navigazione laterale
    ├── dialogs.py         # finestra modale aggiunta / modifica DNS
    ├── info.py            # finestra informazioni e versione
    └── pages/
        ├── base.py        # classe base con helper UI condivisi
        ├── apply.py       # pagina selezione e applicazione DNS
        ├── manage.py      # pagina gestione lista DNS
        ├── manual.py      # pagina inserimento manuale
        └── settings.py    # pagina tema e informazioni
```

### Requisiti

1. Python >= 3.10
2. Privilegi di amministratore o root per applicare le modifiche DNS

#### Librerie necessarie

Nessuna libreria esterna richiesta.
Il progetto usa esclusivamente la libreria standard Python:
`tkinter`, `json`, `os`, `subprocess`, `platform`, `sys`, `re`

### Utilizzo

```bash
python main.py
sudo python main.py
```

### Note

- Su **Windows** le modifiche vengono applicate, tramite `netsh`, alle schede attive collegate a Internet. Le schede virtuali (Hyper-V, WSL) senza gateway e le VPN non vengono toccate.
- Su **Linux** si usa NetworkManager o systemd-resolved se presenti; altrimenti viene modificato `/etc/resolv.conf`, salvando prima una copia per il ripristino.
- Su **macOS** vengono aggiornati tutti i servizi di rete tramite `networksetup`.
- Su **Windows** e **Linux**, per i provider noti viene impostato anche il DNS IPv6 corrispondente. Per gli altri, su Windows l'app avvisa se la rete fornisce un DNS IPv6 che potrebbe essere usato al posto di quello scelto.
- Il `config.json` viene creato automaticamente al primo avvio con una lista DNS predefinita, in `%APPDATA%/DNSManager` (Windows), `~/.config/DNSManager` (Linux) o `~/Library/Application Support/DNSManager` (macOS). Può essere modificato anche manualmente.

---

## English

A Python GUI application for managing system DNS servers on Windows, Linux and macOS.
Apply DNS from a configurable list, enter custom addresses, or restore automatic settings, all without touching the code.

### Description

The application uses a Tkinter based GUI to let the user:
- Select a DNS server from a customizable list and apply it to the system in one click.
- View currently active DNS addresses directly in the interface, with real time refresh.
- Manually enter primary and secondary DNS addresses, with quick fill suggestions.
- Add, edit or remove entries from the DNS list, changes are saved automatically to `config.json`.
- Restore automatic DNS (DHCP) with a single button.
- Switch between three themes (Light, Dark, Violet) instantly, without restarting the app.

### Main features

- One-click DNS apply from a configurable list
- Real-time display of currently active DNS
- Manual input with IP address validation
- Full list management (add, edit, remove, reset to defaults)
- Automatic save to `config.json`
- DHCP restore
- Three runtime-switchable themes (Light / Dark / Violet)
- Correct Windows 11 detection via build number
- No external dependencies, standard library only

### Requirements

1. Python >= 3.10
2. Administrator or root privileges to apply DNS changes

#### Required libraries

No external libraries required.
Uses only Python's standard library:
`tkinter`, `json`, `os`, `subprocess`, `platform`, `sys`, `re`

### Usage

```bash
python main.py
sudo python main.py
```

---

## Changelog

### v1.0.5
- Fix: su Windows non si aprono più finestre di PowerShell / netsh durante la lettura e il cambio dei DNS; la lettura usa le API di sistema ed è immediata
- Nuova icona dell'app; l'eseguibile Windows ora si chiama `DNS Manager.exe`
- L'eseguibile Windows chiede da solo i permessi di amministratore all'avvio
- Fix: su Windows i DNS venivano applicati anche alle schede virtuali (Hyper-V, WSL) e alle VPN
- Fix: il DNS IPv6 del router poteva essere usato al posto di quello scelto; ora viene impostato anche l'IPv6 dei provider noti, altrimenti su Windows l'app avvisa
- Fix: su Linux il ripristino lasciava il sistema senza DNS; aggiunto il supporto a NetworkManager e systemd-resolved
- Fix: su macOS l'applicazione si fermava al primo servizio non riuscito e il ripristino ignorava gli errori
- Fix: il messaggio sui permessi di amministratore ora compare anche su Windows e macOS
- Fix: i successi parziali vengono segnalati come avvisi e non più come errori
- Fix: l'interfaccia non si blocca più durante la lettura dei DNS, e l'esito di un'operazione viene mostrato anche cambiando pagina
- Fix: l'app non si avviava se era installato il pacchetto `dnspython`
- Fix: l'app non si avviava con un `config.json` valido ma con struttura errata; accettati anche i file con BOM
- Fix: "Ripristina Predefiniti" poteva mantenere le modifiche fatte alla lista
- Fix: la lista DNS salvata dalle versioni fino alla 1.0.3 viene recuperata al primo avvio
- Fix: i nomi numerici (es. `007`) venivano alterati in modifica; rifiutati i nomi vuoti e gli indirizzi non utilizzabili come DNS
- Fix: layout alla dimensione minima della finestra e scorrimento della lista con touchpad, macOS e Linux

### v1.0.4
- Fix: su macOS, una chiamata errata (`.lstrip()` su un oggetto `CompletedProcess`) causava un `AttributeError` ad ogni applicazione DNS
- Fix: su Windows, il rilevamento delle interfacce di rete attive dipendeva dalla stringa inglese "Connected" e falliva con Windows in lingua italiana o altre lingue
- Fix: su Windows, l'applicazione o il ripristino del DNS si interrompeva alla prima interfaccia non compatibile, lasciando le altre non configurate senza avviso
- Fix: la lettura dei DNS attivi su Windows poteva mischiare indirizzi primario/secondario provenienti da interfacce diverse
- Fix: un tema non valido o corrotto in `config.json` causava un crash all'avvio dell'app
- Fix: un `config.json` corrotto veniva scartato silenziosamente; ora viene preservato come backup (`config.json.corrotto`) prima di ripartire dai valori predefiniti
- Fix: `config.json` non dipende più dalla cartella di avvio dell'app; viene salvato in una posizione stabile (`%APPDATA%/DNSManager` su Windows)
- Fix: due voci della lista DNS con lo stesso nome potevano causare l'applicazione dell'indirizzo sbagliato
- Fix: la validazione degli indirizzi IP ora rifiuta correttamente ottetti malformati (es. `+1`, `007`)
- Fix: le operazioni di applicazione/ripristino DNS non bloccano più l'interfaccia grafica durante l'esecuzione

### v1.0.3
- Fix: risolto errore TclError causato dal binding globale della rotellina del mouse, che si verificava passando da "Applica DNS" ad altre pagine.
- Fix: impedito lo scroll della lista DNS quando tutti gli elementi sono già visibili nello spazio disponibile
- Aggiornata la versione mostrata in sidebar e nella finestra info


### v1.0.2
- Fix: corretta la dimensione della finestra di aggiunta / modifica DNS, che nascondeva i pulsanti Salva e Annulla rendendo impossibile confermare le modifiche.

### v1.0.1
- Fix: corretti newline non interpretati (`\\n` invece di `\n`) nei messaggi di conferma di apply.py e manage.py

### v1.0.0
- Prima release pubblica
- GUI completa con 4 sezioni: Applica DNS, Gestisci Lista, Modifica Manuale, Impostazioni
- Visualizzazione DNS attivi in tempo reale con pulsante di refresh
- Lista DNS configurabile salvata su `config.json`
- Tre temi grafici selezionabili a runtime (Chiaro / Scuro / Viola)
- Supporto multi-OS: Windows (`netsh`), Linux (`/etc/resolv.conf`), macOS (`networksetup`)
- Rilevamento corretto di Windows 11 tramite build number
