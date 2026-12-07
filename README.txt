LOCAL LLM BENCHMARK RUNNER — v1.1

Run benchmark_runner.py (not benchmark_hardware.py).

v1.1 fixes
- Passes the exact selected model ID directly to benchmark_speed.py.
- Removes the second model-selection menu in automated mode.
- Passes tests, temperature, repeats, and session ID as explicit CLI arguments.
- Shares the same session ID between speed and hardware reports.
- Standalone benchmark_speed.py remains interactive when run without arguments.

Files
- benchmark_runner.py: automated controller; start here
- benchmark_speed.py: speed benchmark
- benchmark_hardware.py: hardware monitoring helpers / standalone monitor
- config.json: LM Studio endpoint and defaults
- results/: generated reports

Run:
  python benchmark_runner.py

Quick Run defaults: 100, 500, 2000 tokens; temperature 0.0; 3 repeats; 1-second hardware sampling.

Requirements: Windows, Python 3.10+, LM Studio 0.4.0+ with server enabled, NVIDIA driver/nvidia-smi, and requests.

Already-loaded models are reused and not unloaded. Models loaded by this runner are unloaded by their returned instance_id. Hardware metrics are system-wide, not per-process.

Validation: Python syntax compilation passed. Actual LM Studio integration must be tested on the target PC.
