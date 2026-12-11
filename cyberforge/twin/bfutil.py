"""Small Batfish helpers shared by the twin L3 adapter (optional dependency: pybatfish)."""
import json


def frame_rows(df):
    return json.loads(df.to_json(orient="records", default_handler=str))
