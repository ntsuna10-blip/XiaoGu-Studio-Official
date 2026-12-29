#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Packs the corresponding source of the LGPL and MPL parts inside the bundled OpenCode program, together with
# the source of Bun and OpenCode that is needed to relink it. Publish the archive beside every wheel or installer.
# Usage: scripts/release/opencode-sources.sh <output directory>
set -euo pipefail
# Fixed identity and time, so that the same pins give the same archive.
export GIT_AUTHOR_NAME=sources GIT_AUTHOR_EMAIL= GIT_COMMITTER_NAME=sources GIT_COMMITTER_EMAIL= \
  GIT_AUTHOR_DATE='1700000000 +0000' GIT_COMMITTER_DATE='1700000000 +0000'
mkdir -p "$1"; out=$(cd "$1" && pwd); version=1.19.5
root=$(cd "$(dirname "$0")/../.." && pwd)
grep -q "\"opencode-ai\": \"$version\"" "$root/package.json" || { echo "package.json bundles another OpenCode version: update the pins" >&2; exit 1; }
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
stage="$work/XiaoGu-Studio-opencode-$version-sources"; mkdir "$stage"

pack() { # name, repository, commit, paths...
  local name=$1 repository=$2 commit=$3; shift 3
  git init -q "$work/$name"
  git -C "$work/$name" remote add origin "https://github.com/$repository.git"
  git -C "$work/$name" fetch -q --depth 1 --filter=blob:none origin "$commit"
  # A tree of the wanted paths only: git archive would otherwise download every file of the repository first.
  git -C "$work/$name" ls-tree -r "$commit" -- "$@" | git -C "$work/$name" update-index --index-info
  git -C "$work/$name" archive --prefix="$name/" "$(git -C "$work/$name" write-tree --missing-ok |
    xargs git -C "$work/$name" commit-tree -m "$commit")" |
    gzip -n -9 > "$stage/$name-${commit:0:12}.tar.gz"
}
crate() { # name, version, sha256
  curl -sfL --retry 3 "https://static.crates.io/crates/$1/$1-$2.crate" -o "$stage/$1-$2.crate"
  echo "$3  $stage/$1-$2.crate" | sha256sum -c --quiet
}

pack opencode anomalyco/opencode 810c0eba1a7348036f8bdf61e6632d0c36c6876c &
pids=$!
pack bun oven-sh/bun 38afee6c84fcf48c0edb2466aa4b27d287a59c30 & pids="$pids $!"
# JavaScriptCore, WTF and bmalloc with their build files; browser engine, tests and websites are not linked into Bun.
pack webkit oven-sh/WebKit d6375c72affe0f70222cdcb45012b10f0bf3a9d5 CMakeLists.txt CMakePresets.json Configurations \
  Dockerfile icu scripts Source/CMakeLists.txt Source/JavaScriptCore Source/WTF Source/bmalloc Source/cmake \
  Source/ThirdParty/unifdef Source/ThirdParty/capstone Source/ThirdParty/gtest Source/ThirdParty/gmock Tools/TestWebKitAPI \
  Source/WebCore/LICENSE-LGPL-2 Source/WebCore/LICENSE-LGPL-2.1 Source/WebCore/LICENSE-APPLE Tools/CMakeLists.txt Tools/Scripts & pids="$pids $!"
pack tinycc oven-sh/tinycc 05f0fafaa3be31e31d7b4b5c17dc60f62c991171 & pids="$pids $!"
# libgit2 is GPL version 2 with a linking exception; the other crates are MPL-2.0.
crate libgit2-sys 0.18.7+1.9.6 23c7391e4b9f4ffab1a624223cc1d7385ff9a678f490768add717de7ea2f4d89
crate cssparser 0.36.0 dae61cf9c0abb83bd659dab65b7e4e38d8236824c85f0f804f173567bda257d2
crate cssparser-macros 0.6.1 13b588ba4ac1a99f7f2964d24b3d896ddc6bf847ee3855dbd4366f058cfcd331
crate dtoa-short 0.3.5 cd1511a7b6a56299bd043a9c167a6d2bfb37bf84a6dfceaba651168adfb43c87
crate selectors 0.33.0 feef350c36147532e1b79ea5c1f3791373e61cbd9a6a2615413b3807bb164fb7
crate option-ext 0.2.0 04744f49eae99ab78e0d5c0b603ab218f515ea8cfe5a456d7629ad883a3b6e7d
for pid in $pids; do wait "$pid"; done

cp "$root/scripts/release/opencode-sources.sh" "$stage/"
(cd "$stage" && sha256sum -- * > SHA256SUMS)
archive="$out/XiaoGu-Studio-opencode-$version-sources.tar"
tar --sort=name --mtime='@0' --owner=0 --group=0 --numeric-owner -C "$work" -cf "$archive" "$(basename "$stage")"
(cd "$out" && sha256sum "$(basename "$archive")" | tee "$(basename "$archive").sha256")
