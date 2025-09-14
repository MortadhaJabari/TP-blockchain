#!/usr/bin/env python3
"""
blockchain_sim.py
Simulation of a simple blockchain with Proof-of-Work (PoW) and Proof-of-Stake (PoS).

- Outputs CSV results to the current folder.
- If matplotlib/pandas are installed, displays and saves plots and dataframes.
- Parameters are at the top of the file for easy tuning.
"""

import hashlib
import time
import random
import csv
import os
from dataclasses import dataclass, field
from typing import List, Dict, Tuple

# Optional libs
try:
    import pandas as pd
except Exception:
    pd = None

try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None

# ---------------------------
# Parameters - tune here
# ---------------------------
NUM_POW_BLOCKS = 10
POW_DIFFICULTY = 4            # number of leading zeros required in hex hash
HASH_ENERGY_JOULES = 2e-7     # simulated energy per hash attempt (arbitrary)
NUM_POS_VALIDATORS = 10
NUM_POS_BLOCKS = 200
POS_INITIAL_STAKE_MIN = 10
POS_INITIAL_STAKE_MAX = 200
POS_REWARD = 5.0              # tokens rewarded per validated block
RANDOM_SEED = None            # set to int for reproducible runs, e.g. 42

OUTPUT_DIR = "sim_results"
# ---------------------------

if RANDOM_SEED is not None:
    random.seed(RANDOM_SEED)

# --- Data model ---
@dataclass
class Block:
    index: int
    transactions: List[str]
    timestamp: float
    previous_hash: str
    nonce: int = 0
    miner: str = ""
    hash: str = field(default="", init=False)

    def calculate_hash(self) -> str:
        content = f"{self.index}{self.transactions}{self.timestamp}{self.previous_hash}{self.nonce}{self.miner}"
        return hashlib.sha256(content.encode()).hexdigest()

    def finalize(self):
        self.hash = self.calculate_hash()


class SimpleBlockchain:
    def __init__(self):
        self.chain: List[Block] = []
        self.create_genesis()

    def create_genesis(self):
        genesis = Block(index=0, transactions=["Genesis Block"], timestamp=time.time(), previous_hash="0")
        genesis.finalize()
        self.chain.append(genesis)

    @property
    def last_block(self) -> Block:
        return self.chain[-1]

    def add_block(self, block: Block):
        block.previous_hash = self.last_block.hash
        block.finalize()
        self.chain.append(block)


# --- PoW mining ---
def mine_block_pow(block: Block, difficulty: int, max_attempts: int = 10**9) -> Tuple[str, int, float]:
    """
    Increment nonce until hash has `difficulty` leading zeros (hex).
    Returns (hash, attempts, time_taken_seconds).
    """
    prefix = "0" * difficulty
    attempts = 0
    start = time.time()
    while attempts < max_attempts:
        block.nonce += 1
        attempts += 1
        h = block.calculate_hash()
        if h.startswith(prefix):
            block.hash = h
            end = time.time()
            return h, attempts, end - start
    # fallback
    end = time.time()
    return block.calculate_hash(), attempts, end - start


# --- PoS selection ---
def select_validator_pos(validators: Dict[str, float]) -> str:
    names = list(validators.keys())
    stakes = list(validators.values())
    # Python 3.8+: random.choices supports weights
    chosen = random.choices(names, weights=stakes, k=1)[0]
    return chosen


# --- Simulations ---
def run_pow_simulation(num_blocks: int, difficulty: int, energy_per_hash_j: float) -> List[Dict]:
    print(f"Running PoW simulation: {num_blocks} blocks, difficulty={difficulty} (leading zeros)")
    chain = SimpleBlockchain()
    stats = []
    for i in range(1, num_blocks + 1):
        blk = Block(index=i,
                    transactions=[f"tx: miner reward {i}"],
                    timestamp=time.time(),
                    previous_hash=chain.last_block.hash,
                    miner=f"miner{i}")
        h, attempts, t_taken = mine_block_pow(blk, difficulty)
        chain.add_block(blk)
        energy_j = attempts * energy_per_hash_j
        stats.append({
            "index": blk.index,
            "miner": blk.miner,
            "hash": blk.hash,
            "nonce": blk.nonce,
            "attempts": attempts,
            "time_s": t_taken,
            "energy_j": energy_j
        })
        print(f"PoW Block {blk.index} mined by {blk.miner}: attempts={attempts}, time={t_taken:.4f}s, energy~{energy_j:.6f} J")
    return stats


def run_pos_simulation(num_validators: int, num_blocks: int, stake_min: int, stake_max: int, reward: float) -> Tuple[List[Dict], Dict[str, float], Dict[str, int]]:
    print(f"\nRunning PoS simulation: {num_blocks} blocks, {num_validators} validators")
    # create validators with random stakes
    validators = {}
    for v in range(1, num_validators + 1):
        stake = random.randint(stake_min, stake_max)
        validators[f"Validator{v}"] = float(stake)

    chain = SimpleBlockchain()
    pos_stats = []
    block_counts = {name: 0 for name in validators.keys()}
    for i in range(1, num_blocks + 1):
        chosen = select_validator_pos(validators)
        block = Block(index=i,
                      transactions=[f"tx: pos reward {i}"],
                      timestamp=time.time(),
                      previous_hash=chain.last_block.hash,
                      miner=chosen)
        block.finalize()
        chain.add_block(block)
        # reward
        validators[chosen] += reward
        block_counts[chosen] += 1
        pos_stats.append({
            "index": block.index,
            "validator": chosen,
            "hash": block.hash
        })
    # Print a short distribution summary
    sorted_counts = sorted(block_counts.items(), key=lambda kv: kv[1], reverse=True)
    print("PoS distribution (validator : blocks validated):")
    for name, cnt in sorted_counts:
        print(f"  {name:10s} : {cnt}")
    return pos_stats, validators, block_counts


# --- Output helpers ---
def ensure_output_dir(path: str):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)


def write_csv(path: str, fieldnames: List[str], rows: List[Dict]):
    with open(path, "w", newline='', encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def main():
    ensure_output_dir(OUTPUT_DIR)

    # PoW
    pow_stats = run_pow_simulation(NUM_POW_BLOCKS, POW_DIFFICULTY, HASH_ENERGY_JOULES)
    pow_csv = os.path.join(OUTPUT_DIR, "pow_stats.csv")
    if pow_stats:
        write_csv(pow_csv, list(pow_stats[0].keys()), pow_stats)
        print(f"PoW stats written to: {pow_csv}")

    # PoS
    pos_stats, validators_final, pos_block_counts = run_pos_simulation(NUM_POS_VALIDATORS, NUM_POS_BLOCKS, POS_INITIAL_STAKE_MIN, POS_INITIAL_STAKE_MAX, POS_REWARD)
    pos_csv = os.path.join(OUTPUT_DIR, "pos_blocks.csv")
    validators_csv = os.path.join(OUTPUT_DIR, "pos_validators_summary.csv")
    if pos_stats:
        write_csv(pos_csv, list(pos_stats[0].keys()), pos_stats)
        print(f"PoS block log written to: {pos_csv}")

    # validators summary
    validators_rows = []
    for name, stake in validators_final.items():
        validators_rows.append({
            "validator": name,
            "stake": stake,
            "blocks_validated": pos_block_counts.get(name, 0)
        })
    write_csv(validators_csv, list(validators_rows[0].keys()), validators_rows)
    print(f"PoS validators summary written to: {validators_csv}")

    # If pandas is available, display nice summaries and optionally plot
    if pd is not None:
        pow_df = pd.DataFrame(pow_stats)
        pos_df = pd.DataFrame(pos_stats)
        validators_df = pd.DataFrame(validators_rows)

        print("\n--- PoW summary ---")
        if not pow_df.empty:
            print(f"Difficulty: {POW_DIFFICULTY} leading zeros")
            print(f"Mined {len(pow_df)} blocks. Average mining time: {pow_df['time_s'].mean():.4f}s. Avg attempts: {pow_df['attempts'].mean():.0f}. Total simulated energy: {pow_df['energy_j'].sum():.6f} J")
            pow_df.to_csv(os.path.join(OUTPUT_DIR, "pow_stats_pd.csv"), index=False)

        print("\n--- PoS summary ---")
        if not validators_df.empty:
            print(validators_df.sort_values("blocks_validated", ascending=False).to_string(index=False))
            validators_df.to_csv(os.path.join(OUTPUT_DIR, "pos_validators_summary_pd.csv"), index=False)

        # plotting if matplotlib present
        if plt is not None:
            # PoW plots (time & attempts)
            if not pow_df.empty:
                fig, axes = plt.subplots(1, 2, figsize=(12, 4))
                axes[0].plot(pow_df["index"], pow_df["time_s"], marker="o")
                axes[0].set_title("PoW: mining time per block")
                axes[0].set_xlabel("Block index")
                axes[0].set_ylabel("Time (s)")

                axes[1].plot(pow_df["index"], pow_df["attempts"], marker="o")
                axes[1].set_title("PoW: attempts per block")
                axes[1].set_xlabel("Block index")
                axes[1].set_ylabel("Attempts")

                plt.tight_layout()
                pow_plot = os.path.join(OUTPUT_DIR, "pow_plots.png")
                plt.savefig(pow_plot)
                print(f"PoW plots saved to: {pow_plot}")
                plt.show()

            # PoS distribution
            if not validators_df.empty:
                fig2, ax2 = plt.subplots(figsize=(8, 4))
                ax2.bar(validators_df["validator"], validators_df["blocks_validated"])
                ax2.set_title("PoS: blocks validated per validator")
                ax2.set_xlabel("Validator")
                ax2.set_ylabel("Blocks validated")
                plt.xticks(rotation=45)
                plt.tight_layout()
                pos_plot = os.path.join(OUTPUT_DIR, "pos_distribution.png")
                plt.savefig(pos_plot)
                print(f"PoS distribution plot saved to: {pos_plot}")
                plt.show()
        else:
            print("\nmatplotlib not available - skipping plots (install matplotlib to enable plots).")
    else:
        print("\npandas not available - saved CSVs but no DataFrame printouts (install pandas for nicer output).")

    print("\nSimulation complete. Results are in the folder:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
