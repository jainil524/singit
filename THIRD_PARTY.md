# Third-party software

Singit uses these projects. Thank you to everyone who made them.

## Engine (Python)

| Project | What Singit uses it for | License |
|---|---|---|
| [FastAPI](https://github.com/fastapi/fastapi) | The engine's API | MIT |
| [Uvicorn](https://github.com/encode/uvicorn) | Runs the engine | BSD-3-Clause |
| [python-multipart](https://github.com/Kludex/python-multipart) | Receives recordings and files | Apache-2.0 |
| [librosa](https://github.com/librosa/librosa) | Pitch tracking (pYIN) and audio tools | ISC |
| [NumPy](https://numpy.org/), [SciPy](https://scipy.org/) | Number crunching | BSD-3-Clause |
| [Numba](https://numba.pydata.org/) | The faster pitch decoder | BSD-2-Clause |
| [soundfile](https://github.com/bastibe/python-soundfile) | Reading and writing WAV files | BSD-3-Clause |
| [PyAV](https://github.com/PyAV-Org/PyAV) | Decoding audio, saving recordings as Opus. Its wheels include FFmpeg libraries under the LGPL | BSD-3-Clause |
| [Demucs](https://github.com/facebookresearch/demucs) | Separating the singer from the music | MIT |
| [PyTorch](https://pytorch.org/) | Runs Demucs | BSD-style (see its license) |
| [python-stretch](https://github.com/gregogiudici/python-stretch), with [Signalsmith Stretch](https://github.com/Signalsmith-Audio/signalsmith-stretch) | Moving music to another key | MIT |
| [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) | Provides the ffmpeg program | BSD-2-Clause. The ffmpeg program it downloads is under the GPL |
| [Rubber Band](https://breakfastquay.com/rubberband/), inside that ffmpeg | Moving the singer's voice to another key | GPL |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Downloading songs from links you add | Unlicense |

## Web page

| Project | What Singit uses it for | License |
|---|---|---|
| [Vue 2](https://github.com/vuejs/vue) | The screens | MIT |
| [Vite](https://github.com/vitejs/vite) | Builds and serves the page | MIT |
| [Anek Latin and Anek Devanagari](https://github.com/EkType/Anek), through [Fontsource](https://fontsource.org/) | The type | SIL Open Font License 1.1 |

## Services

| Service | What is sent |
|---|---|
| [LRCLIB](https://lrclib.net/) | The title and artist of a song, to find its lyrics |
| YouTube | Only when you add a link yourself |

## Note on sharing

Singit runs the ffmpeg program as a separate tool and doesn't include it in this repository. Anyone who ships Singit as an installer must follow the GPL for the ffmpeg program they include, or replace it.
