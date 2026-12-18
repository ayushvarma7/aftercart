#!/bin/sh
set -e
# Build data and the logistic model on first start (cached in the tme-data volume).
python -m tme_data.build --if-missing || python -m tme_data.build --synthetic --if-missing
if [ ! -f "$TME_DATA_DIR/models/lr.json" ]; then
  python backend/scripts/train_lr.py --seed 21 --n-train 60000
fi
exec uvicorn tme_server.main:build_app --factory --host 0.0.0.0 --port 8000 --app-dir backend/src
