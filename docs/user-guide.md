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
2. Go to **Freestyle** and choose **Start singing**. Hold a comfortable note and watch the circle.
3. Choose **Finish and see report**.
4. Go to **Songs**, add one song you know well, and sing it.

## Freestyle

The circle shows the 12 notes. The light shows yours, and the number shows how far you are from its center. Choose **Finish and see report** when you are done, or **Cancel** to throw the take away.

The result has three tabs:

- **Overview:** your score, and the recording to listen back to.
- **Advice:** what went well and what to practice.
- **Your voice:** your range, key, vibrato and longest breath in this take.

## Songs

### Add songs

Choose **Add songs**, then:

- paste a YouTube link and choose **Add this song**, or
- paste a playlist link and choose **Add whole playlist** (up to 50 songs), or
- choose **Choose files**, or drop files anywhere on the page.

A song can be up to 12 minutes long. Preparing it takes a little over half its length, so about two and a half minutes for a four-minute song. It happens only once per song. You can sing other songs meanwhile, or close Singit and let it continue next time.

### Before you sing

- **Backing:** *With the singer* is easier. *Music only* is the real test.
- **The gold melody:** click anywhere on it to start from that point.
- **Lyrics:** are they wrong? Choose **Change**. Too early or too late? Use **Earlier** and **Later**.
- **Range:** compares the song's notes with the notes from your last freestyle take, and tells you if another octave suits you better.

### While you sing

The notes come towards you. Below them, **Sing this** is the note to sing, **You** is the one you are singing, and the pointer between them shows whether you are too low or too high. During a long intro, use **Skip to the singing**.

**Finish and score** ends the song early and scores what you sang. **Cancel** saves nothing.

### Your result

- **Overview:** the score and every line you sang. Play your recording with the **Music**, with the **Singer**, or **Only you**. On each line, **Singer** and **You** let you hear the difference, and **Practice** takes you straight to that line.
- **Advice:** tips, and the parts worth practicing.
- **Every note:** each note, with the ones that cost you most.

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
- A take counts as your **best** when it covers at least half of the song.
- **How strict** in Settings changes how close counts as a hit.

> **Singing in another key is not supported yet**
>
> If you move a song a few steps up or down to suit your voice, most notes count as too low or too high, although the tune is right. Until this is built, choose songs near your range. See *Singing in your own key*.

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
| Lyrics size | Larger words on the singing screen |
| Microphone | Choose and test it |
| How strict | Gentle, Normal or Strict. Applies to new takes |
| Start songs with | The singer, or music only |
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
| The score seems too low | Wear headphones, and check whether you sang in another key |

**Songs that work less well:** duets, rap, and songs with many voices at once. Singit follows one voice.

## Your privacy

Your voice, scores and songs stay on your computer. Only two things use the internet: downloading a YouTube song you add, and looking up its lyrics, which sends the title and artist.

YouTube downloading is for personal practice only.

## See also

*Music words* for every music term, [Singit flows](flows.md) for pictures, [Singit developer guide](developer-guide.md) for how it is built

Names in *italics* under "See also" and in the text are notes in the Singit folder of the Obsidian vault.
