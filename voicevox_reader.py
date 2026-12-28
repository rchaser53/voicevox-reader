#!/usr/bin/env python3
"""Read text files aloud with a local VOICEVOX Engine."""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Iterable


DEFAULT_EXTENSIONS = ".txt,.md,.text,.rst"


def request_json(url: str, *, data: bytes | None = None) -> dict:
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(f"VOICEVOX Engine に接続できません ({url}): {exc}") from exc


def synthesize(text: str, base_url: str, speaker: int, speed: float) -> bytes:
    query = urllib.parse.urlencode({"text": text, "speaker": speaker})
    audio_query = request_json(f"{base_url}/audio_query?{query}", data=b"")
    audio_query["speedScale"] = speed
    body = json.dumps(audio_query, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url}/synthesis?speaker={speaker}",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.read()
    except urllib.error.URLError as exc:
        raise RuntimeError(f"音声合成に失敗しました: {exc}") from exc


def split_text(text: str, limit: int) -> list[str]:
    """Split on paragraph/sentence boundaries, then hard-split long sentences."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    sentences = re.split(r"(?<=[。！？.!?])\s*|\n+", text)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        while len(sentence) > limit:
            if current:
                chunks.append(current)
                current = ""
            chunks.append(sentence[:limit])
            sentence = sentence[limit:]
        candidate = f"{current} {sentence}".strip()
        if len(candidate) > limit and current:
            chunks.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def find_files(directory: Path, extensions: set[str], recursive: bool) -> Iterable[Path]:
    iterator = directory.rglob("*") if recursive else directory.iterdir()
    return sorted(path for path in iterator if path.is_file() and path.suffix.lower() in extensions)


def play_wav(data: bytes) -> None:
    """Play a WAV using an OS player, without third-party Python packages."""
    system = platform.system()
    player = "afplay" if system == "Darwin" else ("powershell" if system == "Windows" else None)
    linux_player = shutil.which("paplay") or shutil.which("aplay")
    if system == "Linux":
        player = linux_player
    elif system == "Windows":
        player = shutil.which("powershell") or shutil.which("pwsh")
    if not player:
        raise RuntimeError("音声プレーヤーが見つかりません。--output を指定してWAVを保存してください。")

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temporary:
        temporary.write(data)
        filename = temporary.name
    try:
        if system == "Windows":
            escaped = filename.replace("'", "''")
            command = [player, "-NoProfile", "-Command", f"(New-Object Media.SoundPlayer '{escaped}').PlaySync()"]
        else:
            command = [player, filename]
        subprocess.run(command, check=True)
    finally:
        Path(filename).unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="指定ディレクトリ内の文章ファイルをVOICEVOXで読み上げます")
    parser.add_argument("directory", type=Path, help="読み上げる文章ファイルがあるディレクトリ")
    parser.add_argument("--speaker", type=int, default=1, help="VOICEVOXのspeaker ID (既定: 1)")
    parser.add_argument("--host", default="http://127.0.0.1:50021", help="VOICEVOX Engine URL")
    parser.add_argument("--speed", type=float, default=1.0, help="話速 (0.5〜2.0、既定: 1.0)")
    parser.add_argument("--recursive", "-r", action="store_true", help="サブディレクトリも検索")
    parser.add_argument("--extensions", default=DEFAULT_EXTENSIONS, help=f"対象拡張子をカンマ区切りで指定 (既定: {DEFAULT_EXTENSIONS})")
    parser.add_argument("--output", type=Path, help="合成したWAVを保存するディレクトリ (指定時は再生しません)")
    parser.add_argument("--chunk-size", type=int, default=180, help="合成ごとの最大文字数 (既定: 180)")
    args = parser.parse_args(argv)

    directory = args.directory.expanduser()
    if not directory.is_dir():
        parser.error(f"ディレクトリが見つかりません: {directory}")
    if not 0.5 <= args.speed <= 2.0:
        parser.error("--speed は 0.5 から 2.0 の範囲で指定してください")
    if args.chunk_size < 1:
        parser.error("--chunk-size は1以上で指定してください")
    extensions = {ext.strip().lower() if ext.strip().startswith(".") else f".{ext.strip().lower()}" for ext in args.extensions.split(",") if ext.strip()}
    files = list(find_files(directory, extensions, args.recursive))
    if not files:
        print(f"対象ファイルがありません: {directory} ({', '.join(sorted(extensions))})", file=sys.stderr)
        return 1

    base_url = args.host.rstrip("/")
    output = args.output.expanduser() if args.output else None
    if output:
        output.mkdir(parents=True, exist_ok=True)

    try:
        for file_index, path in enumerate(files, 1):
            try:
                contents = path.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError) as exc:
                print(f"スキップ: {path}: {exc}", file=sys.stderr)
                continue
            chunks = split_text(contents, args.chunk_size)
            if not chunks:
                print(f"空のためスキップ: {path}")
                continue
            print(f"[{file_index}/{len(files)}] {path}")
            for chunk_index, chunk in enumerate(chunks, 1):
                audio = synthesize(chunk, base_url, args.speaker, args.speed)
                if output:
                    target = output / f"{file_index:03d}_{path.stem}_{chunk_index:04d}.wav"
                    target.write_bytes(audio)
                    print(f"  保存: {target}")
                else:
                    play_wav(audio)
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        print(f"エラー: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
