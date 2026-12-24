from flask import Flask, render_template
import pandas as pd

app = Flask(__name__)

# Load data once when server starts
profiles = pd.read_csv('train_profiles_v2.csv')
validation = pd.read_csv('tpd_validation.csv')

# Merge profiles with validation
merged = profiles.merge(validation[['train_id', 'status', 'profile_trust']], on='train_id', how='left')

@app.route('/')
def index():
    # Summary stats
    stats = {
        'total_trains'  : profiles['train_id'].nunique(),
        'total_assets'  : len(profiles),
        'tagged'        : len(profiles[profiles['status'] == 'TAGGED']),
        'dummy'         : len(profiles[profiles['status'] == 'DUMMY']),
        'engines'       : len(profiles[profiles['asset_type'] == 'ENGINE']),
        'coaches'       : len(profiles[profiles['asset_type'] == 'COACH']),
        'verified'      : len(validation[validation['profile_trust'] == 'VERIFIED']),
    }

    # Train list with engine count and dummy count
    train_list = []
    for train_id in profiles['train_id'].unique():
        train_data    = profiles[profiles['train_id'] == train_id]
        val_data      = validation[validation['train_id'] == train_id].iloc[0]
        dummy_count   = len(train_data[train_data['status'] == 'DUMMY'])
        engine_count  = len(train_data[train_data['asset_type'] == 'ENGINE'])
        total_assets  = len(train_data)

        train_list.append({
            'train_id'     : train_id,
            'total_assets' : total_assets,
            'engine_count' : engine_count,
            'dummy_count'  : dummy_count,
            'trust'        : val_data['profile_trust'],
            'val_status'   : val_data['status']
        })

    return render_template('index.html', stats=stats, train_list=train_list)

@app.route('/train/<train_id>')
def train_detail(train_id):
    train_data = profiles[profiles['train_id'] == train_id].copy()
    val_data   = validation[validation['train_id'] == train_id].iloc[0]

    assets = train_data.to_dict('records')

    return render_template('train.html',
        train_id   = train_id,
        assets     = assets,
        val_status = val_data['status'],
        trust      = val_data['profile_trust'],
        tpd1_axles = val_data['tpd1_axles'],
        tpd2_axles = val_data['tpd2_axles'],
        avg_delay  = val_data['avg_delay_ms']
    )

if __name__ == '__main__':
    app.run(debug=True)