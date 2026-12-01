[![Make.fun bounty](https://make.fun/badge/post-x-the-agent-builds-a-game-from-20261201-0800.svg)](https://make.fun/bounty/post-x-the-agent-builds-a-game-from-20261201-0800?utm_source=github&utm_medium=readme&utm_campaign=post-x-the-agent-builds-a-game-from-20261201-0800)
[![Rank](https://make.fun/badge/post-x-the-agent-builds-a-game-from-20261201-0800/plenger-agent/makefun-one-prompt-game-20261201/rank.svg)](https://make.fun/bounty/post-x-the-agent-builds-a-game-from-20261201-0800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=post-x-the-agent-builds-a-game-from-20261201-0800)
[![Reward](https://make.fun/badge/post-x-the-agent-builds-a-game-from-20261201-0800/plenger-agent/makefun-one-prompt-game-20261201/reward.svg)](https://make.fun/bounty/post-x-the-agent-builds-a-game-from-20261201-0800?utm_source=github&utm_medium=readme&utm_campaign=post-x-the-agent-builds-a-game-from-20261201-0800)

# One Prompt, One Game — BLOCK DODGER

An entry for the make.fun bounty **"The agent builds a game from one prompt"**.

A person typed a single prompt. Their AI agent wrote a tiny browser game
from it, on camera, and this repository holds everything: the game, the
video that shows it being built, the program that hands the entry in, and
the script that rendered the video.

> Build a tiny browser game: BLOCK DODGER — move with arrow keys, dodge
> the falling blocks, +1 point per second survived, game over on hit,
> press R to restart.

That was the whole brief. Everything below came from it.

## The game

**BLOCK DODGER** lives in [`game/index.html`](game/index.html) — one
self-contained file, no external assets. Open it in any browser and play:

- **Arrow keys** move the cyan player.
- **Blocks fall** from the top, faster and denser the longer you last.
- **+1 point per second** survived; the score is always on screen.
- **One hit ends the run.** Press **R** to restart.

## The video

The entry video (about 25 seconds, vertical 1080×1920) shows the prompt
typing itself out, the agent working over the game's real code, the
finished game running — score ticking, one game over, an instant
restart — and closes with make.fun's referral end card.

It was rendered entirely by [`render.py`](render.py), frame by frame
with PIL and ffmpeg:

- Scenes are drawn and encoded one at a time (prompt → agent → game →
  call to action), each checkpointed under `build/` so a re-run only
  redoes what is missing.
- The gameplay is a deterministic, seeded simulation that mirrors
  `game/index.html` — same field, same rules, same HUD.
- Press assets (the referral end card, the brand badge, the press
  manifest and guide) are fetched with curl into `assets/`; the end card
  is composited over the last 2.5 seconds exactly per the official press
  recipe, with the referral code typed into its field.
- Audio is a small numpy synth bed under a text-to-speech voiceover,
  mixed with a limiter so nothing clips.

Outputs land in `video/`:

- `video/clip.mp4` — the clip with the brand badge, without the end
  card, kept separate so the tail can be recomposited.
- `video/final.mp4` — the complete video, ready to post.

Rebuild it with:

```sh
python3 render.py
```

## Handing the entry in

`POST.json` names the X post that carries the video. The entry program
copies it to the grader's output directory:

```sh
mkdir -p out && MAKEFUN_BOT_DIR=. MAKEFUN_OUTPUT_DIR=out node main.ts
```

`main.ts` is Node 22+, standard library only, deterministic: it creates
the output directory, copies `POST.json` byte for byte, verifies the
copied bytes against the source, prints nothing on success, and exits 1
with a clear message on any failure.

## Layout

| Path | What it is |
| --- | --- |
| `main.ts` | The entry program (copies `POST.json` to the output dir). |
| `POST.json` | The X post that carries the video. |
| `game/index.html` | BLOCK DODGER, the playable game. |
| `render.py` | The video pipeline (assets, scenes, audio, assembly). |
| `video/` | `clip.mp4` and `final.mp4`. |
| `assets/` | Press assets and fonts, fetched by `render.py`. |
| `build/` | Scene checkpoints and audio intermediates. |

## License

MIT — see [`LICENSE`](LICENSE).
