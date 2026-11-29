"""
Composant partagé de gestion du profil enfant dans la barre latérale (sidebar).
Synchronise automatiquement le profil actif (stocké en SQLite local) entre tous les modules
sans modifier la mise en page principale des pages.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import streamlit as st

from utils.database import (
    calculer_age_enfant,
    create_profile,
    delete_profile,
    list_profiles,
    update_profile,
)


def render_sidebar_profile_selector() -> dict[str, Any] | None:
    """
    Affiche le sélecteur et la gestion du profil enfant actif dans st.sidebar.
    Retourne le profil actif (avec age_info calculé) ou None s'il n'y en a pas.
    """
    profiles = list_profiles()

    with st.sidebar:
        st.divider()
        st.markdown("**👶 Profil enfant (suivi enregistré)**")

        active_profile: dict[str, Any] | None = None

        if profiles:
            id_to_profile = {p["id"]: p for p in profiles}
            profile_ids = [p["id"] for p in profiles]

            current_id = st.session_state.get("active_child_id")
            if current_id not in id_to_profile:
                current_id = profile_ids[0]
                st.session_state["active_child_id"] = current_id

            selected_id = st.selectbox(
                "Enfant suivi :",
                options=profile_ids,
                index=profile_ids.index(current_id),
                format_func=lambda pid: (
                    f"{id_to_profile[pid]['pseudonyme']} "
                    f"({'Garçon' if id_to_profile[pid]['sexe'] == 'garcon' else 'Fille'})"
                ),
                key="sidebar_profile_select",
            )
            st.session_state["active_child_id"] = selected_id
            active_profile = dict(id_to_profile[selected_id])
            try:
                active_profile["age_info"] = calculer_age_enfant(active_profile["date_naissance"])
                age_m = active_profile["age_info"]["mois"]
                age_j = active_profile["age_info"]["jours"]
                st.caption(f"Né(e) le {active_profile['date_naissance']} • {age_m} mois ({age_j} j)")
            except ValueError:
                active_profile["age_info"] = {"jours": 0, "semaines": 0, "mois": 0, "mois_decimal": 0.0}
        else:
            st.caption("Aucun profil enregistré. Créez un profil pour sauvegarder vaccins et mesures.")

        # Création d'un nouveau profil
        with st.expander("➕ Créer un profil enfant", expanded=False):
            new_name = st.text_input("Prénom ou pseudonyme :", key="sb_new_name")
            new_sexe = st.selectbox("Sexe :", ["Fille", "Garçon"], key="sb_new_sexe")
            new_dob = st.date_input(
                "Date de naissance :",
                value=date.today() - timedelta(days=90),
                max_value=date.today(),
                key="sb_new_dob",
            )
            if st.button("Enregistrer le profil", key="sb_create_btn", use_container_width=True):
                try:
                    new_id = create_profile(new_name, new_sexe, new_dob)
                    st.session_state["active_child_id"] = new_id
                    st.success("Profil enregistré.")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))

        # Modification / Suppression du profil actif
        if active_profile is not None:
            with st.expander("✏️ Modifier / Supprimer ce profil", expanded=False):
                edit_name = st.text_input(
                    "Prénom / pseudonyme :",
                    value=active_profile["pseudonyme"],
                    key=f"sb_edit_name_{active_profile['id']}",
                )
                edit_sexe_idx = 1 if active_profile["sexe"] == "garcon" else 0
                edit_sexe = st.selectbox(
                    "Sexe :",
                    ["Fille", "Garçon"],
                    index=edit_sexe_idx,
                    key=f"sb_edit_sexe_{active_profile['id']}",
                )
                edit_dob = st.date_input(
                    "Date de naissance :",
                    value=date.fromisoformat(active_profile["date_naissance"]),
                    max_value=date.today(),
                    key=f"sb_edit_dob_{active_profile['id']}",
                )
                if st.button("Mettre à jour", key=f"sb_update_btn_{active_profile['id']}", use_container_width=True):
                    try:
                        update_profile(active_profile["id"], edit_name, edit_sexe, edit_dob)
                        st.success("Profil mis à jour.")
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))

                confirm_del = st.checkbox(
                    "Confirmer la suppression définitive (profil + vaccins + mesures)",
                    key=f"sb_confirm_del_{active_profile['id']}",
                )
                if st.button(
                    "🗑️ Supprimer le profil",
                    disabled=not confirm_del,
                    key=f"sb_del_btn_{active_profile['id']}",
                    use_container_width=True,
                ):
                    delete_profile(active_profile["id"])
                    st.session_state.pop("active_child_id", None)
                    st.success("Profil supprimé.")
                    st.rerun()

    return active_profile
