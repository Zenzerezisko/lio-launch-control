# Lio Launch Control Room

Procurement and launch-readiness demo built around the supplied Soony snapshot.

## Run locally

Requires Python 3.10 or later; the application and Soony client use the Python standard library.

```powershell
py -3.12 main.py serve
```

Open `http://127.0.0.1:8000`. To generate a fresh JSON risk report, run `py -3.12 main.py analyze`.

## Soony synchronization

The private Soony snapshot is intentionally not stored in this repository. Put the files under `Data/live/` or configure a local `.env` from `.env.example`, then run:

```powershell
Copy-Item .env.example .env
# Edit .env and set your Soony API URL and team token.
py -3.12 main.py sync
```

Never commit `.env` or the `Data/` directory. Generated decisions and audit records under `reports/` are local and ignored by Git.

## Public demo

`public-demo/` is a static, synthetic-data-only showcase. It has no connection to the Soony API and records demo decisions only in the current browser session.
