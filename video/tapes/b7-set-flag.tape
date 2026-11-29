# Beat 7 (CLI lane): direct, ungoverned on/off toggle (journaled, undo-able).
Output "video/captures/b7-set-flag.mp4"
Set FontSize 22
Set TypingSpeed 35ms
#@ run video/capture/reseed.sh
Sleep 800ms
#@ mark b7-set-flag
Type "fp set-flag app_comments --on --as mann --reason 'open comments in production'"
Enter
Wait /falcons \$ $/ 60s
Sleep 4s
Screenshot "/tmp/b7.png"
