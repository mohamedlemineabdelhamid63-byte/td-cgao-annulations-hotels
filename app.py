"""Tableau de bord du projet d'annulation de deux hôtels."""

import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Annulations hôtelières", layout="wide")


@st.cache_data
def charger_resultats(fichier, version):
    return json.loads(fichier.read_text(encoding="utf-8"))


def nombre(valeur, decimales=0):
    return f"{valeur:,.{decimales}f}".replace(",", "\u202f").replace(".", ",")


def pourcentage(valeur):
    return "—" if valeur is None else f"{nombre(100 * valeur, 1)} %"


fichier_resultats = Path(__file__).with_name("resultats_hotels.json")
resultats = charger_resultats(fichier_resultats, fichier_resultats.stat().st_mtime_ns)
hotels = resultats["hotels"]
seuil_validation = resultats["seuil_retenu"]
seuil_defaut = 36

st.title("Annulations hôtelières")
hotel = st.sidebar.selectbox("Hôtel", ["Ensemble", "Algarve", "Lisbonne"])
donnees = hotels[hotel]
historique = donnees["indicateurs"]

st.header("Indicateurs historiques")
st.caption(
    f"{hotel} · Juillet 2015 à août 2017 · "
    f"{nombre(historique['reservations'])} réservations après nettoyage"
)
indicateurs = [
    ("Taux d’annulation", pourcentage(historique["taux_annulation"])),
    ("CA réalisé estimé", f"{nombre(historique['ca_realise'], 2)} €"),
    ("Nuits vendues", nombre(historique["nuits_vendues"])),
    ("Prix moyen par nuit", f"{nombre(historique['prix_moyen_nuit'], 2)} €"),
    ("CA annulé estimé", f"{nombre(historique['ca_annule'], 2)} €"),
]
for colonne, (titre, valeur) in zip(st.columns(len(indicateurs)), indicateurs):
    colonne.metric(titre, valeur)

st.subheader("CA réalisé par mois d’arrivée")
mensuel = pd.Series(donnees["mensuel"], name="CA réalisé (€)").sort_index()
mensuel.index = pd.to_datetime(mensuel.index, format="%Y-%m")
st.line_chart(mensuel, x_label="Mois d’arrivée", y_label="CA réalisé (€)")

st.subheader("Taux d’annulation selon le délai de réservation")
st.caption("Le délai correspond au nombre de jours entre la réservation et l’arrivée prévue.")
par_delai = pd.DataFrame(donnees["par_delai"])
graphique_delai = alt.Chart(par_delai).mark_bar(color="#267889").encode(
    x=alt.X("delai:N", title="Délai de réservation", sort=par_delai["delai"].tolist()),
    y=alt.Y("taux_annulation:Q", title="Taux d’annulation",
            axis=alt.Axis(format=".0%"), scale=alt.Scale(domain=[0, 1])),
    tooltip=[
        alt.Tooltip("delai:N", title="Délai"),
        alt.Tooltip("taux_annulation:Q", title="Taux d’annulation", format=".1%"),
        alt.Tooltip("annulations:Q", title="Annulations", format=",d"),
        alt.Tooltip("reservations:Q", title="Réservations", format=",d"),
    ],
)
st.altair_chart(graphique_delai, width="stretch")

st.header("Simulation des relances")
st.caption(
    f"{nombre(donnees['reservations_test'])} réservations du test 2017. "
    f"Le seuil affiché au départ ({seuil_defaut} %) correspond à une simulation sur 2017 "
    "pour les deux hôtels réunis. Il donne 61,5 % de rappel et 52,4 % de précision. "
    f"Le seuil choisi sur la validation de fin 2016 est de {seuil_validation} %."
)
st.session_state.setdefault("seuil_simulation", seuil_defaut)
if st.button("Passer au seuil de 30 %"):
    st.session_state["seuil_simulation"] = 30
seuil = st.slider("Seuil de déclenchement", 0, 100, format="%d %%", key="seuil_simulation")
choisi = donnees["seuils"][seuil]
repere = donnees["seuils"][30]

mesures = [
    ("Alertes", "alertes"),
    ("Fausses alertes", "fausses_alertes"),
    ("Annulations manquées", "annulations_manquees"),
    ("Précision", "precision"),
    ("Rappel", "rappel"),
]
comparaison = {}
for titre, cle in mesures:
    formater = pourcentage if cle in ("precision", "rappel") else nombre
    comparaison[titre] = [formater(choisi[cle]), formater(repere[cle])]
tableau = pd.DataFrame(
    comparaison, index=[f"Seuil sélectionné · {seuil} %", "Repère · 30 %"]
)
st.table(tableau)

courbe = pd.DataFrame(donnees["seuils"]).set_index("seuil")["alertes"]
st.subheader("Nombre d’alertes selon le seuil")
st.line_chart(courbe.rename("Alertes"), x_label="Seuil (%)", y_label="Alertes")
st.caption(
    "Une fausse alerte concerne un séjour effectué. Une annulation manquée "
    "n’aurait pas déclenché de relance. Les scores servent à simuler une relance client."
)

st.caption(
    "Source des résultats · reservations_hotels.csv, d’après Antonio, de Almeida et Nunes, "
    "Hotel booking demand datasets, Data in Brief (2019), CC BY 4.0. "
    "Les indicateurs et les comptes par seuil proviennent du notebook du projet."
)
