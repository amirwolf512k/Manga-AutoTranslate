"""Mirror the shared Neko and region editor scripts into Android's offline reader."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT / 'android/app/src/main/assets/reader.html'


def sync():
    web = (ROOT / 'manga_app.py').read_text(encoding='utf-8')
    reader = ANDROID.read_text(encoding='utf-8')
    for marker, end in [('/* Neko2D v', '"""'), ('/* Shared region editor.', '</script>')]:
        start = web.index(marker)
        script = web[start:web.index(end, start)].rstrip()
        a = reader.index(marker)
        reader = reader[:a] + script + '\n' + reader[reader.index('</script>', a):]
    return reader


if __name__ == '__main__':
    ANDROID.write_text(sync(), encoding='utf-8')
