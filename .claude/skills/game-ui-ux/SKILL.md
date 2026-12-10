---
name: game-ui-ux
description: Design and review game-like interfaces for software people use to learn or practice (Singit's singing stage, note keys, scores, streaks, results, settings). Use this skill whenever work touches a live screen that reacts to the person, hit or miss feedback, animations, particles, note highways, keyboards, HUDs, rewards, progress, unlocks, themes or skins, or when someone says a screen feels "unfinished", "boring", "jumpy", "not like a game", or asks for juice, polish, game feel, gamification or cool effects, even if they never say "game".
---

# Game UI and UX

A game screen has two jobs at once: tell the player the truth instantly, and make that truth feel good. Nearly every
"unfinished" game screen fails at one of three things, and they matter in this order:

1. **Stability.** The world holds still, so movement means something.
2. **Response.** Every action gets an answer, in the place where the player is looking.
3. **Material.** Everything on screen is made of the same stuff and lit by the same light.

Effects come after these. Particles on an unstable screen make it worse.

## 1. Hold the world still

The player learns positions: "that note is there". If the frame of reference moves, that learning is thrown away and the
eye must search again. So decide what is the **world** and what is the **actor**. The world never moves by itself.

- Choose scales, ranges and camera **before** play starts, from data you already have (the whole song, the voice
  profile). Never fit them to the last few seconds. If something falls outside, pin it to the edge with a marker.
- Values change inside boxes of a **fixed size**. Use tabular numbers and reserve room for the longest text. A hint that
  comes and goes keeps its space while it's empty.
- Starting, pausing and resuming don't rearrange the screen. Idle and live states share one layout.
- Nothing that carries information scales or shakes. Impact belongs to light, rings and particles around it.
- Check by measuring, not by eye: record the positions of the fixed elements on every frame of a real run and compare
  the first with the last. The allowed difference is 0.

## 2. Answer every action

Plan feedback as layers with different lifetimes. Each layer answers a different question.

| Layer | When | Question | Example |
|---|---|---|---|
| Contact | same frame | Did it register? | The key lights and goes down |
| Confirmation | 80 to 200 ms | Was it right? | The note fills, color and shape change |
| Consequence | 300 to 900 ms | Did it matter? | A ring opens, the streak counts up |
| Memory | stays | How am I doing? | The filled note remains visible as it leaves |

- Drive continuous actions (singing, steering) with **continuous** feedback. Brightness follows loudness, the light
  follows pitch. One-off bursts are for events: a note completed, a streak reached.
- Quick attack, slow release. Things light up at once and fade gently. Symmetric fades feel like lag.
- Grade intensity. If a normal hit uses everything, a great moment has nothing left. Keep roughly a third of the
  brightness and particles for milestones.
- Misses are quiet and informative: show direction and distance, never punish with noise, shaking or red floods.
  People practicing miss a lot.
- Never rely on color alone. Pair it with shape, fill, position or an arrow.
- Judge with the same limits the final score uses, or the player stops believing the screen.

## 3. One material, one light

An element feels pasted on when it ignores its surroundings. Tie it in:

- **Light goes somewhere.** A lit key throws light on its neighbors and on the surface behind it.
- **Contact.** Objects sit on, hang from or slide through something: a rail, a socket, a shadow. Nothing floats without
  a reason.
- **Shared tokens.** Colors come from the theme, edges repeat the same cut and the same line weight, and depth always
  comes from the same direction.
- **Depth by value.** Background darkest and softest, playfield clear, actor brightest and sharpest. Squint: the thing to
  react to should be the first thing you see.
- **Every state is drawn.** Idle, coming, active, hit, partly hit, missed, gone. "Unfinished" usually means two of these
  look the same.

## 4. Offer styles without breaking the game

Skins are a cheap way to give people ownership, as long as each one is a complete design.

- Keep **rules and looks apart**. Geometry, timing and judgment live in one place. A style only decides how a state
  looks. Switching styles must never move a note or change a score.
- Give each style one idea that runs through its material, its hit and its trail (molten metal pours, crystal rings).
  A recolor is a theme, not a style.
- Every style passes the same test: in a still image, can a newcomer tell upcoming, hit and missed notes apart?
- Show a **live preview** built with the real drawing code, not a picture. Apply the choice at once and make it reversible.
- Include one calm style, and honor reduced motion in all of them.

## 5. Motivate without tricking

The goal is that the person gets better and enjoys it, not that they can't stop.

- Feed competence (specific progress: "you now hold F#4"), autonomy (choices that matter) and, if there are others,
  connection. Points alone wear off, and they can crowd out the fun of the activity itself.
- Reward what helps learning: finishing a hard part, improving on yourself, coming back. Not raw time.
- Make the scoring fair before making it exciting. An unfair score with fireworks is still unfair.
- A streak may break without drama. No guilt, no countdown pressure, no lost progress, no fake scarcity.
- End a session at a high point with one clear next step.

## 6. Keep it fast and kind

- Budget: 60 frames per second on a modest laptop while audio is recorded. Aim for drawing below 6 ms per frame. Cache
  gradients and glows as sprites, cap particles, skip what is off screen, and don't create objects inside the loop.
- Use the audio clock for anything that must match sound. Timers drift.
- Offer less motion and no motion. Flashing stays below three times per second.
- Controls work with the keyboard, text stays readable over the brightest effect, and touch targets are at least 44 px.

## How to work

1. Write one sentence for what the player must **see first** on this screen. Everything is judged against it.
2. List the world, the actor and every state of every object. Fill the gaps before drawing anything pretty.
3. Build gray first: positions, sizes and states with flat shapes. Run it with real input. Fix stability and response now.
4. Add material and light, then motion, then particles. After each step, look at a still image and a moving run.
5. Remove one effect. If nobody misses it, leave it out.
6. Measure: positions over time, frame time, and behavior with reduced motion.

## Review checklist

- [ ] No fixed element moves during play (measured)
- [ ] Same layout before, during and after the action
- [ ] Upcoming, active, hit, partly hit and missed are distinct in a grayscale still
- [ ] Feedback starts in the same frame as the input is detected
- [ ] A milestone clearly looks bigger than a normal hit
- [ ] Light from active objects touches their surroundings
- [ ] Every style and theme was looked at, in motion and still
- [ ] Reduced motion keeps all information
- [ ] Frame time was measured on the busiest moment
- [ ] The result screen says one true, specific, useful thing

For note highways, keyboards and other music screens, read [references/music-games.md](references/music-games.md).
