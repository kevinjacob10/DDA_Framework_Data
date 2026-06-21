import re
import time
import os
import csv


# Auto-detect paths 


def find_skyrim_path():
    # Common Steam library locations to check
    possible_drives = ["C", "D", "E", "F", "G"]
    possible_paths = [
        r"{drive}:\SteamLibrary\steamapps\common\Skyrim Special Edition",
        r"{drive}:\Steam\steamapps\common\Skyrim Special Edition",
        r"{drive}:\Program Files (x86)\Steam\steamapps\common\Skyrim Special Edition",
        r"{drive}:\Program Files\Steam\steamapps\common\Skyrim Special Edition",
    ]
    for drive in possible_drives:
        for path_template in possible_paths:
            path = path_template.format(drive=drive)
            if os.path.exists(path):
                return path
    return None

def find_log_path():
    username = os.environ.get("USERNAME") or os.environ.get("USER")
    possible = [
        os.path.join("C:\\Users", username, "Documents", "My Games",
                     "Skyrim Special Edition", "Logs", "Script", "Papyrus.0.log"),
        os.path.join(os.path.expanduser("~"), "Documents", "My Games",
                     "Skyrim Special Edition", "Logs", "Script", "Papyrus.0.log"),
    ]
    for path in possible:
        if os.path.exists(os.path.dirname(path)):
            return path
    # Return best guess even if file doesn't exist yet
    return possible[0]

skyrim_path = find_skyrim_path()

if not skyrim_path:
    print("=" * 50)
    print("ERROR: Could not find Skyrim Special Edition.")
    print("Please enter your Skyrim SE install path manually.")
    print("Example: D:\\SteamLibrary\\steamapps\\common\\Skyrim Special Edition")
    print("=" * 50)
    skyrim_path = input("Skyrim SE path: ").strip()

LOG_PATH    = find_log_path()
OUTPUT_PATH = os.path.join(skyrim_path, "Data", "SKSE", "Plugins", "dda_difficulty.txt")
DATASET_PATH = "fight_data.csv"

os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

print("=" * 50)
print("DDA Live Analyzer — File-Poll Mode")
print(f"Skyrim path : {skyrim_path}")
print(f"Log path    : {LOG_PATH}")
print(f"Output path : {OUTPUT_PATH}")
print("=" * 50)


# Log patterns
sample_pattern = re.compile(
    r"DDA Sample \| Player HP: ([\d\.]+) \| Boss HP: ([\d\.]+) \| PlayerHP%: ([\d\.]+) \| Time: ([\d\.]+)"
)

combat_end_pattern = re.compile(
    r"DDA: Combat ended\. Duration: ([\d]+\.[\d]+)"
)

# Difficulty parameters
STEP           = 0.07
COOLDOWN       = 10
MIN_DIFFICULTY = 1.0
MAX_DIFFICULTY = 1.35

tester_id = input("Enter tester ID: ")

last_increase_time = 0
last_fight_end_time = 0

# Difficulty computation

def compute_target_difficulty(samples):

    if len(samples) < 4:
        return None

    start = samples[-4]
    end   = samples[-1]

    duration = max(0.0001, end[0] - start[0])

    if duration < 4:
        return None

    player_change = end[1] - start[1]
    boss_change   = start[2] - end[2]

    player_dps_taken = max(0, -player_change / duration)
    boss_dps_taken   = max(0, boss_change   / duration)

    total = boss_dps_taken + player_dps_taken

    if total <= 0:
        return None

    dominance = boss_dps_taken / total
    target    = MIN_DIFFICULTY + dominance * (MAX_DIFFICULTY - MIN_DIFFICULTY)

    print(
        f"DPS Debug -> Boss:{boss_dps_taken:.2f} "
        f"Player:{player_dps_taken:.2f} "
        f"Target:{target:.2f}"
    )

    return target

# Write difficulty to file (Papyrus polls this)

def write_difficulty_file(value):
    rounded = round(value, 2)
    try:
        tmp_path = OUTPUT_PATH + ".tmp"
        with open(tmp_path, "w") as f:
            f.write(str(rounded))
        os.replace(tmp_path, OUTPUT_PATH)
        print(f"[DDA] Difficulty written: {rounded}")
    except Exception as e:
        print(f"[DDA] File write error: {e}")

# Fight logging
def log_fight(duration, samples, difficulty):

    if len(samples) < 2:
        return

    start = samples[0]
    end   = samples[-1]

    player_change = end[1] - start[1]
    boss_change   = start[2] - end[2]

    player_dps = -player_change / duration if duration > 0 else 0
    boss_dps   =  boss_change   / duration if duration > 0 else 0

    row = [
        tester_id,
        round(duration, 2),
        round(player_dps, 4),
        round(boss_dps, 4),
        round(end[1], 1),
        round(end[2], 1),
        round(difficulty, 4),
    ]

    file_exists = os.path.exists(DATASET_PATH)

    with open(DATASET_PATH, "a", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow([
                "tester",
                "duration",
                "player_dps_taken",
                "boss_dps_taken",
                "final_player_hp",
                "final_boss_hp",
                "max_difficulty"
            ])
        writer.writerow(row)

    print(f"[DDA] Fight logged — duration:{round(duration,1)}s  max_diff:{round(difficulty,4)}")

# Main analyzer loop

print("Waiting for Papyrus log...")

samples              = []
current_difficulty   = MIN_DIFFICULTY
max_difficulty_reached = MIN_DIFFICULTY

write_difficulty_file(current_difficulty)

last_pos = 0

if os.path.exists(LOG_PATH):
    with open(LOG_PATH, "rb") as f:
        f.seek(0, os.SEEK_END)
        last_pos = f.tell()

while True:

    if not os.path.exists(LOG_PATH):
        time.sleep(1)
        continue

    with open(LOG_PATH, "r", encoding="utf8", errors="ignore") as f:
        f.seek(last_pos)
        lines    = f.readlines()
        last_pos = f.tell()

    for line in lines:

        
        # Combat end detection
        end_match = combat_end_pattern.search(line)

        if end_match:

            now = time.time()

            if now - last_fight_end_time < 2:
                continue

            last_fight_end_time = now
            duration = float(end_match.group(1))

            if len(samples) > 1:
                log_fight(duration, samples, max_difficulty_reached)

            current_difficulty     = MIN_DIFFICULTY
            max_difficulty_reached = MIN_DIFFICULTY

            write_difficulty_file(current_difficulty)
            print(f"[DDA] Combat ended — difficulty reset to {MIN_DIFFICULTY}")

            samples = []
            continue

        # Telemetry sampling
        match = sample_pattern.search(line)

        if not match:
            continue

        player_hp     = float(match.group(1))
        boss_hp       = float(match.group(2))
        player_hp_pct = float(match.group(3))
        t             = float(match.group(4))

        samples.append((t, player_hp, boss_hp, player_hp_pct))
        samples = samples[-8:]

        target_difficulty = compute_target_difficulty(samples)

        if not target_difficulty:
            continue

        now = time.time()

        if now - last_increase_time <= COOLDOWN:
            continue

        if target_difficulty <= current_difficulty:
            continue

        dominance_boost = 1.0
        if target_difficulty > current_difficulty + 0.10:
            dominance_boost = 1.6

        raw_difficulty = min(
            current_difficulty + STEP * dominance_boost,
            target_difficulty,
            MAX_DIFFICULTY
        )

        alpha          = 0.45
        new_difficulty = current_difficulty + alpha * (raw_difficulty - current_difficulty)

        if new_difficulty > current_difficulty:
            current_difficulty     = round(new_difficulty, 4)
            last_increase_time     = now
            max_difficulty_reached = max(max_difficulty_reached, current_difficulty)

            write_difficulty_file(current_difficulty)
            print(f"[DDA] Difficulty increased: {round(current_difficulty, 2)}")

    time.sleep(2)