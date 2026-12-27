# HanziTales

**I learned English through stories.** First came interactive story games on my phone,
then novels on an iPad, with the book on one half of the screen and a translator on the
other. I looked up the same words again and again until they stuck.

With Mandarin, that is harder. You can't sound out a character you have never seen, and
the books I want to read are far above my level. So I built the reader I wished I had:
stories about whatever I choose, with words I can handle, where every word is one click
away.

## What it is

Adaptive Mandarin stories for beginners. An LLM writes each scene, and plain
code checks that the learner can actually read it.

![The reader, with the engineering trace open](docs/reader.png)

## Results

20 scenes, written by DeepSeek V4.1 Flash, checked for plot holes by Claude Haiku
5.5 and graded by GPT-6 Luna:

| | Scenes | Pass | Leaked words | Review words used | Naturalness | Coherence | Cost per scene | Time |
|---|---|---|---|---|---|---|---|---|
| prompt only | 20 | 6 | 2.6% | 98% | 3.70 | 3.95 | $0.0008 | 17s |
| + word list | 20 | 13 | 0.9% | 97% | 3.65 | 3.95 | $0.0007 | 13s |
| + loop | 20 | 20 | 0.0% | 97% | 3.60 | 3.90 | $0.0008 | 14s |
| + critic | 20 | 20 | 0.0% | 95% | 3.90 | 3.90 | $0.0014 | 21s |

- **The loop is what makes scenes readable:** 20 of 20 pass, against 13 with the
  word list alone. The validator also defines "pass", so this shows that the loop
  converges, not that the stories are good.
- **The plot critic helps, but less than hoped.** It changed 16 scenes. In a blind
  comparison in both orders, the new version won 10 times, tied 6 and never lost.
  The 1 to 5 coherence grade did not move, so its fixes are small ones: unclear
  speakers, choices that do not fit the ending.
- On 12 labelled scenes run 3 times each, the critic found the plot hole in 18 of
  18 runs and wrongly complained about a good scene in 3 of 18 (`evals/critic.py`).
- Grades come from a model and have not been compared with a human reader yet.
- In an earlier run the model wrote a whole scene in traditional characters.
  The validator caught it and the loop fixed it.

Reproduce with `.venv/bin/python evals/run.py` (about $0.07, stops at $0.20).

## Run the reader

Needs Python 3.12+, Node and an [OpenRouter](https://openrouter.ai) key.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
cp .env.example .env   # then add your key
(cd web && npm install && npm run build)
.venv/bin/hanzi-web    # http://localhost:8000
```

The reader is a small visual novel: one line at a time, with drawn scenes and
characters that code picks from the words in the text, and the computer's own
Mandarin voice, all dressed as a website from 2003. The interface is in Portuguese. Each chapter teaches up to 3
new words, brings back words you marked for review, and continues from your choice. The server is for
local use only: it has no login, and anyone who reaches it spends your credits.

The radio in the corner plays official videos through YouTube's own player. Nothing is
requested from YouTube until you turn it on, and the music gets quieter while the
Mandarin voice speaks. Open the app as `localhost`: record labels block bare IP addresses.

## Reading levels

New stories can be written for HSK 1 (294 words), 2 (491) or 3 (978). The level sets
the allowed words and how the text is written: longer scenes and sentences, and more
connected ideas (`levels.py`). A story keeps its level, and words taught in a harder
story do not count as known in an easier one.

The same two premises, one opening chapter per level:

| | Characters per sentence | Words outside HSK 1 | Passed the check | Time to start |
|---|---|---|---|---|
| HSK 1 | 9 to 11 | 3 to 6% | 2 of 2 | 54 to 74s |
| HSK 2 | 12 | 28% | 2 of 2 | 81 to 98s |
| HSK 3 | 18 to 19 | 39 to 41% | 2 of 2 | 94 to 126s |

HSK 2 and 3 are experimental: this shows that the levels differ, not that the stories
are good. Every other result in this file is for HSK 1. The validator checks words, not
grammar, so nothing stops a scene from using a structure above the level.

## Validator

```bash
.venv/bin/hanzi-validate "小明喝咖啡。经济很好。" --names 小明 --new 咖啡
.venv/bin/pytest
```

It measures two things separately:

- **Leaks:** words outside the learner's known and allowed new words. Target: 0.
- **New-word density:** how much of the scene is new, even if allowed. Default limit: 5%.

Chinese has no spaces, so the text is segmented with jieba first. Two cases need care:

- jieba glues words together (三个, 看书). These are split and checked by parts.
- Some words are more than their characters (马上 is "right away", not "on a horse").
  HSK words must be known as a whole, except those in `data/transparent.txt`.

### Known limits

- It checks words, not grammar or which meaning of a word is used.
- A non-HSK compound made of known words is accepted, even if its meaning is not obvious.

## Story loop

```bash
.venv/bin/hanzi-story "小明 finds a cat at school" --names 小明 --new 咖啡
```

This calls a paid API through [OpenRouter](https://openrouter.ai) and prints what
the scene cost. The default is a DeepSeek model; try others with `--model`, for
example `--model anthropic/claude-haiku-5.5`.

The model writes a scene, the validator checks
every line (choices included), and the model rewrites only the lines that
failed, up to 3 times. Code applies the rewrites, so lines that already passed
cannot change. If nothing passes, the attempt closest to passing is returned
and marked as failed.

Once the vocabulary passes, a second model reads the scene once for plot holes.
Its fixes go through the same vocabulary check before they are accepted.

It is a workflow with LLM steps, not a multi-agent system: code makes every
routing decision.

## Culture stories

People often say only 塞翁失马 ("the old man at the border lost his horse") and
expect you to know the rest. Ten expressions in `data/culture.json` get a story in
four chapters: someone says it without explaining, the legend is told, today's
situation turns around, and the reader uses it.

- A planner (`planner.py`) decides the plot first, with no vocabulary limit. The
  writer then tells one chapter at a time.
- The model never supplies the origin of an expression. Each card has hand-written
  facts and a source; the six legends quote the classical text. Where an origin is
  unknown or disputed, the card says so.

Which first two chapters make a reader more eager for chapter 3? Ten premises,
judged blind by a model, a win only if picked in both orders (`evals/stories.py`):

| | Wins | Losses | Ties |
|---|---|---|---|
| plan vs. no plan | 7 | 2 | 1 |
| plan + culture vs. no plan | 7 | 2 | 1 |
| plan + culture vs. plan | 3 | 2 | 5 |

- Planning helps. Culture does not make stories more gripping than a plan alone:
  it is there for what it teaches.
- It is a small sample, and no human has judged it yet.
- All 60 chapters stayed within the vocabulary, but simple words bend the legends.
  The judge found every fact told in 7 of 10; the worst, 狐假虎威, kept 2 of 4.
- Changed since that run, and not measured by it: the legends got a few missing
  words (大王, 跑, 先). The three weakest, retold twice each, went from 2/4, 3/4 and
  2/3 facts to 4/4 or 3/4, 4/4 and 3/3.
- Cost of two chapters: $0.0014 without a plan, $0.0051 with one, $0.0083 with culture.

Free stories are planned the same way. The reader can choose the names, and a plan
may ask for up to 3 extra words per chapter (国王, 比赛), which are accepted only if
the HSK dictionary can explain them.

## Next

- [ ] Rerun the story comparison with the new word rules
- [ ] Compare the judge with a fluent human reader
- [ ] Compare more models
- [ ] Schedule reviews (FSRS) instead of a manual list
- [ ] Public demo with pre-generated stories

## Credits

Word lists from [complete-hsk-vocabulary](https://github.com/drkameleon/complete-hsk-vocabulary) (MIT).

Code under the [MIT License](LICENSE).
