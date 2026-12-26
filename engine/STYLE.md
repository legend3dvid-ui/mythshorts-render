# Channel style: our own cast (CS ids >= 40, rig.py)

## Look
- Flat three-tone colour (shadow, base, light). No shine, no soft gradients on characters.
- Dark plum outline: heavy on the actor, thin on the background.
- Big head, big white eyes, bendy brows, flat mitten hands, curled slippers. Elbows and knees are real joints: upper arm and thigh are solid, forearm and shin hinge, flail after a shock and settle (tumble.Hinges).
- One costume colour per character plus gold. Trishanku: red + gold.
- Each character carries one object that reads from any angle (his five-point crown).
- Bright sky or themed world; never grey or blank.

## Movement
- Every bone is a spring in a spring on x, y, z; wrists, feet and chest also twist.
- Every move winds up the opposite way first, snaps, wobbles, then HOLDS (at least 18 frames at 30 fps).
- Limbs may stretch to 1.3x and get thinner as they do.
- Move in depth: at least one reach toward or away from camera per action shot.

## Payoff (every surprise)
1. Freeze beat (nothing moves but the eyes).
2. Close reaction on the face.
3. Show the consequence; never cut away before it lands. 1.5 s minimum in total.

## Camera
- Three sizes only: wide (where), full body (action), face (reaction).
- Slow orbit for depth; still during a reaction. Shake only on impacts.

## Edit
- One story per video. Page tear only at big turns.
- Captions: 2-4 words, white; the twist line in yellow.

## Loose bodies (tumble.py)
- Anyone falling or thrown keeps angular momentum: curling spins faster, spreading slows.
- Air streams limbs upward while falling; spin flings them out; they dangle once stopped.
- Keep the spin mostly in the screen plane so the face keeps coming round.
- Legs are heavy: about half of the arms' movement. Thighs hold their pose; knees are damped.
- Arms act, they do not windmill: damped elbows, one clear gesture at a time.

## Making a video with the cast (see videos/Trishanku)
- `act.py`: Cast (standing, posed) and Fall (tumbling, can be stopped). `CAST_LOOK = True` in the story turns on the look and caption style.
- `retime.py` adds silence after big moments so the payoff lands. Music stops when the action stops.

## Story format (from 2026-12-23)
- First line is "YOU are / YOU just...", and something is already going wrong on frame one. Keep "you" to the end.
- How you got here -> it gets worse -> how it ends -> last line: "This is the story of <name>." The name is never said earlier. No call to action after it.
- `stage.py` holds shared poses, skies and heaven; add new poses there.

## High quality look (Dec 2026, use for every new story: `HQ = True` in story_eat.py)
- Light: ONE warm key light from the side (meadow sun e.g. -7, 6.2, 2.2), weak cool blue fill, rim light behind. Never a sun behind the camera: it flattens faces.
- Faces must have a light side and a shadow side. Characters stand out from a softer, bluer background.
- Camera: low and slightly to one side; something near the lens, the actor above it, the place behind. Keep actors at different depths, not in a row.
- Payoff shots cut to a new angle on the action, with the funny object big in front and the reaction visible behind it.
- Before any full render: look at every shot at full 1080x1920 size, close up, not only on small contact sheets.
- render.yml cuts shots into 40-frame pieces; `shots` input renders only some shots.

## Opening rule (from the Kakudmi numbers: 47.8% stayed, 708 views)
- The strange thing is on screen in the very first frame, big, with one face and at most one other character.
- The strange word is SPOKEN within about 1 second ("YOU are eating grass... and you're the richest king on earth"), never saved for the end of the line. Kakudmi said "dead" at 3.2 s, the grass king says "grass" at 2.8 s: both too late.
- Something moves or the angle changes within the first 1.5 seconds.

## Story format v2 (user's decision, 2026-12-26; replaces the older first and last line rules)
- Frame 1 SHOWS the strange thing. The first line does not describe it, it ASKS about it: "WHY are you eating grass?" Then the story explains.
- The last line is a question, not the name: "Do you know who this is?" Never say or show the name in the video. No name in title, thumbnail or description either, so people can guess in the comments.
- Pick only stories whose first frame makes a stranger ask "why?" with the sound off.
