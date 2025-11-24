import streamlit as st
import pandas as pd
import requests
from datetime import datetime

# ---------------- CONFIG DE BASE ----------------

st.set_page_config(
    page_title="RedDrop – Plateforme médecins (API)",
    page_icon="🩸",
    layout="wide",
)

BASE_URL = "http://localhost:8000"  # API FastAPI

# ---------------- ÉTAT GLOBAL ----------------

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user_email = None

if "current_page" not in st.session_state:
    st.session_state.current_page = "Tableau de bord"

if "selected_patient_id" not in st.session_state:
    st.session_state.selected_patient_id = None

# messages = liste de dicts {recipient, sender, content, timestamp}
if "messages" not in st.session_state:
    st.session_state.messages = []

VALID_USERS = {
    "medecin@reddrop.com": "test123",
    "gyneco@clinique.fr": "secret",
}

# ---------------- APPELS API ----------------

@st.cache_data
def api_get(path: str):
    resp = requests.get(f"{BASE_URL}{path}")
    resp.raise_for_status()
    return resp.json()


def api_post(path: str, payload: dict):
    resp = requests.post(f"{BASE_URL}{path}", json=payload)
    if resp.status_code >= 400:
        try:
            detail = resp.json().get("detail", "")
        except Exception:
            detail = ""
        raise RuntimeError(f"Erreur API ({resp.status_code}) : {detail}")
    return resp.json()


@st.cache_data
def load_patients_df() -> pd.DataFrame:
    data = api_get("/patients")
    return pd.DataFrame(data)


@st.cache_data
def load_recent_sequencings_df() -> pd.DataFrame:
    data = api_get("/sequencings/recent")
    return pd.DataFrame(data)


def get_ia_results_for_patient(patient_id: str):
    resp = requests.get(f"{BASE_URL}/patients/{patient_id}/ia-latest")
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


def get_dashboard_summary():
    return api_get("/dashboard/summary")


def get_patient_sequencings(patient_id: str) -> pd.DataFrame:
    data = api_get(f"/patients/{patient_id}/sequencings")
    return pd.DataFrame(data)


# ---------------- VUE LOGIN ----------------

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

    st.caption("Authentification de démo. L’API n’est pas encore sécurisée (à faire plus tard).")


# ---------------- VUE TABLEAU DE BORD ----------------

def view_dashboard():
    st.title("📊 Tableau de bord clinique")

    st.write(f"Bienvenue sur RedDrop, **Dr {st.session_state.user_email}**.")
    st.caption("Vue d’ensemble de l’activité, basée sur l’API RedDrop.")

    summary = get_dashboard_summary()

    # Ligne d’indicateurs clés
    st.markdown("#### Indicateurs clés")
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

    # Deux colonnes : activité récente / infos & support
    col_left, col_right = st.columns([2, 1])

    # Activité récente
    with col_left:
        st.subheader("🧪 Activité récente")
        recent = load_recent_sequencings_df()
        if not recent.empty:
            recent_display = recent.rename(columns={
                "patient_id": "ID patiente",
                "nom": "Nom",
                "date_sequencage": "Date séquençage",
                "statut_ia": "Statut IA",
                "pathologie_suspectee": "Pathologie suspectée",
            })
            st.dataframe(recent_display, use_container_width=True, hide_index=True)
        else:
            st.info("Aucune analyse récente.")
        st.caption("Derniers séquençages analysés par le modèle IA.")

    # Alertes & contacts
    with col_right:
        st.subheader("🚨 Alertes IA prioritaires")
        if summary["nb_alertes"] > 0:
            st.write(
                "Des patientes présentent un **profil à risque élevé** selon l’IA. "
                "Consultez la page *Patientes* pour détailler chaque dossier."
            )
        else:
            st.write("Aucune alerte IA à haut risque pour le moment.")

        st.markdown("---")
        st.subheader("📞 Contacts rapides")
        st.write("Pour toute question sur :")
        st.markdown("- un **résultat de séquençage** → contactez le **labo partenaire**")
        st.markdown("- une **anomalie technique** → contactez le **technicien RedDrop Lab**")
        st.markdown("- l’**usage clinique de la plateforme** → contactez le **support clinique**")

        st.info("Utilisez la page *Messagerie* pour envoyer un message structuré.")


# ---------------- VUE PATIENTES & DOSSIER ----------------

def show_patient_dossier(patient_id: str):
    patients = load_patients_df()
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
        st.write("Historique des séquençages pour cette patiente (via API).")
        seq_pat = get_patient_sequencings(patient_id)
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
            ]].copy()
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
            st.write(f"Dernier examen du : **{ia['date']}**")
            st.write(f"Statut IA : **{ia['statut_ia']}**")
            st.write(f"Pathologie suspectée : **{ia['pathologie_suspectee']}**")

            col1, col2 = st.columns(2)
            with col1:
                st.metric("Probabilité endométriose", f"{ia['endometriose_prob']*100:.0f}%")
                st.metric("Probabilité SOPK", f"{ia['sopk_prob']*100:.0f}%")
            with col2:
                st.metric("Probabilité adénomyose", f"{ia['adenomyose_prob']*100:.0f}%")
                st.metric("Confiance du modèle", f"{ia['confiance']*100:.0f}%")

    with tab3:
        st.write(
            "Ici tu pourras, plus tard, afficher l’historique clinique "
            "(consultations, imagerie, traitements…)."
        )


def view_patients():
    st.title("👩‍⚕️ Patientes")

    # -------- Vue d’ensemble --------
    patients = load_patients_df()

    st.subheader("Vue d’ensemble")
    st.write("Données chargées depuis l’API `/patients`.")

    display = patients.rename(columns={
        "patient_id": "ID patiente",
        "nom": "Nom",
        "age": "Âge",
        "centre": "Centre",
        "statut_global": "Statut global",
    })
    st.dataframe(display, use_container_width=True, hide_index=True)

    st.markdown("---")

    # -------- Formulaire : ajouter une nouvelle patiente --------
    st.subheader("➕ Ajouter une nouvelle patiente")

    with st.form("add_patient_form"):
        col1, col2 = st.columns(2)

        with col1:
            new_id = st.text_input("ID patiente", placeholder="ex : P006")
            new_nom = st.text_input("Nom", placeholder="Nom de famille")
            new_age = st.number_input("Âge", min_value=0, max_value=120, step=1)

        with col2:
            new_centre = st.text_input("Centre", placeholder="ex : Clinique A")
            new_statut = st.selectbox(
                "Statut global",
                ["Suivi", "En attente", "Clos"],
                index=0,
            )

        submitted = st.form_submit_button("Enregistrer la patiente")

        if submitted:
            if not new_id or not new_nom:
                st.error("ID patiente et Nom sont obligatoires.")
            else:
                payload = {
                    "patient_id": new_id,
                    "nom": new_nom,
                    "age": int(new_age),
                    "centre": new_centre or "",
                    "statut_global": new_statut,
                }
                try:
                    api_post("/patients", payload)
                    load_patients_df.clear()  # on invalide le cache
                    st.success(f"Patiente {new_id} ajoutée avec succès.")
                except Exception as e:
                    st.error(str(e))

    st.markdown("---")

    # -------- Dossier clinique --------
    st.subheader("📁 Dossier clinique")

    patients = load_patients_df()
    ids = patients["patient_id"].tolist()

    if not ids:
        st.info("Aucune patiente dans la base pour le moment.")
        return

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


# ---------------- VUE MESSAGERIE ----------------

def view_messages():
    st.title("💬 Messagerie sécurisée")

    st.write(
        "Espace d’échange entre le médecin et les parties prenantes RedDrop : "
        "**laboratoires partenaires**, **techniciens RedDrop Lab**, **support clinique**."
    )

    # Choix du destinataire (type de compte)
    recipients = [
        "Laboratoire partenaire",
        "Technicien RedDrop Lab",
        "Support clinique RedDrop",
    ]
    selected_recipient = st.selectbox(
        "Destinataire",
        options=recipients,
        index=0,
    )

    # Zone d'historique
    st.markdown("#### Historique de la conversation")

    # Filtrer les messages pour ce destinataire uniquement
    conv_messages = [
        m for m in st.session_state.messages
        if m["recipient"] == selected_recipient
    ]

    if not conv_messages:
        st.info("Aucun message pour le moment avec ce destinataire.")
    else:
        for msg in conv_messages:
            align = "👉" if msg["sender"] == "medecin" else "⬅️"
            st.markdown(
                f"{align} **{msg['sender']}** · _{msg['timestamp']}_  \n"
                f"{msg['content']}"
            )

    st.markdown("---")

    # Zone de rédaction
    st.markdown("#### Nouveau message")

    with st.form("message_form"):
        message_text = st.text_area(
            "Votre message",
            placeholder="Ex : Demande de précision sur un résultat, question technique sur un séquençage…",
            height=120,
        )
        urgent = st.checkbox("Marquer comme urgent pour ce destinataire")
        submitted = st.form_submit_button("Envoyer")

        if submitted:
            if not message_text.strip():
                st.error("Merci de saisir un message avant d’envoyer.")
            else:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
                content = message_text.strip()
                if urgent:
                    content = "🔴 [URGENT] " + content

                st.session_state.messages.append({
                    "recipient": selected_recipient,
                    "sender": "medecin",
                    "content": content,
                    "timestamp": timestamp,
                })
                st.success("Message envoyé (stocké côté interface pour la démo).")
                # Forcer le rerun pour voir le message apparaître dans l’historique
                st.experimental_rerun()

    st.caption(
        "Pour la démo, les messages sont stockés localement dans la session Streamlit. "
        "En production, ils seraient envoyés à l’API et stockés dans la base de données."
    )


# ---------------- LOGIQUE PRINCIPALE ----------------

def main():
    if not st.session_state.logged_in:
        view_login()
        return

    # Sidebar navigation
    with st.sidebar:
        st.title("RedDrop")
        st.caption("Plateforme médecins (API)")

        pages = ("Tableau de bord", "Patientes", "Messagerie")
        page = st.radio(
            "Navigation",
            pages,
            index=pages.index(st.session_state.current_page),
        )
        st.session_state.current_page = page

        st.markdown("---")
        st.write(f"Connecté : **{st.session_state.user_email}**")
        if st.button("Se déconnecter"):
            st.session_state.logged_in = False
            st.session_state.user_email = None
            st.rerun()

    # Routing
    if st.session_state.current_page == "Tableau de bord":
        view_dashboard()
    elif st.session_state.current_page == "Patientes":
        view_patients()
    elif st.session_state.current_page == "Messagerie":
        view_messages()


if __name__ == "__main__":
    main()
