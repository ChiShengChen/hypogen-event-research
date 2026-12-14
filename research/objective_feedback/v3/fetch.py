"""Optional download. Public weights stay outside the repository."""

from tasks import MODELS, Path
from urllib.request import urlopen
import hashlib, sys


def hash_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def get(folder, model, download=False):
    repo, rev, filename, expected = MODELS[model]
    path = Path(folder) / (model + ".gguf")
    if not path.is_file() and download:
        path.parent.mkdir(exist_ok=True, parents=True)
        u = f"https://huggingface.co/{repo}/resolve/{rev}/{filename}"
        tmp = path.with_suffix(".part")
        with urlopen(u, timeout=150) as s, tmp.open("wb") as f:
            while block := s.read(1024 * 1024):
                f.write(block)
        if hash_file(tmp) != expected:
            raise ValueError("Incorrect digest")
        tmp.rename(path)
    if hash_file(path) != expected:
        raise ValueError("Unexpected weights")
    return str(path)


if __name__ == "__main__":
    for key in MODELS:
        print(get(sys.argv[1], key, True))
