# Little Learning Club Playroom

The second CAST Minds prototype is an early-learning playroom. Six activities use pictures, recorded speech, drawing, and musical examples to invite a response. Python defines the rounds, resolves choices, and prepares the same activity screens for connected and offline sessions.

![Playroom home with six activities for early learners](docs/home.png)

## Run locally

From the project directory, start the server with Python 3.10 or later.

```bash
python3 app.py
```

Open [the playroom](http://localhost:3000). Use `--port` to select another port. The server uses the Python standard library.

## Instructional engineering notes

| Activity | Objective | Facilitation |
| --- | --- | --- |
| Sound Safari | Associate an initial sound with a picture and recognize familiar printed words. | Say both words aloud. Invite the learner to identify the sound they share. |
| Trace & Draw | Practice the stroke sequence for A, L, U, and N. | Model the first stroke. The learner can lift and resume at the colored dot, restart, or skip a letter. |
| Number Garden | Count sets, combine small quantities, and extend patterns. | Invite the learner to point once per object or describe what repeats. |
| Hola, Friend! | Connect a Spanish greeting, color, or expression with its meaning. | Replay the word card. Accept a spoken response, a gesture, or a color selection. |
| Make Music | Reproduce a count of three or four beats and compare two pitches. | Demonstrate the sounds before inviting a response. Beat rounds count taps. Timing accuracy is outside their scoring criteria. |
| Wonder Walk | Connect observations about animals, plants, and weather with everyday choices. | Ask which detail helped the learner decide. Try a second example after the round. |

Give the learner time to initiate, retry, or stop an activity. The observations above support discussion with a facilitator. The application stores the voice preference in the browser and keeps responses within the current play session.

## Maintenance

1. Edit the activities and recording references in `content.json`. Use zero-based answer indices. Trace coordinates refer to a 170 by 185 drawing board. Pitch values are frequencies in hertz.
2. Review the affected screen and its feedback together. Python builds each destination in `playroom.py`. The browser handles pointer input in `trace.js` and sound synthesis in `music.js`.
3. Run `python3 -m unittest discover -s tests -v`. The suite checks catalog validation, game transitions, resources, and HTTP delivery.
4. Test the playroom on localhost or HTTPS. Once the service worker activates, reload offline and open a new activity. A browser with Web Audio supports the musical demonstrations. Recorded narration is bundled with the project.

## Browser verification

The optional end-to-end suite uses Playwright with Chromium. With the server running, execute the following commands in a test environment.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r checks/requirements.txt
python3 -m playwright install chromium
python3 checks/browser.py http://localhost:3000
```

## Source and evaluation scope

The published playroom supplied the activity prompts, interface design, letter paths, and recorded vocabulary. This repository implements the Python catalog, screen rendering, and delivery layer and adapts the pointer and audio interactions for the browser. The portfolio edition uses a generic greeting. [Published design reference](https://little-learning-club-playroom.castmind.chatgpt.site)

Software checks establish whether the controls, feedback, audio, and offline screens behave as specified. To investigate pitch discrimination in a facilitated session, present a new pair of notes, reverse their order, and invite the learner to select the higher note in each pair. Record any prompts provided. This procedure is proposed for formative observation.

## Independent reproduction

Open the second music round in `content.json`. Predict the correct response from the frequencies, then follow the round through `music_screen` in `playroom.py` and `bindMusic` in `music.js`. Reverse the frequency order and adjust the answer index in a local copy. Verify both the retry and success paths before committing a content change.

## Catalog quality and evaluation

Music rounds now reject indistinguishable pitches, non-numeric frequencies and beat counts outside 1–16. The cap is a defensive authoring limit, not an evidence-based developmental threshold. Existing activities use three or four beats. Speech synthesis fallback uses only browser-reported local voices; text remains available if none match.

### Formative evaluation protocol (proposed)

Use synthetic examples for software tests. In a caregiver-facilitated session, offer a choice to pause or stop, then present one familiar task and one novel transfer task. Record only anonymous aggregate observations outside the application: independent response, response after a hint, or not observed. Do not equate completion with mastery. Review accessibility with keyboard, touch and assistive technology; note barriers separately from learner performance. No learner study or learning outcome is claimed.

The application is a deterministic Python/browser prototype, not a runtime LLM tutor. AI-assisted development and instructional prompt design should be documented separately from the software's execution path.
