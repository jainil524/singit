# Singit flows

How Singit works, as pictures. The first is for everyone, the rest go deeper.

To use them in Miro, paste the files from [miro](miro/) into **Formats**, **Diagram**, **Build with code**.

## 1. What you do

```mermaid
flowchart TD
    Start([Open Singit]) --> Choice{What do you want to do?}

    Choice -->|Sing anything| F1[Freestyle:<br/>Start singing]
    F1 --> F2[See your note live on the circle]
    F2 --> F3[Finish and see report]

    Choice -->|Sing a song| S1{Is it in your library?}
    S1 -->|No| S2[Add it: YouTube link,<br/>playlist or your own file]
    S2 --> S3[Singit prepares it once]
    S3 --> S4[Choose the song]
    S1 -->|Yes| S4
    S4 --> S5[Pick: with the singer or music only]
    S5 --> S6[Sing along with lyrics and notes]
    S6 --> S7[Finish and score]

    F3 --> R[Your result:<br/>score, advice and listening back]
    S7 --> R
    R --> P{What next?}
    P -->|Practice the song| S6
    P -->|Done for today| H[Saved under Progress]
```

## 2. The parts of the app

```mermaid
flowchart LR
    You((You)) -->|voice| Mic[Microphone]
    subgraph PC[Your computer]
        Mic --> Page
        subgraph Page[Web page, in your browser]
            Live[Live note finder]
            Screens[Screens, stage and charts]
        end
        subgraph Engine[Engine, in Python]
            API[API]
            Prep[Song preparation]
            Score[Scoring and advice]
        end
        Page <-->|/api| API
        API --> Prep
        API --> Score
        DB[(Database:<br/>songs, lyrics, scores, settings)]
        Files[(Files:<br/>music and your recordings)]
        Prep --> DB
        Score --> DB
        Prep --> Files
        Score --> Files
    end
    Prep -.->|only when you add a link| YT[YouTube]
    Prep -.->|title and artist only| LRC[Lyrics service<br/>lrclib.net]
```

Your voice never leaves the computer.

## 3. Preparing a song

```mermaid
flowchart TD
    A[YouTube link or playlist] --> B[Wait for download]
    B --> C[Download the sound]
    U[Your own file] --> D
    C --> D[Wait for preparation]
    D --> E[Split the voice from the music<br/>Demucs]
    E --> F[Save the music without the singer]
    E --> G[Find the singer's notes<br/>50 times per second]
    G --> H{Clear singing found?}
    H -->|No| X[Show why it failed]
    H -->|Yes| I[Save the melody]
    I --> K[Ready to sing]
    I --> J[Look up lyrics and<br/>line them up with the voice]
    J --> L[Show them while you sing]
```

Downloading and preparing run side by side. While one song is being prepared, the next one already downloads. If you close Singit, unfinished songs continue at the next start.

## 4. Singing a song and getting a score

```mermaid
sequenceDiagram
    actor You
    participant Page as Web page
    participant Engine
    participant Data as Database and files

    You->>Page: Sing this song
    Page->>Engine: Get melody, lyrics and music
    Engine-->>Page: Melody, lyrics and music
    loop While you sing
        You->>Page: Voice
        Page-->>You: Your note against the singer's note
    end
    You->>Page: Finish and score
    Page->>Engine: Recording and where the song started
    Engine->>Engine: Find every note you sang
    Engine->>Engine: Remove the sound delay
    Engine->>Engine: Forgive whole octaves
    Engine->>Engine: Compare note by note
    Engine->>Data: Save score, report and recording
    Engine-->>Page: Score, advice and parts to practice
    Page-->>You: Your result
```

## 5. How one note is judged

```mermaid
flowchart TD
    A[One note of the singer] --> B{Did you sing during<br/>at least 30% of it?}
    B -->|No| M[Missed]
    B -->|Yes| C[Take the middle of what you sang]
    C --> D{How far from<br/>the singer's note?}
    D -->|Within the limit| H[Hit]
    D -->|Lower| L[Too low]
    D -->|Higher| S[Too high]
```

The limit is set by **How strict** in Settings: Gentle 70 cents, Normal 50, Strict 30. A cent is one hundredth of a semitone.

> **The gap this shows**
>
> "The singer's note" is fixed. If you sing the whole song a few steps lower, every note lands on *Too low*, although the tune is right. The plan to fix this is in *Singing in your own key*.

## 6. What the score is made of

```mermaid
flowchart LR
    P[Pitch 40%] --> O((Overall))
    N[Notes hit 25%] --> O
    T[Timing 15%] --> O
    C[Completion 10%] --> O
    S[Steadiness 10%] --> O
    O --> G[S from 95<br/>A from 85<br/>B from 70<br/>C from 50<br/>D below 50]
```

Freestyle has no song to compare with, so it uses accuracy 60%, steadiness 30% and the share of notes in tune 10%.

## See also

[Singit user guide](user-guide.md), [Singit developer guide](developer-guide.md)

Names in *italics* under "See also" and in the text are notes in the Singit folder of the Obsidian vault.
