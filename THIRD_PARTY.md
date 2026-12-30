# Credits and scope

The Apache-2.0 grant covers original Pen Lab material. Preserve the notices of the projects below. External software and its documentation retain their own terms.

## Simulation

We build on [Jiayi Weng's original experiment](https://trinkle23897.github.io/beating-neural-nets/) and its [fixed Unitree source revision](https://github.com/Trinkle23897/beating-neural-nets/tree/bbf62bc062c414a93d293769867ca0a9adfae2ae/unitree). The preparation command downloads `eval.py`, `scene.npz` and `365b.py` on request, verifies their digests and constructs a modified starting motion locally. The evaluator and motion code execute during simulation. These inputs and the generated motion are outside this source distribution. See the runner's `UPSTREAM.md` for the modifications and offline setup.

The runner includes these attribution files for the separate simulation assets.

- `licenses/pen-spin.txt` · Unitree Dex5s Pen Spin contributors, BSD 3-Clause.
- `licenses/robot.txt` · HangZhou YuShu TECHNOLOGY CO.,LTD. (Unitree Robotics), BSD 3-Clause.

These notices apply to their respective assets. They do not assert permission to redistribute the separate evaluator or controller. CPython, MuJoCo, NumPy and the other packages in `requirements.lock` are installed separately.

## Companions

The matching K0 DP1 archive retains its own LICENSE and NOTICE files, including the exclusions for branding, artwork and screenshots. The Rulf protocol preview is a separate discussion draft. Neither companion archive is part of the Pen Lab source license. No endorsement by upstream projects is implied.
