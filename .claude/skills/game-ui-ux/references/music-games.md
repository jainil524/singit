# Music and singing screens

Read this when a screen shows notes, keys, pitch or lyrics in time with sound.

## The playfield

- **Pitch is height or position on a keyboard, time is the other axis.** Keep one mapping on every screen of the app, so
  people learn it once.
- **The keyboard is the anchor.** Draw it fixed at the edge where notes arrive. It names the rows, shows what to sing now
  and shows what is being sung. Without it, bars float in space.
- **Fix the range for the whole song.** Use the song's lowest and highest note plus two steps. Pin rare outliers to the
  edge. Wide songs get thinner rows, not a moving camera.
- **The line of now never moves** and is the brightest edge on the field.
- **Show four to seven seconds ahead** for singing. Less leaves no time to breathe, more makes notes tiny.
- **Leave some past visible.** Singers correct themselves by seeing the last second or two.

## Judging

- Show the voice where it really is, and the distance to the target as a direction (up or down), not only a number.
- Forgive octaves. Say so once, calmly.
- Voice tracking flickers. Smooth the actor for drawing (about 60 to 100 ms), never the judgment.
- Show silence as silence: the actor fades out in place, it doesn't drop to zero.

## Sync

- One clock for song, recording and picture. Headphones, especially Bluetooth, add delay: measure or correct it.
- Highlights should appear on the beat or slightly early, never late.

## Lyrics

- The current line stays in one place. The next line is visible but quieter.
- Fill the line in time with the singing. Long lines shrink or wrap inside reserved space. They never push the playfield.

## Keys and notes as objects

States to draw for a **note**: coming, next, active, being hit (partly filled), completed, partly hit and past, missed and
past. For a **key**: idle, target now, target next, sung on pitch, sung off pitch, outside the person's range.

A note has a head (when to start) and a tail (when to stop). Singers need both. Mark the head, and let long notes look long.
