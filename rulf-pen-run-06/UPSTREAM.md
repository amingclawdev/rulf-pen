# Simulation inputs

This preview uses the [public CPU pen experiment](https://github.com/Trinkle23897/beating-neural-nets/tree/bbf62bc062c414a93d293769867ca0a9adfae2ae/unitree) by Jiayi Weng. We extended the observation model to include simulator state, pen diameter and forecasts. Results from this project should be kept separate from the original one-observation challenge.

The archive does not bundle the upstream evaluator, pose source or compiled scene. With your permission, running `prepare.py --fetch` uses curl to retrieve three inputs at that revision over HTTPS. To work offline, pass `--from-dir PATH` with a local copy of its unitree directory containing the Git LFS materialized scene. The script verifies the three digests before writing. It never executes the downloaded code during preparation.

- `scene.npz` supplies the hand, pen and friction data. See the included [pen scene notice](licenses/pen-spin.txt) and [robot notice](licenses/robot.txt).
- `eval.py` supplies the reset, camera observation and pen-axis definitions.
- `365b.py` supplies the first motion. The local conversion adjusts joint 17 on poses six and seven by −1 and +3 table units and the phase by −0.750. The resulting start file must exactly match the frozen experiment.
- Python, MuJoCo, NumPy and other packages are obtained separately. See their distributions for the applicable notices.

Use trusted local files. The simulation executes upstream Python code as well as the included frozen rule implementations. The observations and simulation stay local after setup. No model account or model call is required.
