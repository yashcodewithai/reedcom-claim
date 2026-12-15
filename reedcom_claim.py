#!/usr/bin/env python3
"""
REEDCOM faucet auto-claim script (single wallet, one claim per 6 hours).

What it does:
  - Opens https://reedcomapp.com/wallet in a Chromium browser (Playwright).
  - Fills the public wallet address, solves the simple arithmetic captcha
    shown on the page, and clicks Claim once.
  - Logs the result (success + TX, or the cooldown message) to the
    console and to claim.log next to this script.
  - In --loop mode it waits 6 hours 10 minutes between successful
    claims, so it never hammers the faucet. A state file remembers the
    last successful claim, so restarting the script does not reset
    the timer.

Safety:
  - Only a PUBLIC address is used. Never put a private key / seed
    phrase anywhere in this script or on the faucet page.
  - One address only. No proxies, no IP tricks, no multi-wallet
    rotation -- the faucet allows 1 claim per 6 hours per address/IP.

Usage:
  python reedcom_claim.py --once          # try one claim now, then exit
  python reedcom_claim.py --loop          # keep claiming every ~6h10m
  python reedcom_claim.py --loop --headed # same, but show the browser
  python reedcom_claim.py --once --address <PUBLIC_ADDRESS>
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

FAUCET_URL = "https://reedcomapp.com/wallet"

# Public address only -- safe to share. Change with --address or the
# RDM_ADDRESS environment variable if you ever switch wallets.
DEFAULT_ADDRESS = "162GbedxRepcUhtkRrmhz23RjdhJjzJQLJ"

# Faucet cooldown is 6 hours; wait a little extra so the claim lands
# after the window opens (claiming at exactly 6h00m gets rejected).
COOLDOWN = timedelta(hours=6, minutes=10)
# If the page still says "already claimed", wait this long and retry.
RETRY_AFTER_REJECT = timedelta(minutes=30)

HERE = Path(__file__).resolve().parent
STATE_FILE = HERE / "state.json"
LOG_FILE = HERE / "claim.log"


def log(message: str) -> None:
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def solve_captcha(page_text: str):
    """Find an arithmetic question like '9 + 7 = ?' in the page text."""
    match = re.search(r"(\d+)\s*([+\-xX×*])\s*(\d+)\s*=", page_text)
    if not match:
        return None
    a, op, b = int(match.group(1)), match.group(2), int(match.group(3))
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    return a * b  # x, X, ×, *


def find_input(page, placeholder_pattern: str):
    """First visible input whose placeholder matches the pattern."""
    locator = page.get_by_placeholder(re.compile(placeholder_pattern, re.I))
    for i in range(locator.count()):
        item = locator.nth(i)
        if item.is_visible():
            return item
    return None


def claim_once(address: str, headed: bool) -> str:
    """
    Try one claim. Returns one of:
      'success'  -- claim accepted
      'cooldown' -- page said already claimed in the last 6 hours
      'unknown'  -- anything else (see log)
    """
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not headed)
        page = browser.new_page()
        try:
            page.goto(FAUCET_URL, wait_until="domcontentloaded", timeout=60_000)
            page.wait_for_timeout(3_000)  # let the faucet section render

            # --- wallet address input ---
            # Faucet field placeholder: "Enter your 1... REEDCOM address"
            # (the Balance checker above it has placeholder "Address (1...)"
            # -- do not fill that one). There is also a hidden honeypot
            # field ("Leave this field empty") -- never touch it.
            address_input = find_input(page, r"Enter your.*REEDCOM address")
            if address_input is None:
                log("ERROR: faucet address input not found -- page layout may have changed.")
                return "unknown"
            address_input.fill(address)

            # --- arithmetic captcha ---
            # Label looks like "Solve: 3 + 3 = ?"; the answer box has no
            # placeholder, its accessible name is that same label.
            answer = solve_captcha(page.inner_text("body"))
            if answer is None:
                log("ERROR: captcha question not found on the page.")
                return "unknown"
            captcha_input = page.get_by_role(
                "textbox", name=re.compile(r"Solve:", re.I)
            ).first
            if captcha_input.count() == 0 or not captcha_input.is_visible():
                # Fallback: a visible input that is not the faucet
                # address input and not the balance-checker input.
                captcha_input = None
                inputs = page.locator("input:visible")
                for i in range(inputs.count()):
                    item = inputs.nth(i)
                    placeholder = item.get_attribute("placeholder") or ""
                    if item.input_value() == address:
                        continue
                    if "address" in placeholder.lower():
                        continue
                    captcha_input = item
                    break
            if captcha_input is None:
                log("ERROR: captcha answer input not found.")
                return "unknown"
            captcha_input.fill(str(answer))

            # --- click Claim once ---
            # Button text: "Claim 50 RDM" (disabled until inputs filled).
            claim_button = page.get_by_role(
                "button", name=re.compile(r"claim", re.I)
            ).first
            page.wait_for_timeout(1_000)
            claim_button.click()
            page.wait_for_timeout(5_000)

            body = page.inner_text("body")
            if "already claimed" in body.lower():
                log("Cooldown: this address already claimed in the last 6 hours.")
                return "cooldown"

            tx = re.search(r"TX:\s*([0-9a-fA-F]{32,})", body)
            if "success" in body.lower() or tx:
                log(f"SUCCESS: claim accepted. TX: {tx.group(1) if tx else '(not shown)'}")
                return "success"

            log("UNKNOWN result. Page text after claim (first 500 chars):")
            log(body[:500].replace("\n", " | "))
            return "unknown"
        except PWTimeout as exc:
            log(f"ERROR: page timed out ({exc}).")
            return "unknown"
        except Exception as exc:  # keep the loop alive on surprises
            log(f"ERROR: {type(exc).__name__}: {exc}")
            return "unknown"
        finally:
            browser.close()


def wait_until(moment: datetime) -> None:
    while True:
        remaining = (moment - datetime.now()).total_seconds()
        if remaining <= 0:
            return
        # Sleep in chunks so Ctrl+C stays responsive.
        time.sleep(min(remaining, 60))


def run_loop(address: str, headed: bool) -> None:
    state = load_state()
    log(f"Loop mode started for address {address}")
    log("Press Ctrl+C to stop.")
    while True:
        last = state.get("last_success")
        if last:
            next_allowed = datetime.fromisoformat(last) + COOLDOWN
            if datetime.now() < next_allowed:
                log(f"Last success {last}; next claim at {next_allowed:%Y-%m-%d %H:%M:%S}. Waiting...")
                wait_until(next_allowed)

        result = claim_once(address, headed)
        if result == "success":
            state["last_success"] = datetime.now().isoformat(timespec="seconds")
            save_state(state)
            next_at = datetime.now() + COOLDOWN
            log(f"Next claim at {next_at:%Y-%m-%d %H:%M:%S}.")
            wait_until(next_at)
        elif result == "cooldown":
            # Someone/something claimed recently (maybe the other
            # machine). Check again later instead of spinning.
            retry_at = datetime.now() + RETRY_AFTER_REJECT
            log(f"Will retry at {retry_at:%H:%M:%S}.")
            wait_until(retry_at)
        else:
            retry_at = datetime.now() + RETRY_AFTER_REJECT
            log(f"Will retry at {retry_at:%H:%M:%S}.")
            wait_until(retry_at)


def main() -> int:
    parser = argparse.ArgumentParser(description="REEDCOM faucet auto-claim (1 claim / 6h, single wallet)")
    parser.add_argument("--once", action="store_true", help="try one claim now and exit")
    parser.add_argument("--loop", action="store_true", help="keep claiming every ~6h10m")
    parser.add_argument("--headed", action="store_true", help="show the browser window (default: headless)")
    parser.add_argument(
        "--address",
        default=os.environ.get("RDM_ADDRESS", DEFAULT_ADDRESS),
        help="public wallet address to claim into",
    )
    args = parser.parse_args()

    if not args.once and not args.loop:
        parser.print_help()
        return 2

    if args.once:
        result = claim_once(args.address, args.headed)
        if result == "success":
            state = load_state()
            state["last_success"] = datetime.now().isoformat(timespec="seconds")
            save_state(state)
        return 0 if result in ("success", "cooldown") else 1

    try:
        run_loop(args.address, args.headed)
    except KeyboardInterrupt:
        log("Stopped by user.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
