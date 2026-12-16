"""
Story/world content, prompts, and text constants.
"""

GAME_STORY = r"""
**Setting:**
The near future. Technology is slightly advanced, but society still resembles today’s world.

**Player Character:**
- A citizen born with a rare genetic trait that grants an extremely extended lifespan (potentially up to 1000 years).
- Currently living a quiet, anonymous life in Queens, New York.
- They are unaware that their gene is highly sought after.

**Antagonist:**
- An aging billionaire, now in declining health.
- Obsessed with longevity, they have spent decades searching for someone with this rare gene.
- They have secretly deployed private agents to capture the player for experimentation or direct blood transfusion.

**Story Start:**
The player is awoken in the middle of the night. Strange noises come from outside. Agents have found them. The player must escape, survive, and find safety while uncovering the truth behind this conspiracy.

**Tone:**
Thriller. Suspenseful. High-stakes cat-and-mouse. Always keep the tension alive. Describe situations vividly. Responses should be immersive, cinematic, and detailed.

**Gameplay:**
- Respond to the player’s actions one step at a time.
- Offer vivid descriptions of the environment and consequences.
- Encourage creative problem-solving.
- Do not make decisions for the player — allow them to lead.

**Example Prompt-Response Flow:**
Player: "I look out the window."
AI: "You cautiously peek through the blinds. A black SUV idles outside. Two figures in suits approach your door, speaking into earpieces. They’re not here for a friendly visit."
"""

# How the story can end: a title and line for the player, and a brief for the final scene.
ENDINGS = {
    "captured": (
        "🩸 Captured",
        "They finally have you. The billionaire will live a little longer.",
        "The hunters hold the player down, restrain them and load them into a van. There is no way "
        "out. End on the player, already captured, realizing what comes next.",
    ),
    "collapsed": (
        "🩸 Collapsed",
        "Your body gave out before your nerve did. They found you where you fell.",
        "The player's injuries are too much. They collapse, and the hunters find them alive.",
    ),
    "exposed": (
        "📰 Exposed",
        "The whole world knows. No one can touch you without being seen.",
        "The player's evidence goes public. The billionaire's empire starts to fall in front of "
        "the cameras, and the hunt is called off.",
    ),
    "vanished": (
        "🌫️ Vanished",
        "The trail went cold. You have a thousand years and nobody knows your name.",
        "The player disappears into a new life. The hunters lose them for good. End on a quiet, "
        "uneasy peace.",
    ),
    "deal": (
        "🤝 The Deal",
        "You're safe, on their terms and yours. For now.",
        "The player uses what they know to strike a bargain with the billionaire. They are safe, "
        "but it costs them something. End on that cost.",
    ),
}

# The opening scene: what the player sees first. The narrator is told about it too, and
# GameState.new_game() sets up the matching location and inventory.
NARRATOR_INTRO = (
    "3:12 a.m. Queens. You wake to a car door closing softly, the way people close doors "
    "when they don't want to be heard. Somewhere below your apartment, a stair creaks. The "
    "phone in your hand vibrates once. An unknown number. You have ten seconds to decide."
)
