# Building and contributing

Use Python 3.12 and a separate environment. Install `requirements-dev.txt` and run `python -B -X utf8 -m unittest discover -s tests`. Keep the sample synthetic and test both single manuscripts and file groups. New UI controls use the existing three themes and the same outline icons. Avoid app-wide filters on manuscript graphics.

For a local build, use a dedicated relocatable CPython, a fresh wheel directory and an empty output path. Run `python -m pip install --only-binary=:all: -r requirements.txt --target <wheels>` then `python tools/runtime.py <empty-output> <wheels>`. Copy only tracked source files beside runtime. Verify the bundle after extraction. Never package client settings, the application state directory or personal projects. Always inspect the dependency licenses and platform binaries before distribution.

Submit reproducible steps and redacted diagnostics. Keep edits to the author’s source behind a preview and explicit confirmation. The test workflow does not publish releases.
