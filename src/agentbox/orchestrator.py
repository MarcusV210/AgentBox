from concurrent.futures import ThreadPoolExecutor

from .runtime import run


def run_many(tasks, policy, workers=3):
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(lambda task: run(task, policy), tasks))
