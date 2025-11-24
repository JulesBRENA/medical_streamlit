from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
from pathlib import Path

app = FastAPI(title="RedDrop API")


# ---------- Modèles Pydantic ----------

class PatientCreate(BaseModel):
    patient_id: str
    nom: str
    age: int
    centre: str
    statut_global: str


# ---------- CORS ----------

# Pour que Streamlit (port 8501) puisse appeler l'API (port 8000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # en prod, tu restreins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Accès aux données (CSV pour l'instant) ----------

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR.parent / "data"
PATIENTS_PATH = DATA_DIR / "patients.csv"
SEQUENCINGS_PATH = DATA_DIR / "sequencings.csv"


def load_patients_df() -> pd.DataFrame:
    return pd.read_csv(PATIENTS_PATH)


def load_sequencings_df() -> pd.DataFrame:
    return pd.read_csv(SEQUENCINGS_PATH, parse_dates=["date_sequencage"])


# ---------- Endpoints patients ----------

@app.get("/patients")
def get_patients():
    """Retourne la liste de toutes les patientes."""
    df = load_patients_df()
    return df.to_dict(orient="records")


@app.post("/patients", status_code=201)
def create_patient(patient: PatientCreate):
    """
    Ajoute une nouvelle patiente.
    Pour l'instant : écrit dans le CSV.
    Plus tard : on remplacera par un INSERT en base PostgreSQL.
    """
    df = load_patients_df()

    # Vérifier si l'ID existe déjà
    if (df["patient_id"] == patient.patient_id).any():
        raise HTTPException(status_code=400, detail="Cet ID de patiente existe déjà.")

    # Construire une nouvelle ligne
    new_row = {
        "patient_id": patient.patient_id,
        "nom": patient.nom,
        "age": patient.age,
        "centre": patient.centre,
        "statut_global": patient.statut_global,
    }

    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)

    # Réécriture du CSV (ok pour la démo / petit volume)
    df.to_csv(PATIENTS_PATH, index=False)

    return new_row


@app.get("/patients/{patient_id}")
def get_patient(patient_id: str):
    """Retourne les infos d'une patiente par son ID."""
    df = load_patients_df()
    row = df[df["patient_id"] == patient_id]
    if row.empty:
        raise HTTPException(status_code=404, detail="Patiente introuvable")
    return row.iloc[0].to_dict()


@app.get("/patients/{patient_id}/sequencings")
def get_patient_sequencings(patient_id: str):
    """Retourne l'historique des séquençages d'une patiente."""
    seq = load_sequencings_df()
    rows = seq[seq["patient_id"] == patient_id].sort_values("date_sequencage")
    return rows.to_dict(orient="records")


@app.get("/patients/{patient_id}/ia-latest")
def get_patient_ia_latest(patient_id: str):
    """
    Retourne le dernier résultat IA pour une patiente donnée
    (dernier séquençage chronologique).
    """
    seq = load_sequencings_df()
    rows = seq[seq["patient_id"] == patient_id].sort_values("date_sequencage")
    if rows.empty:
        raise HTTPException(status_code=404, detail="Aucun séquençage pour cette patiente")
    last = rows.iloc[-1]
    return {
        "date": str(last["date_sequencage"].date()),
        "statut_ia": last["statut_ia"],
        "pathologie_suspectee": last["pathologie_suspectee"],
        "endometriose_prob": float(last["endometriose_prob"]),
        "sopk_prob": float(last["sopk_prob"]),
        "adenomyose_prob": float(last["adenomyose_prob"]),
        "confiance": float(last["confiance"]),
    }


# ---------- Endpoints séquençages / dashboard ----------

@app.get("/sequencings/recent")
def get_recent_sequencings(limit: int = 10):
    """Retourne les N derniers séquençages (toutes patientes)."""
    seq = load_sequencings_df()
    patients = load_patients_df()

    recent = seq.sort_values("date_sequencage", ascending=False).head(limit)
    recent = recent.merge(patients[["patient_id", "nom"]], on="patient_id", how="left")

    cols = [
        "patient_id",
        "nom",
        "date_sequencage",
        "statut_ia",
        "pathologie_suspectee",
    ]
    recent = recent[cols]
    recent["date_sequencage"] = recent["date_sequencage"].dt.strftime("%Y-%m-%d")
    return recent.to_dict(orient="records")


@app.get("/dashboard/summary")
def get_dashboard_summary():
    """Stats globales pour le tableau de bord."""
    patients = load_patients_df()
    seq = load_sequencings_df()

    nb_patients = patients["patient_id"].nunique()
    nb_seq = len(seq)
    nb_alertes = (seq["statut_ia"] == "Risque élevé").sum()
    last_date = seq["date_sequencage"].max() if not seq.empty else None

    return {
        "nb_patients": int(nb_patients),
        "nb_sequencages": int(nb_seq),
        "nb_alertes": int(nb_alertes),
        "dernier_sequencage": str(last_date.date()) if last_date is not None else None,
    }
