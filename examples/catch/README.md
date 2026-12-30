# Catch one pen

Start with a simulated drop that defeats all 195 opening moves. Can a switch in midair rescue it? This small, editable example uses standard pen 0304. You can run it from this folder in GitHub's source checkout or from the separate [Catch ZIP](https://github.com/amingclawdev/rulf-pen/releases/download/v0.6.1-preview.2/rulf-pen-catch-06.zip). Neither K0 nor a model account is required.

## 1. Recompute the decision offline

Open a terminal in the folder containing `catch.py`. With Python 3.10 or later run

```sh
python3 -IBS catch.py
python3 -IBS catch.py --pair 0049
```

The program runs four frozen rules on previously measured forecasts. It checks the computed decision against a separately stored digest. On 0304 the controller screened eight opening candidates, generated 288 combinations and stopped after previewing 15 of them. Three combinations qualified. Plan #11 starts with opening move #112 and switches at 300 ms. On 0049, nothing qualifies. Keeping a failure visible is part of this example.

No motion is simulated in this step. The forecast row numbers refer to one specific version of the menu.

## 2. Change one choice

```sh
python3 -IBS catch.py --try-rule
```

The second decision runs [strategy.py](strategy.py) on the same qualified plans. Its starting policy prefers the first eligible plan, #10. Plans #10 and #11 switch at the same instant but apply opposite thumb pulses. Replace `return index` with `return (-tail, -turns, effort, index)` and try again. Lower values rank first. With no eligible plans, the ranking function cannot force an intervention.

Local code is loaded only with `--try-rule`. Review it before running. The script identifies the local source by digest. It never writes a modified rule into the frozen distribution.

## 3. Run the full motion

To find out whether the hand actually catches the pen in simulation, run a new 60-second CPU simulation for each controller.

```sh
bash simulate.sh --try-rule
```

This command needs Bash, CPython 3.12 with venv, curl and internet access on first use. It creates a private `.catch-venv` beside the example, installs the pinned Python packages, fetches three files at a pinned upstream revision, checks their digests and builds the starting motion locally. The simulation executes upstream Python code. Review the runner's `UPSTREAM.md` first. For a prepared environment, set `CATCH_PYTHON` to its Python executable and `CATCH_INPUTS` to a local upstream directory with `eval.py`, `365b.py` and the complete `scene.npz`.

The output gives floor contact, net turns, pass or failure and a trajectory digest. On the reference platform, the previous motion reached the floor at 355 ms. The round-six motion finished 30.41 turns without reaching the floor. On the same machine, the bundled local ranking selected #10 and reached 30.36 turns. Both plans caught this pen. Other starts can behave differently. A pass requires contact with the pen, no floor contact for 60 seconds and at least ten net turns. Close contacts can differ by platform.

Use `bash simulate.sh --pair 0049` for the failure. These two examples were disclosed after evaluation. Changing the ranking here creates a local exercise only. It cannot change the recorded blind results or a K0 station.
