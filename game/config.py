"""
Shared configuration for the game UIs.

Importing this module loads the local env files, so settings are in place before
anything else reads them. Variables already set in the environment win.
"""

import os

from dotenv import load_dotenv

API_KEY_PATH = "./resources/openaiApiKey.env"

load_dotenv(".env")
load_dotenv(API_KEY_PATH)

# App configuration
APP_NAME = "Eternal Hunt: AI Agent Powered Game"
APP_DESC = "You possess a rare gene for extreme longevity. Someone powerful wants it. Run, hide, and find a way out before they corner you. Powered by OpenAI Agents."
APP_VERSION = "0.4.0"
APP_URL = os.getenv("APP_URL", "http://127.0.0.1:7860")

# Example commands
EXAMPLE_COMMANDS = ["Look around", "Check phone", "Open the door", "Run outside"]

# How much of the story is sent to the model each turn. The full story is always
# saved; these limits keep long games inside a local model's context window.
HISTORY_TURNS = 6
LOG_ENTRIES = 12
