import shutil
import requests
from pathlib import Path


class FileDownloader:
    def download(
        self,
        url: str,
        save_path: str,
        params: dict | None = None,
        chunk_size: int = 8192,
    ) -> None:
        """Download a file from a URL and save it to disk."""
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)

        response = requests.get(url, params=params, stream=True)
        response.raise_for_status()

        with open(save_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=chunk_size):
                if chunk:
                    f.write(chunk)

    def copy_local(
        self,
        source_path: str,
        save_path: str,
    ) -> None:
        """Copy a local file to the target save path."""
        source = Path(source_path)
        if not source.exists():
            raise FileNotFoundError(f"Local file not found: {source}")
        if not source.is_file():
            raise ValueError(f"Path is not a file: {source}")

        dest = Path(save_path)
        dest.parent.mkdir(parents=True, exist_ok=True)

        shutil.copy2(source, dest)