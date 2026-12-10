"""Model dosyalarını indirir ve test edilen sürümlerin SHA-256 değerlerini doğrular."""
import hashlib
import json
import shutil
import tempfile
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file,"sha256").hexdigest()

def prepare():
    folder=ROOT/"models"
    folder.mkdir(exist_ok=True)
    for name,info in json.loads((ROOT/"models.json").read_text()).items():
        target=folder/name
        if target.exists() and digest(target)==info["sha256"]:
            continue
        print(f"İndiriliyor: {name}",flush=True)
        with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:
            temp=Path(f.name)
        try:
            with urllib.request.urlopen(info["url"],timeout=60) as response,temp.open("wb") as f:
                shutil.copyfileobj(response,f)
            if digest(temp)!=info["sha256"]:
                raise RuntimeError(f"Model dosyasının doğrulaması başarısız: {name}")
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)
    print("Modeller hazır.")

if __name__=="__main__":
    prepare()
