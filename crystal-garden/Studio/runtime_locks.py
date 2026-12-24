"""Create the shared lock files that a fresh clone does not contain."""
from pathlib import Path

LOCKS = ('painter-studio-v01/studio.lock', 'painter-api-v01/painter.lock')

def ensure(home):
    # Face Studio opens painter.lock read-only and expects at least one byte.
    for name in LOCKS:
        path = Path(home)/name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('ab') as f:
            if f.tell() == 0:
                f.write(b'0')
