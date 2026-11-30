"""Collecteurs des plateformes autres que X (phase 2) : Bluesky, Telegram, Tumblr.
Tous écrivent du JSONL brut (champ "platform") lu par moitrack/normalize.py, et passent par le limiteur de
débit commun (moitrack/collectors/base.py) : on reste nettement sous les limites officielles."""
