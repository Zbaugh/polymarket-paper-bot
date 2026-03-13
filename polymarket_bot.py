import requests
import ast
import json
import time
import os
from datetime import datetime
from pathlib import Path

PORTFOLIO_FILE = Path("paper_portfolio.json")
START_CASH = 10000.0
BASE_TRADE_SIZE = 100.0
MIN_VOLUME = 5000000
MIN_PRICE = 0.12
MAX_PRICE = 0.35
REFRESH_SECONDS = 60
MAX_POSITIONS = 5
MAX_DRAWDOWN_PCT = -10.0

def load_portfolio():
    if PORTFOLIO_FILE.exists():
        try:
            with open(PORTFOLIO_FILE) as f:
                return json.load(f)
        except:
            pass
    return {"cash": START_CASH, "positions": [], "total_start": START_CASH}

def save_portfolio(data):
    with open(PORTFOLIO_FILE, "w") as f:
        json.dump(data, f, indent=2)

def get_current_drawdown(portfolio, total_value):
    return ((total_value - portfolio["total_start"]) / portfolio["total_start"]) * 100

print("🚀 LONG-TERM PAPER TRADING BOT (1–3 month watch mode)")
print("100% simulation — no real trades ever.")
print("Press Ctrl+C to stop.\n")

portfolio = load_portfolio()

while True:
    os.system('clear')
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"🔄 SCAN @ {now} | Cash: ${portfolio['cash']:.2f}\n")

    try:
        resp = requests.get(
            "https://gamma-api.polymarket.com/markets?active=true&closed=false&limit=40",
            timeout=15
        )
        markets = resp.json()

        current_prices = {}
        for m in markets:
            ids = m.get('clobTokenIds', [])
            p_str = m.get('outcomePrices', '[]')
            try:
                p = ast.literal_eval(p_str)
                if ids and len(p) >= 1:
                    current_prices[ids[0]] = float(p[0])
            except:
                pass

        trades_this_cycle = 0
        existing_qs = {p['question'] for p in portfolio['positions']}

        for market in markets:
            q = market.get('question', 'Unknown')
            vol = float(market.get('volume', 0))
            if vol < MIN_VOLUME:
                continue

            p_str = market.get('outcomePrices', '[]')
            try:
                prices = ast.literal_eval(p_str)
                yes_p = float(prices[0]) if len(prices) >= 1 else 0.5
            except:
                continue

            if (MIN_PRICE <= yes_p <= MAX_PRICE and
                portfolio["cash"] >= BASE_TRADE_SIZE and
                len(portfolio["positions"]) < MAX_POSITIONS and
                q not in existing_qs):

                edge_estimate = (yes_p * 2 - 1)
                size = min(BASE_TRADE_SIZE * max(0.5, min(2.0, edge_estimate * 2)), portfolio["cash"] * 0.05)
                cost = size * yes_p

                ids = market.get('clobTokenIds', [])
                yes_short = ids[0][:12] + "..." if ids else "N/A"
                yes_full = ids[0] if ids else None

                portfolio["cash"] -= cost
                portfolio["positions"].append({
                    "question": q,
                    "entry_price": yes_p,
                    "size": size,
                    "yes_token_id": yes_short,
                    "yes_full_id": yes_full
                })
                trades_this_cycle += 1
                print(f"BUY PAPER ${size:.2f} Yes → '{q}' @ {yes_p:.4f}")

            print(f"{q}")
            print(f"   Vol ${vol:,.0f} | Yes {yes_p:.4f} ({yes_p*100:.1f}%)")

        print("\n" + "="*80)
        total_value = portfolio["cash"]
        for pos in portfolio["positions"]:
            entry = pos.get("entry_price", 0.0)
            sz = pos.get("size", 100.0)
            full_id = pos.get("yes_full_id")
            cur_p = current_prices.get(full_id, entry)
            val = sz * cur_p
            pnl = val - (sz * entry)
            print(f"• {pos['question'][:45]}... | Entry {entry:.4f} | Cur {cur_p:.4f} | Val ${val:.2f} | P&L ${pnl:.2f}")
            total_value += val

        dd = get_current_drawdown(portfolio, total_value)
        print(f"\nTotal value: ${total_value:.2f} | Drawdown: {dd:.2f}% | Trades this cycle: {trades_this_cycle}")

        if dd <= MAX_DRAWDOWN_PCT:
            print("!!! DRAWDOWN LIMIT HIT — PAUSING TRADES FOR 24h !!!")
            time.sleep(86400)

        portfolio["total_start"] = max(portfolio["total_start"], total_value)
        save_portfolio(portfolio)

    except Exception as e:
        print(f"Cycle error (retrying): {e}")

    print(f"\nNext scan in {REFRESH_SECONDS}s... (Ctrl+C to stop)")
    time.sleep(REFRESH_SECONDS)
