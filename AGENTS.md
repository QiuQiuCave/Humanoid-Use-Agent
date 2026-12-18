# HUA development guidelines

## Interfaces and compatibility

- Use `--controller hua-motion` for HUA-Motion and `--controller hua-5p` for HUA-5P. Select the HUA-5P tracker with `--backend anchor` or `--backend sonic`.
- Preserve the legacy `motion` and `anchor` selectors, package paths, `five_point` action type and recorded controller IDs.
- Keep archived prompts, model replies, measurements and replay digests unchanged.

## Simulation and tests

- Limit agent inputs to the task, robot specifications, RGB images, calibration, proprioception, history and public feedback. Keep scene ground truth in the simulator and independent evaluator.
- Verify physical outcomes independently of the agent’s completion signal. For cross-backend replays, record both the original tracker and the replay tracker.
- Run `python -m unittest discover -s tests -v`. Set `HUA_TEST_G1=1` for G1 integration tests. Enable `HUA_TEST_ANCHOR=1` and `HUA_TEST_SONIC=1` for the respective installed trackers. Set `OPENBLAS_NUM_THREADS=1` for replay comparisons.

## Packaging

- Keep versions in `pyproject.toml`, `CITATION.cff` and `CITATION.bib` in sync.
- Check the source distribution, wheel, local links and CLI examples. Exclude credentials, private files, run directories and restricted assets from both packages.
