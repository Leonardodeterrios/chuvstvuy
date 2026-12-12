# Медитации для /spa/: голос Яндекс SpeechKit (Алёна, тёплая интонация) + мягкая фоновая музыка,
# которую скрипт сам генерирует (тихие аккорды и шум воды, своя, без лицензий). Запуск в Cloud Shell:
#   pip install --user --break-system-packages numpy imageio-ffmpeg
#   T=$(yc iam create-token) python3 make2.py   (дальше загрузка в бакет делает make2.sh)
import json, os, subprocess, sys, urllib.parse, urllib.request
import numpy as np

SR = 48000
FOLDER = "b1g4ee9h4vh8thnpp6gm"
OUT = "/tmp/med2"


def tts(ssml):
    data = urllib.parse.urlencode({"ssml": ssml, "lang": "ru-RU", "voice": "alena", "emotion": "good", "speed": "0.82",
                                   "format": "lpcm", "sampleRateHertz": str(SR), "folderId": FOLDER}).encode()
    req = urllib.request.Request("https://tts.api.cloud.yandex.net/speech/v1/tts:synthesize", data=data,
                                 headers={"Authorization": "Bearer " + os.environ["T"]})
    with urllib.request.urlopen(req, timeout=120) as r:
        return np.frombuffer(r.read(), dtype="<i2").astype(np.float32) / 32768


def smooth(x, n):  # простой фильтр низких частот скользящим средним
    c = np.cumsum(np.concatenate([np.zeros(n, np.float64), x.astype(np.float64)]))
    y = (c[n:] - c[:-n]) / n
    return np.roll(y, -(n // 2)).astype(np.float32)


def ambient(sec, seed):
    rng = np.random.default_rng(seed)
    n = int(sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    # аккорды: Fmaj7, Am7, Dm9, Cmaj7 (частоты в Гц), каждый по 12 с с плавным переходом
    chords = [[87.31, 174.61, 220.0, 261.63, 329.63], [110.0, 164.81, 220.0, 261.63, 392.0],
              [73.42, 146.83, 220.0, 261.63, 329.63], [65.41, 130.81, 196.0, 246.94, 329.63]]
    step = 12.0
    pad = np.zeros(n, dtype=np.float32)
    for i in range(int(sec // step) + 2):
        ch = chords[(i + seed) % len(chords)]
        a = int(i * step * SR) - int(3 * SR)
        L = int((step + 6) * SR)
        s0, s1 = max(0, a), min(n, a + L)
        if s1 <= s0:
            continue
        tt = (np.arange(s0, s1) - a) / SR
        env = np.sin(np.pi * np.clip(tt / (step + 6), 0, 1)) ** 2  # мягкое нарастание и затухание
        seg = np.zeros(s1 - s0, dtype=np.float32)
        for f in ch:
            for d in (-0.6, 0.0, 0.6):  # лёгкая расстройка, «хоровой» звук
                ph = rng.uniform(0, 2 * np.pi)
                seg += np.sin(2 * np.pi * (f + d) * tt + ph) * (0.6 if f < 120 else 0.35)
        pad[s0:s1] += seg * env
    # шум воды: отфильтрованный шум с медленной волной громкости
    noise = smooth(rng.standard_normal(n).astype(np.float32), 400)
    noise *= 0.5 + 0.5 * np.sin(2 * np.pi * t / 9.0 + 1.3)
    sig = pad / (np.abs(pad).max() + 1e-6) + 0.35 * noise / (np.abs(noise).max() + 1e-6)
    # простая «комната»: несколько затухающих отражений
    out = sig.copy()
    for dl, g in ((0.31, 0.35), (0.47, 0.25), (0.73, 0.18), (1.1, 0.12)):
        k = int(dl * SR)
        out[k:] += g * sig[:-k]
    out = smooth(out, 6)
    return out / (np.abs(out).max() + 1e-6)


def build(mid, ssml, seed):
    v = tts(ssml)
    lead, tail = 4.0, 7.0
    n = int((len(v) / SR + lead + tail) * SR)
    voice = np.zeros(n, dtype=np.float32)
    s = int(lead * SR)
    voice[s:s + len(v)] = v
    mus = ambient(n / SR, seed)
    # громкость музыки: тихо под голосом, чуть громче в паузах и в начале/конце
    venv = smooth(np.abs(voice), int(0.4 * SR))
    duck = 1 - 0.55 * np.clip(venv / (venv.max() * 0.25 + 1e-6), 0, 1)
    fade = np.minimum(1, np.minimum(np.arange(n) / (3 * SR), (n - np.arange(n)) / (5 * SR)))
    mix = voice * 0.95 + mus * 0.16 * duck * fade
    mix /= max(1.0, np.abs(mix).max() / 0.97)
    wav = os.path.join(OUT, mid + ".wav")
    import wave
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype("<i2").tobytes())
    import imageio_ffmpeg
    mp3 = os.path.join(OUT, mid + ".mp3")
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", wav, "-ac", "1", "-b:a", "96k", mp3], check=True)
    os.remove(wav)
    print(mid, round(n / SR), "с", os.path.getsize(mp3) // 1024, "КБ", flush=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    scripts = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "/tmp/scripts.json", encoding="utf-8"))
    for i, (mid, ssml) in enumerate(scripts.items()):
        build(mid, ssml, i)
