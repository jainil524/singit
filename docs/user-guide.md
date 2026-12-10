# Singit user guide

For the person who sings. No technical knowledge needed.

## What Singit does

You sing, and Singit shows which note you are on, scores you, and tells you what to practice.

- **Freestyle:** sing anything you like.
- **Songs:** sing along to a real song and get compared with the singer.
- **Progress:** all your takes, scores and practice days.
- **Settings:** the look, the microphone, how strict the scoring is, and your data.

On every screen **gold is the song and bright light is you**. Red means off pitch. A hollow note is one you didn't sing.

## Start it

In the Singit folder, run:

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Your browser opens at `http://localhost:8080`. Allow the microphone when it asks. To stop Singit, go back to the window where you started it and press Enter.

> **Wear headphones**
>
> When you sing along without them, the microphone hears the song too, and Singit can't tell it apart from you.

## Your first five minutes

1. Open **Settings** and press **Test** next to the microphone. Sing a note. The bar should reach the gold part.
2. Still in Settings, under **Your voice**, choose **Find my range**. The test takes about a minute (see below).
3. Go to **Freestyle** and choose **Start singing**. Hold a comfortable note and watch the circle and the keys.
4. Choose **Finish and see report**.
5. Go to **Songs**, add one song you know well, choose the key Singit suggests, and sing it.

## Freestyle

The circle shows the 12 notes. The light shows yours, and the number shows how far you are from its center. Below it is a keyboard: the key you sing lights up, and your voice rises from it. The keys are chosen from your range before you start, so nothing moves while you sing.

Choose **Finish and see report** when you are done, or **Cancel** to throw the take away.

The result has three tabs:

- **Overview:** your score, and the recording to listen back to.
- **Advice:** what went well and what to practice.
- **Your voice:** your range, key, vibrato and longest breath in this take.

## Your voice and the key

### Find your range

**Settings**, **Your voice**, **Find my range** opens a short test in three parts:

1. **Low:** slide slowly down to the lowest note that still feels comfortable, and hold it.
2. **High:** slide slowly up to the highest comfortable note, and hold it.
3. **Easy:** sing a few relaxed lines of any song.

The keys light up as you reach them. At the end you see your range, the zone where you sing most easily, and your voice type. Your range also grows by itself: notes you hold again and again in your takes are added.

Without the test, Singit makes a first guess from what you have sung.

### Choose the key of a song

Every song has a **Key** panel:

- **− and +** move the song down or up, one step at a time, up to 6 steps.
- **The bars** show how much of the song fits your range in each key. The gem marks the key that suits you best.
- **The keyboard** below shows the song (gold) next to your range (light).

When you choose another key, **the music, the notes on screen and your score all move together**. The first time, preparing the music takes about 20 seconds. After that it is ready at once.

### Sing without music

Choose **No music** under Backing. Start on whatever note feels good: Singit finds the key you sing in and scores you in it. The notes still move across the screen, so you know when to sing.

## Songs

### Add songs

Choose **Add songs**, then:

- paste a YouTube link and choose **Add this song**, or
- paste a playlist link and choose **Add whole playlist** (up to 50 songs), or
- choose **Choose files**, or drop files anywhere on the page.

A song can be up to 12 minutes long. Preparing it takes a little over half its length, so about two and a half minutes for a four-minute song. It happens only once per song. You can sing other songs meanwhile, or close Singit and let it continue next time.

### Before you sing

- **Backing:** *With the singer* is easier. *Music only* is the real test. *No music* lets you choose your own key.
- **The gold melody:** click anywhere on it to start from that point.
- **Lyrics:** are they wrong? Choose **Change**. Too early or too late? Use **Earlier** and **Later**.
- **Range:** compares the song's notes with the notes from your last freestyle take, and tells you if another octave suits you better.

### While you sing

The notes come towards you from the right. On the left stands a keyboard: the key of the note to sing is lit, and a small marker shows exactly where your voice is. The row of the note to sing glows across the screen. Below, **Sing this** is the note to sing, **You** is the one you are singing, and the pointer between them shows whether you are too low or too high. During a long intro, use **Skip to the singing**.

**Keys** at the bottom switches between six looks: Gilded, Resonance, Ember, Crystal, Silk and Ink. Only the look changes, never the notes or the score.

**Finish and score** ends the song early and scores what you sang. **Cancel** saves nothing.

### Your result

- **Overview:** the score and every line you sang. Play your recording with the **Music**, with the **Singer**, or **Only you**. On each line, **Singer** and **You** let you hear the difference, and **Practice** takes you straight to that line.
- **Advice:** tips, and the parts worth practicing.
- **Every note:** each note, with the ones that cost you most.

If you sang the right tune in another key than the music, the result says **Right tune, other key**, shows what the take is worth in your key, and offers to move the song there in one click. Listening back plays the music in the key you sang in.

## What the score means

| Part | Weight | Question it answers |
|---|---|---|
| Pitch | 40% | How close were your notes? |
| Notes hit | 25% | How many did you really hit? |
| Timing | 15% | Did you come in with the singer? |
| Completion | 10% | How much of it did you sing? |
| Steadiness | 10% | Did your long notes stay still? |

**Grades:** S from 95, A from 85, B from 70, C from 50, and D below that.

- Singing a whole octave lower or higher is fine. You are scored in your own octave.
- Singing in another key is fine too: move the song to it, or choose *No music*.
- A take counts as your **best** when it covers at least half of the song.
- **How strict** in Settings changes how close counts as a hit.

## How to practice

1. Listen to the song once without singing.
2. Sing it *With the singer*.
3. Open **Overview** and compare your weakest line using **Singer** and **You**.
4. Choose **Practice your weakest part**, three or four times.
5. Sing the whole song again, then try *Music only*.

Ten minutes every day helps more than an hour once a week. Stop if your throat hurts.

## Progress

- **In a row:** how many days you have sung without a break.
- **Days you sang:** the last 12 weeks.
- **Takes:** open one to see its full result again. The **star** protects its recording when you delete recordings.

## Settings

| Setting | What it does |
|---|---|
| Theme | Aurum, Crimson, Jade, Nocturne or Pearl (the light one) |
| Effects | Less movement, if your computer struggles |
| Key style | How notes, keys and your voice look while you sing. Each card shows it moving |
| Lyrics size | Larger words on the singing screen |
| Your range | The voice test, and what it found |
| Microphone | Choose and test it |
| How strict | Gentle, Normal or Strict. Applies to new takes |
| Start songs with | The singer, music only, or no music |
| Daily goal | Minutes of singing per day |
| Keep my recordings | Off means there is nothing to listen back to |
| Download history | All your scores as a table for Excel |
| Delete recordings | Frees space. Scores and starred recordings stay |
| Delete my history | Removes all takes for good |

## When something goes wrong

| What you see | What to do |
|---|---|
| "The Singit engine isn't running" | Start `start.ps1` again. The page reconnects by itself |
| "Singit was updated, but its engine is still running the old version" | Stop the engine, then start it again |
| "Microphone access was blocked" | Click the icon next to the web address and allow the microphone |
| "Another program is using the microphone" | Close Teams, Zoom or Discord |
| "We couldn't hear you singing" | Test the microphone in Settings, and choose the right one |
| A song can't be downloaded | Try another video of it, or add it as a file |
| "We couldn't find a clear singing voice" | The song has no clear lead singer. Choose another |
| The lyrics are from another song | **Change**, then search, or paste your own |
| The score seems too low | Wear headphones. If you sang in another key, the result says so and offers to move the song |
| "Moving the music" takes a while | Only the first time for each key, about 20 seconds |

**Songs that work less well:** duets, rap, and songs with many voices at once. Singit follows one voice.

## Your privacy

Your voice, scores and songs stay on your computer. Only two things use the internet: downloading a YouTube song you add, and looking up its lyrics, which sends the title and artist.

YouTube downloading is for personal practice only.

## See also

*Music words* for every music term, [Singit flows](flows.md) for pictures, [Singit developer guide](developer-guide.md) for how it is built

Names in *italics* under "See also" and in the text are notes in the Singit folder of the Obsidian vault.
