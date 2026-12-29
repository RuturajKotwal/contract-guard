#!/bin/sh
set -eu

version=1.46.0
case "$(uname -s):$(uname -m)" in
  Darwin:arm64|Darwin:x86_64)
    platform=darwin_all
    digest=a3e21a4d715f4b53ab2cef7cc5c8ec3da5916eefb60c318bf34a829ec0ab05ec
    ;;
  Linux:x86_64)
    platform=linux_amd64
    digest=f426537c8798109d096d2b72e63b02bfcc1de03f3b732c215032b872f76b39c9
    ;;
  Linux:aarch64)
    platform=linux_arm64
    digest=10b4eaab5e1f43021a9963b9087710b0603c430cb14b24c5897568cffce275a9
    ;;
  *)
    printf '%s\n' 'No pinned oasdiff archive for this platform.' >&2
    exit 1
    ;;
esac

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
archive="oasdiff_${version}_${platform}.tar.gz"
url="https://github.com/oasdiff/oasdiff/releases/download/v${version}/${archive}"
curl --fail --silent --show-error --location --max-time 60 --output "$scratch/$archive" "$url"
printf '%s  %s\n' "$digest" "$scratch/$archive" | shasum -a 256 -c
tar -xzf "$scratch/$archive" -C "$scratch" oasdiff
"$scratch/oasdiff" --version
mkdir -p artifacts/tools
install -m 755 "$scratch/oasdiff" artifacts/tools/oasdiff
