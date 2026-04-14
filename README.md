# AsteroidAPI

API [FastAPI](https://fastapi.tiangolo.com/) per dati orientati all'osservazione: lista target dalla pagina MPC whatsup (form "What's Observable"), catalogo NEOCP, tempi di crepuscolo, ephemeris Sole/Luna (astroplan) ed efemeridi MPC via [astroquery](https://astroquery.readthedocs.io/).  
I corpi delle richieste usano **modelli Pydantic** (`app/models.py`) e vanno inviati come **JSON** negli endpoint `POST` sotto `/api/v1/`.

Repository: https://github.com/ziriuz84/AsteroidAPI

## Requisiti

- Python 3.11 o superiore (`requires-python` in `pyproject.toml`)

## Installazione

Ambiente virtuale consigliato. Installazione in modalità editabile con dipendenze di sviluppo (incluso pytest):

```bash
pip install -e ".[dev]"
```

Equivalente, tramite `requirements.txt` del repo (sempre installazione editabile con extra `dev`):

```bash
pip install -r requirements.txt
```

## Avvio locale

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Documentazione interattiva (OpenAPI): http://127.0.0.1:8000/docs  
- Alternativa minimale: eseguire `python testapi.py` con il server già in ascolto (richieste di esempio con `requests`).

## Contratto HTTP

Tutti gli endpoint sotto `/api/v1/` usano **POST** e un body **application/json** (non usare GET con body).

| Metodo | Path | Body (modello) |
|--------|------|----------------|
| POST | `/api/v1/target_list` | `ObjectTargetListPayload` |
| POST | `/api/v1/neocp_confirmation` | `NeocpConfirmationPayload` (`location` annidato) |
| POST | `/api/v1/twilight` | `ObserverCoordinates` |
| POST | `/api/v1/sun_moon` | `ObserverCoordinates` |
| POST | `/api/v1/object_ephemeris` | `ObjectEphemerisPayload` |

Risposta in caso di successo: `{"data": ...}`.

In caso di errori verso servizi esterni (MPC, 7timer dove applicabile), l’API può rispondere con **502** e un messaggio generico in `detail`; i dettagli tecnici sono in genere tracciati via logging lato applicazione.

### Esempi `curl`

NEOCP:

```bash
curl -sS -X POST "http://127.0.0.1:8000/api/v1/neocp_confirmation" \
  -H "Content-Type: application/json" \
  -d '{"location":{"latitude":44,"longitude":9,"altitude":0},"min_score":0,"max_magnitude":30,"height":0}'
```

Target list (form MPC whatsup; il token `authenticity_token` in `ObjectTargetListPayload` va aggiornato se MPC rifiuta la richiesta):

```bash
curl -sS -X POST "http://127.0.0.1:8000/api/v1/target_list" \
  -H "Content-Type: application/json" \
  -d '{"latitude":9,"longitude":44,"year":2023,"month":5,"day":23,"hour":21,"minute":30,"max_objects":50,"object_type":"cmt"}'
```

## Test

```bash
pytest
```

È configurata anche una **GitHub Action** (`.github/workflows/ci.yml`) che su push e pull request installa il pacchetto con le extra `dev` ed esegue `pytest` su Python 3.11 e 3.12, e in parallelo verifica la build della documentazione Sphinx.

## Documentazione Sphinx (HTML)

Sorgenti in `docs/` (reStructuredText). Tema [Furo](https://pradyunsg.me/furo/). Dipendenze extra `docs` nel `pyproject.toml`.

```bash
pip install -e ".[docs]"
sphinx-build -b html docs docs/_build
```

Apri `docs/_build/index.html` nel browser. In alternativa, dalla cartella `docs`: `make html` (richiede `make`).

## Packaging e layout

- Metadati e dipendenze: `pyproject.toml` (nome distribuzione PyPI-style: **asteroidapi**).
- Codice applicativo: pacchetto `app/` (ad es. `app/main.py`, `app/models.py`, `app/libraries/scheduling.py`).
- Licenza: GPL-3.0-or-later (vedi intestazione del progetto in `pyproject.toml`).

## Note

- La funzione `weather()` in `app/libraries/scheduling.py` (previsione 7timer) **non** è esposta come route HTTP; resta utilizzabile da script o da integrazioni future.
- Lo scraper della pagina MPC dipende dalla struttura HTML: se MPC cambia il layout, potrebbe essere necessario aggiornare il parser.
