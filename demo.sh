#!/usr/bin/env bash
# Prova de interoperabilidade: cria um repositório com o gitdz e deixa o
# git de verdade inspecionar o resultado.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
GZ="python3 $DIR/gitdz.py"
ALVO="${1:-$(mktemp -d)}"

mkdir -p "$ALVO"
cd "$ALVO"

echo "linha um" > a.txt
mkdir -p src && echo 'print("oi")' > src/main.py
echo '#!/bin/sh' > run.sh && chmod +x run.sh

echo "--- gitdz init ---"
$GZ init

echo "--- gitdz add . ---"
$GZ add .

echo "--- gitdz commit ---"
$GZ commit -m "primeiro commit, escrito pelo gitdz"

echo
echo "=== agora o git de verdade ==="
echo "--- git log --oneline ---"
git log --oneline

echo "--- git fsck --strict ---"
git fsck --strict && echo "(nenhum erro)"

echo "--- git ls-tree -r HEAD ---"
git ls-tree -r HEAD

echo "--- git status --short ---"
git status --short && echo "(árvore limpa)"

echo "--- git show --stat ---"
git show --stat --oneline HEAD
