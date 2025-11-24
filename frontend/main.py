import streamlit as st
import pandas as pd
import requests

BASE_URL = "http://localhost:8000"

# ---------------- CONFIG DE BASE ----------------

st.set_page_config(
    page_title="RedDrop – Plateforme médecins",
    page_icon="🩸",
    layout="wide",
)

# ---------------- ÉTAT GLOBAL ----------------

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user_email = None

if "current_page" not in st.session_state:
    st.session_state.current_page = "Tableau de bord"

if "selected_patient_id" not in st.session_state:
    st.session_state.selected_patient_id = None

# Utilisateurs de démo
VALID_USERS = {
    "medecin@reddrop.com": "test123",
    "gyneco@clinique.fr": "secret",
}

DATA_PATIENTS = "data/patients.csv"
DATA_SEQUENCINGS = "data/sequencings.csv"


# ---------------- UTILITAIRES DONNÉES ----------------

@st.cache_data
@st.cache_data
def load_patients() -> pd.DataFrame:
    resp = requests.get(f"{BASE_URL}/patients")
    resp.raise_for_status()
    data = resp.json()
    return pd.DataFrame(data)


@st.cache_data
def load_sequencings() -> pd.DataFrame:
    resp = requests.get(f"{BASE_URL}/patients")  # on ne s'en sert plus directement ici
    # tu peux garder cette fonction ou l’enlever si tu n’en as plus besoin
    return pd.DataFrame([])


def get_ia_results_for_patient(patient_id: str) -> dict | None:
    resp = requests.get(f"{BASE_URL}/patients/{patient_id}/ia-latest")
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    data = resp.json()
    # conversion éventuelle de la date
    return data


    last = patient_rows.iloc[-1]
    return {
        "date": last["date_sequencage"],
        "statut_ia": last["statut_ia"],
        "pathologie_suspectee": last["pathologie_suspectee"],
        "endometriose_prob": float(last["endometriose_prob"]),
        "sopk_prob": float(last["sopk_prob"]),
        "adenomyose_prob": float(last["adenomyose_prob"]),
        "confiance": float(last["confiance"]),
    }


# ---------------- VUES ----------------

def view_login():
    st.title("🔐 Connexion médecin")
    st.write("Connectez-vous pour accéder à la plateforme RedDrop.")

    email = st.text_input("Email professionnel")
    password = st.text_input("Mot de passe", type="password")

    if st.button("Se connecter"):
        if email in VALID_USERS and VALID_USERS[email] == password:
            st.session_state.logged_in = True
            st.session_state.user_email = email
            st.rerun()
        else:
            st.error("Identifiants invalides. Exemple : medecin@reddrop.com / test123")

    st.caption("Authentification de démonstration. À remplacer par une auth sécurisée plus tard.")


def view_dashboard():
    st.title("📊 Tableau de bord clinique")

    st.write(f"Bienvenue sur RedDrop, **Dr {st.session_state.user_email}**.")
    st.caption("Vue d’ensemble de l’activité, basée sur l’API.")

    resp = requests.get(f"{BASE_URL}/dashboard/summary")
    resp.raise_for_status()
    summary = resp.json()

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Patientes suivies", summary["nb_patients"])
    with col2:
        st.metric("Séquençages enregistrés", summary["nb_sequencages"])
    with col3:
        st.metric("Alertes IA (haut risque)", summary["nb_alertes"])
    with col4:
        st.metric("Dernier séquençage", summary["dernier_sequencage"] or "N/A")

    st.markdown("---")

    # Activité récente = derniers séquençages
    st.subheader("🧪 Activité récente")

    recent = seq.sort_values("date_sequencage", ascending=False).head(10)
    if not recent.empty:
        recent_display = recent.merge(
            patients[["patient_id", "nom"]],
            on="patient_id",
            how="left",
        )[["patient_id", "nom", "date_sequencage", "statut_ia", "pathologie_suspectee"]]

        recent_display.rename(columns={
            "patient_id": "ID patiente",
            "nom": "Nom",
            "date_sequencage": "Date séquençage",
            "statut_ia": "Statut IA",
            "pathologie_suspectee": "Pathologie suspectée",
        }, inplace=True)

        st.dataframe(recent_display, use_container_width=True, hide_index=True)
    else:
        st.info("Aucun séquençage enregistré pour le moment.")

    st.markdown("---")

    # Répartition simple des statuts IA
    st.subheader("Répartition des statuts IA")
    if not seq.empty:
        st.write(seq["statut_ia"].value_counts())
    else:
        st.write("Pas encore de données.")


def show_patient_dossier(patient_id: str):
    patients = load_patients()
    seq = load_sequencings()

    pat = patients[patients["patient_id"] == patient_id]
    if pat.empty:
        st.error("Patiente inconnue.")
        return

    pat_row = pat.iloc[0]

    st.subheader(f"Dossier de la patiente {patient_id} – {pat_row['nom']}")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.write(f"**Âge :** {pat_row['age']} ans")
    with col2:
        st.write(f"**Centre :** {pat_row['centre']}")
    with col3:
        st.write(f"**Statut global :** {pat_row['statut_global']}")

    tab1, tab2, tab3 = st.tabs(["🧬 Séquençages", "🤖 IA (dernier examen)", "📜 Historique"])

    with tab1:
        st.write("Historique des séquençages pour cette patiente.")
        seq_pat = seq[seq["patient_id"] == patient_id].sort_values("date_sequencage", ascending=False)
        if seq_pat.empty:
            st.info("Aucun séquençage enregistré pour cette patiente.")
        else:
            display = seq_pat[[
                "date_sequencage",
                "statut_ia",
                "pathologie_suspectee",
                "endometriose_prob",
                "sopk_prob",
                "adenomyose_prob",
            ]]
            display.rename(columns={
                "date_sequencage": "Date",
                "statut_ia": "Statut IA",
                "pathologie_suspectee": "Pathologie suspectée",
                "endometriose_prob": "P(Endométriose)",
                "sopk_prob": "P(SOPK)",
                "adenomyose_prob": "P(Adénomyose)",
            }, inplace=True)
            st.dataframe(display, use_container_width=True, hide_index=True)

    with tab2:
        ia = get_ia_results_for_patient(patient_id)
        if ia is None:
            st.info("Pas encore de résultat IA pour cette patiente.")
        else:
            st.write(f"Dernier examen du : **{ia['date'].strftime('%Y-%m-%d')}**")
            st.write(f"Statut IA : **{ia['statut_ia']}**")
            st.write(f"Pathologie suspectée : **{ia['pathologie_suspectee']}**")

            col1, col2 = st.columns(2)
            with col1:
                st.metric("Probabilité endométriose", f"{ia['endometriose_prob']*100:.0f}%")
                st.metric("Probabilité SOPK", f"{ia['sopk_prob']*100:.0f}%")
            with col2:
                st.metric("Probabilité adénomyose", f"{ia['adenomyose_prob']*100:.0f}%")
                st.metric("Confiance du modèle", f"{ia['confiance']*100:.0f}%")

            st.info(ia["commentaire"])

    with tab3:
        st.write(
            "Ici tu pourras, plus tard, afficher l’historique clinique "
            "(consultations, imagerie, traitements…)."
        )


def view_patients():
    st.title("👩‍⚕️ Patientes")

    patients = load_patients()

    st.subheader("Vue d’ensemble")
    st.write(
        "Liste des patientes suivies via le séquençage de sang menstruel. "
        "Ces données viennent du fichier `data/patients.csv`."
    )

    st.dataframe(patients.rename(columns={
        "patient_id": "ID patiente",
        "nom": "Nom",
        "age": "Âge",
        "centre": "Centre",
        "statut_global": "Statut global",
    }), use_container_width=True, hide_index=True)

    st.markdown("---")

    st.subheader("📁 Dossier clinique")

    ids = patients["patient_id"].tolist()

    # index par défaut : dernière patiente sélectionnée, sinon première
    if st.session_state.selected_patient_id in ids:
        default_index = ids.index(st.session_state.selected_patient_id)
    else:
        default_index = 0

    selected_id = st.selectbox(
        "Sélectionnez une patiente :",
        options=ids,
        index=default_index,
    )
    st.session_state.selected_patient_id = selected_id

    show_patient_dossier(selected_id)


# ---------------- LOGIQUE PRINCIPALE ----------------

def main():
    # Pas connecté → on ne montre que le login
    if not st.session_state.logged_in:
        view_login()
        return

    # Sidebar de navigation
    with st.sidebar:
        st.title("RedDrop")
        st.caption("Plateforme médecins")

        page = st.radio(
            "Navigation",
            ("Tableau de bord", "Patientes"),
            index=("Tableau de bord", "Patientes").index(st.session_state.current_page),
        )
        st.session_state.current_page = page

        st.markdown("---")
        st.write(f"Connecté : **{st.session_state.user_email}**")
        if st.button("Se déconnecter"):
            st.session_state.logged_in = False
            st.session_state.user_email = None
            st.rerun()

    # Zone principale
    if st.session_state.current_page == "Tableau de bord":
        view_dashboard()
    elif st.session_state.current_page == "Patientes":
        view_patients()


if __name__ == "__main__":
    main()
