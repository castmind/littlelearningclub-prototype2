"""Exercise the playroom through its browser controls with an isolated browser profile."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
ACTIVITIES = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))["activities"]


def click(page: Page, name: str) -> None:
    page.get_by_role("button", name=name, exact=True).click()


def trace_letter(page: Page, strokes: list, *, pause: bool = False) -> None:
    board = page.locator(".trace-board")
    for stroke in strokes:
        points = board.evaluate(
            """(svg, points) => points.map(([x, y]) => {
              const cursor = new DOMPoint(x, y).matrixTransform(svg.getScreenCTM());
              return [cursor.x, cursor.y];
            })""",
            stroke,
        )
        page.mouse.move(*points[0])
        page.mouse.down()
        for start, end in zip(points, points[1:]):
            midpoint = [(a + b) / 2 for a, b in zip(start, end)]
            page.mouse.move(*midpoint, steps=5)
            if pause:
                page.mouse.up()
                page.mouse.down()
                pause = False
            page.mouse.move(*end, steps=5)
        page.mouse.up()


def check_activity(page: Page, activity: dict) -> None:
    title = activity["title"]
    page.locator(".card").filter(has_text=title).click()
    expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()

    for index, entry in enumerate(activity["rounds"]):
        expect(page.locator(".steps")).to_have_attribute(
            "aria-label", f"Round {index + 1} of {len(activity['rounds'])}"
        )
        if activity["kind"] == "spanish":
            expect(page.locator(".word-card strong")).to_have_text(entry["word"])
            click(page, f"Say {entry['word']} in Spanish")
        if "options" in entry:
            buttons = page.locator(".choice")
            buttons.nth((entry["answer"] + 1) % len(entry["options"])).click()
            expect(page.locator(".feedback")).to_have_text(entry.get("hint", "Try one more time."))
            expect(page.locator(".next")).to_have_count(0)
            buttons.nth(entry["answer"]).click()
            expect(page.locator(".correct")).to_be_disabled()
        elif activity["kind"] == "trace":
            if index == 0:
                trace_letter(page, entry["strokes"][:1])
                click(page, "Start over")
                expect(page.locator(".trace-ink polyline")).to_have_count(0)
            trace_letter(page, entry["strokes"], pause=True)
            expect(page.locator(".feedback")).to_have_text("You traced the letter!")
        elif "beats" in entry:
            click(page, "Play the beats")
            expect(page.locator(".drum")).to_be_disabled()
            if index == 0:
                click(page, "Hear it again")
                expect(page.locator(".drum")).to_be_enabled()
            for _ in range(entry["beats"]):
                click(page, "Tap the drum")
            expect(page.locator(".feedback")).to_have_text("You played every beat!")
        elif "notes" in entry:
            click(page, "Play both notes")
            click(page, "Play note 1")
            click(page, "Play note 2")
            click(page, f"Choose {2 - entry['answer']}")
            expect(page.locator(".feedback")).to_have_text("Try one more time.")
            click(page, f"Choose {entry['answer'] + 1}")
            expect(page.locator(".feedback")).to_have_text(entry["feedback"])

        last = index + 1 == len(activity["rounds"])
        click(page, "Finish" if last else "Next")

    click(page, "Play again")
    expect(page.locator(".steps")).to_have_attribute("aria-label", f"Round 1 of {len(activity['rounds'])}")
    click(page, "All games")


def run(url: str, chromium: str | None) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium)
        context = browser.new_context()
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        page.wait_for_function("Boolean(navigator.serviceWorker.controller)")
        expect(page.locator(".card")).to_have_count(6)
        click(page, "Listen")
        page.wait_for_function("document.querySelector('#narrator').currentTime > 0.1")
        click(page, "Voice on")
        page.reload()
        expect(page.get_by_role("button", name="Voice off")).to_have_attribute("aria-pressed", "false")
        for game in ACTIVITIES:
            check_activity(page, game)
            print(f"Passed {game['title']}", flush=True)

        page.set_viewport_size({"width": 320, "height": 700})
        context.set_offline(True)
        page.reload()
        expect(page.locator(".card")).to_have_count(6)
        page.locator(".card").filter(has_text="Trace & Draw").click()
        click(page, "Skip letter")
        expect(page.locator(".trace-board")).to_have_attribute(
            "aria-label", "Dotted capital L to trace with a finger"
        )
        click(page, "All games")
        page.locator(".card").filter(has_text="Number Garden").click()
        click(page, "Hear it again")
        page.wait_for_function("document.querySelector('#narrator').currentTime > 0.1")
        assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
        assert not errors, errors
        browser.close()
        print("Passed replay, voice persistence, offline navigation, and mobile audio.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--chromium", help="Path to an installed Chromium executable")
    arguments = parser.parse_args()
    run(arguments.url, arguments.chromium)
