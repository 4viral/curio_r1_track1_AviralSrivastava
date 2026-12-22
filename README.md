# Curio recruitment kit

Everything you need for Round 1. Needs Python 3.10+ and Pillow only. The tasks PDF has the full brief.

```bash
python -m pip install -r requirements.txt   # Pillow; add networkx yourself if you want it
python smoke_test.py                         # checks the kit runs on your machine
python run_agent.py --agent example_agents/keyboard_agent.py   # play the practice house yourself
python run_agent.py --agent example_agents/random_agent.py     # a random baseline
```

## What is here
| path | for |
|---|---|
| `docs/interface_contract.md` | The formats every component shares. **Read this first.** |
| `round1/track1_memory/` | `prior_experiences.json`, two current-run logs, `test_situations.json`, `starter/` |
| `round1/track2_decision/` | `scenarios.json` (7 required + 4 stretch), `prior_experiences.json`, `starter/` |
| `round1/track3_spatial/` | `observations.jsonl` (23 observations from a hidden house) + images, `starter/` |
| `round1/common/` | Standard demo output format used by every `starter/run_demos.py` |
| `curio_env/` | The simulated house world and fake vision. Optional in Round 1, handy for extra tests. |
| `layouts/practice.json` | A practice house for the simulator. |
| `run_agent.py` | Runs any agent and writes `runs/<name>/log.jsonl`, images and evidence. |
| `AI_USE_TEMPLATE.md`, `DEVLOG_TEMPLATE.md`, `DECISIONS_TEMPLATE.md`, `agent/` | Templates for the Round 1 submission. |

**Don't read `layouts/*.json` from your agent.** That is the hidden map. Your agent may only use what
`env.reset()`, `env.step()` and `FakeVision.detect()` return.

## Round 1 starters
```bash
cd round1/track1_memory && python starter/run_demos.py    # writes outputs/demo_*.json
```
Every demo starts as `not_implemented`. Make them all `ok`.

## Round 1 submission checklist
AI use is required. Submit one GitHub repository named `curio_r1_<track>_<yourname>` with its full
commit history. The tasks PDF (pages 09-11) explains each item.

- [ ] Code, inputs and `outputs/demo_*.json`
- [ ] `tests/`: your own scenarios and the script that computes your numbers
- [ ] `README.md` with run commands and a link to your screen recording
- [ ] `writeup.md` or `writeup.pdf`: design, results, ablation, three failures, what next
- [ ] `DEVLOG.md` and `DECISIONS.md`
- [ ] `agent/SETUP.md`, `agent/logs/`, and the agent's instruction and config files
- [ ] `AI_USE.md`

## Track 3 data, quick look
```python
import json
obs = [json.loads(l) for l in open("round1/track3_spatial/observations.jsonl")]
print(obs[0]["location_id"], obs[0]["pose"], [d["label"] for d in obs[0]["detections"]])
```
Things change during the sequence. Notice them.
