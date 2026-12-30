"""How much of the 2048 tokens does choosing a function use today? python -m experiments.exp19_images.room"""
from sova.planner import Planner

planner = Planner(["Documents", "Downloads", "Pictures"])
planner.apps = ["Notepad", "Calculator", "Clock"]
for text in ("where is the ferry timetable", "what does the error message on my screen say", "what colour is the car in the holiday photo"):
    print(text, "|", planner.decide([{"role": "user", "content": text}]), planner.last["prompt"], "tokens of 2048")
