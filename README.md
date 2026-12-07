# Local LLM Speed Benchmark

A lightweight Python-based benchmarking tool for measuring the inference speed of locally hosted Large Language Models (LLMs) through **LM Studio's OpenAI-compatible API**.

The project helps you evaluate and compare local LLM performance using practical metrics such as Tokens Per Second (TPS) and Time To First Token (TTFT).

## Features

- **Automatic Model Discovery:** Retrieves available models from the LM Studio API.
- **Interactive Benchmarking:** Select a model and configure benchmark tests directly from the terminal.
- **Multiple Token Limits:** Run tests with different maximum output token limits.
- **Configurable Repetitions:** Repeat each test to obtain more reliable measurements.
- **Temperature Control:** Configure sampling temperature for benchmark runs.
- **Performance Metrics:** Measure generation speed, TTFT, and execution time.
- **Statistical Analysis:** Calculate average and median performance across repeated runs.
- **Exportable Reports:** Save raw benchmark results and summaries in CSV and JSON formats.
- **Partial Results Recovery:** Preserve completed measurements if a benchmark is interrupted or encounters an error.

## Requirements

- Python 3.10 or newer
- [LM Studio](https://lmstudio.ai/)
- A locally available language model loaded or accessible through LM Studio
- LM Studio Local Server enabled
- Python dependency: `requests`

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/moataz-sayed-q/local-llm-benchmark.git
cd local-llm-benchmark
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure LM Studio

1. Open LM Studio.
2. Load the model you want to benchmark.
3. Start the Local Server.
4. Check the API address and port.

The default configuration uses:

```text
http://localhost:1235/v1
```

If your server uses a different address or port, update `base_url` in `config.json`.

## Usage

Run the benchmark:

```bash
python benchmark_speed.py
```

The tool will:

1. Connect to the LM Studio API.
2. Retrieve the available models.
3. Let you select a model.
4. Let you configure the benchmark tests.
5. Ask you to select the temperature and number of repetitions.
6. Run a warm-up request.
7. Execute the selected benchmark tests.
8. Display performance statistics.
9. Save the results automatically.

## Configuration

Benchmark settings can be customized through `config.json`.

Example:

```json
{
  "base_url": "http://localhost:1235/v1",
  "repeats": 3,
  "max_token_tests": [
    100,
    500,
    2000
  ],
  "temperature": 0.0,
  "request_timeout_seconds": 600,
  "connect_timeout_seconds": 15,
  "warmup_max_tokens": 50,
  "results_dir": "results",
  "prompt": "Explain a practical software engineering concept clearly."
}
```

| Parameter | Description |
|---|---|
| `base_url` | LM Studio API endpoint |
| `repeats` | Number of repetitions for each test |
| `max_token_tests` | Maximum output token limits to benchmark |
| `temperature` | Sampling temperature |
| `request_timeout_seconds` | Maximum request duration |
| `connect_timeout_seconds` | Connection timeout |
| `warmup_max_tokens` | Maximum tokens used in the warm-up request |
| `results_dir` | Directory used to store benchmark reports |
| `prompt` | Prompt sent to the selected model |

The interactive interface also allows you to customize test selection, temperature, and repetitions without editing the configuration file.

## Performance Metrics

The benchmark records several metrics:

| Metric | Description |
|---|---|
| Tokens Per Second (TPS) | Number of generated completion tokens per second |
| Time To First Token (TTFT) | Time between sending a request and receiving the first non-empty output |
| Total Elapsed Time | Total time from request initiation until stream completion |
| Average TPS | Arithmetic mean of generation speed across repeated runs |
| Median TPS | Median generation speed across repeated runs |
| Average TTFT | Average time to first output across repeated runs |
| Actual Completion Tokens | Number of completion tokens reported by the API |

### Measurement Methodology

- Each benchmark session begins with a warm-up request, which is excluded from recorded measurements.
- Each selected token limit is tested multiple times.
- Generation speed is calculated using API-reported completion tokens divided by the elapsed time after the first output.
- TTFT is measured separately, from request initiation to the first non-empty content or reasoning output.
- Average and median values are calculated across completed runs.

**Important:** The `max_tokens` parameter represents an upper limit, not a guaranteed output length. Actual generated token counts may vary.

Generation speed includes streaming and network overhead. It should not be interpreted as a pure GPU inference measurement.

## Results

The benchmark automatically creates the results directory when the first report is saved.

Each benchmark session generates:

```text
results/
│
├── speed_<model>_<test_id>.csv
└── speed_<model>_<test_id>.json
```

### CSV Report

Contains individual benchmark runs in a tabular format, including:

- Model ID
- Test ID
- Maximum token limit
- Run number
- Completion tokens
- Tokens per second
- TTFT
- Execution time

Useful for further analysis using Python, Excel, or Power BI.

### JSON Report

Contains:

- Model information
- Benchmark configuration
- Raw benchmark measurements
- Individual test summaries
- Combined performance statistics
- Measurement notes
- Benchmark execution status

Useful for programmatic analysis and future integrations.

## Project Structure

```text
local-llm-benchmark/
│
├── benchmark_speed.py
├── config.json
├── requirements.txt
├── README.md
├── .gitignore
│
└── results/
```

## Limitations

Benchmark results can vary depending on:

- GPU and CPU hardware
- Available VRAM and system memory
- Model architecture and quantization
- Context length and prompt size
- LM Studio configuration
- Background system activity
- Network and API streaming overhead

For meaningful comparisons, use consistent hardware, model settings, prompts, and benchmark configurations.

The tool relies on LM Studio returning completion token usage information through its streaming API. If this information is unavailable, the benchmark reports an error instead of estimating token counts.

## Future Improvements

Potential future enhancements include:

- Benchmark comparison across multiple models.
- Historical performance tracking.
- Automated benchmark execution.
- More detailed performance analysis and visualization.

## License

No license has been specified yet.