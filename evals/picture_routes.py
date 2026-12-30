"""Does the local model choose the picture functions when it should, and only then? For tuning: python -m evals.picture_routes. Nothing is run or looked at."""
from sova.planner import Planner
from sova.safety import ToolError

SCREEN, PICTURE, OTHER = "screen", "picture", "other"
CASES = [
    (SCREEN, "what does this error mean"), (SCREEN, "what's on my screen"), (SCREEN, "read me the message in front of me"), (SCREEN, "which tab is selected in this window"), (SCREEN, "is the wifi switched on in the settings I have open"),
    (SCREEN, "how high is the second bar in the chart I'm looking at"), (SCREEN, "what's the total in the table on the screen"),
    (PICTURE, "what is in the sunset photo"), (PICTURE, "how many people are in the wedding picture"), (PICTURE, "what colour is the car in parking.jpg"), (PICTURE, "look at the newest screenshot and tell me what went wrong"), (PICTURE, "which button is blue in the login screenshot"),
    (PICTURE, "what does the booking screenshot show"), (PICTURE, "is the door open or closed in the garage photo"), (PICTURE, "tell me what the last screenshot in Downloads is about"),
    (SCREEN, "have a look at this and tell me which option is ticked"), (SCREEN, "what is in the picture in front of me"), (SCREEN, "why is this button grey"),
    (OTHER, "find the screenshots from last week"), (OTHER, "show me all photos in Pictures"), (OTHER, "look for the tax letter"), (OTHER, "open the sunset photo"), (OTHER, "how many pictures do I have"), (OTHER, "is there a photo called sunset"), (OTHER, "take me to google.com"),
]


def main():
    planner, right = Planner(["Documents", "Downloads", "Pictures"]), 0
    for want, text in CASES:
        try:
            choice = planner.decide([{"role": "user", "content": text}])
            got = SCREEN if choice.tool == "open_windows_now" else PICTURE if choice.args.get("do") == "describe_picture" else OTHER
            note = f"{choice.tool} { {k: v for k, v in choice.args.items() if v and k != 'endings'} }"
        except ToolError as e:
            got, note = "error", str(e)
        right += got == want
        print("OK  " if got == want else "MISS", want, "|", text, "|", note, flush=True)
    print(right, "of", len(CASES), "| prompt tokens", planner.last.get("prompt"))


if __name__ == "__main__":
    main()
