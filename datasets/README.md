# Datasets Directory

Place supported Speech Emotion Recognition (SER) datasets here before running `scripts/train_audio_model.py`:

- **RAVDESS**: Ryerson Audio-Visual Database of Emotional Speech and Song
  - Expected layout: `datasets/RAVDESS/Actor_01/03-01-01-01-01-01-01.wav`
- **CREMA-D**: Crowd-sourced Emotional Multimodal Actors Dataset
  - Expected layout: `datasets/CREMA-D/1001_DFA_ANG_XX.wav`
- **TESS**: Toronto Emotional Speech Set
  - Expected layout: `datasets/TESS/OAF_angry/OAF_back_angry.wav`
- **SAVEE**: Surrey Audio-Visual Expressed Emotion
  - Expected layout: `datasets/SAVEE/DC_a01.wav`

All four datasets are mapped into our 6 canonical emotion classes:
`Happy`, `Sad`, `Angry`, `Neutral`, `Fear`, `Surprise`.

See `docs/ARCHITECTURE.md` and `README.md` for speaker-independent train/validation/test splitting details.
