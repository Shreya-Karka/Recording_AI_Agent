import glob
import os
import subprocess

FPS = 24


def audio_seconds(path: str) -> float:
    """Ask ffprobe (comes with FFmpeg) how long an audio file is."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True,
    )
    return float(result.stdout.strip())


def make_clip(image: str, audio: str, out_path: str) -> None:
    """One section = one picture shown for exactly as long as its audio."""
    seconds = audio_seconds(audio) + 0.5          # half a second of breathing room
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-loop", "1", "-framerate", str(FPS), "-i", image,   # input 1: the picture, repeated
        "-i", audio,                                          # input 2: the narration
        "-af", "apad",                                        # pad audio with silence at the end
        "-t", f"{seconds:.2f}",                               # clip length = audio length
        "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
        out_path,
    ], check=True)


def join_clips(clips: list[str], out_path: str) -> None:
    """Glue clips end to end. All clips have the same settings, so FFmpeg can
    copy them without re-encoding (-c copy): fast and no quality loss."""
    list_file = out_path + ".txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for clip in clips:
            path = os.path.abspath(clip).replace("\\", "/")   # Windows: C:\a -> C:/a
            f.write(f"file '{path}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", list_file, "-c", "copy", out_path], check=True)
    os.remove(list_file)


if __name__ == "__main__":
    images = sorted(glob.glob("output/images/*.png"))
    audios = sorted(glob.glob("output/audio/*.mp3") + glob.glob("output/audio/*.wav"))
    if len(images) != len(audios):
        raise SystemExit(f"Mismatch: {len(images)} images but {len(audios)} audio files. "
                         "Re-run slides.py and tts.py on the same plan.json.")

    os.makedirs("output/clips", exist_ok=True)
    clips = []
    for i, (image, audio) in enumerate(zip(images, audios), start=1):
        clip = f"output/clips/{i:02d}.mp4"
        make_clip(image, audio, clip)
        clips.append(clip)
        print(f"  clip {i:02d}: {os.path.basename(image)} + {os.path.basename(audio)}")

    join_clips(clips, "output/class.mp4")
    print(f"Done: output/class.mp4 ({audio_seconds('output/class.mp4') / 60:.1f} min)")