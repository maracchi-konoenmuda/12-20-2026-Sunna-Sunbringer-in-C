"""Runs the tests side by side, in several processes, and ends with 1 unless every one of them passed. build.cmd test starts it.

    python tools/run_tests.py            all tests in tests/
    python tools/run_tests.py NAME       only those with NAME in their names, each listed
    python tools/run_tests.py --in FOLDER [NAME]    those in another folder

Each test goes to whichever process is free. Those of a class that prepares something for all of them (setUpClass) stay together. Those that
took longest the last time (build/test_times.json) begin first, so that none of them is left over for the end.
"""

import concurrent.futures
import io
import json
import os
import sys
import time
import unittest

AT_ONCE = max(2, (os.cpu_count() or 2) // 3)  # some tests run several viewers at once themselves, and more is no quicker
TIMES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "test_times.json")
found = {}  # in each process: the tests by their names


def each_of(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from each_of(test)
        else:
            yield test


def find(folder, name):
    loader = unittest.TestLoader()
    if name:
        loader.testNamePatterns = [f"*{name}*"]
    for test in each_of(loader.discover(folder)):
        found[test.id()] = test  # a class that another file imports is found there too, and is run once


def times():
    """How long each part took the last time, by its first test. Without that, or if it cannot be read, any order will do."""
    try:
        with open(TIMES, encoding="utf-8") as file:
            return {name: float(seconds) for name, seconds in json.load(file).items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def parts(took):
    """The names of the tests, in lists of those that stay together; first those that took longest, and before them any that are new."""
    together = {}
    for name, test in found.items():
        prepares = type(test).setUpClass.__func__ is not unittest.TestCase.setUpClass.__func__
        together.setdefault(type(test) if prepares else name, []).append(name)
    return sorted(together.values(), key=lambda names: took.get(names[0], float("inf")), reverse=True)


def run(names):
    """How many ran, what each that was skipped says, whether all is well, what there is to read, and how long it took."""
    said, began = io.StringIO(), time.monotonic()
    result = unittest.TextTestRunner(said, verbosity=0).run(unittest.TestSuite(found[name] for name in names))
    return result.testsRun, [why for _, why in result.skipped], result.wasSuccessful(), said.getvalue(), time.monotonic() - began


def main():
    given = sys.argv[1:]
    folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests")
    if given[:1] == ["--in"] and len(given) > 1:
        folder, given = os.path.abspath(given[1]), given[2:]
    if len(given) > 1:
        sys.exit(__doc__)
    name = given[0] if given else ""
    sys.stdout.reconfigure(errors="replace")
    began = time.monotonic()
    find(folder, name)
    if not found:
        sys.exit(f"There is no test with {name} in its name." if name else f"There is no test in {folder}.")
    ran, skipped, failed, took = 0, [], [], times()
    with concurrent.futures.ProcessPoolExecutor(AT_ONCE, initializer=find, initargs=(folder, name)) as pool:
        running = {pool.submit(run, names): names for names in parts(took)}
        for done in concurrent.futures.as_completed(running):
            names = running[done]
            count, why, well, said, seconds = done.result()
            ran += count
            took[names[0]] = round(seconds, 1)
            skipped += why
            if not well:
                failed += names
                print(said, flush=True)
            if name:
                state = "FAILED" if not well else "skipped" if len(why) == len(names) else "ok"
                print(*(f"{state}  {one}" for one in names), sep="\n", flush=True)
    if not given and folder == os.path.join(os.path.dirname(os.path.dirname(TIMES)), "tests"):
        with open(TIMES, "w", encoding="utf-8") as file:
            json.dump(took, file, indent=0)
    for why in sorted(set(skipped)):
        print(f"Skipped {skipped.count(why)}: {why}")
    print(f"Ran {ran} tests in {time.monotonic() - began:.0f} s, {AT_ONCE} at once")
    if failed:
        print("FAILED, one or more of:" if any(len(names) > 1 and names[0] in failed for names in running.values()) else "FAILED:", *failed, sep="\n    ")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
