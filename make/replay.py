"""Rebuild the blinded test of the paper: write the answers file and the problem folder from the declines listed in results/blinded_injections.csv, instead of drawing new ones.
Usage: python -I make/replay.py <raw results folder> <problem folder (must not exist)> <answers JSON (must not exist, outside the problem folder)>
It uses the same code as the original run (code/実験/219); only the draw is replaced by the published list. The fingerprint (SHA-256) of the answers file of the original run is printed next to the new one.
"""
import csv
import importlib.util
import os
import sys

sys.dont_write_bytecode = True                                           # compiled files would contain local paths

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FARMS = {"Hill of Towie": "Hill", "Penmanshiel": "Pen", "Kelmarsh": "Kel", "Princess Amalia": "Ama"}
ORIGINAL = "1a060eb87d3fa7a9ec3a1649d5f21f67332eeb4170cddeea8d8543662bd0bea6"         # SHA-256 of the answers file of the original run


def events(path, sites):
    with open(path, encoding="utf-8") as f:
        return [{"組": int(r["set"]), "site": FARMS[r["farm"]], "i": sites[FARMS[r["farm"]]]["T"].index(r["turbine"]), "日": r["onset_day"]} for r in csv.DictReader(f)]


def main():
    raw, folder, key = sys.argv[1:]
    s = importlib.util.spec_from_file_location("m219", os.path.join(HERE, "code", "実験", "219_答えを隠した低下.py"))
    M = importlib.util.module_from_spec(s)
    s.loader.exec_module(M)
    listed = events(os.path.join(HERE, "results", "blinded_injections.csv"), M.A.SITES)
    M.draw = lambda seed: listed
    M.make(raw, folder, key)
    new = M.digest(key)
    print("declines", len(listed), "\noriginal answers file", ORIGINAL, "\nnew answers file     ", new)
    if new != ORIGINAL:
        raise SystemExit("stop: the answers file differs from the original run")


if __name__ == "__main__":
    main()
