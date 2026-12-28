# VOICEVOX Reader CLI

指定したディレクトリ内の文章ファイルを、起動中のVOICEVOX Engineで読み上げるCLIです。Python 3.10以上を使い、追加パッケージは不要です。

## 使い方

VOICEVOX Engineを起動してから実行します。既定の接続先は `http://127.0.0.1:50021` です。

```sh
python3 voicevox_reader.py ./articles
```

既定ではディレクトリ直下の `.txt`、`.md`、`.text`、`.rst` をファイル名順に読み上げます。UTF-8の文章ファイルに対応します。

```sh
# サブディレクトリも含める
python3 voicevox_reader.py ./articles --recursive

# 話者と話速を指定
python3 voicevox_reader.py ./articles --speaker 3 --speed 1.2

# 対象拡張子を変更
python3 voicevox_reader.py ./articles --extensions .txt,.md,.html

# 再生せず、合成したWAVを保存
python3 voicevox_reader.py ./articles --output ./audio

# 別のVOICEVOX Engineに接続
python3 voicevox_reader.py ./articles --host http://localhost:50021
```

`--output` を使わない場合、macOSでは `afplay`、Linuxでは `paplay` または `aplay`、WindowsではPowerShellのWAV再生機能で再生します。話者IDはVOICEVOX Engineの `/speakers` APIで確認できます。
