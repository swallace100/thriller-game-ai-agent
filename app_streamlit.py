"""
Eternal Hunt: AI Agent Powered Game — Streamlit Web App
"""

import streamlit as st

from game.config import APP_DESC, APP_NAME, APP_VERSION, EXAMPLE_COMMANDS
from game.content import NARRATOR_INTRO
from game.llm import config_problem
from game.router import ROUTER
from game.ui_shared import (
    STREAMLIT_CSS,
    TIP_TEXT,
    card_html,
    footer_html,
    header_html,
    status_markdown,
)


def open_game(game_id=None):
    """Resume or start a game. Its id lives in the URL, so a refresh keeps it."""
    game_id, state = ROUTER.open(game_id)
    if st.query_params.get("game") != game_id:
        st.query_params["game"] = game_id
    return game_id, state


def sidebar(state):
    with st.sidebar:
        st.markdown(f"### {APP_NAME}")
        st.caption(f"v{APP_VERSION}")
        st.markdown(status_markdown(state))

        if st.button("New game", width="stretch"):
            st.session_state.pop("problem", None)
            open_game()
            st.rerun()

        st.markdown("---")
        st.markdown("##### Examples")
        cols = st.columns(2)
        for i, example in enumerate(EXAMPLE_COMMANDS):
            if cols[i % 2].button(example, key=f"ex_{i}", width="stretch"):
                st.session_state["pending"] = example


def main():
    st.set_page_config(page_title=APP_NAME, page_icon="🎭", layout="centered")
    st.markdown(f"<style>{STREAMLIT_CSS}</style>", unsafe_allow_html=True)

    game_id, state = open_game(st.query_params.get("game"))
    sidebar(state)

    st.markdown(header_html(APP_NAME, APP_VERSION), unsafe_allow_html=True)
    st.markdown(card_html(APP_DESC, TIP_TEXT), unsafe_allow_html=True)
    problem = config_problem()
    if problem:
        st.warning(f"⚠️ {problem}")

    for message in [{"role": "assistant", "content": NARRATOR_INTRO}, *state.history]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    placeholder = "The end. Start a new game?" if state.ending else "Type your action..."
    typed = st.chat_input(placeholder, disabled=bool(state.ending))
    action = typed or st.session_state.pop("pending", None)
    if action:
        with st.chat_message("user"):
            st.markdown(action)
        with st.chat_message("assistant"):
            turns = ROUTER.play(game_id, action)
            with st.spinner("…"):
                turn = next(turns)
            st.markdown(turn.scene)
            with st.spinner("The world reacts…"):
                for turn in turns:
                    pass
        st.session_state["problem"] = turn.problem
        st.rerun()  # redraw with the new history and status

    if st.session_state.get("problem"):
        st.error(st.session_state["problem"])

    st.markdown(footer_html(APP_NAME), unsafe_allow_html=True)


if __name__ == "__main__":
    main()
