#!/usr/bin/env python3
"""Faux LLM pour les tests : lit le prompt sur stdin, note 9 tout épisode
dont le titre contient « agents », 2 les autres."""
import json, re, sys
prompt = sys.stdin.read()
notes = []
for n, titre in re.findall(r"^### (\d+) — \[[^\]]*\] (.*)$", prompt, re.M):
    score = 9 if "agents" in titre.lower() else 2
    notes.append({"n": int(n), "score": score, "raison": "test"})
print("Voici :\n" + json.dumps(notes))
