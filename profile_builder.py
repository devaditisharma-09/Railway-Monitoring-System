import pandas as pd

# Load data
tpd = pd.read_csv('tpd_axle_events.csv')
rfid = pd.read_csv('rfid_tag_reads.csv')

# Convert timestamps to proper datetime
tpd['timestamp_ms'] = pd.to_datetime(tpd['timestamp_ms'])
rfid['timestamp_ms'] = pd.to_datetime(rfid['timestamp_ms'])

# Basic exploration
print("=== TPD DATA ===")
print(tpd.head())
print("Total axle events:", len(tpd))
print("Unique trains:", tpd['train_id'].nunique())

print("\n=== RFID DATA ===")
print(rfid.head())
print("Total tag reads:", len(rfid))

print("\n=== TRAINS LIST ===")
print(tpd['train_id'].unique())



# ── STEP 2: Axle Grouping for one train ──────────────────────────────

# Pick one train to test with
train_id = 'E51M4WU3GA9T'

# Filter only TPD1 events for this train (TPD2 is just validation, ignore for now)
tpd1 = tpd[(tpd['train_id'] == train_id) & (tpd['tpd_sensor'] == 1)]

# Sort by timestamp
tpd1 = tpd1.sort_values('timestamp_ms').reset_index(drop=True)

print(f"\n=== TRAIN {train_id} ===")
print(f"Total axles: {len(tpd1)}")

# Group axles into assets
assets = []
i = 0
asset_number = 1

while i < len(tpd1):
    # First asset is always engine (6 axles)
    # After that every 4 axles is a coach
    if asset_number == 1:
        axle_count = 6
        asset_type = 'ENGINE'
    else:
        axle_count = 4
        asset_type = 'COACH'

    # Slice axles for this asset
    asset_axles = tpd1.iloc[i : i + axle_count]

    if len(asset_axles) == 0:
        break

    start_time = asset_axles.iloc[0]['timestamp_ms']
    end_time   = asset_axles.iloc[-1]['timestamp_ms']

    assets.append({
        'asset_number' : asset_number,
        'asset_type'   : asset_type,
        'axle_start'   : i + 1,
        'axle_end'     : i + len(asset_axles),
        'start_time'   : start_time,
        'end_time'     : end_time
    })

    print(f"Asset {asset_number:>2} | {asset_type:<6} | "
          f"Axles {i+1:>2}-{i+len(asset_axles):>2} | "
          f"{start_time} → {end_time}")

    i += axle_count
    asset_number += 1


    # ── STEP 3: Match RFID reads to each asset time window ───────────────

# Filter RFID reads for this train
rfid_train = rfid[rfid['train_id'] == train_id]

print(f"\n=== TRAIN PROFILE: {train_id} ===")
print(f"{'Asset':<8} {'Type':<8} {'Status':<8} {'Asset ID':<20} {'Tag ID (LEFT)'}")
print("-" * 80)

for asset in assets:
    # Find RFID reads that fall within this asset's time window
    matched = rfid_train[
        (rfid_train['timestamp_ms'] >= asset['start_time']) &
        (rfid_train['timestamp_ms'] <= asset['end_time'])
    ]

    if len(matched) > 0:
        # Tag was read — get LEFT antenna read
        left_read = matched[matched['antenna_id'] == 'LEFT']
        if len(left_read) > 0:
            row = left_read.iloc[0]
            status    = 'TAGGED'
            asset_id  = row['asset_id']
            tag_id    = row['tag_id']
        else:
            # Only RIGHT antenna read available
            row = matched.iloc[0]
            status    = 'TAGGED'
            asset_id  = row['asset_id']
            tag_id    = row['tag_id']
    else:
        # No tag read in this window — place DUMMY
        status    = 'DUMMY'
        asset_id  = 'UNKNOWN'
        tag_id    = '-'

    print(f"{asset['asset_number']:<8} {asset['asset_type']:<8} {status:<8} {asset_id:<20} {tag_id}")




    # ── STEP 4: Build profile for ALL 50 trains ──────────────────────────

all_profiles = []

for train_id in tpd['train_id'].unique():

    # TPD1 only, sorted
    tpd1 = tpd[(tpd['train_id'] == train_id) & (tpd['tpd_sensor'] == 1)]
    tpd1 = tpd1.sort_values('timestamp_ms').reset_index(drop=True)

    # RFID for this train
    rfid_train = rfid[rfid['train_id'] == train_id]

    # Group axles into assets
    i = 0
    asset_number = 1

    while i < len(tpd1):
        axle_count = 6 if asset_number == 1 else 4
        asset_type = 'ENGINE' if asset_number == 1 else 'COACH'

        asset_axles = tpd1.iloc[i : i + axle_count]
        if len(asset_axles) == 0:
            break

        start_time = asset_axles.iloc[0]['timestamp_ms']
        end_time   = asset_axles.iloc[-1]['timestamp_ms']

        # Match RFID
        matched = rfid_train[
            (rfid_train['timestamp_ms'] >= start_time) &
            (rfid_train['timestamp_ms'] <= end_time)
        ]

        if len(matched) > 0:
            left_read = matched[matched['antenna_id'] == 'LEFT']
            row       = left_read.iloc[0] if len(left_read) > 0 else matched.iloc[0]
            status    = 'TAGGED'
            asset_id  = row['asset_id']
            tag_id    = row['tag_id']
        else:
            status    = 'DUMMY'
            asset_id  = 'UNKNOWN'
            tag_id    = '-'

        all_profiles.append({
            'train_id'     : train_id,
            'asset_number' : asset_number,
            'asset_type'   : asset_type,
            'status'       : status,
            'asset_id'     : asset_id,
            'tag_id'       : tag_id,
            'start_time'   : start_time,
            'end_time'     : end_time
        })

        i += axle_count
        asset_number += 1

# Convert to dataframe
profiles_df = pd.DataFrame(all_profiles)

# Save to CSV
profiles_df.to_csv('train_profiles.csv', index=False)

# Summary stats
print("\n=== SUMMARY: ALL 50 TRAINS ===")
print(f"Total assets profiled : {len(profiles_df)}")
print(f"Tagged assets         : {len(profiles_df[profiles_df['status'] == 'TAGGED'])}")
print(f"Dummy assets          : {len(profiles_df[profiles_df['status'] == 'DUMMY'])}")
print(f"Engines found         : {len(profiles_df[profiles_df['asset_type'] == 'ENGINE'])}")
print(f"Coaches found         : {len(profiles_df[profiles_df['asset_type'] == 'COACH'])}")

print("\n=== PER TRAIN DUMMY COUNT ===")
dummy_per_train = profiles_df[profiles_df['status'] == 'DUMMY'].groupby('train_id').size()
print(dummy_per_train.to_string())




# ── STEP 5: Relative gap-based segmentation (speed independent) ───────

import numpy as np

RELATIVE_THRESHOLD = 5.0  # gap must be 5x median to be a new asset

all_profiles_v2 = []
total_rejected = 0

for train_id in tpd['train_id'].unique():

    # TPD1 only, sorted
    tpd1 = tpd[(tpd['train_id'] == train_id) & (tpd['tpd_sensor'] == 1)]
    tpd1 = tpd1.sort_values('timestamp_ms').reset_index(drop=True)

    # RFID for this train
    rfid_train = rfid[rfid['train_id'] == train_id].copy()

    # ── Cross-track read guard ─────────────────────────────────────────
    # Session ends when last axle is confirmed by TPD2
    tpd2_train  = tpd[(tpd['train_id'] == train_id) & (tpd['tpd_sensor'] == 2)]
    session_end = tpd2_train['timestamp_ms'].max()

    # Reject any RFID read that came after session end
    original_count  = len(rfid_train)
    rfid_train      = rfid_train[rfid_train['timestamp_ms'] <= session_end]
    rejected        = original_count - len(rfid_train)
    total_rejected  += rejected

    if rejected > 0:
        print(f"Train {train_id} — {rejected} cross-track read(s) rejected")
    # ──────────────────────────────────────────────────────────────────

    # Calculate gap between consecutive axles in ms
    tpd1['gap_ms'] = tpd1['timestamp_ms'].diff().dt.total_seconds() * 1000

    # Baseline — median of all gaps for this train
    median_gap = tpd1['gap_ms'].median()

    print(f"Train {train_id} | Median axle gap: {median_gap:.1f}ms | Threshold: {median_gap * RELATIVE_THRESHOLD:.1f}ms")

    # Assign segment — new segment when gap > 5x median
    segment_id = 0
    segments   = []
    for idx, row in tpd1.iterrows():
        if pd.notna(row['gap_ms']) and row['gap_ms'] > median_gap * RELATIVE_THRESHOLD:
            segment_id += 1
        segments.append(segment_id)
    tpd1['segment'] = segments

    # Process each segment as one asset
    asset_number = 1
    for seg_id, seg_df in tpd1.groupby('segment'):
        axle_count = len(seg_df)
        start_time = seg_df.iloc[0]['timestamp_ms']
        end_time   = seg_df.iloc[-1]['timestamp_ms']

        # Determine asset type by axle count
        if axle_count == 6:
            asset_type = 'ENGINE'
        elif axle_count == 4:
            asset_type = 'COACH'
        else:
            asset_type = f'UNKNOWN({axle_count}axles)'

        # Match RFID to this asset's time window
        matched = rfid_train[
            (rfid_train['timestamp_ms'] >= start_time) &
            (rfid_train['timestamp_ms'] <= end_time)
        ]

        if len(matched) > 0:
            left_read = matched[matched['antenna_id'] == 'LEFT']
            row       = left_read.iloc[0] if len(left_read) > 0 else matched.iloc[0]
            status    = 'TAGGED'
            asset_id  = row['asset_id']
            tag_id    = row['tag_id']
        else:
            status    = 'DUMMY'
            asset_id  = 'UNKNOWN'
            tag_id    = '-'

        all_profiles_v2.append({
            'train_id'     : train_id,
            'asset_number' : asset_number,
            'asset_type'   : asset_type,
            'axle_count'   : axle_count,
            'status'       : status,
            'asset_id'     : asset_id,
            'tag_id'       : tag_id,
            'start_time'   : start_time,
            'end_time'     : end_time
        })

        asset_number += 1

# Convert to dataframe
profiles_v2_df = pd.DataFrame(all_profiles_v2)

# Save to CSV
profiles_v2_df.to_csv('train_profiles_v2.csv', index=False)

print("\n=== SUMMARY V2: RELATIVE GAP SEGMENTATION ===")
print(f"Total assets profiled : {len(profiles_v2_df)}")
print(f"Tagged assets         : {len(profiles_v2_df[profiles_v2_df['status'] == 'TAGGED'])}")
print(f"Dummy assets          : {len(profiles_v2_df[profiles_v2_df['status'] == 'DUMMY'])}")
print(f"Engines found         : {len(profiles_v2_df[profiles_v2_df['asset_type'] == 'ENGINE'])}")
print(f"Coaches found         : {len(profiles_v2_df[profiles_v2_df['asset_type'] == 'COACH'])}")
print(f"Unknown asset types   : {len(profiles_v2_df[profiles_v2_df['asset_type'].str.startswith('UNKNOWN(')])}")
print(f"Cross-track reads rejected : {total_rejected}")

print("\n=== ENGINE COUNT PER TRAIN ===")
engines_per_train = profiles_v2_df[profiles_v2_df['asset_type'] == 'ENGINE'].groupby('train_id').size()
print(engines_per_train.to_string())


# ── STEP 6: TPD2 Validation (with failure handling) ───────────────────

print("\n=== TPD2 VALIDATION ===")

validation_results = []

for train_id in tpd['train_id'].unique():

    tpd1 = tpd[(tpd['train_id'] == train_id) & (tpd['tpd_sensor'] == 1)].copy()
    tpd2 = tpd[(tpd['train_id'] == train_id) & (tpd['tpd_sensor'] == 2)].copy()

    tpd1_axles = set(tpd1['axle_number'].tolist())
    tpd2_axles = set(tpd2['axle_number'].tolist())

    # Case 1 — Axles in TPD1 but missing in TPD2
    missing_in_tpd2 = tpd1_axles - tpd2_axles

    # Case 2 — Ghost reads in TPD2
    ghost_in_tpd2 = tpd2_axles - tpd1_axles

    # Case 3 — TPD2 fires before TPD1 (timestamp sync issue)
    merged = pd.merge(
        tpd1[['axle_number', 'timestamp_ms']].rename(columns={'timestamp_ms': 'tpd1_time'}),
        tpd2[['axle_number', 'timestamp_ms']].rename(columns={'timestamp_ms': 'tpd2_time'}),
        on='axle_number'
    )
    merged['delay_ms'] = (merged['tpd2_time'] - merged['tpd1_time']).dt.total_seconds() * 1000
    invalid_order = merged[merged['delay_ms'] <= 0]

    # Case 4 — Total count mismatch > 10%
    tpd1_count = len(tpd1_axles)
    tpd2_count = len(tpd2_axles)
    mismatch_pct = abs(tpd1_count - tpd2_count) / tpd1_count * 100 if tpd1_count > 0 else 0

    # Determine status
    issues = []

    if len(missing_in_tpd2) > 0:
        issues.append(f'CASE1:MISSING_AXLES({len(missing_in_tpd2)})')

    if len(ghost_in_tpd2) > 0:
        issues.append(f'CASE2:GHOST_READS({len(ghost_in_tpd2)})')

    if len(invalid_order) > 0:
        issues.append(f'CASE3:SYNC_ISSUE({len(invalid_order)})')

    if mismatch_pct > 10:
        issues.append(f'CASE4:UNRELIABLE({mismatch_pct:.1f}%)')

    # Assign final status
    if len(issues) == 0:
        status = 'OK'
        profile_trust = 'VERIFIED'
    elif 'CASE4' in str(issues):
        status = 'CRITICAL'
        profile_trust = 'UNRELIABLE'
    elif 'CASE3' in str(issues):
        status = 'CRITICAL'
        profile_trust = 'UNVERIFIED'
    elif 'CASE1' in str(issues) or 'CASE2' in str(issues):
        status = 'WARNING'
        profile_trust = 'UNVERIFIED'
    else:
        status = 'WARNING'
        profile_trust = 'UNVERIFIED'

    # Recommended action per issue
    actions = []
    if len(missing_in_tpd2) > 0:
        actions.append(f'Trust TPD1, flag axles {sorted(missing_in_tpd2)} as unconfirmed')
    if len(ghost_in_tpd2) > 0:
        actions.append(f'Ignore ghost axles {sorted(ghost_in_tpd2)} in TPD2')
    if len(invalid_order) > 0:
        actions.append('Report clock sync issue to maintenance team')
    if mismatch_pct > 10:
        actions.append('Discard profile, report sensor failure to maintenance team')

    validation_results.append({
        'train_id'        : train_id,
        'tpd1_axles'      : tpd1_count,
        'tpd2_axles'      : tpd2_count,
        'missing_in_tpd2' : len(missing_in_tpd2),
        'ghost_in_tpd2'   : len(ghost_in_tpd2),
        'invalid_order'   : len(invalid_order),
        'mismatch_pct'    : round(mismatch_pct, 1),
        'avg_delay_ms'    : round(merged['delay_ms'].mean(), 1) if len(merged) > 0 else 0,
        'status'          : status,
        'profile_trust'   : profile_trust,
        'issues'          : ', '.join(issues) if issues else 'None',
        'action'          : ' | '.join(actions) if actions else 'None'
    })

validation_df = pd.DataFrame(validation_results)
validation_df.to_csv('tpd_validation.csv', index=False)

# Summary
ok_count       = len(validation_df[validation_df['status'] == 'OK'])
warning_count  = len(validation_df[validation_df['status'] == 'WARNING'])
critical_count = len(validation_df[validation_df['status'] == 'CRITICAL'])

print(f"Trains OK           : {ok_count}")
print(f"Trains WARNING      : {warning_count}")
print(f"Trains CRITICAL     : {critical_count}")
print(f"Avg TPD2 delay      : {validation_df['avg_delay_ms'].mean():.1f}ms")

print("\n=== DETAILED VALIDATION RESULTS ===")
print(validation_df[[
    'train_id', 'tpd1_axles', 'tpd2_axles',
    'missing_in_tpd2', 'ghost_in_tpd2',
    'invalid_order', 'mismatch_pct',
    'status', 'profile_trust', 'issues'
]].to_string(index=False))

print("\n=== TRAINS NEEDING ATTENTION ===")
attention = validation_df[validation_df['status'] != 'OK']
if len(attention) == 0:
    print("All trains validated successfully — no issues found.")
else:
    for _, row in attention.iterrows():
        print(f"\nTrain {row['train_id']} [{row['status']}]")
        print(f"  Issues  : {row['issues']}")
        print(f"  Action  : {row['action']}")
        print(f"  Trust   : {row['profile_trust']}")