import pickle

import joblib

# ruleid: unverified-model-load
joblib.load("model.joblib")
# ruleid: unverified-model-load
pickle.loads(b"")
# ok: unverified-model-load
joblib.dump({}, "model.joblib")
