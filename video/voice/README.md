# Voiceover

`narration.mp3` is ONE continuous ElevenLabs take of the `>` lines in `docs/demo-script.md`
(voice **Eric**, `eleven_multilingual_v2`, stability 0.40 / style 0.35 / similarity 0.80).
`narration.alignment.json` is the API's character-level timing for that take; Remotion uses
it for scene boundaries (paragraph breaks) and captions.

Take history: take 1 was rejected because "Siddhesh approves… bound to a hash" was heard as
"seed hash" and "no approve tool" as "no approved tool". Beat 3 was reworded and the
whole take regenerated (take 2 = this file). Checked with whisper.cpp (base.en) transcription.

Regenerate (key from the shell environment only, never a file):

    python video/voice/tts_take.py take N   # then rename take-N.* to narration.*
