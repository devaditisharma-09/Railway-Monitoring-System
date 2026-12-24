import csv
import random
import string
from datetime import datetime, timedelta

random.seed(42)

def random_train_id():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))

def random_tag_id():
    return ''.join(random.choices(string.hexdigits.upper(), k=20))

def random_asset_id():
    return 'ASSET-' + ''.join(random.choices(string.digits, k=6))

# Pre-generate asset IDs (real world: assets are registered in a master DB)
# Some assets won't have tags (unregistered)
all_engines = [random_asset_id() for _ in range(80)]
all_coaches = [random_asset_id() for _ in range(400)]

engine_tags = {}   # asset_id -> (tag_id_left, tag_id_right)  -- only tagged engines
coach_tags = {}

# 75% engines are tagged
for e in all_engines:
    if random.random() < 0.75:
        engine_tags[e] = (random_tag_id(), random_tag_id())

# 70% coaches are tagged
for c in all_coaches:
    if random.random() < 0.70:
        coach_tags[c] = (random_tag_id(), random_tag_id())

axle_events = []
rfid_events = []

BASE_TIME = datetime(2026, 4, 30, 6, 0, 0)
current_time = BASE_TIME

AXLE_INTERVAL_MS = 180        # ~180ms between axles within same bogie
BOGIE_GAP_MS = 600            # gap between bogies of same asset
ASSET_GAP_MS = 1200           # gap between two assets
TAG_READ_OFFSET_MS = 80       # RFID read happens ~80ms after first axle of asset

for train_num in range(50):
    train_id = random_train_id()

    # Decide train composition
    num_engines_front = random.choice([1, 1, 1, 2])   # mostly 1 front engine
    num_coaches = random.randint(8, 20)
    num_engines_rear = random.choice([0, 0, 0, 1])    # sometimes rear engine

    # Pick assets for this train
    front_engines = random.sample(all_engines, num_engines_front)
    coaches = random.sample(all_coaches, num_coaches)
    rear_engines = random.sample([e for e in all_engines if e not in front_engines], num_engines_rear) if num_engines_rear else []

    assets = []
    for e in front_engines:
        assets.append(('ENGINE', e))
    for c in coaches:
        assets.append(('COACH', c))
    for e in rear_engines:
        assets.append(('ENGINE', e))

    axle_cursor = current_time
    cumulative_axle = 0

    for asset_type, asset_id in assets:
        num_axles = 6 if asset_type == 'ENGINE' else 4
        asset_start_time = axle_cursor

        axle_times = []

        # Each asset has 2 bogies
        # Engine: bogie1=3axles, bogie2=3axles | Coach: bogie1=2axles, bogie2=2axles
        bogie1_axles = 3 if asset_type == 'ENGINE' else 2
        bogie2_axles = 3 if asset_type == 'ENGINE' else 2

        # Bogie 1 axles
        for i in range(bogie1_axles):
            cumulative_axle += 1
            axle_times.append(axle_cursor)

            # TPD1 event
            axle_events.append({
                'train_id': train_id,
                'tpd_sensor': 1,
                'axle_number': cumulative_axle,
                'timestamp_ms': axle_cursor.strftime('%Y-%m-%d %H:%M:%S.') + f'{axle_cursor.microsecond // 1000:03d}'
            })
            # TPD2 event (slight delay, ~50-100ms after TPD1)
            tpd2_time = axle_cursor + timedelta(milliseconds=random.randint(50, 100))
            axle_events.append({
                'train_id': train_id,
                'tpd_sensor': 2,
                'axle_number': cumulative_axle,
                'timestamp_ms': tpd2_time.strftime('%Y-%m-%d %H:%M:%S.') + f'{tpd2_time.microsecond // 1000:03d}'
            })

            axle_cursor += timedelta(milliseconds=AXLE_INTERVAL_MS + random.randint(-20, 20))

        # Gap between bogies
        axle_cursor += timedelta(milliseconds=BOGIE_GAP_MS + random.randint(-50, 50))

        # Bogie 2 axles
        for i in range(bogie2_axles):
            cumulative_axle += 1
            axle_times.append(axle_cursor)

            axle_events.append({
                'train_id': train_id,
                'tpd_sensor': 1,
                'axle_number': cumulative_axle,
                'timestamp_ms': axle_cursor.strftime('%Y-%m-%d %H:%M:%S.') + f'{axle_cursor.microsecond // 1000:03d}'
            })
            tpd2_time = axle_cursor + timedelta(milliseconds=random.randint(50, 100))
            axle_events.append({
                'train_id': train_id,
                'tpd_sensor': 2,
                'axle_number': cumulative_axle,
                'timestamp_ms': tpd2_time.strftime('%Y-%m-%d %H:%M:%S.') + f'{tpd2_time.microsecond // 1000:03d}'
            })

            axle_cursor += timedelta(milliseconds=AXLE_INTERVAL_MS + random.randint(-20, 20))

        asset_end_time = axle_cursor

        # RFID tag read — only if asset is tagged
        tag_dict = engine_tags if asset_type == 'ENGINE' else coach_tags
        if asset_id in tag_dict:
            tag_left, tag_right = tag_dict[asset_id]

            # Left antenna read
            read_time_left = asset_start_time + timedelta(milliseconds=TAG_READ_OFFSET_MS + random.randint(0, 60))
            rfid_events.append({
                'train_id': train_id,
                'antenna_id': 'LEFT',
                'tag_id': tag_left,
                'asset_id': asset_id,
                'asset_type': asset_type,
                'timestamp_ms': read_time_left.strftime('%Y-%m-%d %H:%M:%S.') + f'{read_time_left.microsecond // 1000:03d}'
            })

            # Right antenna read (few ms apart)
            read_time_right = read_time_left + timedelta(milliseconds=random.randint(10, 40))
            rfid_events.append({
                'train_id': train_id,
                'antenna_id': 'RIGHT',
                'tag_id': tag_right,
                'asset_id': asset_id,
                'asset_type': asset_type,
                'timestamp_ms': read_time_right.strftime('%Y-%m-%d %H:%M:%S.') + f'{read_time_right.microsecond // 1000:03d}'
            })

        # Gap before next asset
        axle_cursor += timedelta(milliseconds=ASSET_GAP_MS + random.randint(-100, 200))

    # Next train starts 10-30 minutes later
    current_time = axle_cursor + timedelta(minutes=random.randint(10, 30))

    # ── INJECT REALISTIC PROBLEMS ─────────────────────────────────────────

import random

# Problem 1 — Cross-track reads
# For 5 random trains, inject 1-3 rogue tag reads AFTER their last TPD2 event
cross_track_trains = random.sample(range(50), 5)
for i in cross_track_trains:
    train_id = list(set(e['train_id'] for e in axle_events))[i]
    # Find last timestamp for this train
    train_times = [e['timestamp_ms'] for e in axle_events if e['train_id'] == train_id]
    last_time   = max(train_times)
    last_dt     = datetime.strptime(last_time, '%Y-%m-%d %H:%M:%S.%f')
    # Inject 1-3 rogue reads after session end
    for _ in range(random.randint(1, 3)):
        rogue_time = last_dt + timedelta(milliseconds=random.randint(200, 800))
        rfid_events.append({
            'train_id'   : train_id,
            'antenna_id' : random.choice(['LEFT', 'RIGHT']),
            'tag_id'     : random_tag_id(),
            'asset_id'   : 'ROGUE-' + ''.join(random.choices(string.digits, k=4)),
            'asset_type' : random.choice(['ENGINE', 'COACH']),
            'timestamp_ms': rogue_time.strftime('%Y-%m-%d %H:%M:%S.') + f'{rogue_time.microsecond // 1000:03d}'
        })

# Problem 2 — Missing TPD2 axles
# For 3 random trains, remove 1-2 TPD2 entries
missing_trains = random.sample(range(50), 3)
for i in missing_trains:
    train_id = list(set(e['train_id'] for e in axle_events))[i]
    tpd2_indices = [j for j, e in enumerate(axle_events) if e['train_id'] == train_id and e['tpd_sensor'] == 2]
    remove_count = random.randint(1, 2)
    to_remove    = random.sample(tpd2_indices, min(remove_count, len(tpd2_indices)))
    for idx in sorted(to_remove, reverse=True):
        axle_events.pop(idx)

# Problem 3 — Ghost reads in TPD2
# For 2 random trains, add extra TPD2 axle events that don't exist in TPD1
ghost_trains = random.sample(range(50), 2)
for i in ghost_trains:
    train_id  = list(set(e['train_id'] for e in axle_events))[i]
    max_axle  = max(e['axle_number'] for e in axle_events if e['train_id'] == train_id)
    last_time = max(e['timestamp_ms'] for e in axle_events if e['train_id'] == train_id)
    last_dt   = datetime.strptime(last_time, '%Y-%m-%d %H:%M:%S.%f')
    ghost_time = last_dt + timedelta(milliseconds=random.randint(100, 300))
    axle_events.append({
        'train_id'    : train_id,
        'tpd_sensor'  : 2,
        'axle_number' : max_axle + 1,
        'timestamp_ms': ghost_time.strftime('%Y-%m-%d %H:%M:%S.') + f'{ghost_time.microsecond // 1000:03d}'
    })

# Problem 4 — TPD2 fires before TPD1 (clock sync issue)
# For 1 random train, swap timestamps of TPD1 and TPD2 for 1 axle
sync_train_idx = random.randint(0, 49)
sync_train_id  = list(set(e['train_id'] for e in axle_events))[sync_train_idx]
tpd1_indices   = [j for j, e in enumerate(axle_events) if e['train_id'] == sync_train_id and e['tpd_sensor'] == 1]
tpd2_indices   = [j for j, e in enumerate(axle_events) if e['train_id'] == sync_train_id and e['tpd_sensor'] == 2]
if tpd1_indices and tpd2_indices:
    pick_axle     = random.choice(range(min(len(tpd1_indices), len(tpd2_indices))))
    t1_idx        = tpd1_indices[pick_axle]
    t2_idx        = tpd2_indices[pick_axle]
    # Make TPD2 earlier than TPD1
    tpd1_time     = axle_events[t1_idx]['timestamp_ms']
    axle_events[t2_idx]['timestamp_ms'] = (
        datetime.strptime(tpd1_time, '%Y-%m-%d %H:%M:%S.%f') - timedelta(milliseconds=random.randint(10, 50))
    ).strftime('%Y-%m-%d %H:%M:%S.') + f'{0:03d}'

# Write CSVs
with open('tpd_axle_events.csv', 'w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=['train_id', 'tpd_sensor', 'axle_number', 'timestamp_ms'])
    writer.writeheader()
    writer.writerows(axle_events)

with open('rfid_tag_reads.csv', 'w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=['train_id', 'antenna_id', 'tag_id', 'asset_id', 'asset_type', 'timestamp_ms'])
    writer.writeheader()
    writer.writerows(rfid_events)

print(f"TPD axle events: {len(axle_events)} rows")
print(f"RFID tag reads:  {len(rfid_events)} rows")
print(f"Trains generated: 50")
print()

# Quick summary per train
import collections
train_axles = collections.Counter(e['train_id'] for e in axle_events if e['tpd_sensor'] == 1)
train_tags  = collections.Counter(e['train_id'] for e in rfid_events if e['antenna_id'] == 'LEFT')
print(f"{'Train ID':<15} {'Axles':>6} {'Tagged Assets':>14}")
print("-" * 38)
for tid in list(train_axles.keys())[:10]:
    print(f"{tid:<15} {train_axles[tid]:>6} {train_tags.get(tid, 0):>14}")
print("... (showing first 10 of 50)")
