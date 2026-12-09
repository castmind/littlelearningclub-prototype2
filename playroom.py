"""Validate the activity catalog and render the playroom's navigable views."""

import json
import re
from dataclasses import asdict, dataclass
from html import escape
from math import ceil, hypot
from pathlib import Path


@dataclass(frozen=True)
class Activity:
    id: str
    title: str
    subject: str
    detail: str
    icon: str
    theme: str
    kind: str
    rounds: list[dict]


@dataclass(frozen=True)
class Speech:
    text: str
    clip: str | None
    language: str = "en-US"


@dataclass(frozen=True)
class View:
    html: str
    prompt: Speech
    audio: Speech | None = None
    focus: str = "#screen-title"
    feedback: str = ""
    interaction: dict | None = None


@dataclass(frozen=True)
class Catalog:
    activities: tuple[Activity, ...]
    lines: dict[str, str]
    narration: dict[str, str]

    def say(self, message: str, language: str = "en-US") -> Speech:
        return Speech(message, self.narration.get(message), language)


def load_content(path: Path) -> Catalog:
    raw = json.loads(path.read_text(encoding="utf-8"))
    narration = {}
    for message, clip in raw["narration"].items():
        if not re.fullmatch(r"[0-9a-f]{12}", clip):
            raise ValueError(f"Invalid narration clip for {message!r}")
        narration[message] = f"audio/{clip}.mp3"

    activities = tuple(Activity(**item) for item in raw["activities"])
    seen = set()
    for game in activities:
        if not re.fullmatch(r"[a-z][a-z0-9-]*", game.id) or game.id in seen:
            raise ValueError(f"Invalid or duplicate activity ID: {game.id!r}")
        seen.add(game.id)
        if not re.fullmatch(r"[a-z][a-z0-9-]*", game.theme):
            raise ValueError(f"{game.title}: invalid theme class")
        if game.kind not in {"quiz", "trace", "spanish", "music"} or not game.rounds:
            raise ValueError(f"{game.title}: unsupported activity type or empty rounds")

        for index, entry in enumerate(game.rounds, start=1):
            location = f"{game.title}, round {index}"
            if game.kind == "trace":
                if not entry["strokes"] or any(len(stroke) < 2 for stroke in entry["strokes"]):
                    raise ValueError(f"{location}: each letter requires a drawable stroke")
                if any(
                    not (0 <= x <= 170 and 0 <= y <= 185)
                    for stroke in entry["strokes"] for x, y in stroke
                ):
                    raise ValueError(f"{location}: a stroke point is outside the board")
                if any(all(point == stroke[0] for point in stroke) for stroke in entry["strokes"]):
                    raise ValueError(f"{location}: a stroke must cover a distance")
            elif game.kind == "music":
                if "beats" in entry:
                    if type(entry["beats"]) is not int or not 1 <= entry["beats"] <= 16:
                        raise ValueError(f"{location}: invalid beat count")
                else:
                    notes = entry["notes"]
                    if len(notes) != 2 or any(type(note) not in (int, float) or not 20 <= note <= 20_000 for note in notes):
                        raise ValueError(f"{location}: expected two playable notes")
                    if notes[0] == notes[1]:
                        raise ValueError(f"{location}: pitches must be distinct")
                    validate_answer(entry["answer"], len(notes), location)
            elif game.kind == "quiz" or "options" in entry:
                if len(entry["options"]) < 2:
                    raise ValueError(f"{location}: expected at least two choices")
                validate_answer(entry["answer"], len(entry["options"]), location)

    return Catalog(activities, raw["voiceLines"], narration)


def validate_answer(answer: int, count: int, location: str) -> None:
    if type(answer) is not int or not 0 <= answer < count:
        raise ValueError(f"{location}: invalid answer index {answer!r}")


def button(label: str, css: str, path: str = "", *, disabled: bool = False) -> str:
    destination = f' data-view="{escape(path)}"' if path else ""
    state = " disabled" if disabled else ""
    return f'<button type="button" class="{css}"{destination}{state}>{label}</button>'


def home_screen(catalog: Catalog) -> View:
    cards = "".join(
        button(
            f'<span class="icon" aria-hidden="true">{escape(game.icon)}</span>'
            f'<span class="card-subject">{escape(game.subject)}</span>'
            f'<strong>{escape(game.title)}</strong>'
            f'<span class="card-detail">{escape(game.detail)}</span>',
            f"card {escape(game.theme)}", f"{game.id}/0",
        )
        for game in catalog.activities
    )
    return View(f"""
      <section class="hero">
        <div class="hero-copy">
          <h1 id="screen-title" tabindex="-1">Hi, <span>friend!</span></h1>
          <p>What do you want to play today?</p>
          <button class="listen hero-listen" type="button">
            <span aria-hidden="true">🔊</span> Listen
          </button>
        </div>
        <div class="hero-art" aria-hidden="true">
          <div class="decor-star decor-star-one">✦</div>
          <div class="decor-star decor-star-two">✷</div>
          <div class="rainbow"></div><div class="cloud cloud-one"></div>
          <div class="cloud cloud-two"></div><div class="sun"><i></i><i></i><b></b></div>
        </div>
      </section>
      <nav class="grid menu" aria-label="Games">{cards}</nav>
    """, catalog.say(catalog.lines["greeting"]))


def game_screen(
    game: Activity, prompt: str, speech: Speech, body: str, *,
    index: int | None = None, audio: Speech | None = None, feedback: str = "",
    focus: str = "#screen-title", solved: bool = False, interaction: dict | None = None,
) -> View:
    back = button('<span aria-hidden="true">⌂</span> All games', "back", "home")
    listen = button('<span aria-hidden="true">🔊</span> Hear it again', "listen")
    progress = ""
    if index is not None:
        markers = "".join(
            '<i aria-hidden="true" class="filled"></i>' if step <= index else '<i aria-hidden="true"></i>'
            for step in range(len(game.rounds))
        )
        progress = f'<div class="steps" role="img" aria-label="Round {index + 1} of {len(game.rounds)}">{markers}</div>'
    advance = next_button(game, index) if solved and index is not None else ""
    markup = f"""
      <div class="game-nav">{back}{progress}</div>
      <section class="play {escape(game.theme)}">
        <h1 class="section-title" id="screen-title" tabindex="-1">{escape(game.title)}</h1>
        <p class="prompt">{escape(prompt)}</p>
        {listen}
        {body}
        <div class="game-bottom"><p class="feedback">{escape(feedback)}</p>{advance}</div>
      </section>
    """
    return View(markup, speech, audio, focus, feedback, interaction)


def next_button(game: Activity, index: int) -> str:
    if index + 1 < len(game.rounds):
        return button("Next", "next", f"{game.id}/{index + 1}")
    return button("Finish", "next", f"{game.id}/finish")


def answers(game: Activity, index: int, entry: dict, selected: int | None, solved: bool) -> str:
    buttons = []
    for option_index, option in enumerate(entry["options"]):
        label = escape(option["label"])
        if "icon" in option:
            label = (
                f'<span class="choice-icon" aria-hidden="true">{escape(option["icon"])}</span>'
                f"<span>{label}</span>"
            )
        css = "choice"
        if option_index == selected:
            css += " correct" if solved else " tried"
        buttons.append(button(label, css, f"{game.id}/{index}/choice/{option_index}", disabled=solved))
    return f'<div class="grid choices">{"".join(buttons)}</div>'


def quiz_screen(catalog: Catalog, game: Activity, index: int, selected: int | None) -> View:
    entry = game.rounds[index]
    options = entry.get("options", [])
    solved = not options or selected == entry["answer"]
    feedback = ""
    focus = "#screen-title"
    if selected is not None:
        feedback = (catalog.lines["correct"] if solved
                    else entry.get("hint", catalog.lines["retry"]))
        focus = ".next" if solved else f".choice:nth-child({selected + 1})"

    picture = escape(entry["picture"])
    if game.kind == "spanish":
        word = escape(entry["word"])
        prompt = catalog.lines["spanishIntro"]
        spoken = catalog.say(entry["word"], "es-MX")
        body = f"""
          <button class="word-card" type="button" aria-label="Say {word} in Spanish">
            <span aria-hidden="true">{picture}</span>
            <strong lang="es">{word}</strong><small>{escape(entry["meaning"])}</small>
          </button>
        """
        if options:
            body += f'<p class="spanish-question">{escape(catalog.lines["spanishFind"])}</p>'
    else:
        prompt = entry["prompt"]
        spoken = catalog.say(prompt)
        body = f'<div class="picture">{picture}</div>'
    if options:
        body += answers(game, index, entry, selected, solved)
    audio = catalog.say(feedback) if feedback else spoken
    return game_screen(
        game, prompt, spoken, body, index=index, audio=audio, feedback=feedback,
        focus=focus, solved=solved,
    )


def sample_stroke(stroke: list[list[int]]) -> list[list[float]]:
    """Sample the dotted path so pointer tracking uses a consistent step length."""
    points = [stroke[0]]
    for (x, y), (end_x, end_y) in zip(stroke, stroke[1:]):
        segments = ceil(hypot(end_x - x, end_y - y) / 4)
        for step in range(1, segments + 1):
            points.append([x + (end_x - x) * step / segments, y + (end_y - y) * step / segments])
    return points


def trace_screen(catalog: Catalog, game: Activity, index: int, *, solved: bool = False) -> View:
    entry = game.rounds[index]
    letter = entry["name"]
    prompt = f"Let’s trace the letter {letter}. Start at the colored dot."
    path = f"{game.id}/{index}"
    skip = f"{game.id}/{index + 1}" if index + 1 < len(game.rounds) else f"{game.id}/finish"
    polylines = [
        " ".join(f"{x},{y}" for x, y in stroke) for stroke in entry["strokes"]
    ]
    guides = "".join(f'<polyline class="stroke-guide" points="{points}"></polyline>' for points in polylines)
    ink = "".join(f'<polyline points="{points}"></polyline>' for points in polylines) if solved else ""
    body = f"""
      <div class="trace-layout">
        <svg class="trace-board" viewBox="0 0 170 185" role="img"
             aria-label="Dotted capital {escape(letter)} to trace with a finger">
          <path class="guide" d="M22 45H148 M22 145H148"></path>
          {guides}<g class="trace-ink">{ink}</g><circle class="trace-dot" r="7" hidden></circle>
        </svg>
        <div class="trace-controls">
          {button("Start over", "utility clear")}
          {button("Skip letter", "utility skip", skip)}
        </div>
      </div>
    """
    speech = catalog.say(prompt)
    feedback = catalog.lines["traceCorrect"] if solved else ""
    interaction = {
        "kind": "trace", "reset": path, "finish": f"{path}/complete",
        "strokes": [] if solved else [sample_stroke(stroke) for stroke in entry["strokes"]],
        "hint": asdict(catalog.say(catalog.lines["traceHint"])),
    }
    return game_screen(
        game, prompt, speech, body, index=index, audio=catalog.say(feedback) if solved else speech,
        feedback=feedback, focus=".next" if solved else "#screen-title",
        solved=solved, interaction=interaction,
    )


def music_screen(
    catalog: Catalog, game: Activity, index: int, selected: int | None, *, tapped: bool = False,
) -> View:
    entry = game.rounds[index]
    path = f"{game.id}/{index}"
    beats = entry.get("beats", 0)
    solved = tapped or (selected is not None and selected == entry["answer"])
    feedback = ""
    focus = "#screen-title"
    if tapped:
        feedback = catalog.lines["tapDone"]
    elif selected is not None:
        feedback = entry["feedback"] if solved else catalog.lines["retry"]
        focus = f".note-pick[data-note='{selected}']"
    if solved:
        focus = ".next"

    demo_label = "Play the beats" if beats else "Play both notes"
    demo = button(f'<span aria-hidden="true">♫</span> {demo_label}', "utility demo")
    if beats:
        marks = (
            '<i class="filled" aria-hidden="true"></i>' if solved else '<i aria-hidden="true"></i>'
        ) * beats
        count = f"{beats if solved else 0} of {beats} beats tapped"
        controls = (
            f'<div class="beats" role="img" aria-label="{count}">{marks}</div>'
            + button('<span aria-hidden="true">🥁</span>Tap the drum', "choice drum", disabled=solved)
        )
    else:
        pairs = []
        for number in range(len(entry["notes"])):
            style = "choice note-pick"
            if selected == number:
                style += " correct" if solved else " tried"
            state = " disabled" if solved else ""
            pairs.append(f"""
              <div class="note-pair">
                <button class="utility note-sample" type="button" data-note="{number}">
                  <span aria-hidden="true">♫</span> Play note {number + 1}
                </button>
                <button class="{style}" type="button" data-note="{number}"
                  data-view="{path}/choice/{number}"{state}>Choose {number + 1}</button>
              </div>
            """)
        controls = f'<div class="note-grid">{"".join(pairs)}</div>'
    speech = catalog.say(entry["prompt"])
    audio = catalog.say(feedback) if feedback else speech
    if tapped:
        audio = None
    interaction = {"kind": "music", "beats": beats, "notes": entry.get("notes", []), "solved": solved}
    if beats:
        interaction["finish"] = f"{path}/complete"
    return game_screen(
        game, entry["prompt"], speech, f'<div class="music-controls">{demo}</div>{controls}',
        index=index, audio=audio, feedback=feedback, focus=focus, solved=solved,
        interaction=interaction,
    )


def build_views(catalog: Catalog) -> dict[str, View]:
    views = {"home": home_screen(catalog)}
    for game in catalog.activities:
        for index, entry in enumerate(game.rounds):
            path = f"{game.id}/{index}"
            if game.kind == "trace":
                views[path] = trace_screen(catalog, game, index)
                views[f"{path}/complete"] = trace_screen(catalog, game, index, solved=True)
            elif game.kind == "music":
                views[path] = music_screen(catalog, game, index, None)
                if "beats" in entry:
                    views[f"{path}/complete"] = music_screen(catalog, game, index, None, tapped=True)
                else:
                    for choice in range(len(entry["notes"])):
                        views[f"{path}/choice/{choice}"] = music_screen(catalog, game, index, choice)
            else:
                views[path] = quiz_screen(catalog, game, index, None)
                for choice in range(len(entry.get("options", []))):
                    views[f"{path}/choice/{choice}"] = quiz_screen(catalog, game, index, choice)
        prompt = catalog.lines["done"]
        speech = catalog.say(prompt)
        again = button("Play again", "next again", f"{game.id}/0")
        home = button("All games", "utility home-again", "home")
        views[f"{game.id}/finish"] = game_screen(
            game, prompt, speech,
            '<div class="finish-star" aria-hidden="true">🌟</div>'
            f'<div class="finish-actions">{again}{home}</div>', audio=speech,
        )
    return views
