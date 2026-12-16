"""
Eternal Hunt: AI Agent Powered Game — Gradio Web App
"""

import os

import gradio as gr
import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response

from game.config import APP_DESC, APP_NAME, APP_URL, APP_VERSION, EXAMPLE_COMMANDS
from game.content import NARRATOR_INTRO
from game.llm import config_problem
from game.router import ROUTER
from game.ui_shared import (
    GRADIO_CSS,
    TIP_TEXT,
    build_gradio_theme,
    card_html,
    footer_html,
    header_html,
    status_markdown,
)

PLACEHOLDER = "Type your action..."


def _messages(state):
    return [{"role": "assistant", "content": NARRATOR_INTRO}, *state.history]


def _box(state, text=""):
    """The action box, closed once the story has ended."""
    if state.ending:
        return gr.update(value="", interactive=False, placeholder="The end. Start a new game?")
    return gr.update(value=text, interactive=True, placeholder=PLACEHOLDER)


def open_game(game_id):
    """Resume the game this browser was playing, or start one."""
    game_id, state = ROUTER.open(game_id)
    return game_id, _box(state), _messages(state), status_markdown(state)


def new_game():
    return open_game(None)


def play(message, game_id):
    """Show the action at once, the scene when it is written, then what it changed."""
    game_id, state = ROUTER.open(game_id)
    shown = [*_messages(state), {"role": "user", "content": message}]
    yield game_id, "", [*shown, {"role": "assistant", "content": "…"}], gr.skip()

    for turn in ROUTER.play(game_id, message):
        if turn.problem:
            # The turn didn't happen: give the player their text back
            failed = [*shown, {"role": "assistant", "content": turn.problem}]
            yield game_id, _box(state, message), failed, status_markdown(state)
            return
        # Leave the box alone from here on: the player may already be typing their next move
        scene = [*shown, {"role": "assistant", "content": turn.scene}]
        yield game_id, gr.skip(), scene, f"⏳ *The world reacts…*\n\n{status_markdown(state)}"
    box = _box(state) if state.ending else gr.skip()
    yield game_id, box, _messages(state), status_markdown(state)


def build_app():
    with gr.Blocks(title=APP_NAME, analytics_enabled=False) as blocks:
        # Kept in the browser, so a refresh or a server restart resumes the same game.
        # The id only names a save file; a fixed secret keeps it readable after a restart.
        game_id = gr.BrowserState(None, storage_key="eternal-hunt-game", secret="eternal-hunt")

        gr.HTML(header_html(APP_NAME, APP_VERSION))
        gr.HTML(card_html(APP_DESC, TIP_TEXT))
        problem = config_problem()
        if problem:
            gr.Markdown(f"⚠️ {problem}")

        with gr.Row():
            with gr.Column(scale=3):
                chatbot = gr.Chatbot(show_label=False, height=520)
                box = gr.Textbox(placeholder=PLACEHOLDER, show_label=False, autofocus=True)
                with gr.Row():
                    examples = [gr.Button(text, size="sm") for text in EXAMPLE_COMMANDS]
            with gr.Column(scale=1, min_width=220):
                status = gr.Markdown()
                restart = gr.Button("New game", size="sm")

        outputs = [game_id, box, chatbot, status]
        box.submit(play, [box, game_id], outputs, concurrency_limit=5)
        for button in examples:
            button.click(play, [button, game_id], outputs, concurrency_limit=5)
        restart.click(new_game, None, outputs)
        blocks.load(open_game, game_id, outputs)

        gr.HTML(footer_html(APP_NAME))

    return blocks


app = FastAPI()


# ----- FastAPI routes -----
@app.get("/manifest.json")
def manifest():
    data = {
        "name": APP_NAME,
        "short_name": "Outlive",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": "#4f46e5",
        "icons": [],
        "scope": "/",
        "id": APP_URL.rstrip("/") + "/",
    }
    return JSONResponse(data)


@app.get("/robots.txt")
def robots():
    return PlainTextResponse(
        f"User-agent: *\nAllow: /\nSitemap: {APP_URL.rstrip('/')}/sitemap.xml\n"
    )


@app.get("/sitemap.xml")
def sitemap():
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>{APP_URL.rstrip("/")}/</loc></url>
</urlset>"""
    return Response(content=xml, media_type="application/xml")


if os.path.exists("favicon.ico"):

    @app.get("/favicon.ico")
    def favicon():
        return FileResponse("favicon.ico", media_type="image/x-icon")


# Mounted last, so the routes above win over Gradio's own
app = gr.mount_gradio_app(app, build_app(), path="/", theme=build_gradio_theme(), css=GRADIO_CSS)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "7860")))
