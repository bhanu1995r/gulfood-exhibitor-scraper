import time
import os

def wait_ajax():
    time.sleep(2)

def load_progress(file):
    if os.path.exists(file):
        with open(file, "r") as f:
            return int(f.read().strip())
    return 0

def save_progress(file, idx):
    with open(file, "w") as f:
        f.write(str(idx))