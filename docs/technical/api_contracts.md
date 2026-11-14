# Contratti Python e HTTP

Documento normativo corrente (revisione 3.2). Riferimenti storici: §13.1–13.2. I numeri sono conservati per continuità, non richiedono un documento monolitico. Vedi [indice](../INDEX.md).

### 13.1 API Python del motore

`load_config`, `Simulation.from_config`, `validate`, `snapshot`, `step` ed
export CSV sono eseguibili. Il runner programma politiche e gestisce checkpoint.
Il [contratto T12](t12_publication.md) descrive l'API interattiva corrente.

```python
config = load_config("configs/t08-calibrated.yaml")
sim = Simulation.from_config(config)
for _ in range(config.simulation.steps_per_year):
    sim.step()
    if sim.status == "TERMINATED":
        break
sim.export_csv("runs/example/metrics.csv")
```

`step()` è sincrono e indipendente dal browser e dall'orologio.
`snapshot()` contiene `run_id`, `week`, `step_unit`, `state_version`,
metriche, mercati, eventi, `checksum` e `checksum_version`. La risposta
del salvataggio HTTP espone `checksum_version` accanto a
`economic_checksum`. Il [contratto T11](t11_checkpoint.md) definisce
stato, registri storici e conversione esplicita v1. Il [contratto T15](t15_archive.md)
descrive il formato v3 e l'export progressivo.

### 13.2 API HTTP

| Metodo/percorso | Funzione |
|---|---|
| `POST /api/runs` | Crea simulazione da scenario/configurazione validata |
| `GET /api/runs/{id}/snapshot` | Ultimo stato coerente e politiche pendenti |
| `POST /api/runs/{id}/commands` | Step, batch, run, pause, speed, policy; corpo tipizzato e `command_id` |
| `GET /api/runs/{id}/metrics?from_week=&to_week=` | Storico completo nell'intervallo |
| `GET /api/runs/{id}/event-history?from_week=&to_week=` | Eventi economici nell'intervallo |
| `GET /api/runs/{id}/markets/{market_id}` | Offerte, scambi, quantità e prezzi aggregati |
| `GET /api/runs/{id}/agents/{agent_id}` | Stato, bilancio e transazioni paginate |
| `POST /api/runs/{id}/checkpoints` | Salvataggio a confine di step |
| `POST /api/runs/import` | Caricamento validato in nuovo run in pausa |
| `GET /api/runs/{id}/export/metrics.csv` | Export storico |
| `WS /api/runs/{id}/events` | Snapshot/eventi numerati, stato runner, conferme |

La risposta di accettazione riporta `command_id`, stato e periodo assegnato.
Lo snapshot successivo mostra l'applicazione e la politica attiva. Sono
distinguibili gli errori di validazione, i conflitti e i guasti.

Corpi JSON e percorsi locali sono descritti nei [contratti T06](t06_contracts.md).
Equivalenze dei campi di periodo, WebSocket, dettaglio e recupero dello storico
sono nel [contratto T12](t12_publication.md).
