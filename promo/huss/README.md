# The huss

The breath sound for every "Huss huss huss" ad. The owner approved it on
2026-12-02 and asked for it to be used for all Huss projects from then on.

- `huss.py` makes it. Every breath is new, so nothing is a repeated sample.
- `huss_params.json` holds its fitted settings. Do not refit or edit them.

Make a demo (two triplets, timed like the reference):

    python3 -c "import numpy as np, huss; from scipy.io import wavfile; r=np.random.default_rng(1); y=np.zeros(int(1.6*huss.SR))
    for t0 in (0.1, 0.9):
        for at, x in huss.triplet(r, start=t0):
            i=int(at*huss.SR); y[i:i+len(x)]+=x[:len(y)-i]
    wavfile.write('huss_demo.wav', huss.SR, (y/abs(y).max()*.8*32767).astype('int16'))"

See `docs/HANDOFF.md`, "The ad series", for how it was made and how to mix it.
