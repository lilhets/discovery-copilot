# Scenarios

Synthetic discovery call transcripts. All companies are fictional.

| Set | Transcripts | Use |
| --- | --- | --- |
| Dev | 01 to 08 | Tuning prompts and settings. |
| Test | 09 to 12 | Measured once per step, after tuning, never used to tune. |
| Stress | 13 to 16 | Measured once, never tuned on. Written in a deliberately different style to estimate how the copilot behaves on real calls: automatic transcription errors, non-native English, rambling or off-topic speakers, a customer who talks in technologies instead of needs, several people around one laptop, a call cut short with no summary. |
| Exam | 17 to 24 | Step 3 final exam, run once on 2026-12-24 with step 3 frozen. Now seen: a new version needs a new exam. |

For step 3, sets 01 to 16 were all used for tuning (split `tune` in `eval/splits.json`).

The `Type:` line in the headers of 01 to 16 describes the case for the reader. `backend/transcript.py` removes it before the model sees the transcript, because it can give the answer away.

The transcripts assume the call has been diarized (each turn has a speaker) and that the presales engineer's turns are labelled `[Presales]`.
