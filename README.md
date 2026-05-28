# MIS Automation

Professional financial dashboard system.

## Streamlit App

Run locally:

```powershell
python -m streamlit run streamlit_app.py --server.port 8502
```

Open:

```text
http://localhost:8502
```

Upload:

- `PandL.xlsx`
- `TrialBal.xlsx`

## Deploy To Streamlit Community Cloud

1. Push this project to GitHub.
2. Go to:

```text
https://share.streamlit.io/
```

3. Click **New app**.
4. Select your GitHub repo.
5. Set main file path:

```text
streamlit_app.py
```

6. Deploy.

Streamlit will use `requirements.txt` automatically.

## Current Web App

The frontend has sidebar pages for:

- MIS Dashboard
- Balance Sheet
- Cash Flow
- Reports
- Analysis

It supports upload for:

- `PandL.xlsx`
- `TrialBal.xlsx`

The React app sends uploaded files to the Python backend API. The frontend is UI only; calculations are handled by the backend.

## Run Backend

```powershell
pip install -r requirements.txt
python -m uvicorn backend_api:app --reload --host 127.0.0.1 --port 8000
```

Backend endpoint:

```text
http://localhost:8000/api/upload
```

## Run Frontend

Install Node.js LTS from:

```text
https://nodejs.org/
```

Then open a second PowerShell window:

```powershell
npm install
npm run dev
```

Open:

```text
http://localhost:5173
```

## Legacy Engine

`generate_mis.py` contains the earlier XML parser and ledger mapping engine. It remains available for future XML automation and mapping workflows.
