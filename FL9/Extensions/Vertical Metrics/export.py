"""FontLab post-process script for static and variable TT and PS profiles."""


def postprocess(data):
    from runpy import run_path
    from pathlib import Path
    import fontlab as fl

    prefs = fl.flPreferences()
    folder = Path(prefs.dataPath or prefs.dataPathDefault) / 'Vertical Metrics'
    run_path(str(folder / 'fl9_vertical_export.py'))['postprocess'](data)
