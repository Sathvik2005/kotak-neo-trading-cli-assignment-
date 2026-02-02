# Kotak Neo Trading CLI

Welcome! This project is a hands-on prototype of a One-Cancels-Other (OCO) trading assistant for the Kotak Neo platform. It was built to demonstrate how a Python command-line tool can juggle live market data, non-blocking user input, and automated order management without overwhelming the trader.

## What makes it interesting
- **Non-blocking workflow** – the CLI accepts new trades immediately while background threads manage live positions.
- **Live LTP ticker** – see price updates in-place every half second without floods of console lines.
- **OCO automation** – the app fires the entry order and watches both stop-loss and target legs, cancelling the opposite side the moment one fills.
- **Mock-friendly design** – a bundled `MockNeoAPI` lets you rehearse the entire flow before touching the real Kotak Neo APIs.

## Getting started
1. **Clone the repository**
   ```bash
   git clone https://github.com/Sathvik2005/kotak-neo-trading-cli-assignment.git
   cd kotak-neo-trading-cli-assignment
   ```
2. **Create a virtual environment (optional but recommended)**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate  # Windows
   ```
3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

## Running the CLI
```bash
python neo_oco_cli.py
```
You will be guided through selecting a symbol, choosing buy or sell, and entering your stop-loss/target distances. A dedicated thread keeps streaming the latest traded price so you can make informed calls while the order manager runs in the background.

## Configuration tips
- Environment variables (see `config.py`) control risk limits, refresh rates, and whether to use the mock API.
- Flip `USE_MOCK_API` to `false` and plug in your Kotak Neo credentials once you are ready for live trading.
- Adjust default stop-loss and target distances to match your strategy.

## Testing the mock API
If you want to explore the mock behaviour:
```bash
python mock_neo_api.py
```
This runs a short demo that places market and limit orders so you can see the simulated fills and status polling in action.

## Troubleshooting
- Make sure your terminal supports Unicode so the emojis render correctly; otherwise you can strip them from the prints.
- If live prices stop moving, double-check your network connection or restart the CLI to renew the streaming thread.
- When integrating the real Kotak Neo SDK, confirm authentication before sending trades—failed logins can silently block order placement.

## Contributing
Suggestions, bug reports, and pull requests are very welcome. Please open an issue describing your idea or what went wrong, and include logs when possible so we can reproduce the problem quickly.

Enjoy experimenting, and feel free to tailor the tool to your trading workflow!
